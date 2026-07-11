import re
from collections import Counter
from typing import List, Optional, Tuple

from core.types import SceneEntry, SceneMapOutput
from core.utils import normalize_word

STAGE_ACTIONS = {
    "hook": "stickman sits still, listening",
    "setup": "stickman idle, occasional gesture",
    "development": "stickman gestures, walks occasionally",
    "reframe": "stickman stands, camera/background shifts",
    "close": "stickman sits calmly, looks up",
}

DEFAULT_BACKGROUND = "gradient"
MAX_SANE_SCENE_COUNT = 300  # soft threshold — flags likely runaway script generation


class ScenePlannerEngine:
    """
    Takes script + timestamps.
    Maps narrative beats to visual actions.
    Returns scene timing map for animator.
    """

    def _tokenize(self, text: str) -> List[str]:
        # Strip apostrophes first so contractions stay as one token:
        # "it's" → "its", "don't" → "dont" — matching how normalize_word()
        # handles Whisper's output (e.g. Whisper emits "it's" → "its").
        cleaned = re.sub(r"[''`]", "", text)
        return re.findall(r"\b\w+\b", cleaned)

    def _align_paragraph(
        self,
        paragraph_words: List[str],
        timestamp_words: List[dict],
        cursor: int,
    ) -> Tuple[Optional[float], Optional[float], int, bool]:
        """Align paragraph words to timestamps sequentially.

        Returns (start_time, end_time, new_cursor, aligned).
        new_cursor is always returned so the caller can advance past consumed
        timestamps even when alignment fails.
        """
        if not paragraph_words:
            return None, None, cursor, False

        start_time: Optional[float] = None
        end_time: Optional[float] = None
        idx = cursor
        aligned_count = 0
        last_norm_tw = ""

        for pw in paragraph_words:
            norm_pw = normalize_word(pw)
            if not norm_pw:
                continue

            found = False
            while idx < len(timestamp_words):
                tw = timestamp_words[idx]
                norm_tw = normalize_word(tw["word"])
                last_norm_tw = norm_tw
                idx += 1
                if norm_tw == norm_pw:
                    if start_time is None:
                        start_time = tw["start"]
                    end_time = tw["end"]
                    aligned_count += 1
                    found = True
                    break

            if not found:
                print(
                    f"  [align debug] expected '{norm_pw}', "
                    f"last seen '{last_norm_tw}' at ts idx {idx - 1}"
                )
                return start_time, end_time, idx, False

        total_expected = len([w for w in paragraph_words if normalize_word(w)])
        if aligned_count == total_expected:
            return start_time, end_time, idx, True
        return start_time, end_time, idx, False

    def _proportional_times(
        self,
        word_offset: int,
        paragraph_word_count: int,
        total_words: int,
        total_duration: float,
    ) -> Tuple[float, float]:
        if total_words <= 0:
            return 0.0, total_duration
        start = (word_offset / total_words) * total_duration
        end = ((word_offset + paragraph_word_count) / total_words) * total_duration
        return round(start, 2), round(end, 2)

    def run(self, script: dict, timestamps: dict) -> dict:
        """
        Args:
            script: dict matching ScriptOutput schema
            timestamps: dict matching TimestampsOutput schema

        Returns:
            dict matching SceneMapOutput schema
        """
        print("  → Mapping script paragraphs to scene timings...")

        paragraphs = script.get("paragraphs", [])
        if not paragraphs:
            raise ValueError("Script dict contains no paragraphs for scene planning.")

        timestamp_words = timestamps.get("words", [])
        total_duration = timestamps.get("total_duration", 0.0)
        title = script.get("title", "Untitled")

        all_script_words: List[str] = []
        for p in paragraphs:
            all_script_words.extend(self._tokenize(p.get("text", "")))
        total_words = len(all_script_words)

        stage_counters: Counter = Counter()
        scenes: List[SceneEntry] = []
        cursor = 0
        word_offset = 0
        last_end_time: float = 0.0  # tracks the real end of the previous scene

        for paragraph in paragraphs:
            text = paragraph.get("text", "")
            stage = paragraph.get("stage", "development")
            pause_after = paragraph.get("pause_after", False)
            para_words = self._tokenize(text)
            para_word_count = len(para_words)

            start_time, end_time, new_cursor, aligned = self._align_paragraph(
                para_words, timestamp_words, cursor
            )

            # Always advance cursor past consumed timestamps, even on fallback.
            # Without this, every subsequent paragraph restarts from the same
            # stale position causing cascading failures and overlapping times.
            cursor = new_cursor

            if not aligned or start_time is None or end_time is None:
                prop_start, prop_end = self._proportional_times(
                    word_offset, para_word_count, total_words, total_duration
                )
                # Clamp: if proportional start is before the last real end
                # (happens when aligned paragraphs ran longer than predicted),
                # shift this scene to start right after the previous one ends
                # while preserving the estimated duration.
                prop_duration = prop_end - prop_start
                start_time = max(prop_start, last_end_time)
                end_time = round(start_time + prop_duration, 2)
                start_time = round(start_time, 2)
                print(
                    f"  → Alignment fallback for stage '{stage}' "
                    f"(paragraph {stage_counters[stage] + 1})"
                )

            last_end_time = end_time
            word_offset += para_word_count
            stage_counters[stage] += 1
            beat_name = f"{stage}_{stage_counters[stage]}"

            notes = ""
            if pause_after:
                notes = "pause beat — allow breathing room"

            action = STAGE_ACTIONS.get(stage, STAGE_ACTIONS["development"])
            duration = round(end_time - start_time, 2)

            scenes.append(
                SceneEntry(
                    beat_name=beat_name,
                    start_time=start_time,
                    end_time=end_time,
                    duration=duration,
                    action=action,
                    background_style=DEFAULT_BACKGROUND,
                    notes=notes,
                )
            )

        # Hard validation: scenes must be sequential and non-zero duration.
        for i in range(1, len(scenes)):
            prev = scenes[i - 1]
            cur = scenes[i]
            if cur.start_time < prev.end_time or cur.end_time <= cur.start_time:
                raise ValueError(
                    f"Scene timing violation: '{cur.beat_name}' "
                    f"[{cur.start_time}–{cur.end_time}] overlaps or is invalid "
                    f"relative to '{prev.beat_name}' [end={prev.end_time}]"
                )
        print(f"  ✓ Scene timings validated: {len(scenes)} scenes, all sequential")

        if len(scenes) > MAX_SANE_SCENE_COUNT:
            print(
                f"  ⚠ Scene count ({len(scenes)}) exceeds the sane threshold of "
                f"{MAX_SANE_SCENE_COUNT} — this may indicate runaway script "
                "generation. Proceeding, but consider reviewing the script output."
            )

        try:
            validated = SceneMapOutput(
                title=title,
                total_scenes=len(scenes),
                scenes=scenes,
                total_duration=total_duration,
            )
        except Exception as exc:
            raise RuntimeError(f"Scene map output failed schema validation: {exc}") from exc

        return validated.model_dump()
