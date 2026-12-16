import os
from dataclasses import dataclass
from pathlib import Path
from typing import List, Optional, Tuple
from src.config import StorageConfig

SUPPORTED_EXTENSIONS = {".pdf", ".md", ".markdown", ".txt", ".docx", ".pptx", ".ipynb"}


@dataclass
class CourseWorkspace:
    name: str
    slug: str
    course_dir: Path
    materials_dir: Path
    studio_dir: Path
    material_files: List[Path]


def slugify_course(name: str) -> str:
    cleaned = "".join(ch if ch.isalnum() or ch in ("-", "_") else "_" for ch in name.strip())
    while "__" in cleaned:
        cleaned = cleaned.replace("__", "_")
    return cleaned.strip("_") or "Corso"


def detect_google_drive_mounts() -> List[Path]:
    """Cerca i mount locali standard di Google Drive Desktop su Windows."""
    candidates: List[Path] = []
    for letter in ("G:", "H:", "I:", "D:", "E:"):
        for subfolder in ("Il mio Drive", "My Drive"):
            candidates.append(Path(f"{letter}\\{subfolder}"))
    home = Path.home()
    for subfolder in ("Google Drive", "Il mio Drive", "My Drive"):
        candidates.append(home / subfolder)
    return [p for p in candidates if p.exists() and p.is_dir()]


def resolve_workspace_root(
    config: StorageConfig,
    explicit_root: Optional[str] = None,
) -> Tuple[Path, str]:
    """Risolve la cartella root di PoliTo_Studio (esplicita, env, Drive Desktop o fallback locale)."""
    if explicit_root:
        root = Path(explicit_root).expanduser().resolve()
        return root, "Percorso --root"

    env_root = os.environ.get("POLITO_DRIVE_ROOT", "").strip()
    if env_root:
        root = Path(env_root).expanduser().resolve()
        return root, "Variabile POLITO_DRIVE_ROOT"

    if config.drive_root_path.strip():
        root = Path(config.drive_root_path.strip()).expanduser().resolve()
        return root, "Config drive_root_path"

    mounts = detect_google_drive_mounts()
    if mounts:
        mount = mounts[0]
        return mount / config.drive_folder_name, f"Google Drive Desktop ({mount})"

    project_root = Path(__file__).resolve().parent.parent.parent
    fallback = Path(config.local_fallback_dir)
    if not fallback.is_absolute():
        fallback = project_root / fallback
    return fallback.resolve(), "Cartella locale (Drive Desktop non montato)"


def init_course_workspace(root: Path, course_name: str, config: StorageConfig) -> CourseWorkspace:
    """Crea la struttura <root>/<Corso>/01_Materiali e 02_Studio."""
    course_dir = root / course_name.strip()
    materials_dir = course_dir / config.materials_subdir
    studio_dir = course_dir / config.studio_subdir
    materials_dir.mkdir(parents=True, exist_ok=True)
    studio_dir.mkdir(parents=True, exist_ok=True)
    return CourseWorkspace(
        name=course_dir.name,
        slug=slugify_course(course_dir.name),
        course_dir=course_dir,
        materials_dir=materials_dir,
        studio_dir=studio_dir,
        material_files=collect_material_files(course_dir, materials_dir, config.studio_subdir),
    )


def collect_material_files(course_dir: Path, materials_dir: Path, studio_subdir: str) -> List[Path]:
    """Raccoglie i file supportati dentro 01_Materiali (o direttamente nel corso se 01_Materiali non esiste)."""
    files: List[Path] = []
    if materials_dir.exists() and materials_dir.is_dir():
        search_root = materials_dir
        skip_studio = False
    else:
        search_root = course_dir
        skip_studio = True

    for path in sorted(search_root.rglob("*")):
        if not path.is_file():
            continue
        if path.name.startswith(".") or path.name.startswith("~$"):
            continue
        if skip_studio and studio_subdir in path.relative_to(course_dir).parts:
            continue
        if path.suffix.lower() in SUPPORTED_EXTENSIONS:
            files.append(path)
    return files


def discover_courses(root: Path, config: StorageConfig, filter_course: Optional[str] = None) -> List[CourseWorkspace]:
    """Scopre le cartelle corso dentro <root>."""
    if not root.exists() or not root.is_dir():
        return []

    courses: List[CourseWorkspace] = []
    target_lower = filter_course.strip().lower() if filter_course else None

    for entry in sorted(root.iterdir(), key=lambda p: p.name.lower()):
        if not entry.is_dir() or entry.name.startswith(".") or entry.name.startswith("_"):
            continue
        if target_lower and entry.name.lower() != target_lower and slugify_course(entry.name).lower() != target_lower:
            continue

        materials_dir = entry / config.materials_subdir
        studio_dir = entry / config.studio_subdir
        files = collect_material_files(entry, materials_dir, config.studio_subdir)

        # Considera cartella corso se ha 01_Materiali, 02_Studio, oppure almeno un file supportato
        if materials_dir.exists() or studio_dir.exists() or files:
            courses.append(
                CourseWorkspace(
                    name=entry.name,
                    slug=slugify_course(entry.name),
                    course_dir=entry,
                    materials_dir=materials_dir,
                    studio_dir=studio_dir,
                    material_files=files,
                )
            )
    return courses
