"""Shared LLM client with automatic Gemini → Groq fallback.

Tries Gemini first (fast, generous free tier). If Gemini isn't configured,
fails to import, or hits a quota/rate-limit error, falls back to Groq
automatically. Callers get back plain text content and don't need to know
which provider actually served the request.
"""

import os
from typing import Optional

DEFAULT_GEMINI_MODEL = "gemini-2.5-flash"
DEFAULT_GROQ_MODEL = "llama-3.3-70b-versatile"

_QUOTA_KEYWORDS = ("quota", "rate limit", "rate_limit", "resource_exhausted", "429")


def _is_quota_or_rate_limit_error(exc: Exception) -> bool:
    message = str(exc).lower()
    return any(keyword in message for keyword in _QUOTA_KEYWORDS)


class LLMClient:
    """
    Generates text via Gemini, automatically falling back to Groq once
    Gemini hits its rate/quota limit (or isn't configured at all).
    """

    def __init__(
        self,
        gemini_model: str = DEFAULT_GEMINI_MODEL,
        groq_model: str = DEFAULT_GROQ_MODEL,
    ):
        self.gemini_model_name = gemini_model
        self.groq_model_name = groq_model
        self.last_provider: Optional[str] = None

        self._gemini_client = self._init_gemini()
        self._groq_client = self._init_groq()

        if self._gemini_client is None and self._groq_client is None:
            raise ValueError(
                "No LLM provider configured. Set GEMINI_API_KEY (free at "
                "https://aistudio.google.com/apikey) and/or GROQ_API_KEY "
                "(free at https://console.groq.com/keys)."
            )

    def _init_gemini(self):
        gemini_key = os.getenv("GEMINI_API_KEY")
        if not gemini_key:
            return None
        try:
            import google.generativeai as genai

            genai.configure(api_key=gemini_key)
            return genai.GenerativeModel(self.gemini_model_name)
        except ImportError:
            print(
                "  → GEMINI_API_KEY is set but google-generativeai isn't "
                "installed (pip install google-generativeai). Skipping Gemini."
            )
            return None
        except Exception as exc:
            print(f"  → Gemini setup failed ({exc}). Skipping Gemini.")
            return None

    def _init_groq(self):
        groq_key = os.getenv("GROQ_API_KEY")
        if not groq_key:
            return None
        from groq import Groq

        return Groq(api_key=groq_key)

    def _call_gemini(self, prompt: str, temperature: float, json_mode: bool) -> str:
        generation_config = {"temperature": temperature}
        if json_mode:
            generation_config["response_mime_type"] = "application/json"
        response = self._gemini_client.generate_content(
            prompt, generation_config=generation_config
        )
        content = response.text
        if not content:
            raise RuntimeError("Gemini returned an empty response.")
        return content

    def _call_groq(
        self,
        system_prompt: str,
        user_prompt: str,
        temperature: float,
        max_tokens: Optional[int],
    ) -> str:
        kwargs = {
            "model": self.groq_model_name,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "temperature": temperature,
        }
        if max_tokens is not None:
            kwargs["max_tokens"] = max_tokens

        response = self._groq_client.chat.completions.create(**kwargs)
        content = response.choices[0].message.content
        if not content:
            raise RuntimeError("Groq returned an empty response.")
        return content

    def generate(
        self,
        system_prompt: str,
        user_prompt: str,
        *,
        temperature: float = 0.7,
        max_tokens: Optional[int] = None,
        json_mode: bool = True,
    ) -> str:
        """Generate text, trying Gemini first and falling back to Groq.

        Args:
            system_prompt: instructions/context for the model
            user_prompt: the actual request
            temperature: sampling temperature (used by both providers)
            max_tokens: only applied to Groq (Gemini manages its own limits)
            json_mode: request strict JSON output where the provider supports it

        Returns:
            Raw text content from whichever provider succeeded.
        """
        last_error: Optional[Exception] = None

        if self._gemini_client is not None:
            try:
                combined_prompt = f"{system_prompt}\n\n{user_prompt}"
                content = self._call_gemini(combined_prompt, temperature, json_mode)
                self.last_provider = "gemini"
                return content
            except Exception as exc:
                last_error = exc
                if _is_quota_or_rate_limit_error(exc):
                    print(
                        f"  → Gemini quota/rate limit reached ({exc}); "
                        "falling back to Groq..."
                    )
                else:
                    print(f"  → Gemini call failed ({exc}); falling back to Groq...")

        if self._groq_client is not None:
            try:
                content = self._call_groq(
                    system_prompt, user_prompt, temperature, max_tokens
                )
                self.last_provider = "groq"
                return content
            except Exception as exc:
                last_error = exc

        raise RuntimeError(
            f"All configured LLM providers failed. Last error: {last_error}"
        )
