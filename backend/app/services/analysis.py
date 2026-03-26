"""
AI-powered book extraction from transcript text using Claude API.
"""

import json
from typing import Any

import anthropic
from rapidfuzz import fuzz

from app.config import settings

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

BOOK_EXTRACTION_TOOL = {
    "name": "extract_books",
    "description": "Extract all book mentions from the provided content.",
    "input_schema": {
        "type": "object",
        "properties": {
            "books": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "title": {"type": "string", "description": "Book title"},
                        "author": {
                            "type": ["string", "null"],
                            "description": "Author name or null if unknown",
                        },
                        "sentiment": {
                            "type": "string",
                            "enum": ["RECOMMENDED", "NOT_RECOMMENDED", "MENTIONED"],
                            "description": "Creator's sentiment toward the book",
                        },
                        "evidence": {
                            "type": "string",
                            "description": "Verbatim quote or paraphrase as evidence",
                        },
                    },
                    "required": ["title", "sentiment", "evidence"],
                },
            }
        },
        "required": ["books"],
    },
}


def _deduplicate_books(books: list[dict[str, Any]], threshold: int = 90) -> list[dict[str, Any]]:
    """
    Collapse books with similar titles using rapidfuzz.
    Keeps the first occurrence when a duplicate is detected.
    """
    deduplicated: list[dict[str, Any]] = []

    for book in books:
        title = book["title"]
        is_duplicate = False

        for kept in deduplicated:
            similarity = fuzz.token_sort_ratio(title.lower(), kept["title"].lower())
            if similarity >= threshold:
                is_duplicate = True
                break

        if not is_duplicate:
            deduplicated.append(book)

    return deduplicated


def extract_books(transcript: str, source_type: str) -> list[dict[str, Any]]:
    """
    Send transcript to Claude API using tool use to extract structured
    book mentions. Returns a deduplicated list of book dicts.

    Each dict has keys: title, author, sentiment, evidence.
    """
    if not transcript or not transcript.strip():
        return []

    client = anthropic.Anthropic(api_key=settings.ANTHROPIC_API_KEY)

    response = client.messages.create(
        model="claude-sonnet-4-6",
        max_tokens=4096,
        tools=[BOOK_EXTRACTION_TOOL],
        tool_choice={"type": "tool", "name": "extract_books"},
        messages=[
            {
                "role": "user",
                "content": EXTRACTION_PROMPT.format(text=transcript),
            }
        ],
    )

    # Extract tool call result
    books: list[dict[str, Any]] = []
    for block in response.content:
        if block.type == "tool_use" and block.name == "extract_books":
            tool_input = block.input
            if isinstance(tool_input, dict):
                books = tool_input.get("books", [])
            elif isinstance(tool_input, str):
                parsed = json.loads(tool_input)
                books = parsed.get("books", [])
            break

    # Ensure required fields and normalize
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

    return _deduplicate_books(normalized)
