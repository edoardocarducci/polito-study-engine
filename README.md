# PoliTo Study Engine (Drive-First)

Strumento semplice e affidabile per trasformare i materiali dei tuoi corsi (PDF, slide `.pptx`, appunti `.md`/`.txt`, documenti `.docx`, notebook `.ipynb`) in **compendi di studio pronti anche da telefono** (`.md` + `.html` responsive con formule KaTeX e ricerca rapida).

Niente più login fragili al portale, cookie scaduti o scraping che si rompe: metti i file dei corsi su Google Drive e il tool genera automaticamente i file di studio.

---

## Come funziona in 3 passi

1. **Inizializza un corso**:
   ```powershell
   py -3.11 src/cli.py init "Analisi Matematica 1"
   ```
   Vengono create due cartelle dentro `PoliTo_Studio/<Corso>` (su Google Drive Desktop se montato, altrimenti in `data/PoliTo_Studio`):
   - `01_Materiali` → ci butti PDF, slide, dispense, eserciziari
   - `02_Studio` → qui trovi `Compendio_<Corso>.md` e `Compendio_<Corso>.html`

2. **Carica i file in `01_Materiali`** (da PC o dall'app Google Drive del telefono).

3. **Genera i compendi**:
   ```powershell
   py -3.11 src/cli.py build
   ```
   - Salta automaticamente i corsi in cui i file non sono cambiati (usa `--force` per rigenerare tutto).
   - Se vuoi anche una sintesi d'esame generata con AI (opzionale), imposta `GEMINI_API_KEY` o `OPENAI_API_KEY` e aggiungi `--ai`.

---

## Comandi principali

```powershell
# Mostra la cartella rilevata, i corsi e lo stato dei compendi
py -3.11 src/cli.py status

# Crea la struttura per un nuovo corso
py -3.11 src/cli.py init "Algebra Lineare"

# Genera/aggiorna i compendi per tutti i corsi
py -3.11 src/cli.py build

# Specifica una cartella radice diversa (es. un percorso Drive personalizzato)
py -3.11 src/cli.py build --root "G:\Il mio Drive\PoliTo_Studio"
```

Puoi anche usare lo script rapido PowerShell:

```powershell
.\scripts\run.ps1 status
.\scripts\run.ps1 build
```
