<p align="center">
  <img src="docs/banner-polito-study-engine.jpg" alt="PoliTo Study Engine Banner" width="100%" />
</p>

# PoliTo Study Engine (Drive-First)

<p align="center">
  <strong>Automated Drive-First Pipeline for Turning Course Materials into Mobile-Ready Study Compendiums</strong>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Python-3.11+-3776AB?logo=python&logoColor=white" alt="Python 3.11+">
  <img src="https://img.shields.io/badge/Math-KaTeX-329895" alt="KaTeX">
  <img src="https://img.shields.io/badge/Storage-Google%20Drive%20%2F%20Local-4285F4" alt="Drive-First">
  <img src="https://img.shields.io/badge/License-MIT-green" alt="MIT License">
</p>

Strumento leggero e affidabile per trasformare i materiali dei corsi universitari (PDF, slide `.pptx`, appunti `.md`/`.txt`, documenti `.docx`, notebook `.ipynb`) in **compendi di studio pronti anche da telefono** (`.md` + `.html` responsive con formule **KaTeX** e ricerca rapida integrata).

Architettura **Drive-First**: nessun login fragile al portale, cookie scaduti o scraping soggetto a rotture — basta inserire i file dei corsi nella cartella sincronizzata su Google Drive (o nella directory locale di fallback) e la pipeline genera in modo incrementale i compendi solo per i corsi modificati.

---

## Installazione

```powershell
py -3.11 -m pip install -r requirements.txt
```

---

## Come Funziona in 3 Passi

1. **Inizializza un corso**:
   ```powershell
   py -3.11 src/cli.py init "Analisi Matematica 1"
   ```
   Vengono create due cartelle dentro `PoliTo_Studio/<Corso>` (su Google Drive Desktop se montato, altrimenti in `data/PoliTo_Studio`):
   - `01_Materiali` → inserisci qui PDF, slide, dispense, notebook ed eserciziari
   - `02_Studio` → qui vengono generati `Compendio_<Corso>.md` e `Compendio_<Corso>.html`

2. **Carica i file in `01_Materiali`** (da PC o dall'app Google Drive del telefono).

3. **Genera/aggiorna i compendi**:
   ```powershell
   py -3.11 src/cli.py build
   ```
   - Tracciamento incrementale con SQLite (`state.db` + SHA-256): salta i corsi invariati (usa `--force` per rigenerare tutto).
   - Sintesi d'esame AI opzionale: imposta `GEMINI_API_KEY` o `OPENAI_API_KEY` e aggiungi `--ai`.

---

## Comandi Principali

```powershell
# Mostra la cartella rilevata, i corsi e lo stato dei compendi
py -3.11 src/cli.py status

# Crea la struttura per un nuovo corso
py -3.11 src/cli.py init "Algebra Lineare"

# Genera/aggiorna i compendi per tutti i corsi
py -3.11 src/cli.py build

# Specifica una cartella radice personalizzata
py -3.11 src/cli.py build --root "G:\Il mio Drive\PoliTo_Studio"
```

Script rapidi PowerShell portabili (risolvono automaticamente percorso del progetto e interprete Python):
```powershell
.\scripts\run.ps1 status
.\scripts\run.ps1 build
.\scripts\register_task.ps1   # Pianifica l'aggiornamento automatico giornaliero su Windows Task Scheduler
```

---

## References & Open-Source Credits

- **Note / Disclaimer**: Progetto indipendente realizzato per uso personale di studio; **non è affiliato né sponsorizzato dal Politecnico di Torino**.
- **Open-Source Libraries & Tools**:
  - [KaTeX](https://katex.org/) — rendering matematico LaTeX veloce nei compendi HTML
  - [Rich](https://github.com/Textualize/rich) — tabelle e output CLI strutturato
  - [Pydantic](https://github.com/pydantic/pydantic) & [PyYAML](https://github.com/yaml/pyyaml) — configurazione tipizzata
  - [pypdf](https://github.com/py-pdf/pypdf), [python-docx](https://github.com/python-openxml/python-docx), [python-pptx](https://github.com/scanny/python-pptx) — estrazione strutturata da PDF, DOCX e PPTX
  - [Requests](https://github.com/psf/requests) — integrazione opzionale con API LLM (Google Gemini / OpenAI)

---

## Licenza

Distribuito sotto licenza [MIT](LICENSE).
