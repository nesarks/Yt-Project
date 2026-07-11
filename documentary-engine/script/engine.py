import re
from typing import List

from core.llm_client import DEFAULT_GEMINI_MODEL, DEFAULT_GROQ_MODEL, LLMClient
from core.types import ScriptOutput, ScriptParagraph
from core.utils import parse_llm_json

WORDS_PER_SECOND = 135 / 60  # ~130-140 wpm narration pace
MIN_WORDS = 1400
GROQ_MAX_TOKENS = 4096  # only applied when the Groq fallback is used

SCRIPT_SYSTEM_PROMPT = """You are a documentary narration scriptwriter for philosophical YouTube videos.

Return ONLY valid JSON with this exact schema:
{
  "title": string,
  "paragraphs": [
    {
      "text": string,
      "stage": "hook" | "setup" | "development" | "reframe" | "close",
      "pause_after": boolean
    }
  ]
}

Field types:
- title: compelling documentary title (string)
- paragraphs: array of narration paragraphs
- text: full paragraph of spoken narration (string)
- stage: narrative stage — one of hook, setup, development, reframe, close
- pause_after: true if a natural pause should follow this paragraph (boolean)

Structure requirements:
- hook: ~30 seconds of narration (opening question or provocation)
- setup: context and framing
- development: 2-4 beats exploring the ideas
- reframe: perspective shift
- close: soft, reflective ending

TONE AND LANGUAGE — write as if explaining this to a curious 11-year-old:
- Use simple, everyday words. If you must use a bigger idea or term, immediately
  explain it in plain language using a relatable example (something a kid would
  know: friends, school, games, animals, food, everyday objects).
- Short, clear sentences. Avoid academic, technical, or abstract wording.
- Warm, friendly, conversational voice — like a favorite teacher telling a story,
  not a lecture.
- Keep the ideas honest and not dumbed-down in substance, just explained simply.

Target 1,400-2,000 words total. Mark natural pause points with pause_after: true.
Tag every paragraph with its narrative stage. No markdown, no code fences.

IMPORTANT: Your response must total at least 1,400 words across all paragraphs combined. \
Do not stop early. If you are unsure you have written enough, continue adding \
development beats until the word count requirement is met."""

SCRIPT_RETRY_PROMPT = """CRITICAL: Return ONLY a single valid JSON object. No markdown fences.
No explanation. No prose before or after the JSON.
Schema: {"title": str, "paragraphs": [{"text": str, "stage": str, "pause_after": bool}]}"""


class ScriptEngine:
    """
    Takes knowledge about a topic.
    Generates a narration script.
    Returns structured script with timing estimates.

    Uses Gemini first, automatically falling back to Groq once Gemini
    hits its rate/quota limit (or isn't configured at all).
    """

    def __init__(
        self,
        gemini_model: str = DEFAULT_GEMINI_MODEL,
        groq_model: str = DEFAULT_GROQ_MODEL,
    ):
        self.llm_client = LLMClient(gemini_model=gemini_model, groq_model=groq_model)

    def _word_count(self, text: str) -> int:
        return len(re.findall(r"\b\w+\b", text))

    def _estimate_duration(self, text: str) -> float:
        return self._word_count(text) / WORDS_PER_SECOND

    def _build_paragraphs(self, raw_paragraphs: List[dict]) -> List[ScriptParagraph]:
        paragraphs = []
        for item in raw_paragraphs:
            text = item.get("text", "").strip()
            if not text:
                continue
            stage = item.get("stage", "development")
            pause_after = bool(item.get("pause_after", False))
            duration = self._estimate_duration(text)
            paragraphs.append(
                ScriptParagraph(
                    text=text,
                    stage=stage,
                    pause_after=pause_after,
                    estimated_duration_seconds=round(duration, 2),
                )
            )
        return paragraphs

    def _call_llm(self, user_prompt: str, strict: bool = False) -> str:
        prompt = user_prompt
        if strict:
            prompt += f"\n\n{SCRIPT_RETRY_PROMPT}"

        try:
            return self.llm_client.generate(
                SCRIPT_SYSTEM_PROMPT,
                prompt,
                temperature=0.8,
                max_tokens=GROQ_MAX_TOKENS,
            )
        except Exception as exc:
            raise RuntimeError(f"Script LLM call failed: {exc}") from exc

    def run(self, knowledge: dict) -> dict:
        """
        Args:
            knowledge: dict matching ResearchOutput schema

        Returns:
            dict matching ScriptOutput schema
        """
        print("  → Calling LLM for script generation (Gemini, falling back to Groq)...")

        topic = knowledge.get("topic", "Unknown topic")
        summary = knowledge.get("summary", "")
        key_concepts = knowledge.get("key_concepts", [])
        sources = knowledge.get("sources", [])

        user_prompt = (
            f"Write a full narration script for a philosophical documentary on: {topic}\n\n"
            f"Research summary:\n{summary}\n\n"
            f"Key concepts: {', '.join(key_concepts)}\n"
            f"Sources: {', '.join(sources)}\n\n"
            "Target 1,400-2,000 words. Structure: Hook (~30s) → Setup → "
            "2-4 development beats → Reframe → Soft close.\n\n"
            "Remember: explain this simply, like you're talking to a curious "
            "11-year-old. Simple words, short sentences, relatable everyday "
            "examples for any bigger idea.\n\n"
            f"IMPORTANT: At least {MIN_WORDS} words total across all paragraphs. "
            "Add development beats until the word count requirement is met."
        )

        content = self._call_llm(user_prompt)
        try:
            data = parse_llm_json(content)
        except ValueError:
            print("  → JSON parse failed, retrying with stricter prompt...")
            content = self._call_llm(user_prompt, strict=True)
            try:
                data = parse_llm_json(content)
            except ValueError as exc:
                raise RuntimeError(
                    f"ScriptEngine failed to parse valid JSON after retry: {exc}"
                ) from exc

        title = data.get("title", topic)
        paragraphs = self._build_paragraphs(data.get("paragraphs", []))
        if not paragraphs:
            raise RuntimeError("ScriptEngine received no valid paragraphs from the LLM.")

        full_text = "\n\n".join(p.text for p in paragraphs)
        total_word_count = self._word_count(full_text)

        # Retry once if the script is too short.
        if total_word_count < MIN_WORDS:
            print(f"  → Script only {total_word_count} words, retrying for length...")
            retry_prompt = (
                user_prompt
                + f"\n\nYour previous attempt was only {total_word_count} words. "
                f"You must write at least {MIN_WORDS} words this time. "
                "Add more development beats and elaborate more within each paragraph. "
                "Keep the simple, 11-year-old-friendly tone throughout — do not "
                "become more academic just because you're adding more content."
            )
            content = self._call_llm(retry_prompt)
            try:
                data = parse_llm_json(content)
            except ValueError as exc:
                raise RuntimeError(
                    f"ScriptEngine length-retry failed to parse JSON: {exc}"
                ) from exc

            paragraphs = self._build_paragraphs(data.get("paragraphs", []))
            if not paragraphs:
                raise RuntimeError("ScriptEngine length-retry returned no paragraphs.")
            full_text = "\n\n".join(p.text for p in paragraphs)
            total_word_count = self._word_count(full_text)

            if total_word_count < MIN_WORDS:
                print(
                    f"  ⚠ Script is {total_word_count} words, "
                    f"below {MIN_WORDS} target after retry."
                )

        print(f"  → Script generated via {self.llm_client.last_provider}")

        estimated_duration_seconds = round(
            sum(p.estimated_duration_seconds for p in paragraphs), 2
        )

        try:
            validated = ScriptOutput(
                title=title,
                paragraphs=paragraphs,
                total_word_count=total_word_count,
                estimated_duration_seconds=estimated_duration_seconds,
                full_text=full_text,
            )
        except Exception as exc:
            raise RuntimeError(f"Script output failed schema validation: {exc}") from exc

        return validated.model_dump()
