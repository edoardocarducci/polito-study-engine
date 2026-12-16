import json
import re
import zipfile
import xml.etree.ElementTree as ET
from dataclasses import asdict, dataclass
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional


@dataclass
class ExtractedDocument:
    path: str
    rel_path: str
    filename: str
    file_type: str
    modified_at: str
    mtime: float
    size_bytes: int
    sha256: str
    unit_count: int  # pagine / slide / celle / sezioni
    sections: List[Dict[str, str]]
    key_points: List[str]
    formulas: List[str]
    definitions: List[str]
    text: str
    warning: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "ExtractedDocument":
        return cls(**data)


DEF_KEYWORDS = re.compile(
    r"^(definizione|teorema|lemma|proposizione|corollario|propriet[aà]|"
    r"osservazione|esempio|nota|regola|principio|criterio|legge|"
    r"definition|theorem|proposition|corollary|remark|example)\b",
    re.IGNORECASE,
)

LATEX_FORMULA_RE = re.compile(r"(\$\$[^$]+\$\$|\$[^$\n]{2,120}\$)")
MATH_SYMBOL_RE = re.compile(r"[=≤≥≠≈∈∉∀∃⇒⇔→∑∫∏√∇∂±×·]")


def _clean_line(line: str) -> str:
    return re.sub(r"[ \t]+", " ", line).strip()


def _read_text_with_fallback(path: Path) -> str:
    raw = path.read_bytes()
    for enc in ("utf-8-sig", "utf-8", "cp1252", "latin-1"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", errors="replace")


def _extract_insights(text: str) -> tuple[List[str], List[str], List[str]]:
    """Estrae punti chiave, definizioni/teoremi e possibili formule da testo reale."""
    key_points: List[str] = []
    formulas: List[str] = []
    definitions: List[str] = []
    seen_k = set()
    seen_f = set()
    seen_d = set()

    for raw_line in text.splitlines():
        line = _clean_line(raw_line)
        if not line or len(line) < 4:
            continue

        # Formule LaTeX esplicite
        for match in LATEX_FORMULA_RE.findall(line):
            cleaned_f = match.strip()
            if len(cleaned_f) >= 4 and cleaned_f not in seen_f and len(formulas) < 40:
                seen_f.add(cleaned_f)
                formulas.append(cleaned_f)

        # Equazioni compatte non LaTeX (evita URL, JSON, righe troppo lunghe)
        if (
            "http://" not in line
            and "https://" not in line
            and not line.startswith("{")
            and 6 <= len(line) <= 110
            and "=" in line
            and MATH_SYMBOL_RE.search(line)
            and not line.endswith("{")
            and line.count("=") <= 3
        ):
            # Scarta assegnazioni di codice ovvie
            if not re.match(r"^[a-zA-Z_][a-zA-Z0-9_]*\s*=\s*[\[\{\"'0-9a-zA-Z_]+$", line):
                if line not in seen_f and len(formulas) < 40:
                    seen_f.add(line)
                    formulas.append(line)

        # Definizioni / Teoremi / Note importanti
        stripped_bullet = re.sub(r"^[-*•\d.)]+\s*", "", line)
        if DEF_KEYWORDS.match(stripped_bullet) and len(stripped_bullet) >= 12:
            item = stripped_bullet[:280]
            if item not in seen_d and len(definitions) < 30:
                seen_d.add(item)
                definitions.append(item)

        # Punti elenco o titoli significativi
        if line.startswith(("- ", "* ", "• ")) or re.match(r"^#{1,4}\s+", line):
            point = re.sub(r"^#{1,4}\s+", "", line)
            point = re.sub(r"^[-*•]\s+", "", point).strip()
            if 10 <= len(point) <= 220 and point not in seen_k and len(key_points) < 35:
                seen_k.add(point)
                key_points.append(point)

    return key_points, formulas, definitions


def _split_markdown_or_text_sections(text: str, default_title: str) -> List[Dict[str, str]]:
    sections: List[Dict[str, str]] = []
    current_title = default_title
    current_lines: List[str] = []

    for line in text.splitlines():
        heading_match = re.match(r"^(#{1,4})\s+(.+)$", line.strip())
        if heading_match:
            body = "\n".join(current_lines).strip()
            if body:
                sections.append({"title": current_title, "content": body})
            current_title = heading_match.group(2).strip()
            current_lines = []
        else:
            current_lines.append(line)

    tail = "\n".join(current_lines).strip()
    if tail:
        sections.append({"title": current_title, "content": tail})

    return sections or [{"title": default_title, "content": text.strip()}]


def _extract_pdf(path: Path) -> tuple[int, List[Dict[str, str]], str, Optional[str]]:
    try:
        from pypdf import PdfReader
    except ImportError:
        return (
            0,
            [],
            "",
            "Modulo 'pypdf' mancante: installa con `py -3.11 -m pip install pypdf` per leggere i PDF.",
        )

    reader = PdfReader(str(path))
    pages_text: List[str] = []
    sections: List[Dict[str, str]] = []

    for idx, page in enumerate(reader.pages, start=1):
        raw = page.extract_text() or ""
        cleaned_lines = [_clean_line(ln) for ln in raw.splitlines() if _clean_line(ln)]
        page_text = "\n".join(cleaned_lines)
        if page_text:
            pages_text.append(page_text)
            first_line = cleaned_lines[0][:90] if cleaned_lines else ""
            title = f"Pagina {idx} — {first_line}" if first_line else f"Pagina {idx}"
            sections.append({"title": title, "content": page_text})

    full_text = "\n\n".join(pages_text)
    warning = None
    if not full_text.strip():
        warning = "Nessun testo estraibile dal PDF (probabile PDF scansionato come immagine)."
    return len(reader.pages), sections, full_text, warning


def _extract_docx(path: Path) -> tuple[int, List[Dict[str, str]], str, Optional[str]]:
    try:
        from docx import Document
    except ImportError:
        return (
            0,
            [],
            "",
            "Modulo 'python-docx' mancante: installa con `py -3.11 -m pip install python-docx`.",
        )

    doc = Document(str(path))
    sections: List[Dict[str, str]] = []
    current_title = path.stem
    current_lines: List[str] = []
    all_lines: List[str] = []

    for para in doc.paragraphs:
        txt = _clean_line(para.text)
        if not txt:
            continue
        style_name = (para.style.name or "").lower() if para.style else ""
        if "heading" in style_name or "titolo" in style_name:
            if current_lines:
                sections.append({"title": current_title, "content": "\n".join(current_lines)})
            current_title = txt
            current_lines = []
        else:
            current_lines.append(txt)
        all_lines.append(txt)

    if current_lines:
        sections.append({"title": current_title, "content": "\n".join(current_lines)})

    full_text = "\n".join(all_lines)
    warning = None if full_text.strip() else "Documento DOCX vuoto o senza testo leggibile."
    return max(1, len(sections)), sections, full_text, warning


def _extract_pptx(path: Path) -> tuple[int, List[Dict[str, str]], str, Optional[str]]:
    # Usa python-pptx se presente, altrimenti lettura XML nativa via zipfile
    try:
        from pptx import Presentation

        prs = Presentation(str(path))
        sections: List[Dict[str, str]] = []
        all_text: List[str] = []
        for idx, slide in enumerate(prs.slides, start=1):
            lines: List[str] = []
            for shape in slide.shapes:
                if hasattr(shape, "text") and shape.text:
                    for ln in shape.text.splitlines():
                        cl = _clean_line(ln)
                        if cl:
                            lines.append(cl)
            slide_text = "\n".join(lines)
            if slide_text:
                title = f"Slide {idx} — {lines[0][:80]}"
                sections.append({"title": title, "content": slide_text})
                all_text.append(slide_text)
        full_text = "\n\n".join(all_text)
        warning = None if full_text.strip() else "Nessun testo trovato nelle slide."
        return len(prs.slides), sections, full_text, warning
    except ImportError:
        pass

    # Fallback puro Python su archivio .pptx
    sections = []
    all_text = []
    with zipfile.ZipFile(path, "r") as zf:
        slide_names = sorted(
            [n for n in zf.namelist() if re.match(r"^ppt/slides/slide\d+\.xml$", n)],
            key=lambda s: int(re.search(r"(\d+)\.xml$", s).group(1)),
        )
        for idx, name in enumerate(slide_names, start=1):
            xml_bytes = zf.read(name)
            root = ET.fromstring(xml_bytes)
            texts = [_clean_line(el.text) for el in root.iter() if el.tag.endswith("}t") and el.text]
            texts = [t for t in texts if t]
            slide_text = "\n".join(texts)
            if slide_text:
                sections.append({"title": f"Slide {idx} — {texts[0][:80]}", "content": slide_text})
                all_text.append(slide_text)

    full_text = "\n\n".join(all_text)
    warning = None if full_text.strip() else "Nessun testo estraibile dal file PPTX."
    return len(sections), sections, full_text, warning


def _extract_ipynb(path: Path) -> tuple[int, List[Dict[str, str]], str, Optional[str]]:
    raw = _read_text_with_fallback(path)
    nb = json.loads(raw)
    cells = nb.get("cells", [])
    sections: List[Dict[str, str]] = []
    md_chunks: List[str] = []
    current_title = f"Notebook: {path.stem}"
    buf: List[str] = []

    for cell in cells:
        ctype = cell.get("cell_type")
        source = cell.get("source", [])
        text = "".join(source) if isinstance(source, list) else str(source)
        text = text.strip()
        if not text:
            continue
        if ctype == "markdown":
            md_chunks.append(text)
            for ln in text.splitlines():
                m = re.match(r"^(#{1,4})\s+(.+)$", ln.strip())
                if m:
                    if buf:
                        sections.append({"title": current_title, "content": "\n".join(buf)})
                        buf = []
                    current_title = m.group(2).strip()
                else:
                    buf.append(ln)
        elif ctype == "code":
            # Estrai solo commenti o definizioni di funzione dal codice per non appesantire
            sig_lines = [
                ln.strip()
                for ln in text.splitlines()
                if ln.strip().startswith(("#", "def ", "class "))
            ]
            if sig_lines:
                snippet = "\n".join(sig_lines[:8])
                buf.append(f"```python\n{snippet}\n```")
                md_chunks.append(snippet)

    if buf:
        sections.append({"title": current_title, "content": "\n".join(buf)})

    full_text = "\n\n".join(md_chunks)
    warning = None if full_text.strip() else "Notebook privo di celle di testo leggibili."
    return len(cells), sections, full_text, warning


def extract_document(
    path: Path,
    base_dir: Path,
    sha256: str,
    max_chars: int = 30000,
) -> ExtractedDocument:
    stat = path.stat()
    ext = path.suffix.lower().lstrip(".")
    if ext == "markdown":
        ext = "md"

    rel_path = str(path.relative_to(base_dir))
    modified_at = datetime.fromtimestamp(stat.st_mtime).strftime("%d/%m/%Y %H:%M")
    warning: Optional[str] = None
    unit_count = 1
    sections: List[Dict[str, str]] = []
    text = ""

    try:
        if ext == "pdf":
            unit_count, sections, text, warning = _extract_pdf(path)
        elif ext in ("md", "txt"):
            text = _read_text_with_fallback(path)
            sections = _split_markdown_or_text_sections(text, path.stem)
            unit_count = len(sections)
            if not text.strip():
                warning = "File di testo vuoto."
        elif ext == "docx":
            unit_count, sections, text, warning = _extract_docx(path)
        elif ext == "pptx":
            unit_count, sections, text, warning = _extract_pptx(path)
        elif ext == "ipynb":
            unit_count, sections, text, warning = _extract_ipynb(path)
        else:
            warning = f"Formato non supportato: .{ext}"
    except Exception as exc:
        warning = f"Errore durante l'estrazione: {exc}"

    if len(text) > max_chars:
        text = text[:max_chars].rstrip() + "\n\n[... contenuto troncato al limite configurato ...]"

    key_points, formulas, definitions = _extract_insights(text)

    return ExtractedDocument(
        path=str(path),
        rel_path=rel_path,
        filename=path.name,
        file_type=ext.upper(),
        modified_at=modified_at,
        mtime=stat.st_mtime,
        size_bytes=stat.st_size,
        sha256=sha256,
        unit_count=unit_count,
        sections=sections,
        key_points=key_points,
        formulas=formulas,
        definitions=definitions,
        text=text,
        warning=warning,
    )
