from core.llm_client import DEFAULT_GEMINI_MODEL, DEFAULT_GROQ_MODEL, LLMClient
from core.types import ResearchOutput
from core.utils import parse_llm_json

RESEARCH_SYSTEM_PROMPT = """You are a research assistant for philosophical YouTube documentaries.
Return ONLY valid JSON matching this schema:
{
  "topic": "string — the research topic",
  "sources": ["3-5 URLs or reference titles"],
  "key_concepts": ["5-8 main philosophical ideas"],
  "summary": "2-3 paragraphs of rich raw material for scriptwriting"
}
No markdown, no code fences, no prose outside the JSON object."""

RESEARCH_RETRY_PROMPT = """CRITICAL: Return ONLY a single valid JSON object. No markdown fences.
No explanation. No prose before or after the JSON.
Schema: {"topic": str, "sources": [str], "key_concepts": [str], "summary": str}"""


class ResearchEngine:
    """
    Takes a topic.
    Researches it (via LLM or web search).
    Returns structured knowledge.

    Uses Gemini first, automatically falling back to Groq once Gemini
    hits its rate/quota limit (or isn't configured at all).
    """

    def __init__(
        self,
        gemini_model: str = DEFAULT_GEMINI_MODEL,
        groq_model: str = DEFAULT_GROQ_MODEL,
    ):
        self.llm_client = LLMClient(gemini_model=gemini_model, groq_model=groq_model)

    def _call_llm(self, topic: str, strict: bool = False) -> str:
        user_content = (
            f'Research this topic for a philosophical YouTube documentary: "{topic}"\n\n'
            "Provide 3-5 credible sources, 5-8 key concepts, and a 2-3 paragraph summary "
            "with usable scriptwriting raw material."
        )
        if strict:
            user_content += f"\n\n{RESEARCH_RETRY_PROMPT}"

        try:
            return self.llm_client.generate(
                RESEARCH_SYSTEM_PROMPT, user_content, temperature=0.7
            )
        except Exception as exc:
            raise RuntimeError(f"Research LLM call failed: {exc}") from exc

    def run(self, topic: str) -> dict:
        """
        Args:
            topic: The documentary topic (e.g. "Taoism by Alan Watts")

        Returns:
            dict matching ResearchOutput schema
        """
        print("  → Calling LLM for research (Gemini, falling back to Groq)...")

        content = self._call_llm(topic)
        try:
            data = parse_llm_json(content)
        except ValueError:
            print("  → JSON parse failed, retrying with stricter prompt...")
            content = self._call_llm(topic, strict=True)
            try:
                data = parse_llm_json(content)
            except ValueError as exc:
                raise RuntimeError(
                    f"ResearchEngine failed to parse valid JSON after retry: {exc}"
                ) from exc

        print(f"  → Research generated via {self.llm_client.last_provider}")
        data["topic"] = data.get("topic", topic)

        try:
            validated = ResearchOutput.model_validate(data)
        except Exception as exc:
            raise RuntimeError(f"Research output failed schema validation: {exc}") from exc

        return validated.model_dump()
