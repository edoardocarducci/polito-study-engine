# PoliTo Study Engine 🎓🚀

Sistema autonomo di sincronizzazione per il **Politecnico di Torino** e compilatore incrementale del **Compendio Master d'Esame**.

## Caratteristiche Principali

1. **Autenticazione Intelligente (Shibboleth SSO & 2FA)**:
   - Profilo browser Chromium persistente: fai il login una sola volta; le sessioni successive avvengono in background.
   - Pre-flight check & validazione *magic-bytes* (`%PDF-`, `ftyp`) per evitare di scaricare file corrotti o pagine di login scadute.

2. **Harvester 1° Semestre (Materiali + Videolezioni)**:
   - Scansione automatica dei corsi del **1° Semestre** dal Portale della Didattica.
   - Download delle slide, esercitazioni e temi d'esame.
   - Supporto videolezioni sia su flussi MP4/Kaltura sia su registrazioni multipista BigBlueButton (`webcams.webm` + `deskshare.webm`).

3. **Sincronizzazione Google Drive Senza Intasare l'SSD**:
   - Upload diretto su Google Drive (tramite `rclone` in streaming o cartella sincronizzata).
   - Rimozione automatica della cache dei file video `.mp4` pesanti una volta caricati e trascritti.

4. **Compendio Master d'Esame Incrementale**:
   - Non un semplice riassunto! Genera un testo unico di studio (`Compendio_Esame_<Corso>.md` e `.html` interattivo con KaTeX).
   - Conserva formule $\LaTeX$, enunciati rigorosi, **dimostrazioni passo-passo complete**, enfasi orale del docente e ricettario per gli esercizi.

---

## Utilizzo Rapido

```powershell
# 1. Login iniziale (apre una finestra per inserire matricola sXXXXXX e 2FA)
python src/cli.py login

# 2. Verifica dello stato della sessione
python src/cli.py check

# 3. Scansione automatica materiali e videolezioni del 1° semestre
python src/cli.py scan

# 4. Compilazione del Compendio d'Esame Master (Markdown + HTML interattivo)
python src/cli.py build

# 5. Visualizzazione Dashboard dello stato
python src/cli.py status

# 6. Esecuzione pipeline completa end-to-end
python src/cli.py run
```
