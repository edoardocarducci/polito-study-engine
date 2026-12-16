import hashlib
import json
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, Optional


class StateLedger:
    """Archivio SQLite locale per tracciare materiali elaborati e build dei compendi."""

    def __init__(self, db_path: Optional[str] = None):
        if not db_path:
            root_dir = Path(__file__).resolve().parent.parent.parent
            db_path = str(root_dir / "state.db")
        self.db_path = db_path
        self._init_db()

    def _get_conn(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self):
        with self._get_conn() as conn:
            cursor = conn.cursor()
            cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS drive_builds (
                    course_slug TEXT PRIMARY KEY,
                    course_name TEXT NOT NULL,
                    root_path TEXT NOT NULL,
                    files_fingerprint TEXT NOT NULL,
                    file_count INTEGER NOT NULL,
                    md_path TEXT,
                    html_path TEXT,
                    built_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
                """
            )
            cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS material_cache (
                    file_key TEXT PRIMARY KEY,
                    course_slug TEXT NOT NULL,
                    rel_path TEXT NOT NULL,
                    mtime REAL NOT NULL,
                    size_bytes INTEGER NOT NULL,
                    sha256 TEXT NOT NULL,
                    extracted_json TEXT NOT NULL,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
                """
            )
            conn.commit()

    @staticmethod
    def compute_sha256(file_path: str) -> str:
        sha = hashlib.sha256()
        with open(file_path, "rb") as f:
            while chunk := f.read(65536):
                sha.update(chunk)
        return sha.hexdigest()

    def get_build_state(self, course_slug: str) -> Optional[Dict[str, Any]]:
        with self._get_conn() as conn:
            row = conn.execute(
                "SELECT * FROM drive_builds WHERE course_slug = ?",
                (course_slug,),
            ).fetchone()
            return dict(row) if row else None

    def record_build(
        self,
        course_slug: str,
        course_name: str,
        root_path: str,
        files_fingerprint: str,
        file_count: int,
        md_path: str,
        html_path: str,
    ):
        with self._get_conn() as conn:
            conn.execute(
                """
                INSERT INTO drive_builds (
                    course_slug, course_name, root_path, files_fingerprint,
                    file_count, md_path, html_path, built_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(course_slug) DO UPDATE SET
                    course_name=excluded.course_name,
                    root_path=excluded.root_path,
                    files_fingerprint=excluded.files_fingerprint,
                    file_count=excluded.file_count,
                    md_path=excluded.md_path,
                    html_path=excluded.html_path,
                    built_at=excluded.built_at
                """,
                (
                    course_slug,
                    course_name,
                    root_path,
                    files_fingerprint,
                    file_count,
                    md_path,
                    html_path,
                    datetime.now().isoformat(timespec="seconds"),
                ),
            )
            conn.commit()

    def get_cached_extraction(self, file_key: str, mtime: float, size_bytes: int) -> Optional[Dict[str, Any]]:
        with self._get_conn() as conn:
            row = conn.execute(
                "SELECT mtime, size_bytes, extracted_json FROM material_cache WHERE file_key = ?",
                (file_key,),
            ).fetchone()
            if not row:
                return None
            if abs(float(row["mtime"]) - float(mtime)) < 1e-6 and int(row["size_bytes"]) == int(size_bytes):
                try:
                    return json.loads(row["extracted_json"])
                except json.JSONDecodeError:
                    return None
            return None

    def save_cached_extraction(
        self,
        file_key: str,
        course_slug: str,
        rel_path: str,
        mtime: float,
        size_bytes: int,
        sha256: str,
        extracted_dict: Dict[str, Any],
    ):
        with self._get_conn() as conn:
            conn.execute(
                """
                INSERT INTO material_cache (
                    file_key, course_slug, rel_path, mtime, size_bytes, sha256, extracted_json, updated_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(file_key) DO UPDATE SET
                    mtime=excluded.mtime,
                    size_bytes=excluded.size_bytes,
                    sha256=excluded.sha256,
                    extracted_json=excluded.extracted_json,
                    updated_at=excluded.updated_at
                """,
                (
                    file_key,
                    course_slug,
                    rel_path,
                    mtime,
                    size_bytes,
                    sha256,
                    json.dumps(extracted_dict, ensure_ascii=False),
                    datetime.now().isoformat(timespec="seconds"),
                ),
            )
            conn.commit()
