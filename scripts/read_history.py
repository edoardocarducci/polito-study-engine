import sqlite3
import tempfile
import shutil
from src.auth.opera_reader import OPERA_DIR

def read_history():
    h_path = OPERA_DIR / "Default" / "History"
    if not h_path.exists():
        print("History file not found.")
        return
    tmp = tempfile.NamedTemporaryFile(delete=False, suffix=".db")
    try:
        shutil.copy2(h_path, tmp.name)
        conn = sqlite3.connect(tmp.name)
        c = conn.cursor()
        c.execute("SELECT url, title FROM urls WHERE url LIKE '%polito.it%' ORDER BY last_visit_time DESC LIMIT 20")
        rows = c.fetchall()
        for u, t in rows:
            print(f"{u} | {t}")
        conn.close()
    except Exception as e:
        print("Error reading history:", e)

if __name__ == "__main__":
    read_history()
