"""Tests for app.services.ingestion — post type detection behavior."""

from unittest.mock import MagicMock, patch

import pytest

from app.services.ingestion import detect_post_type, fetch_oembed


class TestDetectPostType:
    def test_video_post_with_video_formats(self):
        """Returns VIDEO when yt-dlp reports non-image formats."""
        mock_info = {
            "_type": "video",
            "formats": [
                {"ext": "mp4"},
                {"ext": "webm"},
            ],
        }

        with patch("yt_dlp.YoutubeDL") as MockYDL:
            mock_ydl = MagicMock()
            mock_ydl.extract_info.return_value = mock_info
            MockYDL.return_value.__enter__ = MagicMock(return_value=mock_ydl)
            MockYDL.return_value.__exit__ = MagicMock(return_value=False)

            post_type, info = detect_post_type("https://www.tiktok.com/@user/video/123")

        assert post_type == "VIDEO"
        assert info == mock_info

    def test_photo_post_detected_by_type_playlist(self):
        """Returns PHOTO when yt-dlp info _type is 'playlist'."""
        mock_info = {
            "_type": "playlist",
            "formats": [],
        }

        with patch("yt_dlp.YoutubeDL") as MockYDL:
            mock_ydl = MagicMock()
            mock_ydl.extract_info.return_value = mock_info
            MockYDL.return_value.__enter__ = MagicMock(return_value=mock_ydl)
            MockYDL.return_value.__exit__ = MagicMock(return_value=False)

            post_type, info = detect_post_type("https://www.tiktok.com/@user/photo/456")

        assert post_type == "PHOTO"

    def test_photo_post_detected_by_image_formats(self):
        """Returns PHOTO when all formats are image extensions."""
        mock_info = {
            "_type": "video",
            "formats": [
                {"ext": "jpg"},
                {"ext": "jpeg"},
                {"ext": "png"},
            ],
        }

        with patch("yt_dlp.YoutubeDL") as MockYDL:
            mock_ydl = MagicMock()
            mock_ydl.extract_info.return_value = mock_info
            MockYDL.return_value.__enter__ = MagicMock(return_value=mock_ydl)
            MockYDL.return_value.__exit__ = MagicMock(return_value=False)

            post_type, _ = detect_post_type("https://www.tiktok.com/@user/photo/789")

        assert post_type == "PHOTO"

    def test_mixed_formats_returns_video(self):
        """Returns VIDEO when formats include both image and video types."""
        mock_info = {
            "_type": "video",
            "formats": [
                {"ext": "mp4"},
                {"ext": "jpg"},
            ],
        }

        with patch("yt_dlp.YoutubeDL") as MockYDL:
            mock_ydl = MagicMock()
            mock_ydl.extract_info.return_value = mock_info
            MockYDL.return_value.__enter__ = MagicMock(return_value=mock_ydl)
            MockYDL.return_value.__exit__ = MagicMock(return_value=False)

            post_type, _ = detect_post_type("https://www.tiktok.com/@user/video/mixed")

        assert post_type == "VIDEO"

    def test_none_info_returns_video(self):
        """Returns VIDEO when yt-dlp returns None."""
        with patch("yt_dlp.YoutubeDL") as MockYDL:
            mock_ydl = MagicMock()
            mock_ydl.extract_info.return_value = None
            MockYDL.return_value.__enter__ = MagicMock(return_value=mock_ydl)
            MockYDL.return_value.__exit__ = MagicMock(return_value=False)

            post_type, info = detect_post_type("https://www.tiktok.com/@user/video/null")

        assert post_type == "VIDEO"
        assert info is None

    def test_webp_counts_as_image(self):
        """Returns PHOTO when all formats are webp."""
        mock_info = {
            "_type": "video",
            "formats": [{"ext": "webp"}, {"ext": "webp"}],
        }

        with patch("yt_dlp.YoutubeDL") as MockYDL:
            mock_ydl = MagicMock()
            mock_ydl.extract_info.return_value = mock_info
            MockYDL.return_value.__enter__ = MagicMock(return_value=mock_ydl)
            MockYDL.return_value.__exit__ = MagicMock(return_value=False)

            post_type, _ = detect_post_type("https://www.tiktok.com/@user/photo/webp")

        assert post_type == "PHOTO"


class TestFetchOembed:
    def test_returns_oembed_data_on_success(self):
        """fetch_oembed returns parsed JSON when the request succeeds."""
        expected = {
            "title": "My BookTok Video",
            "author_name": "booktok_creator",
            "thumbnail_url": "https://example.com/thumb.jpg",
        }

        with patch("httpx.get") as mock_get:
            mock_response = MagicMock()
            mock_response.status_code = 200
            mock_response.json.return_value = expected
            mock_get.return_value = mock_response

            result = fetch_oembed("https://www.tiktok.com/@user/video/123")

        assert result["title"] == "My BookTok Video"
        assert result["author_name"] == "booktok_creator"
        assert result["thumbnail_url"] == "https://example.com/thumb.jpg"

    def test_returns_empty_dict_on_http_error(self):
        """fetch_oembed returns {} when the HTTP request fails."""
        with patch("httpx.get") as mock_get:
            mock_response = MagicMock()
            mock_response.status_code = 404
            mock_get.return_value = mock_response

            result = fetch_oembed("https://www.tiktok.com/@user/video/notfound")

        assert result == {}

    def test_returns_empty_dict_on_exception(self):
        """fetch_oembed returns {} when httpx raises an exception."""
        with patch("httpx.get", side_effect=Exception("Network error")):
            result = fetch_oembed("https://www.tiktok.com/@user/video/error")

        assert result == {}
