import os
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

class PolitoAuthManager:
    def __init__(self, data_dir: Optional[str] = None):
        if not data_dir:
            root_dir = Path(__file__).resolve().parent.parent.parent
            data_dir = str(root_dir / "data" / "browser_profile")
        self.profile_dir = data_dir
        os.makedirs(self.profile_dir, exist_ok=True)

    def interactive_login(self, timeout_sec: int = 300) -> bool:
        """
        Apre una finestra di Chromium con profilo persistente per permettere
        allo studente di inserire credenziali (sXXXXXX) e confermare l'eventuale 2FA/MFA.
        La sessione rimarrà salvata in locale per tutti i run successivi.
        """
        print("[*] Avvio browser interattivo per il login al Politecnico di Torino...")
        print("[*] Effettua l'accesso istituzionale con credenziali e 2FA.")

        with sync_playwright() as p:
            context = p.chromium.launch_persistent_context(
                user_data_dir=self.profile_dir,
                headless=False,
                viewport={"width": 1280, "height": 800},
                args=["--disable-blink-features=AutomationControlled"]
            )
            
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
                    print("[✓] Login rilevato con successo! Sessione persistente salvata.")
                    time.sleep(2)  # Attendi la scrittura dei cookie
                    break
                time.sleep(1.5)

            context.close()
            return logged_in

    def verify_session(self) -> bool:
        """
        Controllo Pre-Flight: verifica in modalità headless se la sessione salvata
        è ancora valida senza aprire finestre grafiche.
        """
        with sync_playwright() as p:
            try:
                context = p.chromium.launch_persistent_context(
                    user_data_dir=self.profile_dir,
                    headless=True,
                    args=["--disable-blink-features=AutomationControlled"]
                )
                page = context.new_page()
                page.goto(PORTAL_URL, wait_until="domcontentloaded", timeout=20000)
                content = page.content()
                url = page.url.lower()
                context.close()

                # Se siamo reindirizzati all'IdP o a una pagina di errore/login, la sessione è scaduta
                if "idp.polito.it" in url or "login" in url:
                    return False
                return any(m.lower() in content.lower() for m in LOGIN_SUCCESS_MARKERS)
            except Exception as e:
                print(f"[!] Errore durante il check della sessione: {e}")
                return False

    def get_authenticated_requests_session(self) -> requests.Session:
        """
        Estrae i cookie dal profilo Playwright e restituisce una sessione `requests`
        pronta per il download rapido dei file con controllo dei magic bytes.
        """
        session = requests.Session()
        session.headers.update({
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            "Referer": "https://didattica.polito.it/"
        })

        with sync_playwright() as p:
            context = p.chromium.launch_persistent_context(
                user_data_dir=self.profile_dir,
                headless=True
            )
            cookies = context.cookies("https://didattica.polito.it")
            for c in cookies:
                session.cookies.set(c["name"], c["value"], domain=c["domain"], path=c["path"])
            context.close()

        return session
