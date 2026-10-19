import os
import yaml
from pathlib import Path
from pydantic import BaseModel, Field
from typing import List, Optional

class PolitoConfig(BaseModel):
    base_url: str = "https://didattica.polito.it"
    login_url: str = "https://idp.polito.it/idp/profile/SAML2/Redirect/SSO"
    portal_home: str = "https://didattica.polito.it/pls/portal30/sviluppo.pkg_appl_pds.in"
    semesters: List[int] = Field(default_factory=lambda: [1])
    academic_year: str = "2026/2027"

class StorageConfig(BaseModel):
    cache_dir: str = "data/cache"
    compendium_dir: str = "data/compendiums"
    drive_root_folder: str = "PoliTo_Primo_Semestre"
    drive_mode: str = "rclone"  # 'rclone', 'gdrive_api', 'local_folder'
    rclone_remote_name: str = "gdrive"
    auto_delete_large_videos_after_upload: bool = True

class TranscriptionConfig(BaseModel):
    engine: str = "faster-whisper"
    model_size: str = "small"
    device: str = "auto"
    compute_type: str = "float16"
    language: str = "it"

class CompendiumConfig(BaseModel):
    generate_html: bool = True
    generate_pdf: bool = True
    include_lecture_transcripts: bool = True
    include_exam_questions: bool = True
    include_exercise_playbook: bool = True

class AppConfig(BaseModel):
    polito: PolitoConfig = Field(default_factory=PolitoConfig)
    storage: StorageConfig = Field(default_factory=StorageConfig)
    transcription: TranscriptionConfig = Field(default_factory=TranscriptionConfig)
    compendium: CompendiumConfig = Field(default_factory=CompendiumConfig)

def load_config(config_path: Optional[str] = None) -> AppConfig:
    root_dir = Path(__file__).resolve().parent.parent
    if not config_path:
        config_path = str(root_dir / "config.yaml")

    if os.path.exists(config_path):
        with open(config_path, "r", encoding="utf-8") as f:
            data = yaml.safe_load(f) or {}
            return AppConfig(**data)
    return AppConfig()
