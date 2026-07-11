import asyncio
from pathlib import Path
from typing import Optional

from mutagen.mp3 import MP3

from core.types import VoiceOutput

DEFAULT_VOICE = "en-US-AndrewNeural"
# edge-tts rate offset, e.g. "-10%" = 10% slower, "+0%" = normal speed.
DEFAULT_RATE = "-10%"


class TTSEngine:
    """
    Takes a script.
    Generates narration audio via TTS.
    Saves .mp3 to disk.
    Returns metadata.
    """

    def __init__(
        self,
        provider: str = "edge-tts",
        voice: str = DEFAULT_VOICE,
        rate: str = DEFAULT_RATE,
    ):
        self.provider = provider
        self.voice = voice
        self.rate = rate

    def _measure_audio(self, path: str) -> tuple[float, int]:
        try:
            audio = MP3(path)
            duration = float(audio.info.length)
            sample_rate = getattr(audio.info, "sample_rate", None) or 24000
            return duration, int(sample_rate)
        except Exception as exc:
            raise RuntimeError(
                f"Failed to read audio duration from {path}: {exc}"
            ) from exc

    async def _generate_edge_tts(self, text: str, output_path: str) -> None:
        import edge_tts

        communicate = edge_tts.Communicate(text, self.voice, rate=self.rate)
        await communicate.save(output_path)

    def _run_edge_tts(self, text: str, output_path: str) -> None:
        try:
            asyncio.run(self._generate_edge_tts(text, output_path))
        except Exception as exc:
            raise RuntimeError(f"edge-tts audio generation failed: {exc}") from exc

    def run(self, script: dict, output_path: str) -> dict:
        """
        Args:
            script: dict matching ScriptOutput schema
            output_path: where to save the .mp3 file

        Returns:
            dict matching VoiceOutput schema
        """
        print(f"  → Generating narration audio via {self.provider}...")

        if self.provider != "edge-tts":
            raise ValueError(
                f"Unsupported TTS provider '{self.provider}'. Only 'edge-tts' is implemented."
            )

        full_text = script.get("full_text", "")
        if not full_text.strip():
            raise ValueError("Script dict is missing 'full_text' for TTS input.")

        word_count = script.get("total_word_count", 0)
        if not word_count:
            word_count = len(full_text.split())

        output = Path(output_path)
        output.parent.mkdir(parents=True, exist_ok=True)

        self._run_edge_tts(full_text, output_path)

        if not output.exists():
            raise RuntimeError(f"TTS completed but audio file not found at {output_path}")

        duration_seconds, sample_rate = self._measure_audio(output_path)

        try:
            validated = VoiceOutput(
                audio_file_path=output_path,
                duration_seconds=round(duration_seconds, 2),
                word_count=word_count,
                sample_rate=sample_rate,
                provider=self.provider,
            )
        except Exception as exc:
            raise RuntimeError(f"Voice output failed schema validation: {exc}") from exc

        return validated.model_dump()
