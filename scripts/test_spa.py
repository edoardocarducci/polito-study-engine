import json
from playwright.sync_api import sync_playwright

def inspect_spa():
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context()
        
        with open("data/cookies.json", "r", encoding="utf-8") as f:
            cookies = json.load(f)
            
        for c in cookies:
            name = c["name"]
            val = c["value"]
            try:
                if name.startswith("__Host-"):
                    context.add_cookies([{
                        "name": name,
                        "value": val,
                        "url": "https://idp.polito.it" if "idp" in name else "https://didattica.polito.it",
                        "path": "/"
                    }])
                else:
                    context.add_cookies([{
                        "name": name,
                        "value": val,
                        "domain": ".polito.it",
                        "path": "/"
                    }])
            except Exception as e:
                pass
            
        page = context.new_page()
        
        print("[*] Caricamento Portale Studente SPA...")
        page.goto("https://didattica.polito.it/pls/static/studente/#/", wait_until="networkidle", timeout=30000)
        
        print("Final URL:", page.url)
        print("Page Title:", page.title())
        
        page.wait_for_timeout(3000)
        
        text = page.content()
        with open("data/spa_rendered.html", "w", encoding="utf-8") as f:
            f.write(text)
            
        print("Rendered HTML saved to data/spa_rendered.html. Length:", len(text))
        
        links = page.query_selector_all("a")
        print(f"Total links on page: {len(links)}")
        for l in links[:25]:
            t = l.inner_text().strip().replace("\n", " ")
            h = l.get_attribute("href") or ""
            if t:
                print(f" - {t} -> {h}")
                
        browser.close()

if __name__ == "__main__":
    inspect_spa()
