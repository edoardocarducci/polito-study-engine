import argparse
import sys
from pathlib import Path
from rich.console import Console
from rich.panel import Panel
from rich.table import Table

# Aggiungi root al sys.path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.config import load_config
from src.db.ledger import StateLedger
from src.pipeline.compendium_engine import CompendiumEngine
from src.sync.drive_sync import (
    discover_courses,
    init_course_workspace,
    resolve_workspace_root,
)

console = Console(legacy_windows=False)


def _get_root(args, config):
    explicit_root = getattr(args, "root", None)
    root, source = resolve_workspace_root(config.storage, explicit_root=explicit_root)
    return root, source


def cmd_init(args):
    config = load_config()
    root, source = _get_root(args, config)
    root.mkdir(parents=True, exist_ok=True)
    ws = init_course_workspace(root, args.corso, config.storage)
    console.print(
        Panel.fit(
            f"[bold green]Corso inizializzato[/bold green]\n"
            f"Origine: [cyan]{source}[/cyan]\n"
            f"Cartella materiali (metti qui PDF/slide): [bold]{ws.materials_dir}[/bold]\n"
            f"Cartella studio (output compendi): [bold]{ws.studio_dir}[/bold]"
        )
    )


def cmd_status(args):
    config = load_config()
    ledger = StateLedger()
    root, source = _get_root(args, config)
    courses = discover_courses(root, config.storage)

    console.print(f"[cyan]Cartella Drive/Studio rilevata:[/cyan] [bold]{root}[/bold] ({source})")
    if not courses:
        console.print(
            "[yellow]Nessun corso trovato.[/yellow] Crea il primo corso con:\n"
            "  [bold]py -3.11 src/cli.py init \"Nome Corso\"[/bold]"
        )
        return

    table = Table(title="PoliTo Study Engine — Stato Corsi")
    table.add_column("Corso", style="cyan")
    table.add_column("Materiali", justify="right")
    table.add_column("Compendio MD", justify="center")
    table.add_column("Compendio HTML", justify="center")
    table.add_column("Ultimo Build", style="dim")

    for c in courses:
        md_file = c.studio_dir / f"Compendio_{c.slug}.md"
        html_file = c.studio_dir / f"Compendio_{c.slug}.html"
        state = ledger.get_build_state(c.slug)
        built_at = state["built_at"] if state else "-"
        table.add_row(
            c.name,
            str(len(c.material_files)),
            "[green]OK[/green]" if md_file.exists() else "[yellow]Mancante[/yellow]",
            "[green]OK[/green]" if html_file.exists() else "[yellow]Mancante[/yellow]",
            built_at,
        )
    console.print(table)


def cmd_build(args):
    config = load_config()
    ledger = StateLedger()
    engine = CompendiumEngine(ledger, config.compendium)
    root, source = _get_root(args, config)
    courses = discover_courses(root, config.storage, filter_course=getattr(args, "corso", None))

    console.print(f"[cyan]Sorgente:[/cyan] [bold]{root}[/bold] ({source})")
    if not courses:
        target = getattr(args, "corso", None)
        if target:
            console.print(f"[yellow]Corso '{target}' non trovato dentro {root}.[/yellow]")
        else:
            console.print(
                f"[yellow]Nessun corso trovato in {root}.[/yellow]\n"
                f"Crea una cartella con: [bold]py -3.11 src/cli.py init \"Nome Corso\"[/bold]"
            )
        return

    for c in courses:
        md_path, html_path, skipped = engine.build_course(
            c,
            use_ai=getattr(args, "ai", False),
            force=getattr(args, "force", False),
        )
        if skipped:
            console.print(
                f"[dim][SKIP][/dim] [cyan]{c.name}[/cyan]: nessuna modifica ({len(c.material_files)} file) -> {md_path}"
            )
        else:
            msg = f"[bold green][OK][/bold green] [cyan]{c.name}[/cyan] ({len(c.material_files)} file) -> {md_path}"
            if html_path:
                msg += f" | {html_path}"
            console.print(msg)


def main():
    shared = argparse.ArgumentParser(add_help=False)
    shared.add_argument(
        "--root",
        default=argparse.SUPPRESS,
        help="Cartella radice PoliTo_Studio (altrimenti rileva Google Drive Desktop o usa cartella locale)",
    )

    parser = argparse.ArgumentParser(
        description="PoliTo Study Engine — Pipeline Drive-First per generare compendi di studio",
        parents=[shared],
    )
    subparsers = parser.add_subparsers(dest="command", help="Comando da eseguire")

    init_p = subparsers.add_parser(
        "init",
        parents=[shared],
        help="Crea le cartelle 01_Materiali e 02_Studio per un corso",
    )
    init_p.add_argument("corso", help="Nome del corso (es. 'Analisi Matematica 1')")

    build_p = subparsers.add_parser(
        "build",
        parents=[shared],
        help="Estrae i materiali e genera Compendio_<Corso>.md e .html",
    )
    build_p.add_argument("corso", nargs="?", default=None, help="Nome opzionale di un singolo corso")
    build_p.add_argument("--force", action="store_true", help="Rigenera anche se i file non sono cambiati")
    build_p.add_argument(
        "--ai",
        action="store_true",
        help="Aggiunge sintesi d'esame AI (richiede GEMINI_API_KEY o OPENAI_API_KEY)",
    )

    subparsers.add_parser(
        "status",
        parents=[shared],
        help="Mostra la cartella Drive rilevata, i corsi e lo stato dei compendi",
    )

    args = parser.parse_args()
    if args.command == "init":
        cmd_init(args)
    elif args.command == "build":
        cmd_build(args)
    elif args.command == "status":
        cmd_status(args)
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
