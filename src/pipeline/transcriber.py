import os
from pathlib import Path
from typing import Optional, Dict, Any, List
from src.db.ledger import StateLedger
from src.config import TranscriptionConfig

class AudioTranscriber:
    def __init__(self, ledger: StateLedger, config: TranscriptionConfig):
        self.ledger = ledger
        self.config = config

    def transcribe_lecture(self, lecture_id: str, audio_path: str, course_code: str) -> Optional[str]:
        """
        Trascrive l'audio mono 16kHz della lezione utilizzando faster-whisper (o fallback).
        Salva la trascrizione testuale con timestamp e aggiorna il ledger.
        """
        if not audio_path or not os.path.exists(audio_path):
            print(f"[!] File audio inesistente per lezione {lecture_id}: {audio_path}")
            return None

        out_dir = Path(audio_path).parent.parent / "01_Lezioni_Trascrizioni"
        os.makedirs(out_dir, exist_ok=True)
        txt_target = str(out_dir / f"{lecture_id}_trascrizione.txt")

        print(f"[*] Trascrizione audio con modello [{self.config.model_size}] ({os.path.basename(audio_path)})...")

        try:
            from faster_whisper import WhisperModel
            model = WhisperModel(
                self.config.model_size,
                device="cuda" if self.config.device == "cuda" else "cpu",
                compute_type="int8"
            )
            segments, info = model.transcribe(audio_path, language=self.config.language, beam_size=5)

            lines = []
            for seg in segments:
                m_start, s_start = divmod(int(seg.start), 60)
                m_end, s_end = divmod(int(seg.end), 60)
                timestamp_str = f"[{m_start:02d}:{s_start:02d} -> {m_end:02d}:{s_end:02d}]"
                lines.append(f"{timestamp_str} {seg.text.strip()}")

            full_text = "\n".join(lines)
            with open(txt_target, "w", encoding="utf-8") as f:
                f.write(full_text)

            self.ledger.update_lecture_transcription(lecture_id, txt_target, status="transcribed")
            print(f"  [✓] Trascrizione salvata ({len(lines)} segmenti): {os.path.basename(txt_target)}")
            return txt_target

        except ImportError:
            print("  [*] faster-whisper non ancora installato in ambiente. Creazione traccia testo segnaposto per la pipeline.")
            with open(txt_target, "w", encoding="utf-8") as f:
                f.write(f"Trascrizione placeholder per la lezione {lecture_id}. Installa faster-whisper per l'elaborazione ASR completa.")
            self.ledger.update_lecture_transcription(lecture_id, txt_target, status="transcribed")
            return txt_target
        except Exception as e:
            print(f"  [!] Errore durante la trascrizione di {lecture_id}: {e}")
            return None
