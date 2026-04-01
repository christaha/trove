"""
AI-powered book extraction from transcript text.

Uses Gemini Flash when GEMINI_API_KEY is set (free tier, good for local dev),
otherwise falls back to Claude via the Anthropic API.
"""

import json
import logging
from typing import Any

from rapidfuzz import fuzz

from app.config import settings

logger = logging.getLogger(__name__)

EXTRACTION_PROMPT = """\
You are analyzing content from a BookTok post.

Identify every book mentioned by title (include the author if determinable).
For each book, classify the creator's sentiment:
  - RECOMMENDED — creator suggests others read it
  - NOT_RECOMMENDED — creator advises against it or expresses disappointment
  - MENTIONED — referenced with no clear recommendation

For each book return: title, author (or null), sentiment, evidence (verbatim quote or paraphrase).

Content:
{text}
"""

# Shared JSON schema for the expected response structure
_BOOKS_JSON_SCHEMA = {
    "type": "object",
    "properties": {
        "books": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "title": {"type": "string"},
                    "author": {"type": "string", "nullable": True},
                    "sentiment": {
                        "type": "string",
                        "enum": ["RECOMMENDED", "NOT_RECOMMENDED", "MENTIONED"],
                    },
                    "evidence": {"type": "string"},
                },
                "required": ["title", "sentiment", "evidence"],
            },
        }
    },
    "required": ["books"],
}

# Anthropic tool definition (kept for Claude fallback)
_BOOK_EXTRACTION_TOOL = {
    "name": "extract_books",
    "description": "Extract all book mentions from the provided content.",
    "input_schema": _BOOKS_JSON_SCHEMA,
}


def _deduplicate_books(books: list[dict[str, Any]], threshold: int = 90) -> list[dict[str, Any]]:
    """Collapse books with similar titles using rapidfuzz."""
    deduplicated: list[dict[str, Any]] = []
    for book in books:
        title = book["title"]
        if not any(
            fuzz.token_sort_ratio(title.lower(), kept["title"].lower()) >= threshold
            for kept in deduplicated
        ):
            deduplicated.append(book)
    return deduplicated


def _normalize_books(books: list[Any]) -> list[dict[str, Any]]:
    normalized = []
    for book in books:
        if not isinstance(book, dict) or not book.get("title"):
            continue
        normalized.append(
            {
                "title": str(book["title"]).strip(),
                "author": book.get("author") or None,
                "sentiment": book.get("sentiment", "MENTIONED"),
                "evidence": book.get("evidence", ""),
            }
        )
    return normalized


def _extract_with_gemini(transcript: str) -> list[dict[str, Any]]:
    import google.genai as genai
    from google.genai import types

    logger.info("[_extract_with_gemini] Calling Gemini 2.0 Flash (transcript=%d chars)", len(transcript))
    client = genai.Client(api_key=settings.GEMINI_API_KEY)
    response = client.models.generate_content(
        model="gemini-2.0-flash",
        contents=EXTRACTION_PROMPT.format(text=transcript),
        config=types.GenerateContentConfig(
            response_mime_type="application/json",
            response_schema=_BOOKS_JSON_SCHEMA,
        ),
    )
    parsed = json.loads(response.text)
    books = parsed.get("books", [])
    logger.info("[_extract_with_gemini] Response received — %d raw book(s)", len(books))
    return books


def _extract_with_claude(transcript: str) -> list[dict[str, Any]]:
    import anthropic

    logger.info("[_extract_with_claude] Calling Claude claude-sonnet-4-6 (transcript=%d chars)", len(transcript))
    client = anthropic.Anthropic(api_key=settings.ANTHROPIC_API_KEY)
    response = client.messages.create(
        model="claude-sonnet-4-6",
        max_tokens=4096,
        tools=[_BOOK_EXTRACTION_TOOL],
        tool_choice={"type": "tool", "name": "extract_books"},
        messages=[{"role": "user", "content": EXTRACTION_PROMPT.format(text=transcript)}],
    )
    for block in response.content:
        if block.type == "tool_use" and block.name == "extract_books":
            tool_input = block.input
            if isinstance(tool_input, str):
                tool_input = json.loads(tool_input)
            books = tool_input.get("books", [])
            logger.info("[_extract_with_claude] Response received — %d raw book(s)", len(books))
            return books
    logger.warning("[_extract_with_claude] No extract_books tool use block found in response")
    return []


def extract_books(transcript: str, source_type: str) -> list[dict[str, Any]]:
    """
    Extract structured book mentions from a transcript.

    Uses Gemini Flash when GEMINI_API_KEY is configured, otherwise Claude.
    Returns a deduplicated list of dicts with keys: title, author, sentiment, evidence.
    """
    if not transcript or not transcript.strip():
        logger.info("[extract_books] Empty transcript — skipping extraction")
        return []

    provider = "gemini" if settings.GEMINI_API_KEY else "claude"
    logger.info("[extract_books] Using provider=%s, source_type=%s, transcript=%d chars",
                provider, source_type, len(transcript))

    if settings.GEMINI_API_KEY:
        raw_books = _extract_with_gemini(transcript)
    else:
        raw_books = _extract_with_claude(transcript)

    normalized = _normalize_books(raw_books)
    logger.info("[extract_books] After normalization: %d book(s)", len(normalized))

    deduplicated = _deduplicate_books(normalized)
    logger.info("[extract_books] After deduplication: %d book(s) (threshold=90%%)", len(deduplicated))

    return deduplicated
