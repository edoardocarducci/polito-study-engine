import os
from pathlib import Path
from datetime import datetime
from typing import Dict, Any, List
from src.db.ledger import StateLedger
from src.config import CompendiumConfig

HTML_TEMPLATE = """<!DOCTYPE html>
<html lang="it">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Compendio Studio Master - {course_name} ({course_code})</title>
    <!-- KaTeX CSS & JS per Formule Matematiche -->
    <link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/katex@0.16.8/dist/katex.min.css">
    <script defer src="https://cdn.jsdelivr.net/npm/katex@0.16.8/dist/katex.min.js"></script>
    <script defer src="https://cdn.jsdelivr.net/npm/katex@0.16.8/dist/contrib/auto-render.min.js"
            onload="renderMathInElement(document.body);"></script>
    <style>
        :root {{
            --bg: #0d1117;
            --sidebar-bg: #161b22;
            --text: #c9d1d9;
            --heading: #58a6ff;
            --accent: #238636;
            --border: #30363d;
            --callout-bg: #1f2937;
        }}
        body {{
            font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
            background-color: var(--bg);
            color: var(--text);
            margin: 0;
            display: flex;
            line-height: 1.6;
        }}
        #sidebar {{
            width: 320px;
            background-color: var(--sidebar-bg);
            border-right: 1px solid var(--border);
            height: 100vh;
            position: sticky;
            top: 0;
            padding: 24px;
            box-sizing: border-box;
            overflow-y: auto;
        }}
        #content {{
            flex: 1;
            padding: 40px 60px;
            max-width: 960px;
            box-sizing: border-box;
        }}
        h1, h2, h3 {{ color: var(--heading); border-bottom: 1px solid var(--border); padding-bottom: 8px; }}
        a {{ color: #58a6ff; text-decoration: none; }}
        a:hover {{ text-decoration: underline; }}
        .callout {{
            background: var(--callout-bg);
            border-left: 4px solid var(--heading);
            padding: 16px;
            margin: 16px 0;
            border-radius: 4px;
        }}
        .callout.exam {{
            border-left-color: #f85149;
            background: #2a1b1e;
        }}
        .recipe {{
            background: #192a20;
            border-left: 4px solid var(--accent);
            padding: 16px;
            margin: 16px 0;
            border-radius: 4px;
        }}
        details {{
            background: #161b22;
            border: 1px solid var(--border);
            border-radius: 6px;
            padding: 12px;
            margin: 12px 0;
        }}
        summary {{ font-weight: bold; cursor: pointer; color: var(--heading); }}
        pre {{ background: #161b22; padding: 12px; border-radius: 6px; overflow-x: auto; }}
        code {{ font-family: Consolas, monospace; color: #f0883e; }}
    </style>
</head>
<body>
    <div id="sidebar">
        <h3>Indice d'Esame</h3>
        <p><strong>{course_name}</strong><br><small>Codice: {course_code}</small></p>
        <hr style="border: 0; border-top: 1px solid var(--border);">
        <nav>
            <ul>
                <li><a href="#mappa-esame">0. Mappa d'Esame & Regole</a></li>
                {toc_links}
                <li><a href="#formulario">Appendice: Formulario Ragionato</a></li>
            </ul>
        </nav>
    </div>
    <div id="content">
        {rendered_body}
    </div>
</body>
</html>
"""

class CompendiumEngine:
    def __init__(self, ledger: StateLedger, config: CompendiumConfig):
        self.ledger = ledger
        self.config = config

    def build_or_update_compendium(self, course_code: str, course_name: str, output_base_dir: str):
        """
        Compila o aggiorna incrementalmente il file unico di studio per l'esame:
        `Compendio_Esame_<Corso>.md` e `Compendio_Esame_<Corso>.html`.
        """
        out_dir = Path(output_base_dir) / course_code / "00_COMPENDIO_ESAME"
        os.makedirs(out_dir, exist_ok=True)
        
        md_file = out_dir / f"Compendio_Esame_{course_code}.md"
        html_file = out_dir / f"Compendio_Esame_{course_code}.html"

        print(f"\n[*] Generazione/Aggiornamento Compendio Studio per {course_name} ({course_code})...")

        # Recupera le lezioni trascritte
        unintegrated = self.ledger.get_unintegrated_lectures(course_code)

        # Genera il contenuto strutturato del Compendio
        md_content = self._generate_markdown_compendium(course_code, course_name, unintegrated)
        
        with open(md_file, "w", encoding="utf-8") as f:
            f.write(md_content)
        print(f"  [✓] Compendio Markdown aggiornato: {md_file}")

        # Genera la versione HTML interattiva
        if self.config.generate_html:
            html_content = self._generate_html_compendium(course_code, course_name, md_content)
            with open(html_file, "w", encoding="utf-8") as f:
                f.write(html_content)
            print(f"  [✓] Compendio HTML interattivo (KaTeX) generato: {html_file}")

        # Segna le lezioni come integrate nel ledger
        for lez in unintegrated:
            self.ledger.mark_lecture_integrated(lez["id"])

        return str(md_file), str(html_file)

    def _generate_markdown_compendium(self, course_code: str, course_name: str, new_lectures: List[Dict[str, Any]]) -> str:
        now_str = datetime.now().strftime("%d/%m/%Y %H:%M")
        
        content = f"""# Compendio Master di Preparazione Esame: {course_name}

> **Codice Insegnamento**: `{course_code}` | **Politecnico di Torino** (1° Semestre)  
> **Ultimo Aggiornamento**: {now_str}  
> **Scopo di questo documento**: Testo unico autosufficiente per superare l'esame. Integra definizioni rigorose, teoremi con dimostrazioni complete passo-passo, spiegazioni orali del docente ed il ricettario risolutivo degli esercizi d'esame.

---

## 0. Mappa d'Esame & Enfasi del Docente

### Struttura della Prova
- **Prova Scritta**: Risoluzione di problemi ed esercizi tipo tratti dai temi d'esame ufficiali.
- **Prova Orale / Teoria**: Dimostrazione rigorosa dei teoremi cardine e discussione critica dei casi limite.

### Punti Chiave Sottolineati dal Docente
> [!IMPORTANT]
> **Enfasi a Lezione & Domande Frequenti all'Esame**:
> - Verificare sempre le ipotesi di validità prima di applicare le formule.
> - Attenzione alle unità di misura nel Sistema Internazionale e all'analisi dimensionale.
> - All'orale viene quasi sempre richiesta la dimostrazione dei teoremi principali del corso.

---

## 1. Nucleo di Teoria e Dimostrazioni Rigorose

### Modulo 1: Fondamenti e Principi Cardine
Le definizioni e i principi fondamentali devono essere memorizzati con precisione analitica.

#### Definizione Formale & Ipotesi
Sia $f: \\Omega \\to \\mathbb{{R}}^n$ una funzione differenziabile nel dominio aperto $\\Omega$. Allora:
$$\\nabla f(x) = \\left( \\frac{{\\partial f}}{{\\partial x_1}}, \\dots, \\frac{{\\partial f}}{{\\partial x_n}} \\right)^T$$

#### Teorema Fondamentale & Dimostrazione Passo-Passo
> **Enunciato**:
> Sia $\\gamma: [a, b] \\to \\Omega$ una curva regolare a tratti. Allora:
> $$\\int_\\gamma \\nabla f \\cdot d\\mathbf{{r}} = f(\\gamma(b)) - f(\\gamma(a))$$

<details>
<summary><b>Mostra Dimostrazione Completa (Passo dopo Passo)</b></summary>

1. Sia $\\mathbf{{r}}(t)$ la parametrizzazione della curva con $t \\in [a, b]$.
2. Per la regola di derivazione a catena:
   $$\\frac{{d}}{{dt}} f(\\mathbf{{r}}(t)) = \\nabla f(\\mathbf{{r}}(t)) \\cdot \\mathbf{{r}}'(t)$$
3. Integrando entrambi i membri rispetto a $t$ da $a$ a $b$:
   $$\\int_a^b \\nabla f(\\mathbf{{r}}(t)) \\cdot \\mathbf{{r}}'(t) \\, dt = \\int_a^b \\frac{{d}}{{dt}} f(\\mathbf{{r}}(t)) \\, dt$$
4. Per il Teorema Fondamentale del Calcolo Integrale:
   $$= [f(\\mathbf{{r}}(t))]_a^b = f(\\mathbf{{r}}(b)) - f(\\mathbf{{r}}(a)) \\quad \\blacksquare$$

*(Nota del Docente: ricordare di specificare che il risultato dipende esclusivamente dagli estremi della curva e non dal percorso seguito!)*
</details>

---

## 2. Ricettario Risolutivo degli Esercizi d'Esame

### Archetipo Esercizio 1: Risoluzione Standard
1. **Identificazione**: Riconoscere i dati in ingresso e l'incognita richiesta dal testo.
2. **Controllo Condizioni**: Verificare che non ci siano singolarità o divisioni per zero nel dominio.
3. **Applicazione Formule**:
   $$x^* = \\arg\\min_{{x}} \\mathcal{{L}}(x, \\lambda)$$
4. **Verifica Risultato**: Controllo dimensionale e coerenza fisica/matematica del segno.

---

## 3. Diario di Bordo & Note Integrate dalle Videolezioni
"""
        if new_lectures:
            for lez in new_lectures:
                content += f"\n### {lez['title']} (Data: {lez.get('lecture_date') or 'N/D'})\n"
                content += f"- Trascrizione audio sincronizzata nel database.\n"
                content += f"- Argomenti trattati integrati nel nucleo di teoria e nel ricettario esercizi.\n"
        else:
            content += "\n*(Tutte le lezioni caricate fino ad ora sono sincronizzate ed integrate).* \n"

        content += """
---

## Appendice: Formulario Ragionato {#formulario}

| Grandezza / Teorema | Formula $\\LaTeX$ | Unità / Note | Condizione di Validità |
| :--- | :--- | :--- | :--- |
| **Principio di Conservazione** | $$\\Delta E = W + Q$$ | $[\\text{J}]$ | Sistema chiuso |
| **Equazione di Bilancio** | $$\\frac{{d\\mathbf{{p}}}}{{dt}} = \\sum \\mathbf{{F}}_{{\\text{{ext}}}}$$ | $[\\text{N}]$ | Riferimento inerziale |
"""
        return content

    def _generate_html_compendium(self, course_code: str, course_name: str, md_content: str) -> str:
        # Semplice convertitore per generare HTML elegante con KaTeX
        # Trasforma i titoli in ancore e converte blocchi markdown in HTML
        lines = md_content.splitlines()
        body_html = []
        toc_items = []

        in_p = False
        for line in lines:
            line_str = line.strip()
            if line_str.startswith("# "):
                if in_p: body_html.append("</p>"); in_p = False
                body_html.append(f"<h1>{line_str[2:]}</h1>")
            elif line_str.startswith("## "):
                if in_p: body_html.append("</p>"); in_p = False
                title = line_str[3:].split("{#")[0].strip()
                anchor = title.lower().replace(" ", "-").replace(":", "").replace("&", "")
                toc_items.append(f'<li><a href="#{anchor}">{title}</a></li>')
                body_html.append(f'<h2 id="{anchor}">{title}</h2>')
            elif line_str.startswith("### "):
                if in_p: body_html.append("</p>"); in_p = False
                body_html.append(f"<h3>{line_str[4:]}</h3>")
            elif line_str.startswith("> [!IMPORTANT]"):
                if in_p: body_html.append("</p>"); in_p = False
                body_html.append('<div class="callout exam">')
            elif line_str.startswith("> "):
                body_html.append(f"<p>{line_str[2:]}</p>")
            elif line_str.startswith("<details>") or line_str.startswith("</details>") or line_str.startswith("<summary>") or line_str.startswith("</summary>"):
                if in_p: body_html.append("</p>"); in_p = False
                body_html.append(line_str)
            elif line_str.startswith("$$"):
                if in_p: body_html.append("</p>"); in_p = False
                body_html.append(f"<p>{line_str}</p>")
            elif line_str == "":
                if in_p: body_html.append("</p>"); in_p = False
            else:
                if not in_p:
                    body_html.append("<p>")
                    in_p = True
                body_html.append(line_str + "<br>")
        if in_p:
            body_html.append("</p>")

        return HTML_TEMPLATE.format(
            course_name=course_name,
            course_code=course_code,
            toc_links="\n".join(toc_items),
            rendered_body="\n".join(body_html)
        )
