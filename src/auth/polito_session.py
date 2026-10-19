import os
import json
import time
from pathlib import Path
from typing import Optional, Dict
import requests
from playwright.sync_api import sync_playwright, BrowserContext, Page

PORTAL_URL = "https://didattica.polito.it/pls/portal30/sviluppo.pkg_appl_pds.in"
LOGIN_SUCCESS_MARKERS = [
    "didattica.polito.it/pls/portal30",
    "Carico didattico",
    "Segreteria online",
    "Insegnamenti",
    "Portale della Didattica"
]

SAFE_BROWSER_ARGS = [
    "--no-sandbox",
    "--disable-gpu",
    "--disable-software-rasterizer",
    "--disable-dev-shm-usage",
    "--disable-blink-features=AutomationControlled"
]

class PolitoAuthManager:
    def __init__(self, data_dir: Optional[str] = None):
        if not data_dir:
            root_dir = Path(__file__).resolve().parent.parent.parent
            data_dir = str(root_dir / "data" / "browser_profile")
        self.profile_dir = str(Path(data_dir).resolve())
        self.cookies_file = str(Path(self.profile_dir).parent / "cookies.json")
        os.makedirs(self.profile_dir, exist_ok=True)

    def _launch_context(self, p, headless: bool = False) -> BrowserContext:
        """
        Lancia il browser con profilo isolato provando in ordine:
        1. Google Chrome nativo (evita conflitti con Opera)
        2. Microsoft Edge nativo
        3. Chromium Playwright
        """
        for channel in ["chrome", "msedge", None]:
            try:
                kwargs = {
                    "user_data_dir": self.profile_dir,
                    "headless": headless,
                    "args": SAFE_BROWSER_ARGS
                }
                if channel:
                    kwargs["channel"] = channel
                if not headless:
                    kwargs["viewport"] = {"width": 1280, "height": 800}

                context = p.chromium.launch_persistent_context(**kwargs)
                return context
            except Exception as e:
                continue

        # Fallback estremo
        return p.chromium.launch_persistent_context(
            user_data_dir=self.profile_dir,
            headless=headless,
            args=SAFE_BROWSER_ARGS
        )

    def interactive_login(self, timeout_sec: int = 300) -> bool:
        """
        Apre una finestra di Chrome/Edge pulita e isolata per accedere a PoliTo.
        Non interferisce con Opera o altri browser aperti.
        """
        print("[*] Avvio finestra di accesso isolata (Chrome / Edge)...")
        print("[*] Inserisci credenziali istituzionali (sXXXXXX) e conferma eventuale 2FA.")

        with sync_playwright() as p:
            context = self._launch_context(p, headless=False)
            page = context.new_page()
            page.goto("https://didattica.polito.it", wait_until="domcontentloaded")

            start_time = time.time()
            logged_in = False
            
            while time.time() - start_time < timeout_sec:
                url = page.url.lower()
                content = page.content()
                
                # Rilevamento completamento login
                if "didattica.polito.it" in url and any(m.lower() in content.lower() for m in LOGIN_SUCCESS_MARKERS):
                    logged_in = True
                    print("\n[✓] Login PoliTo rilevato con successo! Sessione persistente salvata.")
                    time.sleep(2)
                    
                    # Salva copia di backup dei cookie in cookies.json
                    cookies = context.cookies("https://didattica.polito.it")
                    with open(self.cookies_file, "w", encoding="utf-8") as f:
                        json.dump(cookies, f, indent=2)
                    break
                time.sleep(1.5)

            context.close()
            return logged_in

    def save_manual_cookies(self, cookie_string: str) -> bool:
        """
        Permette allo studente di incollare direttamente i cookie di sessione
        se preferisce non aprire finestre di login.
        Formato: 'name1=val1; name2=val2'
        """
        cookies = []
        for pair in cookie_string.split(";"):
            if "=" in pair:
                k, v = pair.strip().split("=", 1)
                cookies.append({
                    "name": k.strip(),
                    "value": v.strip(),
                    "domain": ".polito.it",
                    "path": "/"
                })
        
        with open(self.cookies_file, "w", encoding="utf-8") as f:
            json.dump(cookies, f, indent=2)
        print(f"[✓] Salvati {len(cookies)} cookie di sessione da stringa manuale.")
        return True

    def verify_session(self) -> bool:
        """
        Controllo Pre-Flight: verifica se la sessione salvata è ancora valida.
        """
        # 1. Prova tramite requests veloce con cookies.json se esiste
        if os.path.exists(self.cookies_file):
            try:
                sess = self.get_authenticated_requests_session()
                r = sess.get(PORTAL_URL, timeout=15, allow_redirects=True)
                if r.status_code == 200 and any(m.lower() in r.text.lower() for m in LOGIN_SUCCESS_MARKERS):
                    return True
            except Exception:
                pass

        # 2. Controllo tramite browser headless
        with sync_playwright() as p:
            try:
                context = self._launch_context(p, headless=True)
                page = context.new_page()
                page.goto(PORTAL_URL, wait_until="domcontentloaded", timeout=20000)
                content = page.content()
                url = page.url.lower()
                context.close()

                if "idp.polito.it" in url or "login" in url:
                    return False
                return any(m.lower() in content.lower() for m in LOGIN_SUCCESS_MARKERS)
            except Exception as e:
                print(f"[!] Errore durante il check della sessione: {e}")
                return False

    def get_authenticated_requests_session(self) -> requests.Session:
        """
        Restituisce una sessione `requests` autenticata per il download rapido dei file.
        """
        session = requests.Session()
        session.headers.update({
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            "Referer": "https://didattica.polito.it/"
        })

        if os.path.exists(self.cookies_file):
            try:
                with open(self.cookies_file, "r", encoding="utf-8") as f:
                    cookies = json.load(f)
                for c in cookies:
                    val = c.get("value", "")
                    clean_val = "".join(ch for ch in val if 32 <= ord(ch) <= 126)
                    if clean_val:
                        session.cookies.set(c["name"], clean_val, domain=c.get("domain", "didattica.polito.it"), path=c.get("path", "/"))
                return session
            except Exception:
                pass

        with sync_playwright() as p:
            context = self._launch_context(p, headless=True)
            cookies = context.cookies("https://didattica.polito.it")
            for c in cookies:
                session.cookies.set(c["name"], c["value"], domain=c["domain"], path=c["path"])
            context.close()

        return session
