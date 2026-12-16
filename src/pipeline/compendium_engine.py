import hashlib
import html
import os
import re
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
import requests

from src.config import CompendiumConfig
from src.db.ledger import StateLedger
from src.pipeline.extractor import ExtractedDocument, extract_document
from src.sync.drive_sync import CourseWorkspace


HTML_TEMPLATE = """<!DOCTYPE html>
<html lang="it">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Compendio Studio — {course_title}</title>
  <link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/katex@0.16.11/dist/katex.min.css" />
  <script defer src="https://cdn.jsdelivr.net/npm/katex@0.16.11/dist/katex.min.js"></script>
  <script defer src="https://cdn.jsdelivr.net/npm/katex@0.16.11/dist/contrib/auto-render.min.js"
    onload="renderMathInElement(document.body, {{delimiters:[{{left:'$$',right:'$$',display:true}},{{left:'$',right:'$',display:false}}]}});"></script>
  <style>
    :root {{
      --bg: #0f141b;
      --surface: #171e29;
      --surface-2: #1f2836;
      --text: #e6edf3;
      --muted: #9aa7b8;
      --accent: #4ea1ff;
      --ok: #3fb950;
      --warn: #d29922;
      --border: #2c3647;
    }}
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0;
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
      background: var(--bg);
      color: var(--text);
      line-height: 1.6;
    }}
    .topbar {{
      position: sticky;
      top: 0;
      z-index: 30;
      display: flex;
      align-items: center;
      gap: 10px;
      padding: 10px 14px;
      background: rgba(15, 20, 27, 0.95);
      border-bottom: 1px solid var(--border);
      backdrop-filter: blur(8px);
    }}
    .menu-btn {{
      display: none;
      background: var(--surface-2);
      color: var(--text);
      border: 1px solid var(--border);
      border-radius: 8px;
      padding: 8px 12px;
      font-size: 14px;
      cursor: pointer;
    }}
    .topbar-title {{
      font-weight: 700;
      font-size: 15px;
      white-space: nowrap;
      overflow: hidden;
      text-overflow: ellipsis;
      flex: 1;
    }}
    .search-input {{
      width: 220px;
      max-width: 45vw;
      padding: 7px 10px;
      border-radius: 8px;
      border: 1px solid var(--border);
      background: var(--surface);
      color: var(--text);
      font-size: 14px;
    }}
    .layout {{
      display: flex;
      min-height: calc(100vh - 54px);
    }}
    aside {{
      width: 290px;
      flex-shrink: 0;
      background: var(--surface);
      border-right: 1px solid var(--border);
      padding: 18px;
      position: sticky;
      top: 54px;
      height: calc(100vh - 54px);
      overflow-y: auto;
    }}
    aside h3 {{
      margin-top: 0;
      font-size: 13px;
      text-transform: uppercase;
      letter-spacing: 0.05em;
      color: var(--muted);
    }}
    aside ul {{
      list-style: none;
      padding: 0;
      margin: 0;
    }}
    aside li {{ margin: 8px 0; }}
    aside a {{
      color: var(--accent);
      text-decoration: none;
      font-size: 14px;
      display: block;
      padding: 4px 6px;
      border-radius: 6px;
    }}
    aside a:hover {{ background: var(--surface-2); }}
    main {{
      flex: 1;
      max-width: 900px;
      padding: 24px 28px 60px;
      min-width: 0;
    }}
    .meta-grid {{
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(150px, 1fr));
      gap: 10px;
      margin: 16px 0 24px;
    }}
    .stat-card {{
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: 10px;
      padding: 12px 14px;
    }}
    .stat-label {{ font-size: 12px; color: var(--muted); }}
    .stat-value {{ font-size: 20px; font-weight: 700; margin-top: 2px; }}
    .card {{
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: 12px;
      padding: 16px 18px;
      margin: 16px 0;
    }}
    h1, h2, h3 {{ color: #ffffff; line-height: 1.3; }}
    h1 {{ font-size: 26px; margin-top: 0; }}
    h2 {{ font-size: 20px; border-bottom: 1px solid var(--border); padding-bottom: 6px; margin-top: 28px; }}
    details.doc-card {{
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: 12px;
      margin: 14px 0;
      overflow: hidden;
    }}
    details.doc-card > summary {{
      cursor: pointer;
      padding: 14px 16px;
      font-weight: 600;
      background: var(--surface-2);
      display: flex;
      justify-content: space-between;
      align-items: center;
      gap: 10px;
      flex-wrap: wrap;
    }}
    .doc-body {{ padding: 14px 18px; }}
    .badge {{
      display: inline-block;
      font-size: 11px;
      padding: 2px 8px;
      border-radius: 999px;
      border: 1px solid var(--border);
      color: var(--muted);
    }}
    .warn {{
      border-left: 4px solid var(--warn);
      background: rgba(210, 153, 34, 0.12);
      padding: 10px 12px;
      border-radius: 6px;
      margin: 10px 0;
      font-size: 14px;
    }}
    .formula-pill {{
      background: var(--surface-2);
      border: 1px solid var(--border);
      border-radius: 8px;
      padding: 8px 12px;
      margin: 8px 0;
      overflow-x: auto;
    }}
    .table-wrap {{ overflow-x: auto; }}
    table {{ width: 100%; border-collapse: collapse; font-size: 14px; }}
    th, td {{ text-align: left; padding: 8px 10px; border-bottom: 1px solid var(--border); }}
    th {{ color: var(--muted); font-weight: 600; }}
    pre {{
      background: #0b0f14;
      border: 1px solid var(--border);
      border-radius: 8px;
      padding: 12px;
      overflow-x: auto;
      font-size: 13px;
    }}
    .section-block {{
      margin: 14px 0;
      padding-top: 10px;
      border-top: 1px dashed var(--border);
    }}
    .section-block h4 {{
      margin: 0 0 6px;
      color: var(--accent);
      font-size: 15px;
    }}
    .section-text {{
      white-space: pre-wrap;
      word-break: break-word;
      font-size: 14px;
      color: #d6dee8;
      margin: 0;
    }}
    @media (max-width: 900px) {{
      .menu-btn {{ display: inline-block; }}
      aside {{
        position: fixed;
        left: 0;
        top: 53px;
        z-index: 25;
        transform: translateX(-100%);
        transition: transform 0.2s ease;
        width: 82vw;
        max-width: 310px;
      }}
      aside.open {{ transform: translateX(0); }}
      main {{ padding: 16px 14px 50px; }}
      h1 {{ font-size: 22px; }}
    }}
  </style>
</head>
<body>
  <header class="topbar">
    <button class="menu-btn" onclick="document.getElementById('sidebar').classList.toggle('open')">Indice</button>
    <div class="topbar-title">{course_title}</div>
    <input id="searchBox" class="search-input" type="search" placeholder="Cerca nel corso..." oninput="filterDocs(this.value)" />
  </header>
  <div class="layout">
    <aside id="sidebar">
      <h3>Indice rapido</h3>
      <ul>
        <li><a href="#panoramica" onclick="closeMenu()">Panoramica</a></li>
        <li><a href="#materiali" onclick="closeMenu()">Materiali ({doc_count})</a></li>
        {ai_nav_link}
        <li><a href="#formule" onclick="closeMenu()">Formule &amp; Definizioni</a></li>
        <li><a href="#documenti" onclick="closeMenu()">Appunti per Documento</a></li>
        <li><a href="#checklist" onclick="closeMenu()">Checklist Esame</a></li>
      </ul>
    </aside>
    <main>
      <section id="panoramica">
        <h1>{course_title}</h1>
        <p style="color: var(--muted);">Aggiornato il {updated_at} · Generato da PoliTo Study Engine</p>
        <div class="meta-grid">
          <div class="stat-card"><div class="stat-label">Documenti</div><div class="stat-value">{doc_count}</div></div>
          <div class="stat-card"><div class="stat-label">Pagine / Sezioni</div><div class="stat-value">{total_units}</div></div>
          <div class="stat-card"><div class="stat-label">Formule rilevate</div><div class="stat-value">{formula_count}</div></div>
          <div class="stat-card"><div class="stat-label">Definizioni / Teoremi</div><div class="stat-value">{def_count}</div></div>
        </div>
      </section>
      {body_html}
    </main>
  </div>
  <script>
    function closeMenu() {{
      document.getElementById('sidebar').classList.remove('open');
    }}
    function filterDocs(q) {{
      const needle = (q || '').trim().toLowerCase();
      document.querySelectorAll('.searchable-block').forEach(el => {{
        const match = !needle || el.textContent.toLowerCase().includes(needle);
        el.style.display = match ? '' : 'none';
      }});
    }}
  </script>
</body>
</html>
"""


class CompendiumEngine:
    def __init__(self, ledger: StateLedger, config: CompendiumConfig):
        self.ledger = ledger
        self.config = config

    def _compute_course_fingerprint(self, files: List[Path], base_dir: Path) -> str:
        h = hashlib.sha256()
        for f in files:
            st = f.stat()
            rel = str(f.relative_to(base_dir))
            h.update(f"{rel}|{st.st_size}|{st.st_mtime:.6f}\n".encode("utf-8"))
        return h.hexdigest()

    def build_course(
        self,
        course: CourseWorkspace,
        use_ai: bool = False,
        force: bool = False,
    ) -> Tuple[Path, Optional[Path], bool]:
        """
        Estrae i materiali reali del corso e genera Compendio_<Corso>.md e .html in 02_Studio.
        Ritorna (md_path, html_path, skipped).
        """
        course.studio_dir.mkdir(parents=True, exist_ok=True)
        md_path = course.studio_dir / f"Compendio_{course.slug}.md"
        html_path = course.studio_dir / f"Compendio_{course.slug}.html"

        base_dir = course.materials_dir if course.materials_dir.exists() else course.course_dir
        fingerprint = self._compute_course_fingerprint(course.material_files, base_dir)
        prev = self.ledger.get_build_state(course.slug)

        if (
            not force
            and not use_ai
            and prev
            and prev.get("files_fingerprint") == fingerprint
            and md_path.exists()
            and (not self.config.generate_html or html_path.exists())
        ):
            return md_path, (html_path if self.config.generate_html else None), True

        docs: List[ExtractedDocument] = []
        for path in course.material_files:
            st = path.stat()
            rel_path = str(path.relative_to(base_dir))
            file_key = f"{course.slug}::{rel_path}"
            cached = None if force else self.ledger.get_cached_extraction(file_key, st.st_mtime, st.st_size)
            if cached:
                docs.append(ExtractedDocument.from_dict(cached))
            else:
                sha = self.ledger.compute_sha256(str(path))
                doc = extract_document(path, base_dir, sha, max_chars=self.config.max_chars_per_doc)
                docs.append(doc)
                self.ledger.save_cached_extraction(
                    file_key=file_key,
                    course_slug=course.slug,
                    rel_path=rel_path,
                    mtime=st.st_mtime,
                    size_bytes=st.st_size,
                    sha256=sha,
                    extracted_dict=doc.to_dict(),
                )

        ai_summary: Optional[str] = None
        if use_ai and docs:
            ai_summary = self._generate_ai_summary(course.name, docs)

        md_content = self._render_markdown(course.name, docs, ai_summary)
        md_path.write_text(md_content, encoding="utf-8")

        out_html: Optional[Path] = None
        if self.config.generate_html:
            html_content = self._render_html(course.name, docs, ai_summary)
            html_path.write_text(html_content, encoding="utf-8")
            out_html = html_path

        self.ledger.record_build(
            course_slug=course.slug,
            course_name=course.name,
            root_path=str(course.course_dir),
            files_fingerprint=fingerprint,
            file_count=len(docs),
            md_path=str(md_path),
            html_path=str(out_html) if out_html else "",
        )
        return md_path, out_html, False

    def _generate_ai_summary(self, course_name: str, docs: List[ExtractedDocument]) -> Optional[str]:
        """Genera una sintesi d'esame opzionale usando Gemini o OpenAI se una API key è configurata."""
        chunks: List[str] = []
        total_budget = 24000
        for doc in docs:
            if not doc.text.strip():
                continue
            snippet = doc.text[:4000]
            block = f"### {doc.filename}\n{snippet}"
            if sum(len(c) for c in chunks) + len(block) > total_budget:
                break
            chunks.append(block)

        if not chunks:
            return None

        prompt = (
            f"Sei un tutor universitario del Politecnico di Torino. "
            f"Sulla base SOLO di questi estratti reali del corso '{course_name}', produci in italiano chiaro "
            f"(pensato anche per la lettura da telefono):\n"
            f"1) Mappa sintetica dei concetti chiave;\n"
            f"2) Errori tipici o ipotesi critiche da ricordare all'esame;\n"
            f"3) 5 domande di autoverifica.\n\n"
            + "\n\n".join(chunks)
        )

        gemini_key = os.environ.get("GEMINI_API_KEY", "").strip()
        if gemini_key:
            try:
                url = (
                    f"https://generativelanguage.googleapis.com/v1beta/models/"
                    f"{self.config.ai_model_gemini}:generateContent?key={gemini_key}"
                )
                resp = requests.post(
                    url,
                    json={"contents": [{"parts": [{"text": prompt}]}]},
                    timeout=45,
                )
                resp.raise_for_status()
                data = resp.json()
                text = data["candidates"][0]["content"]["parts"][0]["text"]
                return text.strip()
            except Exception as exc:
                return f"*(Sintesi AI Gemini non riuscita: {exc})*"

        openai_key = os.environ.get("OPENAI_API_KEY", "").strip()
        if openai_key:
            try:
                resp = requests.post(
                    "https://api.openai.com/v1/chat/completions",
                    headers={"Authorization": f"Bearer {openai_key}"},
                    json={
                        "model": self.config.ai_model_openai,
                        "messages": [{"role": "user", "content": prompt}],
                    },
                    timeout=45,
                )
                resp.raise_for_status()
                data = resp.json()
                return data["choices"][0]["message"]["content"].strip()
            except Exception as exc:
                return f"*(Sintesi AI OpenAI non riuscita: {exc})*"

        return "*(Flag `--ai` attivo, ma nessuna chiave `GEMINI_API_KEY` o `OPENAI_API_KEY` impostata nell'ambiente.)*"

    def _collect_aggregated(self, docs: List[ExtractedDocument]) -> Tuple[List[str], List[str]]:
        formulas: List[str] = []
        definitions: List[str] = []
        seen_f = set()
        seen_d = set()
        for doc in docs:
            for f in doc.formulas:
                if f not in seen_f:
                    seen_f.add(f)
                    formulas.append(f)
            for d in doc.definitions:
                if d not in seen_d:
                    seen_d.add(d)
                    definitions.append(d)
        return formulas, definitions

    def _render_markdown(
        self,
        course_name: str,
        docs: List[ExtractedDocument],
        ai_summary: Optional[str],
    ) -> str:
        now_str = datetime.now().strftime("%d/%m/%Y %H:%M")
        total_units = sum(d.unit_count for d in docs)
        formulas, definitions = self._collect_aggregated(docs)

        lines: List[str] = [
            f"# Compendio di Studio: {course_name}",
            "",
            f"> **Aggiornato il:** {now_str} | **Documenti:** {len(docs)} | **Pagine/Sezioni totali:** {total_units}",
            "",
            "---",
            "",
            "## 1. Indice dei Materiali",
            "",
        ]

        if not docs:
            lines.append("*Nessun file trovato in `01_Materiali`. Aggiungi PDF, slide, Markdown o appunti e riesegui `build`.*")
        else:
            lines.append("| File | Tipo | Pagine/Sezioni | Modificato | Note |")
            lines.append("| :--- | :---: | :---: | :---: | :--- |")
            for d in docs:
                note = d.warning or "Estratto"
                lines.append(f"| `{d.rel_path}` | {d.file_type} | {d.unit_count} | {d.modified_at} | {note} |")

        if ai_summary:
            lines.extend(["", "---", "", "## 2. Sintesi AI per l'Esame", "", ai_summary])

        lines.extend(["", "---", "", "## Formule e Definizioni Rilevate", ""])
        if definitions:
            lines.append("### Definizioni, Teoremi e Note Chiave")
            lines.append("")
            for item in definitions[:40]:
                lines.append(f"- {item}")
            lines.append("")
        if formulas:
            lines.append("### Formule ed Espressioni Rilevate")
            lines.append("")
            for f in formulas[:40]:
                lines.append(f"- {f}")
            lines.append("")
        if not definitions and not formulas:
            lines.append("*Nessuna formula LaTeX o definizione formale rilevata automaticamente nei testi estratti.*")

        lines.extend(["", "---", "", "## Appunti Estratti per Documento", ""])
        for d in docs:
            lines.append(f"### {d.filename}")
            lines.append(f"*Percorso:* `{d.rel_path}` · *Tipo:* {d.file_type} · *Unità:* {d.unit_count}")
            lines.append("")
            if d.warning:
                lines.append(f"> **Nota:** {d.warning}")
                lines.append("")
            if d.key_points:
                lines.append("**Punti chiave rilevati:**")
                for kp in d.key_points[:15]:
                    lines.append(f"- {kp}")
                lines.append("")
            for sec in d.sections[:30]:
                lines.append(f"#### {sec['title']}")
                lines.append("")
                lines.append(sec["content"])
                lines.append("")
            if len(d.sections) > 30:
                lines.append(f"*... altre {len(d.sections) - 30} sezioni omesse nel riepilogo compatto ...*")
                lines.append("")

        lines.extend(["---", "", "## Checklist di Ripasso d'Esame", ""])
        if docs:
            for d in docs:
                lines.append(f"- [ ] Studiato e ripetuto `{d.filename}`")
        else:
            lines.append("- [ ] Caricare i materiali in `01_Materiali`")
        lines.append("")
        return "\n".join(lines)

    def _render_html(
        self,
        course_name: str,
        docs: List[ExtractedDocument],
        ai_summary: Optional[str],
    ) -> str:
        now_str = datetime.now().strftime("%d/%m/%Y %H:%M")
        total_units = sum(d.unit_count for d in docs)
        formulas, definitions = self._collect_aggregated(docs)

        parts: List[str] = []

        # Sezione Materiali
        parts.append('<section id="materiali" class="card">')
        parts.append("<h2>Indice dei Materiali</h2>")
        if not docs:
            parts.append(
                "<p>Nessun file trovato in <code>01_Materiali</code>. Carica PDF, slide o appunti su Drive e riesegui <code>build</code>.</p>"
            )
        else:
            parts.append('<div class="table-wrap"><table><thead><tr><th>File</th><th>Tipo</th><th>Unità</th><th>Stato</th></tr></thead><tbody>')
            for d in docs:
                status = html.escape(d.warning or "OK")
                parts.append(
                    f"<tr><td><code>{html.escape(d.rel_path)}</code></td>"
                    f"<td><span class=\"badge\">{html.escape(d.file_type)}</span></td>"
                    f"<td>{d.unit_count}</td><td>{status}</td></tr>"
                )
            parts.append("</tbody></table></div>")
        parts.append("</section>")

        ai_nav_link = ""
        if ai_summary:
            ai_nav_link = '<li><a href="#sintesi-ai" onclick="closeMenu()">Sintesi AI</a></li>'
            parts.append('<section id="sintesi-ai" class="card searchable-block">')
            parts.append("<h2>Sintesi AI per l'Esame</h2>")
            parts.append(f'<div class="section-text">{html.escape(ai_summary)}</div>')
            parts.append("</section>")

        # Formule & Definizioni
        parts.append('<section id="formule" class="card searchable-block">')
        parts.append("<h2>Formule &amp; Definizioni Rilevate</h2>")
        if definitions:
            parts.append("<h3>Definizioni, Teoremi e Note</h3><ul>")
            for item in definitions[:40]:
                parts.append(f"<li>{html.escape(item)}</li>")
            parts.append("</ul>")
        if formulas:
            parts.append("<h3>Formule ed Espressioni</h3>")
            for f in formulas[:40]:
                parts.append(f'<div class="formula-pill">{html.escape(f)}</div>')
        if not definitions and not formulas:
            parts.append("<p>Nessuna formula o definizione formale rilevata automaticamente.</p>")
        parts.append("</section>")

        # Appunti per Documento
        parts.append('<section id="documenti">')
        parts.append("<h2>Appunti per Documento</h2>")
        for idx, d in enumerate(docs):
            open_attr = " open" if idx < 3 else ""
            parts.append(f'<details class="doc-card searchable-block"{open_attr}>')
            parts.append(
                f"<summary><span>{html.escape(d.filename)}</span>"
                f"<span class=\"badge\">{html.escape(d.file_type)} · {d.unit_count} unità</span></summary>"
            )
            parts.append('<div class="doc-body">')
            if d.warning:
                parts.append(f'<div class="warn">{html.escape(d.warning)}</div>')
            if d.key_points:
                parts.append("<strong>Punti chiave rilevati:</strong><ul>")
                for kp in d.key_points[:15]:
                    parts.append(f"<li>{html.escape(kp)}</li>")
                parts.append("</ul>")
            for sec in d.sections[:30]:
                parts.append('<div class="section-block">')
                parts.append(f"<h4>{html.escape(sec['title'])}</h4>")
                parts.append(f'<pre class="section-text">{html.escape(sec["content"])}</pre>')
                parts.append("</div>")
            if len(d.sections) > 30:
                parts.append(f"<p><em>... altre {len(d.sections) - 30} sezioni omesse ...</em></p>")
            parts.append("</div></details>")
        parts.append("</section>")

        # Checklist
        parts.append('<section id="checklist" class="card">')
        parts.append("<h2>Checklist di Ripasso</h2><ul>")
        if docs:
            for d in docs:
                parts.append(f"<li><label><input type=\"checkbox\" /> {html.escape(d.filename)}</label></li>")
        else:
            parts.append("<li>Aggiungi i materiali in <code>01_Materiali</code>.</li>")
        parts.append("</ul></section>")

        return HTML_TEMPLATE.format(
            course_title=html.escape(course_name),
            updated_at=html.escape(now_str),
            doc_count=len(docs),
            total_units=total_units,
            formula_count=len(formulas),
            def_count=len(definitions),
            ai_nav_link=ai_nav_link,
            body_html="\n".join(parts),
        )
