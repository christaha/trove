"""
TikTok post metadata fetching and post-type detection.
"""

import logging
from typing import Any, Optional

import httpx
import yt_dlp

logger = logging.getLogger(__name__)


def detect_post_type(url: str) -> tuple[str, Optional[dict]]:
    """
    Use yt-dlp to fetch post metadata and determine whether the post is a
    VIDEO or PHOTO (slideshow) post.

    Returns:
        (post_type, info_dict)  where post_type is "VIDEO" or "PHOTO"
    """
    logger.info("[detect_post_type] Extracting info from url=%s", url)
    ydl_opts = {
        "quiet": True,
        "no_warnings": True,
        "skip_download": True,
    }

    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        info = ydl.extract_info(url, download=False)

    if info is None:
        logger.warning("[detect_post_type] yt-dlp returned no info for url=%s — defaulting to VIDEO", url)
        return "VIDEO", None

    # Photo post: type is "playlist" OR all formats are image types
    image_extensions = {"jpg", "jpeg", "png", "webp"}
    formats = info.get("formats") or []
    logger.debug("[detect_post_type] _type=%r, format_count=%d", info.get("_type"), len(formats))

    is_photo = info.get("_type") == "playlist" or (
        len(formats) > 0
        and all(f.get("ext", "").lower() in image_extensions for f in formats)
    )

    post_type = "PHOTO" if is_photo else "VIDEO"
    logger.info("[detect_post_type] Resolved post_type=%s for url=%s", post_type, url)
    return post_type, info


def fetch_oembed(url: str) -> dict[str, Any]:
    """
    Fetch display metadata from TikTok's oEmbed endpoint.
    Returns a dict with title, author_name, thumbnail_url, etc.
    Falls back to empty dict on failure.
    """
    oembed_url = f"https://www.tiktok.com/oembed?url={url}"
    logger.info("[fetch_oembed] Requesting oEmbed metadata, url=%s", url)
    try:
        response = httpx.get(oembed_url, timeout=10.0, follow_redirects=True)
        if response.status_code == 200:
            data = response.json()
            logger.info("[fetch_oembed] Received oEmbed — title=%r, author=%r",
                        data.get("title"), data.get("author_name"))
            return data
        logger.warning("[fetch_oembed] Unexpected status %d from oEmbed endpoint", response.status_code)
    except Exception as exc:
        logger.warning("[fetch_oembed] Request failed: %s — returning empty metadata", exc)
    return {}
