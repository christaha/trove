"""Tests for app.services.analysis — book extraction behavior."""

from unittest.mock import MagicMock, patch

import pytest

from app.services.analysis import _deduplicate_books, extract_books


FIXTURE_TRANSCRIPT = """\
So I just finished The Midnight Library by Matt Haig and I absolutely loved it.
If you're looking for something uplifting, definitely read it.
I also tried to read The House in the Cerulean Sea but I couldn't get into it at all,
not recommended for people who like fast-paced books.
Oh and I mentioned Project Hail Mary briefly — it's by Andy Weir but I haven't read it yet.
"""

ANTHROPIC_PATCH = "app.services.analysis.anthropic.Anthropic"


def _make_mock_response(books: list[dict]) -> MagicMock:
    """Build a mock Anthropic API response with the given books in the tool call."""
    tool_use_block = MagicMock()
    tool_use_block.type = "tool_use"
    tool_use_block.name = "extract_books"
    tool_use_block.input = {"books": books}

    response = MagicMock()
    response.content = [tool_use_block]
    return response


class TestExtractBooks:
    def test_extracts_books_from_transcript(self):
        """Returns a list of books with correct fields from a transcript."""
        mock_books = [
            {
                "title": "The Midnight Library",
                "author": "Matt Haig",
                "sentiment": "RECOMMENDED",
                "evidence": "I absolutely loved it",
            },
            {
                "title": "The House in the Cerulean Sea",
                "author": None,
                "sentiment": "NOT_RECOMMENDED",
                "evidence": "couldn't get into it at all",
            },
            {
                "title": "Project Hail Mary",
                "author": "Andy Weir",
                "sentiment": "MENTIONED",
                "evidence": "I haven't read it yet",
            },
        ]

        with patch(ANTHROPIC_PATCH) as MockAnthropicClass:
            mock_client = MagicMock()
            mock_client.messages.create.return_value = _make_mock_response(mock_books)
            MockAnthropicClass.return_value = mock_client

            result = extract_books(FIXTURE_TRANSCRIPT, "TRANSCRIPT")

        assert len(result) == 3
        titles = {b["title"] for b in result}
        assert "The Midnight Library" in titles
        assert "Project Hail Mary" in titles

    def test_empty_transcript_returns_empty_list(self):
        """Returns [] when transcript is empty, without making API calls."""
        result = extract_books("", "TRANSCRIPT")
        assert result == []

    def test_whitespace_only_transcript_returns_empty_list(self):
        """Returns [] when transcript is only whitespace, without making API calls."""
        result = extract_books("   \n\t  ", "TRANSCRIPT")
        assert result == []

    def test_sentiment_values_preserved(self):
        """Sentiment values from Claude are preserved as-is."""
        mock_books = [
            {"title": "Good Book", "sentiment": "RECOMMENDED", "evidence": "loved it"},
            {"title": "Bad Book", "sentiment": "NOT_RECOMMENDED", "evidence": "hated it"},
            {"title": "OK Book", "sentiment": "MENTIONED", "evidence": "just mentioned"},
        ]

        with patch(ANTHROPIC_PATCH) as MockAnthropicClass:
            mock_client = MagicMock()
            mock_client.messages.create.return_value = _make_mock_response(mock_books)
            MockAnthropicClass.return_value = mock_client

            result = extract_books("Some content with books", "TRANSCRIPT")

        sentiments = {b["sentiment"] for b in result}
        assert "RECOMMENDED" in sentiments
        assert "NOT_RECOMMENDED" in sentiments
        assert "MENTIONED" in sentiments

    def test_books_missing_title_are_filtered(self):
        """Books without a title are filtered out."""
        mock_books = [
            {"title": "Valid Book", "sentiment": "RECOMMENDED", "evidence": "great"},
            {"title": "", "sentiment": "MENTIONED", "evidence": "no title"},
            {"sentiment": "MENTIONED", "evidence": "no title key at all"},
        ]

        with patch(ANTHROPIC_PATCH) as MockAnthropicClass:
            mock_client = MagicMock()
            mock_client.messages.create.return_value = _make_mock_response(mock_books)
            MockAnthropicClass.return_value = mock_client

            result = extract_books("Content with books", "TRANSCRIPT")

        # Only "Valid Book" should remain
        assert len(result) == 1
        assert result[0]["title"] == "Valid Book"

    def test_deduplication_collapses_similar_titles(self):
        """Titles that are very similar are collapsed to one entry."""
        mock_books = [
            {"title": "The Midnight Library", "sentiment": "RECOMMENDED", "evidence": "loved it"},
            {"title": "midnight library", "sentiment": "MENTIONED", "evidence": "mentioned again"},
            {"title": "Unique Book Title", "sentiment": "MENTIONED", "evidence": "different"},
        ]

        with patch(ANTHROPIC_PATCH) as MockAnthropicClass:
            mock_client = MagicMock()
            mock_client.messages.create.return_value = _make_mock_response(mock_books)
            MockAnthropicClass.return_value = mock_client

            result = extract_books("Content", "TRANSCRIPT")

        # "The Midnight Library" and "midnight library" should be collapsed
        titles = [b["title"] for b in result]
        assert len(result) == 2  # one de-duplicated + "Unique Book Title"
        assert "Unique Book Title" in titles

    def test_no_books_found_returns_empty_list(self):
        """Returns [] when Claude finds no books."""
        with patch(ANTHROPIC_PATCH) as MockAnthropicClass:
            mock_client = MagicMock()
            mock_client.messages.create.return_value = _make_mock_response([])
            MockAnthropicClass.return_value = mock_client

            result = extract_books("This is unrelated content", "TRANSCRIPT")

        assert result == []

    def test_author_can_be_none(self):
        """Books with no author have author=None."""
        mock_books = [
            {"title": "Anonymous Book", "author": None, "sentiment": "RECOMMENDED", "evidence": "great"},
        ]

        with patch(ANTHROPIC_PATCH) as MockAnthropicClass:
            mock_client = MagicMock()
            mock_client.messages.create.return_value = _make_mock_response(mock_books)
            MockAnthropicClass.return_value = mock_client

            result = extract_books("Content", "TRANSCRIPT")

        assert len(result) == 1
        assert result[0]["author"] is None


class TestDeduplicateBooks:
    def test_exact_duplicates_collapsed(self):
        """Exact duplicate titles are collapsed to one."""
        books = [
            {"title": "Same Book", "sentiment": "RECOMMENDED", "evidence": "e1"},
            {"title": "Same Book", "sentiment": "MENTIONED", "evidence": "e2"},
        ]
        result = _deduplicate_books(books)
        assert len(result) == 1
        assert result[0]["title"] == "Same Book"

    def test_case_insensitive_duplicates_collapsed(self):
        """Titles differing only in case are collapsed."""
        books = [
            {"title": "The Great Gatsby", "sentiment": "RECOMMENDED", "evidence": "e1"},
            {"title": "the great gatsby", "sentiment": "MENTIONED", "evidence": "e2"},
        ]
        result = _deduplicate_books(books)
        assert len(result) == 1

    def test_distinct_titles_preserved(self):
        """Clearly different titles are all preserved."""
        books = [
            {"title": "Book Alpha", "sentiment": "RECOMMENDED", "evidence": "e1"},
            {"title": "Book Beta", "sentiment": "MENTIONED", "evidence": "e2"},
            {"title": "Book Gamma", "sentiment": "NOT_RECOMMENDED", "evidence": "e3"},
        ]
        result = _deduplicate_books(books)
        assert len(result) == 3

    def test_empty_list_returns_empty(self):
        """Empty input returns empty output."""
        assert _deduplicate_books([]) == []

    def test_first_occurrence_is_kept(self):
        """When collapsing duplicates, the first occurrence is kept."""
        books = [
            {"title": "The midnight library", "sentiment": "RECOMMENDED", "evidence": "first"},
            {"title": "Midnight Library", "sentiment": "NOT_RECOMMENDED", "evidence": "second"},
        ]
        result = _deduplicate_books(books)
        assert len(result) == 1
        assert result[0]["evidence"] == "first"
