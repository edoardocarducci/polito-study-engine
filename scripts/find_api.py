import re
from src.auth.polito_session import PolitoAuthManager

def find_api():
    s = PolitoAuthManager().get_authenticated_requests_session()
    for name in ["application.class.js", "common.init.js", "loader.class.js"]:
        url = f"https://didattica.polito.it/pls/static/assets/2.0/js/{name}"
        res = s.get(url)
        if res.status_code == 200:
            text = res.text
            matches = [m.start() for m in re.finditer(r'corsi', text, re.IGNORECASE)]
            print(f"{name}: found {len(matches)} occurrences of 'corsi'")
            for idx in matches[:5]:
                snippet = text[max(0, idx-100):min(len(text), idx+150)].replace('\n', ' ')
                print(f"  Snippet: {snippet}")

    # Cerca anche in js/app.js della SPA
    res_app = s.get("https://didattica.polito.it/pls/static/studente/js/app.js")
    if res_app.status_code == 200:
        matches = [m.start() for m in re.finditer(r'ajax|get|post|fetch', res_app.text, re.IGNORECASE)]
        print(f"app.js: found {len(matches)} occurrences of ajax/fetch")
        for idx in matches[:5]:
            snippet = res_app.text[max(0, idx-60):min(len(res_app.text), idx+120)].replace('\n', ' ')
            print(f"  App.js snippet: {snippet}")

if __name__ == "__main__":
    find_api()
