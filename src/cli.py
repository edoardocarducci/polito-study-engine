import os
import sys
import argparse
from pathlib import Path
from rich.console import Console
from rich.table import Table
from rich.panel import Panel

# Aggiungi root al sys.path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.config import load_config
from src.db.ledger import StateLedger
from src.auth.polito_session import PolitoAuthManager
from src.harvesters.portale_scraper import PolitoScraper
from src.harvesters.video_extractor import VideoExtractor
from src.sync.drive_sync import GoogleDriveSync
from src.pipeline.transcriber import AudioTranscriber
from src.pipeline.compendium_engine import CompendiumEngine

console = Console()

def cmd_login(args):
    auth = PolitoAuthManager()
    console.print(Panel.fit("[bold cyan]Autenticazione Istituzionale Politecnico di Torino[/bold cyan]\n"
                            "Si aprirà una finestra browser isolata (Chrome/Edge).\n"
                            "Inserisci matricola (sXXXXXX), password ed eventuale 2FA."))
    success = auth.interactive_login()
    if success:
        console.print("[bold green]✓ Login completato e sessione salvata con successo![/bold green]")
    else:
        console.print("[bold red]✗ Login non completato o timeout scaduto.[/bold red]")

def cmd_set_cookies(args):
    auth = PolitoAuthManager()
    if not args.cookies:
        cookies_str = console.input("[cyan]Incolla la stringa dei cookie del Portale PoliTo: [/cyan]")
    else:
        cookies_str = args.cookies
    auth.save_manual_cookies(cookies_str)
    console.print("[bold green]✓ Cookie di sessione salvati con successo![/bold green]")

def cmd_import_opera(args):
    from src.auth.opera_reader import OperaCookieReader
    import json
    console.print(Panel.fit("[bold cyan]Importazione Automatica Credenziali/Sessione da Opera[/bold cyan]\n"
                            "Estrae in modo sicuro la sessione di didattica.polito.it salvata nel tuo profilo di Opera."))
    cookies = OperaCookieReader.extract_polito_cookies(wait_if_locked=True)
    if not cookies:
        console.print("[bold red]Nessun cookie PoliTo trovato o operazione annullata.[/bold red]")
        return
    
    auth = PolitoAuthManager()
    with open(auth.cookies_file, "w", encoding="utf-8") as f:
        json.dump(cookies, f, indent=2)
    console.print(f"[bold green]✓ Importati con successo {len(cookies)} cookie di sessione da Opera![/bold green]")
    
    console.print("[cyan]Verifica connessione al Portale della Didattica...[/cyan]")
    if auth.verify_session():
        console.print("[bold green]✓ Connessione riuscita! Il sistema è pronto per scaricare materiali e lezioni.[/bold green]")
    else:
        console.print("[bold yellow]! I cookie sono stati importati, ma la sessione sul portale sembra scaduta. Effettua l'accesso su didattica.polito.it con Opera e riprova.[/bold yellow]")

def cmd_check(args):
    auth = PolitoAuthManager()
    console.print("[cyan]Verifica validità sessione PoliTo in corso...[/cyan]")
    valid = auth.verify_session()
    if valid:
        console.print("[bold green]✓ Sessione attiva e autenticata sul Portale della Didattica.[/bold green]")
    else:
        console.print("[bold yellow]! Sessione scaduta o non presente. Esegui: python src/cli.py login[/bold yellow]")

def cmd_status(args):
    ledger = StateLedger()
    courses = ledger.get_courses(semester=1)
    
    table = Table(title="Insegnamenti 1° Semestre - PoliTo Study Engine")
    table.add_column("Codice", style="cyan")
    table.add_column("Insegnamento", style="white")
    table.add_column("Semestre", justify="center")
    table.add_column("Stato Compendio", style="green")

    if not courses:
        console.print("[yellow]Nessun corso scansionato finora. Esegui: python src/cli.py scan[/yellow]")
        return

    for c in courses:
        table.add_row(
            c["course_code"],
            c["course_name"],
            str(c["semester"]),
            "Pronto / Sincronizzato"
        )
    console.print(table)

def cmd_scan(args):
    config = load_config()
    ledger = StateLedger()
    auth = PolitoAuthManager()

    if not auth.verify_session():
        console.print("[bold yellow]! Sessione scaduta. Richiesto login rapido...[/bold yellow]")
        if not auth.interactive_login():
            console.print("[bold red]Accesso non riuscito.[/bold red]")
            return

    req_session = auth.get_authenticated_requests_session()
    scraper = PolitoScraper(ledger, session=req_session)

    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        context = p.chromium.launch_persistent_context(
            user_data_dir=auth.profile_dir,
            headless=True
        )
        page = context.new_page()
        courses = scraper.discover_courses(page, target_semesters=config.polito.semesters)
        console.print(f"[bold green]✓ Censiti {len(courses)} corsi del 1° semestre.[/bold green]")

        for c in courses:
            code = c["course_code"]
            name = c["course_name"]
            page.goto(c["url"], wait_until="domcontentloaded")
            scraper.harvest_materials(page, code, name, config.storage.cache_dir)
            scraper.harvest_lectures(page, code, name)

        context.close()

def cmd_build(args):
    config = load_config()
    ledger = StateLedger()
    engine = CompendiumEngine(ledger, config.compendium)
    
    courses = ledger.get_courses(semester=1)
    if not courses:
        console.print("[yellow]Nessun corso registrato nel ledger. Esegui prima 'scan'.[/yellow]")
        return

    for c in courses:
        md_path, html_path = engine.build_or_update_compendium(c["course_code"], c["course_name"], config.storage.compendium_dir)
        console.print(f"[bold green]✓ Compendio {c['course_code']} aggiornato:[/bold green] [underline]{html_path}[/underline]")

def cmd_run(args):
    console.print(Panel.fit("[bold blue]Esecuzione Pipeline Completa PoliTo Study Engine[/bold blue]"))
    cmd_check(args)
    cmd_scan(args)
    cmd_build(args)
    cmd_status(args)

def main():
    parser = argparse.ArgumentParser(description="PoliTo Study Engine CLI")
    subparsers = parser.add_subparsers(dest="command", help="Comando da eseguire")

    subparsers.add_parser("login", help="Effettua il login interattivo a PoliTo (IDP/2FA)")
    subparsers.add_parser("import-opera", help="Importa automaticamente la sessione e le credenziali salvate in Opera")
    cookie_parser = subparsers.add_parser("set-cookies", help="Salva manualmente i cookie di sessione esportati dal browser")
    cookie_parser.add_argument("cookies", nargs="?", default="", help="Stringa dei cookie (formato 'name=val; name2=val2')")
    subparsers.add_parser("check", help="Verifica se la sessione PoliTo è attiva")
    subparsers.add_parser("scan", help="Scansiona materiali e videolezioni del 1° semestre")
    subparsers.add_parser("status", help="Visualizza lo stato dei corsi e dei compendi")
    subparsers.add_parser("build", help="Genera/aggiorna i Compendi di Studio (MD + HTML)")
    subparsers.add_parser("run", help="Esegue la pipeline completa (scan + sync + build)")

    args = parser.parse_args()
    if args.command == "login":
        cmd_login(args)
    elif args.command == "import-opera":
        cmd_import_opera(args)
    elif args.command == "set-cookies":
        cmd_set_cookies(args)
    elif args.command == "check":
        cmd_check(args)
    elif args.command == "scan":
        cmd_scan(args)
    elif args.command == "status":
        cmd_status(args)
    elif args.command == "build":
        cmd_build(args)
    elif args.command == "run":
        cmd_run(args)
    else:
        parser.print_help()

if __name__ == "__main__":
    main()
