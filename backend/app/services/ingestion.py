"""
TikTok post metadata fetching and post-type detection.
"""

from typing import Any, Optional

import httpx
import yt_dlp


def detect_post_type(url: str) -> tuple[str, Optional[dict]]:
    """
    Use yt-dlp to fetch post metadata and determine whether the post is a
    VIDEO or PHOTO (slideshow) post.

    Returns:
        (post_type, info_dict)  where post_type is "VIDEO" or "PHOTO"
    """
    ydl_opts = {
        "quiet": True,
        "no_warnings": True,
        "skip_download": True,
    }

    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        info = ydl.extract_info(url, download=False)

    if info is None:
        return "VIDEO", None

    # Photo post: type is "playlist" OR all formats are image types
    image_extensions = {"jpg", "jpeg", "png", "webp"}
    formats = info.get("formats") or []

    is_photo = info.get("_type") == "playlist" or (
        len(formats) > 0
        and all(f.get("ext", "").lower() in image_extensions for f in formats)
    )

    return ("PHOTO" if is_photo else "VIDEO", info)


def fetch_oembed(url: str) -> dict[str, Any]:
    """
    Fetch display metadata from TikTok's oEmbed endpoint.
    Returns a dict with title, author_name, thumbnail_url, etc.
    Falls back to empty dict on failure.
    """
    oembed_url = f"https://www.tiktok.com/oembed?url={url}"
    try:
        response = httpx.get(oembed_url, timeout=10.0, follow_redirects=True)
        if response.status_code == 200:
            return response.json()
    except Exception:
        pass
    return {}
