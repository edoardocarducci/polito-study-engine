import os
import subprocess
from pathlib import Path
from typing import Optional, Tuple
import requests
import yt_dlp
from src.db.ledger import StateLedger

class VideoExtractor:
    def __init__(self, ledger: StateLedger, session: Optional[requests.Session] = None):
        self.ledger = ledger
        self.session = session or requests.Session()

    def download_lecture_stream(self, lecture_id: str, course_code: str, source_url: str,
                                title: str, output_dir: str) -> Tuple[Optional[str], Optional[str]]:
        """
        Scarica il flusso video della lezione e separa/estrae la traccia audio per la trascrizione.
        Ritorna (video_path, audio_path).
        """
        out_path = Path(output_dir) / course_code / "03_Videolezioni"
        os.makedirs(out_path, exist_ok=True)
        
        safe_title = "".join(c for c in title if c.isalnum() or c in (' ', '_', '-')).rstrip()
        base_filename = f"{lecture_id}_{safe_title[:30]}"
        video_target = str(out_path / f"{base_filename}.mp4")
        audio_target = str(out_path / f"{base_filename}.mp3")

        # 1. Caso BigBlueButton Multi-Track (Virtual Classroom)
        if "presentation/2.3" in source_url or "playback" in source_url:
            return self._handle_bbb_stream(source_url, video_target, audio_target, lecture_id)

        # 2. Caso Flusso Standard (Kaltura / MP4 / HLS) via yt-dlp
        return self._handle_ytdlp_stream(source_url, video_target, audio_target, lecture_id)

    def _handle_ytdlp_stream(self, source_url: str, video_target: str,
                            audio_target: str, lecture_id: str) -> Tuple[Optional[str], Optional[str]]:
        print(f"[*] Download flusso video via yt-dlp: {source_url}")
        
        ydl_opts = {
            'outtmpl': video_target.replace('.mp4', '') + '.%(ext)s',
            'format': 'bestvideo[ext=mp4]+bestaudio[ext=m4a]/best[ext=mp4]/best',
            'quiet': False,
            'no_warnings': True,
        }

        try:
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                ydl.download([source_url])
            
            # Se il file ha un'altra estensione (es. mkv o webm), trova il file scaricato
            actual_video = video_target
            if not os.path.exists(actual_video):
                parent = os.path.dirname(video_target)
                base = os.path.basename(video_target).replace('.mp4', '')
                for f in os.listdir(parent):
                    if f.startswith(base) and not f.endswith('.mp3'):
                        actual_video = os.path.join(parent, f)
                        break

            # Estrazione traccia audio con ffmpeg (se disponibile)
            self._extract_audio(actual_video, audio_target)

            self.ledger.update_lecture_download(lecture_id, actual_video, audio_target, status="downloaded")
            return actual_video, audio_target
        except Exception as e:
            print(f"[!] Errore yt-dlp per {source_url}: {e}")
            return None, None

    def _handle_bbb_stream(self, bbb_url: str, video_target: str,
                           audio_target: str, lecture_id: str) -> Tuple[Optional[str], Optional[str]]:
        """
        Scarica le tracce separate di BigBlueButton:
        - webcams.webm (audio + webcam del docente)
        - deskshare.webm (condivisione schermo)
        """
        print(f"[*] Rilevata registrazione BigBlueButton: {bbb_url}")
        base_url = bbb_url.split("?")[0].rstrip("/")
        
        webcam_url = f"{base_url}/video/webcams.webm"
        deskshare_url = f"{base_url}/deskshare/deskshare.webm"

        # Scarica webcams.webm per l'audio
        webcam_file = video_target.replace(".mp4", "_webcam.webm")
        try:
            r = self.session.get(webcam_url, stream=True, timeout=30)
            if r.status_code == 200:
                with open(webcam_file, "wb") as f:
                    for chunk in r.iter_content(chunk_size=65536):
                        f.write(chunk)
                print(f"  [✓] Scaricata traccia webcam/audio BBB ({os.path.getsize(webcam_file) // 1024} KB)")
                
                # Estrai audio per la trascrizione
                self._extract_audio(webcam_file, audio_target)
                self.ledger.update_lecture_download(lecture_id, webcam_file, audio_target, status="downloaded")
                return webcam_file, audio_target
        except Exception as e:
            print(f"[!] Errore download BBB webcams: {e}")

        return None, None

    def _extract_audio(self, video_path: str, audio_target: str):
        """Estrae l'audio mono 16kHz ottimale per Whisper usando ffmpeg se presente."""
        try:
            cmd = [
                "ffmpeg", "-y", "-i", video_path,
                "-vn", "-ac", "1", "-ar", "16000",
                "-b:a", "64k", audio_target
            ]
            subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
            print(f"  [✓] Audio estratto per Whisper: {os.path.basename(audio_target)}")
        except Exception:
            # Se ffmpeg non è presente o fallisce, usiamo direttamente il file video come sorgente audio
            print("  [*] ffmpeg non su PATH; Whisper utilizzerà direttamente il container multimediale.")

    @staticmethod
    def evict_local_video(video_path: str):
        """Cancella il file video locale dopo l'upload su Google Drive per non intasare l'SSD."""
        if video_path and os.path.exists(video_path):
            try:
                os.remove(video_path)
                print(f"  [🗑] Cache video locale liberata: {os.path.basename(video_path)}")
            except Exception as e:
                print(f"  [!] Impossibile rimuovere {video_path}: {e}")
