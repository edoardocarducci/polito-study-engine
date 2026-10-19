import os
import json
import base64
import shutil
import sqlite3
import tempfile
import time
from pathlib import Path
from typing import List, Dict, Optional
import win32crypt
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

OPERA_DIR = Path(os.environ.get("APPDATA", "")) / "Opera Software" / "Opera Stable"
LOCAL_STATE_PATH = OPERA_DIR / "Local State"
COOKIES_DB_PATH = OPERA_DIR / "Default" / "Network" / "Cookies"

class OperaCookieReader:
    @staticmethod
    def get_encryption_key() -> Optional[bytes]:
        """Recupera e decifra la Master Key DPAPI di Opera da 'Local State'."""
        if not LOCAL_STATE_PATH.exists():
            return None
        try:
            with open(LOCAL_STATE_PATH, "r", encoding="utf-8") as f:
                local_state = json.load(f)
            encrypted_key_b64 = local_state.get("os_crypt", {}).get("encrypted_key")
            if not encrypted_key_b64:
                return None
            
            encrypted_key = base64.b64decode(encrypted_key_b64)
            # Rimuove il prefisso 'DPAPI' (5 byte)
            encrypted_key = encrypted_key[5:]
            # Decifra con Windows DPAPI
            master_key = win32crypt.CryptUnprotectData(encrypted_key, None, None, None, 0)[1]
            return master_key
        except Exception as e:
            print(f"[!] Errore recupero Master Key Opera: {e}")
            return None

    @staticmethod
    def decrypt_cookie_value(encrypted_val: bytes, key: bytes) -> str:
        """Decifra il valore del cookie cifrato con AES-GCM (v10/v11)."""
        if not encrypted_val:
            return ""
        try:
            if encrypted_val.startswith(b"v10") or encrypted_val.startswith(b"v11"):
                nonce = encrypted_val[3:15]
                ciphertext = encrypted_val[15:]
                aesgcm = AESGCM(key)
                decrypted = aesgcm.decrypt(nonce, ciphertext, None)
                # In modern Chromium (v10/v11), i primi 32 byte sono un hash binario di firma
                if len(decrypted) > 32:
                    raw_val = decrypted[32:].decode("utf-8", errors="ignore")
                else:
                    raw_val = decrypted.decode("utf-8", errors="ignore")
                # Filtra solo caratteri ASCII validi per gli header HTTP (RFC 6265)
                return "".join(c for c in raw_val if 32 <= ord(c) <= 126)
            decrypted = win32crypt.CryptUnprotectData(encrypted_val, None, None, None, 0)[1]
            raw_val = decrypted.decode("utf-8", errors="ignore")
            return "".join(c for c in raw_val if 32 <= ord(c) <= 126)
        except Exception:
            return ""

    @classmethod
    def extract_polito_cookies(cls, wait_if_locked: bool = True) -> List[Dict[str, str]]:
        """
        Estrae automaticamente tutti i cookie di sessione PoliTo direttamente
        dal profilo di Opera dell'utente. Se Opera è in esecuzione e blocca il file,
        attende la chiusura momentanea del browser.
        """
        if not COOKIES_DB_PATH.exists():
            print(f"[!] Database cookie Opera non trovato in: {COOKIES_DB_PATH}")
            return []

        master_key = cls.get_encryption_key()
        if not master_key:
            print("[!] Impossibile decifrare la Master Key di Opera.")
            return []

        with tempfile.NamedTemporaryFile(delete=False, suffix=".db") as tmp:
            tmp_path = tmp.name

        copied = False
        while not copied:
            try:
                shutil.copy2(COOKIES_DB_PATH, tmp_path)
                copied = True
            except PermissionError:
                if not wait_if_locked:
                    return []
                print("\n[!] Opera è attualmente aperto e mantiene il blocco esclusivo sui cookie.")
                print("[*] Per importare automaticamente le tue credenziali e la sessione salvata:")
                print("    👉 Chiudi un attimo la finestra di Opera e premi INVIO qui sotto...")
                input("    (Premi Invio dopo aver chiuso Opera): ")
            except Exception as e:
                print(f"[!] Errore durante l'accesso al profilo Opera: {e}")
                return []

        try:
            conn = sqlite3.connect(tmp_path)
            cursor = conn.cursor()
            
            cursor.execute("""
            SELECT host_key, name, path, encrypted_value 
            FROM cookies 
            WHERE host_key LIKE '%polito.it%'
            """)
            
            polito_cookies = []
            for host_key, name, path, encrypted_val in cursor.fetchall():
                val = cls.decrypt_cookie_value(encrypted_val, master_key)
                if val:
                    polito_cookies.append({
                        "name": name,
                        "value": val,
                        "domain": host_key,
                        "path": path
                    })

            conn.close()
            return polito_cookies
        except Exception as e:
            print(f"[!] Errore lettura cookie decifrati: {e}")
            return []
        finally:
            if os.path.exists(tmp_path):
                try:
                    os.remove(tmp_path)
                except Exception:
                    pass
