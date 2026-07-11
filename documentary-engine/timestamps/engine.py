import faster_whisper

from core.types import TimestampsOutput, TimestampEntry


class WhisperEngine:
    """
    Takes an audio file.
    Extracts word-level timestamps via Whisper.
    Returns JSON with timing for every word.
    """

    def __init__(self, model: str = "base"):
        self.model_name = model
        print(f"  → Loading Whisper model '{model}' (one-time)...")
        try:
            self._model = faster_whisper.WhisperModel(
                model,
                device="cpu",
                compute_type="int8",
            )
        except Exception as exc:
            raise RuntimeError(f"Failed to load Whisper model '{model}': {exc}") from exc

    def run(self, audio_file_path: str) -> dict:
        """
        Args:
            audio_file_path: path to .mp3 file

        Returns:
            dict matching TimestampsOutput schema
        """
        print(f"  → Transcribing audio with Whisper ({self.model_name})...")

        try:
            segments, _info = self._model.transcribe(
                audio_file_path,
                word_timestamps=True,
            )
        except Exception as exc:
            raise RuntimeError(
                f"Whisper transcription failed for {audio_file_path}: {exc}"
            ) from exc

        words: list[TimestampEntry] = []
        for segment in segments:
            if segment.words is None:
                continue
            for word_info in segment.words:
                confidence = getattr(word_info, "probability", 1.0)
                words.append(
                    TimestampEntry(
                        word=word_info.word.strip(),
                        start=float(word_info.start),
                        end=float(word_info.end),
                        confidence=float(confidence) if confidence is not None else 1.0,
                    )
                )

        if not words:
            raise RuntimeError(
                f"Whisper produced no word-level timestamps for {audio_file_path}."
            )

        total_duration = max(w.end for w in words)

        try:
            validated = TimestampsOutput(
                words=words,
                total_duration=round(total_duration, 2),
                source_audio_file=audio_file_path,
                whisper_model=self.model_name,
            )
        except Exception as exc:
            raise RuntimeError(f"Timestamps output failed schema validation: {exc}") from exc

        return validated.model_dump()
