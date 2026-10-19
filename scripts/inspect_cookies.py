import sqlite3
import tempfile
import shutil
from src.auth.opera_reader import COOKIES_DB_PATH, OperaCookieReader
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

def test_decoding():
    tmp = tempfile.NamedTemporaryFile(delete=False, suffix='.db')
    shutil.copy2(COOKIES_DB_PATH, tmp.name)
    conn = sqlite3.connect(tmp.name)
    c = conn.cursor()
    c.execute("SELECT name, host_key, encrypted_value FROM cookies WHERE host_key LIKE '%polito.it%'")
    key = OperaCookieReader.get_encryption_key()
    
    clean_count = 0
    total = 0
    for name, host_key, enc_val in c.fetchall():
        total += 1
        nonce = enc_val[3:15]
        payload = enc_val[15:]
        try:
            res = AESGCM(key).decrypt(nonce, payload, None)
            val = res[32:].decode("utf-8")
            clean_count += 1
            print(f"OK: {name} = {val[:30]}...")
        except Exception as e:
            print(f"Error {name}: {e}")
            
    print(f"\nResult: {clean_count}/{total} cookies perfectly decrypted with 32-byte header stripped!")
    conn.close()

if __name__ == "__main__":
    test_decoding()
