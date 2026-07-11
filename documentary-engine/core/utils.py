"""Shared utilities for the documentary engine pipeline."""

import json
import re
from pathlib import Path
from typing import Any, Dict


def load_json(path: Path) -> Dict[str, Any]:
    """Load a JSON file and return its contents as a dict."""
    with open(path, "r") as f:
        return json.load(f)


def save_json(data: Dict[str, Any], path: Path) -> None:
    """Save a dict to a JSON file with pretty formatting."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w") as f:
        json.dump(data, f, indent=2)


def strip_markdown_fences(text: str) -> str:
    """Remove markdown code fences from an LLM response."""
    text = text.strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*\n?", "", text)
        text = re.sub(r"\n?```\s*$", "", text)
    return text.strip()


MAX_LLM_RESPONSE_BYTES = 200_000  # ~200KB guard against a pathological/runaway response


def parse_llm_json(text: str) -> Dict[str, Any]:
    """Parse JSON from an LLM response, stripping markdown fences first."""
    if len(text.encode("utf-8", errors="ignore")) > MAX_LLM_RESPONSE_BYTES:
        raise ValueError(
            f"LLM response exceeds the {MAX_LLM_RESPONSE_BYTES} byte safety limit "
            f"({len(text)} chars) — refusing to parse a runaway response."
        )
    cleaned = strip_markdown_fences(text)
    try:
        return json.loads(cleaned, strict=False)
    except json.JSONDecodeError as exc:
        raise ValueError(f"Failed to parse JSON from LLM response: {exc}") from exc


def normalize_word(word: str) -> str:
    """Normalize a word for fuzzy alignment (lowercase, no punctuation)."""
    return re.sub(r"[^\w]", "", word.lower())
