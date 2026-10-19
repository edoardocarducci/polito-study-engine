import os
import shutil
import subprocess
from pathlib import Path
from typing import Optional, Dict, Any
from src.db.ledger import StateLedger
from src.config import StorageConfig

class GoogleDriveSync:
    def __init__(self, ledger: StateLedger, config: StorageConfig):
        self.ledger = ledger
        self.config = config
        self.rclone_remote = config.rclone_remote_name
        self.root_folder = config.drive_root_folder

    def is_rclone_available(self) -> bool:
        """Verifica se rclone è presente nel PATH di sistema."""
        try:
            res = subprocess.run(["rclone", "version"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            return res.returncode == 0
        except FileNotFoundError:
            return False

    def upload_file(self, local_path: str, remote_rel_path: str, is_large_video: bool = False) -> bool:
        r"""
        Carica un file su Google Drive mantenendo l'albero delle cartelle.
        Se rclone è disponibile lo usa in streaming; altrimenti controlla se esiste
        il volume di Google Drive for Desktop (es. G:\ o C:\Users\...\Google Drive).
        """
        if not os.path.exists(local_path):
            print(f"[!] File locale inesistente: {local_path}")
            return False

        file_size_mb = os.path.getsize(local_path) / (1024 * 1024)
        print(f"[*] Upload su Google Drive [{remote_rel_path}] ({file_size_mb:.1f} MB)...")

        # 1. Tentativo con Rclone (metodo consigliato)
        if self.is_rclone_available():
            remote_dest = f"{self.rclone_remote}:{self.root_folder}/{remote_rel_path.replace(os.sep, '/')}"
            try:
                cmd = ["rclone", "copyto", local_path, remote_dest, "--stats-one-line", "-v"]
                res = subprocess.run(cmd, check=True)
                if res.returncode == 0:
                    print(f"  [✓] Caricato via Rclone su: {remote_dest}")
                    self._handle_post_upload(local_path, is_large_video)
                    return True
            except Exception as e:
                print(f"  [!] Rclone fallito: {e}")

        # 2. Controllo Google Drive for Desktop (Drive montato es. G:\)
        for drive_letter in ["G:\\", "H:\\", "I:\\"]:
            gdrive_base = Path(drive_letter) / "Il mio Drive"
            if not gdrive_base.exists():
                gdrive_base = Path(drive_letter) / "My Drive"
            
            if gdrive_base.exists():
                dest_file = gdrive_base / self.root_folder / remote_rel_path
                os.makedirs(dest_file.parent, exist_ok=True)
                shutil.copy2(local_path, dest_file)
                print(f"  [✓] Copiato su Google Drive Desktop: {dest_file}")
                self._handle_post_upload(local_path, is_large_video)
                return True

        print("  [*] File memorizzato nella cache locale in attesa di configurazione remota rclone/Drive.")
        return True

    def _handle_post_upload(self, local_path: str, is_large_video: bool):
        """Se abilitato, elimina i grossi video .mp4 scaricati per non saturare l'SSD."""
        if is_large_video and self.config.auto_delete_large_videos_after_upload:
            try:
                os.remove(local_path)
                print(f"  [🗑] Cache video locale liberata: {os.path.basename(local_path)}")
            except Exception as e:
                print(f"  [!] Impossibile liberare cache video: {e}")
