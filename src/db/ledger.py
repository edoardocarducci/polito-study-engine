import sqlite3
import hashlib
from pathlib import Path
from datetime import datetime
from typing import Optional, List, Dict, Any

class StateLedger:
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
            
            # Tabella Corsi
            cursor.execute("""
            CREATE TABLE IF NOT EXISTS courses (
                course_code TEXT PRIMARY KEY,
                course_name TEXT NOT NULL,
                semester INTEGER NOT NULL,
                academic_year TEXT,
                professors TEXT,
                url TEXT,
                last_scanned TIMESTAMP
            )
            """)

            # Tabella Materiale Didattico (Slide, Esercitazioni, Dispense)
            cursor.execute("""
            CREATE TABLE IF NOT EXISTS materials (
                id TEXT PRIMARY KEY,
                course_code TEXT NOT NULL,
                node_id TEXT,
                title TEXT NOT NULL,
                category TEXT,
                original_url TEXT,
                local_path TEXT,
                sha256 TEXT,
                size_bytes INTEGER,
                drive_id TEXT,
                sync_status TEXT DEFAULT 'pending',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (course_code) REFERENCES courses (course_code)
            )
            """)

            # Tabella Videolezioni & Registrazioni Virtual Classroom
            cursor.execute("""
            CREATE TABLE IF NOT EXISTS lectures (
                id TEXT PRIMARY KEY,
                course_code TEXT NOT NULL,
                lecture_number INTEGER,
                title TEXT NOT NULL,
                lecture_date TEXT,
                video_type TEXT, -- 'mp4', 'kaltura', 'bbb_multitrack'
                source_url TEXT,
                video_local_path TEXT,
                audio_local_path TEXT,
                video_drive_id TEXT,
                download_status TEXT DEFAULT 'pending', -- 'pending', 'downloaded', 'uploaded_to_drive'
                transcription_status TEXT DEFAULT 'pending', -- 'pending', 'transcribed', 'failed'
                transcript_text_path TEXT,
                compendium_integrated INTEGER DEFAULT 0,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (course_code) REFERENCES courses (course_code)
            )
            """)

            # Tabella Stato Compendi Studio
            cursor.execute("""
            CREATE TABLE IF NOT EXISTS compendiums (
                course_code TEXT PRIMARY KEY,
                last_compiled_at TIMESTAMP,
                version INTEGER DEFAULT 1,
                md_path TEXT,
                html_path TEXT,
                drive_id TEXT,
                FOREIGN KEY (course_code) REFERENCES courses (course_code)
            )
            """)
            conn.commit()

    @staticmethod
    def compute_sha256(file_path: str) -> str:
        sha = hashlib.sha256()
        with open(file_path, "rb") as f:
            while chunk := f.read(65536):
                sha.update(chunk)
        return sha.hexdigest()

    def upsert_course(self, code: str, name: str, semester: int, academic_year: str = "", professors: str = "", url: str = ""):
        with self._get_conn() as conn:
            conn.execute("""
            INSERT INTO courses (course_code, course_name, semester, academic_year, professors, url, last_scanned)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(course_code) DO UPDATE SET
                course_name=excluded.course_name,
                semester=excluded.semester,
                academic_year=excluded.academic_year,
                professors=excluded.professors,
                url=excluded.url,
                last_scanned=excluded.last_scanned
            """, (code, name, semester, academic_year, professors, url, datetime.now()))
            conn.commit()

    def get_courses(self, semester: Optional[int] = None) -> List[Dict[str, Any]]:
        with self._get_conn() as conn:
            cursor = conn.cursor()
            if semester:
                cursor.execute("SELECT * FROM courses WHERE semester = ?", (semester,))
            else:
                cursor.execute("SELECT * FROM courses")
            return [dict(row) for row in cursor.fetchall()]

    def is_material_already_synced(self, material_id: str, sha256: Optional[str] = None) -> bool:
        with self._get_conn() as conn:
            cursor = conn.cursor()
            if sha256:
                cursor.execute("SELECT id FROM materials WHERE (id = ? OR sha256 = ?) AND sync_status = 'uploaded_to_drive'", (material_id, sha256))
            else:
                cursor.execute("SELECT id FROM materials WHERE id = ? AND sync_status = 'uploaded_to_drive'", (material_id,))
            return cursor.fetchone() is not None

    def record_material(self, mat_id: str, course_code: str, title: str, original_url: str,
                        local_path: str, sha256: str, size_bytes: int, category: str = "slide",
                        sync_status: str = "downloaded", drive_id: str = ""):
        with self._get_conn() as conn:
            conn.execute("""
            INSERT INTO materials (id, course_code, title, category, original_url, local_path, sha256, size_bytes, sync_status, drive_id, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(id) DO UPDATE SET
                local_path=excluded.local_path,
                sha256=excluded.sha256,
                size_bytes=excluded.size_bytes,
                sync_status=excluded.sync_status,
                drive_id=CASE WHEN excluded.drive_id != '' THEN excluded.drive_id ELSE materials.drive_id END,
                updated_at=excluded.updated_at
            """, (mat_id, course_code, title, category, original_url, local_path, sha256, size_bytes, sync_status, drive_id, datetime.now()))
            conn.commit()

    def record_lecture(self, lecture_id: str, course_code: str, title: str, lecture_date: str,
                       video_type: str, source_url: str, lecture_number: Optional[int] = None):
        with self._get_conn() as conn:
            conn.execute("""
            INSERT INTO lectures (id, course_code, lecture_number, title, lecture_date, video_type, source_url)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(id) DO UPDATE SET
                title=excluded.title,
                lecture_date=excluded.lecture_date,
                video_type=excluded.video_type,
                source_url=excluded.source_url
            """, (lecture_id, course_code, lecture_number, title, lecture_date, video_type, source_url))
            conn.commit()

    def update_lecture_download(self, lecture_id: str, video_path: str, audio_path: str = "", status: str = "downloaded"):
        with self._get_conn() as conn:
            conn.execute("""
            UPDATE lectures SET video_local_path = ?, audio_local_path = ?, download_status = ?, updated_at = ?
            WHERE id = ?
            """, (video_path, audio_path, status, datetime.now(), lecture_id))
            conn.commit()

    def update_lecture_drive(self, lecture_id: str, drive_id: str, status: str = "uploaded_to_drive"):
        with self._get_conn() as conn:
            conn.execute("""
            UPDATE lectures SET video_drive_id = ?, download_status = ?, updated_at = ?
            WHERE id = ?
            """, (drive_id, status, datetime.now(), lecture_id))
            conn.commit()

    def update_lecture_transcription(self, lecture_id: str, transcript_path: str, status: str = "transcribed"):
        with self._get_conn() as conn:
            conn.execute("""
            UPDATE lectures SET transcript_text_path = ?, transcription_status = ?, updated_at = ?
            WHERE id = ?
            """, (transcript_path, status, datetime.now(), lecture_id))
            conn.commit()

    def get_pending_transcriptions(self, course_code: Optional[str] = None) -> List[Dict[str, Any]]:
        with self._get_conn() as conn:
            cursor = conn.cursor()
            if course_code:
                cursor.execute("SELECT * FROM lectures WHERE course_code = ? AND transcription_status != 'transcribed'", (course_code,))
            else:
                cursor.execute("SELECT * FROM lectures WHERE transcription_status != 'transcribed'")
            return [dict(row) for row in cursor.fetchall()]

    def get_unintegrated_lectures(self, course_code: str) -> List[Dict[str, Any]]:
        with self._get_conn() as conn:
            cursor = conn.cursor()
            cursor.execute("""
            SELECT * FROM lectures 
            WHERE course_code = ? AND transcription_status = 'transcribed' AND compendium_integrated = 0
            ORDER BY lecture_date ASC, lecture_number ASC
            """, (course_code,))
            return [dict(row) for row in cursor.fetchall()]

    def mark_lecture_integrated(self, lecture_id: str):
        with self._get_conn() as conn:
            conn.execute("UPDATE lectures SET compendium_integrated = 1, updated_at = ? WHERE id = ?", (datetime.now(), lecture_id))
            conn.commit()
