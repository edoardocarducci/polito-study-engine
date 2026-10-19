import os
import re
import time
from pathlib import Path
from typing import List, Dict, Any, Optional
from bs4 import BeautifulSoup
import requests
from src.db.ledger import StateLedger

MAGIC_BYTES = {
    "pdf": b"%PDF-",
    "zip": b"PK\x03\x04",
    "mp4": b"ftyp"
}

class PolitoScraper:
    def __init__(self, ledger: StateLedger, session: Optional[requests.Session] = None):
        self.ledger = ledger
        self.session = session or requests.Session()

    def discover_courses(self, page = None, target_semesters: List[int] = [1]) -> List[Dict[str, Any]]:
        """
        Analizza la home del Portale della Didattica / Carico Didattico
        ed estrae tutti i corsi attivi del 1° semestre.
        Funziona sia via sessione HTTP diretta (ultra-veloce) sia tramite Playwright.
        """
        print("[*] Ricerca insegnamenti del 1° semestre dal Portale della Didattica...")
        courses = []
        seen_codes = set()

        # 1. Tentativo prioritario: API REST JSON ufficiale PoliTo (dalla nuova SPA)
        try:
            api_url = "https://didattica.polito.it/pls/portal30/sviluppo.studente.getStudentData"
            headers = {
                "X-Requested-With": "XMLHttpRequest",
                "Content-Type": "text/x-json",
                "Referer": "https://didattica.polito.it/pls/static/studente/",
                "Accept": "application/json, text/javascript, */*; q=0.01"
            }
            res_api = self.session.get(api_url, headers=headers, timeout=15)
            if res_api.status_code == 200:
                payload = res_api.json()
                data_obj = payload.get("data") if isinstance(payload.get("data"), dict) else payload
                corsi_list = data_obj.get("corsi") or payload.get("corsi") or []
                
                for item in corsi_list:
                    code = str(item.get("cod_ins") or item.get("id") or item.get("codice", "")).strip().upper()
                    name = item.get("nome") or item.get("descrizione") or item.get("name", f"Corso_{code}")
                    periodo = item.get("periodo") or item.get("semestre") or 1
                    try:
                        sem = int(str(periodo)[0])
                    except Exception:
                        sem = 1
                    
                    if code and code not in seen_codes and sem in target_semesters:
                        seen_codes.add(code)
                        c_url = f"https://didattica.polito.it/pls/portal30/sviluppo.pkg_appl_pds.in?p_insegnamento={code}"
                        courses.append({
                            "course_code": code,
                            "course_name": name,
                            "semester": sem,
                            "url": c_url
                        })
                        self.ledger.upsert_course(code=code, name=name, semester=sem, url=c_url)
                        print(f"  [+] Rilevato corso 1° semestre (da API): [{code}] {name}")
                if courses:
                    return courses
        except Exception:
            pass

        # 2. Fallback: Scraping HTML
        portal_url = "https://didattica.polito.it/pls/portal30/sviluppo.pkg_appl_pds.in"
        if page is not None:
            page.goto(portal_url, wait_until="domcontentloaded", timeout=30000)
            time.sleep(1.5)
            html_text = page.content()
        else:
            res = self.session.get(portal_url, timeout=20)
            html_text = res.text

        soup = BeautifulSoup(html_text, "html.parser")
        course_links = soup.find_all("a", href=re.compile(r"p_insegnamento=([0-9A-Za-z]+)", re.IGNORECASE))
        seen_codes = set()
        
        for link in course_links:
            href = link.get("href", "")
            match = re.search(r"p_insegnamento=([0-9A-Za-z]+)", href, re.IGNORECASE)
            if not match:
                continue
            
            code = match.group(1).upper()
            if code in seen_codes:
                continue
            seen_codes.add(code)

            name = link.get_text(strip=True) or f"Corso_{code}"
            
            parent_tr = link.find_parent("tr")
            row_text = parent_tr.get_text(" ", strip=True) if parent_tr else ""
            
            semester = 1
            if "2° periodo" in row_text.lower() or "semestre 2" in row_text.lower() or "periodo: 2" in row_text.lower():
                semester = 2

            if semester in target_semesters:
                full_url = href if href.startswith("http") else f"https://didattica.polito.it{href}"
                courses.append({
                    "course_code": code,
                    "course_name": name,
                    "semester": semester,
                    "url": full_url
                })
                self.ledger.upsert_course(code=code, name=name, semester=semester, url=full_url)
                print(f"  [+] Rilevato corso 1° semestre: [{code}] {name}")

        return courses

    def harvest_materials(self, course_url: str, course_code: str, course_name: str, cache_dir: str, page = None):
        """
        Scansiona la sezione 'Materiale' dell'insegnamento e scarica i file PDF/ZIP.
        """
        print(f"\n[*] Scansione materiale per il corso: {course_name} ({course_code})")
        course_dir = Path(cache_dir) / f"{course_code}_{course_name[:20].replace(' ', '_')}" / "02_Materiale_Didattico"
        os.makedirs(course_dir, exist_ok=True)

        if page is not None:
            page.goto(course_url, wait_until="domcontentloaded")
            html_text = page.content()
        else:
            try:
                res = self.session.get(course_url, timeout=20)
                html_text = res.text
            except Exception as e:
                print(f"  [!] Errore accesso a {course_url}: {e}")
                return

        soup = BeautifulSoup(html_text, "html.parser")
        download_links = soup.find_all("a", href=re.compile(r"(download|materiale|allegato|\.pdf|\.zip)", re.IGNORECASE))

        for idx, link in enumerate(download_links):
            href = link.get("href", "")
            if not href or href.startswith("javascript"):
                continue
            
            full_url = href if href.startswith("http") else f"https://didattica.polito.it{href}"
            title = link.get_text(strip=True) or f"Materiale_{idx}"
            title_clean = re.sub(r'[\\/*?:"<>|]', "_", title)

            node_match = re.search(r"id=([0-9]+)", full_url, re.IGNORECASE)
            node_id = node_match.group(1) if node_match else f"{course_code}_{idx}"
            mat_id = f"{course_code}_{node_id}"

            if self.ledger.is_material_already_synced(mat_id):
                continue

            target_filename = f"{title_clean}.pdf" if not any(title_clean.lower().endswith(ext) for ext in [".pdf", ".zip", ".docx"]) else title_clean
            target_path = course_dir / target_filename

            try:
                res = self.session.get(full_url, stream=True, timeout=30)
                if res.status_code == 200:
                    first_bytes = res.raw.read(16)
                    if b"<!DOCTYPE" in first_bytes or b"<html" in first_bytes:
                        continue
                    
                    with open(target_path, "wb") as f:
                        f.write(first_bytes)
                        for chunk in res.iter_content(chunk_size=65536):
                            f.write(chunk)

                    file_hash = StateLedger.compute_sha256(str(target_path))
                    file_size = os.path.getsize(target_path)
                    
                    self.ledger.record_material(
                        mat_id=mat_id,
                        course_code=course_code,
                        title=title,
                        original_url=full_url,
                        local_path=str(target_path),
                        sha256=file_hash,
                        size_bytes=file_size,
                        sync_status="downloaded"
                    )
                    print(f"  [✓] Scaricato: {target_filename} ({file_size // 1024} KB)")
            except Exception as e:
                print(f"  [!] Errore download {full_url}: {e}")

    def harvest_lectures(self, course_url: str, course_code: str, course_name: str, page = None) -> List[Dict[str, Any]]:
        """
        Scansiona la sezione 'Videolezioni' / 'Virtual Classroom' e censisce tutte le lezioni.
        """
        print(f"[*] Ricerca videolezioni registrate per {course_code}...")
        if page is not None:
            page.goto(course_url, wait_until="domcontentloaded")
            html_text = page.content()
        else:
            try:
                res = self.session.get(course_url, timeout=20)
                html_text = res.text
            except Exception as e:
                print(f"  [!] Errore accesso videolezioni per {course_code}: {e}")
                return []

        soup = BeautifulSoup(html_text, "html.parser")
        lectures = []
        video_links = soup.find_all("a", href=re.compile(r"(playback|kaltura|registraz|video|mp4)", re.IGNORECASE))
        
        for idx, link in enumerate(video_links):
            href = link.get("href", "")
            title = link.get_text(strip=True) or f"Lezione_{idx+1}"
            
            date_match = re.search(r"(\d{2}[/-]\d{2}[/-]\d{2,4})", title)
            lecture_date = date_match.group(1) if date_match else ""
            
            video_type = "mp4"
            if "playback/presentation" in href or "bbb" in href.lower():
                video_type = "bbb_multitrack"
            elif "kaltura" in href.lower():
                video_type = "kaltura"

            lecture_id = f"lez_{course_code}_{idx+1}"
            full_url = href if href.startswith("http") else f"https://didattica.polito.it{href}"

            self.ledger.record_lecture(
                lecture_id=lecture_id,
                course_code=course_code,
                lecture_number=idx + 1,
                title=title,
                lecture_date=lecture_date,
                video_type=video_type,
                source_url=full_url
            )
            lectures.append({
                "id": lecture_id,
                "title": title,
                "url": full_url,
                "type": video_type
            })

        print(f"  [+] Trovate {len(lectures)} videolezioni.")
        return lectures
