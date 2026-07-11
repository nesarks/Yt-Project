from pathlib import Path
from typing import List, Optional

from core.types import CaptionOutput, CaptionSegment

MIN_PHRASE_WORDS = 2
MAX_PHRASE_WORDS = 8
MAX_PHRASE_DURATION_SECONDS = 3.0
SENTENCE_END_CHARS = (".", "!", "?")

ASS_PLAY_RES_X = 1920
ASS_PLAY_RES_Y = 1080
# "Rounded" style font — libass falls back gracefully to a default sans-serif
# via fontconfig substitution if this exact font isn't installed.
ASS_FONT_NAME = "Arial Rounded MT Bold"
ASS_FONT_SIZE = 80
ASS_FADE_MS = 200

# Style block fields (see _build_ass_header for the full [V4+ Styles] format).
ASS_BOLD = 1
ASS_ITALIC = 0
ASS_BORDER_STYLE = 1  # outline + shadow
ASS_OUTLINE_WIDTH = 4
ASS_SHADOW_DEPTH = 3
# Numpad-style alignment: 8 = top-center. Captions sit at the top of the
# frame, centered horizontally, reading naturally left-to-right, using
# libass's standard automatic word-wrap (no fixed narrow box).
ASS_ALIGNMENT = 8
# Small, generous margins only — not a tight box. Automatic wrap uses the
# full width between these margins.
ASS_MARGIN_L = 40
ASS_MARGIN_R = 40
ASS_MARGIN_V = 60  # distance from the TOP of the frame for a top-alignment style


class CaptionGeneratorEngine:
    """
    Takes Whisper word-level timestamps.
    Groups words into readable, phrase-based captions.
    Generates a styled .ass subtitle file for ffmpeg to burn in.
    """

    def _group_words_into_phrases(self, words: List[dict]) -> List[CaptionSegment]:
        """Group sequential words into 2-8 word phrases, capped at ~3 seconds.

        Also prefers to break on sentence-ending punctuation once the
        minimum phrase length is met, for more natural-feeling captions.
        """
        phrases: List[CaptionSegment] = []
        current_words: List[str] = []
        phrase_start: Optional[float] = None
        last_end: float = 0.0

        for word_info in words:
            word_text = str(word_info.get("word", "")).strip()
            if not word_text:
                continue

            start = float(word_info.get("start", 0.0))
            end = float(word_info.get("end", 0.0))

            if phrase_start is None:
                phrase_start = start

            current_words.append(word_text)
            last_end = end

            duration = last_end - phrase_start
            ends_sentence = word_text.endswith(SENTENCE_END_CHARS)
            should_break = (
                len(current_words) >= MAX_PHRASE_WORDS
                or duration >= MAX_PHRASE_DURATION_SECONDS
                or (ends_sentence and len(current_words) >= MIN_PHRASE_WORDS)
            )

            if should_break:
                phrases.append(
                    CaptionSegment(
                        start=phrase_start,
                        end=last_end,
                        text=" ".join(current_words),
                    )
                )
                current_words = []
                phrase_start = None

        if current_words and phrase_start is not None:
            phrases.append(
                CaptionSegment(start=phrase_start, end=last_end, text=" ".join(current_words))
            )

        return phrases

    def _format_ass_time(self, seconds: float) -> str:
        """Format seconds as ASS time: H:MM:SS.CC (centiseconds)."""
        total_centiseconds = max(round(seconds * 100), 0)
        hours, remainder = divmod(total_centiseconds, 360000)
        minutes, remainder = divmod(remainder, 6000)
        secs, centiseconds = divmod(remainder, 100)
        return f"{hours}:{minutes:02d}:{secs:02d}.{centiseconds:02d}"

    def _sanitize_ass_text(self, text: str) -> str:
        """Escape characters that would break ASS override-tag parsing."""
        return text.replace("{", "(").replace("}", ")")

    def _build_ass_header(self, title: str) -> str:
        return (
            "[Script Info]\n"
            f"Title: {title}\n"
            "ScriptType: v4.00+\n"
            "WrapStyle: 0\n"
            "ScaledBorderAndShadow: yes\n"
            "YCbCr Matrix: TV.601\n"
            f"PlayResX: {ASS_PLAY_RES_X}\n"
            f"PlayResY: {ASS_PLAY_RES_Y}\n"
            "\n"
            "[V4+ Styles]\n"
            "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, "
            "OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, "
            "ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, "
            "Alignment, MarginL, MarginR, MarginV, Encoding\n"
            f"Style: Caption,{ASS_FONT_NAME},{ASS_FONT_SIZE},"
            "&H00FFFFFF,&H000000FF,&H00000000,&H64000000,"
            f"{ASS_BOLD},{ASS_ITALIC},0,0,100,100,0,0,"
            f"{ASS_BORDER_STYLE},{ASS_OUTLINE_WIDTH},{ASS_SHADOW_DEPTH},"
            f"{ASS_ALIGNMENT},{ASS_MARGIN_L},{ASS_MARGIN_R},{ASS_MARGIN_V},1\n"
            "\n"
            "[Events]\n"
            "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n"
        )

    def _build_ass_dialogue_line(self, segment: CaptionSegment) -> str:
        start = self._format_ass_time(segment.start)
        end = self._format_ass_time(segment.end)
        text = self._sanitize_ass_text(segment.text)
        # Positioning comes entirely from the style's Alignment/Margin
        # fields (top-center, generous side margins) — no per-line
        # override needed, so automatic word-wrap and rendered position
        # always agree (this previously caused overflow when combined
        # with an explicit \pos()).
        return (
            f"Dialogue: 0,{start},{end},Caption,,0,0,0,,"
            f"{{\\fad({ASS_FADE_MS},{ASS_FADE_MS})}}{text}\n"
        )

    def run(self, timestamps: dict, output_dir: str) -> dict:
        """
        Args:
            timestamps: dict matching TimestampsOutput schema
            output_dir: project output directory
                        (subtitle file saved to <output_dir>/subtitles/)

        Returns:
            dict matching CaptionOutput schema
        """
        print("  → Generating phrase-based captions...")

        words = timestamps.get("words", [])
        if not words:
            raise ValueError("Timestamps contain no words for caption generation.")

        segments = self._group_words_into_phrases(words)
        if not segments:
            raise RuntimeError("Caption generator produced no caption segments.")

        subtitles_dir = Path(output_dir) / "subtitles"
        subtitles_dir.mkdir(parents=True, exist_ok=True)
        subtitle_path = subtitles_dir / "subtitles.ass"

        content = self._build_ass_header("Documentary Captions")
        for segment in segments:
            content += self._build_ass_dialogue_line(segment)

        try:
            with open(subtitle_path, "w", encoding="utf-8") as f:
                f.write(content)
        except OSError as exc:
            raise RuntimeError(
                f"Failed to write subtitle file to {subtitle_path}: {exc}"
            ) from exc

        print(f"  → Saved {len(segments)} caption segments to {subtitle_path}")

        try:
            validated = CaptionOutput(
                subtitle_path=str(subtitle_path),
                total_segments=len(segments),
                captions=segments,
            )
        except Exception as exc:
            raise RuntimeError(f"Caption output failed schema validation: {exc}") from exc

        return validated.model_dump()
