import os
from pathlib import Path
from typing import Optional
import yaml
from pydantic import BaseModel, Field


class StorageConfig(BaseModel):
    drive_folder_name: str = "PoliTo_Studio"
    drive_root_path: str = ""
    local_fallback_dir: str = "data/PoliTo_Studio"
    materials_subdir: str = "01_Materiali"
    studio_subdir: str = "02_Studio"


class CompendiumConfig(BaseModel):
    generate_html: bool = True
    max_chars_per_doc: int = 30000
    ai_model_gemini: str = "gemini-2.5-flash"
    ai_model_openai: str = "gpt-4o-mini"


class AppConfig(BaseModel):
    storage: StorageConfig = Field(default_factory=StorageConfig)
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
