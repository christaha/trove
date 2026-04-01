"""
Celery tasks for the Trove processing pipeline.

Chain: fetch_metadata → extract_content → analyze_content
"""

import logging
import uuid

from celery import chain
from sqlalchemy import create_engine
from sqlmodel import Session, select

from app.config import settings
from app.models.book_mention import BookMention
from app.models.video import Video
from app.workers.celery_app import celery_app

logger = logging.getLogger(__name__)

# Synchronous engine for Celery workers (Celery is sync)
_sync_url = settings.DATABASE_URL.replace("+asyncpg", "")
sync_engine = create_engine(_sync_url, echo=False)


def _get_video(session: Session, video_id: str) -> Video:
    result = session.exec(select(Video).where(Video.id == uuid.UUID(video_id)))
    video = result.first()
    if not video:
        raise ValueError(f"Video {video_id} not found")
    return video


def _fail_video(video_id: str, error: str) -> None:
    logger.error("Marking video %s as FAILED: %s", video_id, error)
    with Session(sync_engine) as session:
        try:
            video = _get_video(session, video_id)
            video.job_status = "FAILED"
            video.job_error = error[:2000]
            session.add(video)
            session.commit()
        except Exception:
            logger.exception("Could not persist FAILED status for video %s", video_id)


@celery_app.task(name="fetch_metadata", bind=True, max_retries=3, default_retry_delay=10)
def fetch_metadata(self, video_id: str) -> str:
    """Fetch TikTok metadata and detect post type, then chain to extract_content."""
    logger.info("[fetch_metadata] Starting — video_id=%s (attempt %d/%d)",
                video_id, self.request.retries + 1, self.max_retries + 1)
    try:
        from app.services.ingestion import detect_post_type, fetch_oembed

        with Session(sync_engine) as session:
            video = _get_video(session, video_id)
            logger.info("[fetch_metadata] Fetched video record, url=%s", video.tiktok_url)

            logger.info("[fetch_metadata] Detecting post type…")
            post_type, ydl_info = detect_post_type(video.tiktok_url)
            logger.info("[fetch_metadata] Post type detected: %s", post_type)

            logger.info("[fetch_metadata] Fetching oEmbed metadata…")
            oembed = fetch_oembed(video.tiktok_url)

            video.post_type = post_type
            video.title = oembed.get("title") or (ydl_info or {}).get("title")
            video.author_name = oembed.get("author_name") or (ydl_info or {}).get("uploader")
            video.thumbnail_url = oembed.get("thumbnail_url")
            video.job_status = "TRANSCRIBING"

            session.add(video)
            session.commit()

        logger.info("[fetch_metadata] Saved metadata — title=%r, author=%r, post_type=%s",
                    video.title, video.author_name, post_type)

        # Chain to next task
        logger.info("[fetch_metadata] Chaining extract_content → analyze_content for video_id=%s", video_id)
        chain(extract_content.si(video_id), analyze_content.si(video_id)).delay()
        return video_id

    except Exception as exc:
        logger.warning("[fetch_metadata] Failed (attempt %d): %s — will retry",
                       self.request.retries + 1, exc)
        _fail_video(video_id, str(exc))
        raise self.retry(exc=exc)


@celery_app.task(name="extract_content", bind=True, max_retries=3, default_retry_delay=10)
def extract_content(self, video_id: str) -> str:
    """Download and extract text content from the TikTok post."""
    logger.info("[extract_content] Starting — video_id=%s (attempt %d/%d)",
                video_id, self.request.retries + 1, self.max_retries + 1)
    try:
        with Session(sync_engine) as session:
            video = _get_video(session, video_id)
            tiktok_url = video.tiktok_url
            post_type = video.post_type

        logger.info("[extract_content] post_type=%s, routing to %s extractor",
                    post_type, "OCR" if post_type == "PHOTO" else "audio transcription")

        if post_type == "PHOTO":
            from app.services.ocr import extract_text_from_images

            transcript = extract_text_from_images(tiktok_url)
        else:
            # Default to VIDEO path
            from app.services.transcription import transcribe_audio

            transcript = transcribe_audio(tiktok_url)

        logger.info("[extract_content] Extraction complete — transcript length=%d chars", len(transcript))

        with Session(sync_engine) as session:
            video = _get_video(session, video_id)
            video.transcript = transcript
            session.add(video)
            session.commit()

        logger.info("[extract_content] Transcript saved for video_id=%s", video_id)
        return video_id

    except Exception as exc:
        logger.warning("[extract_content] Failed (attempt %d): %s — will retry",
                       self.request.retries + 1, exc)
        _fail_video(video_id, str(exc))
        raise self.retry(exc=exc)


@celery_app.task(name="analyze_content", bind=True, max_retries=3, default_retry_delay=10)
def analyze_content(self, video_id: str) -> str:
    """Analyze transcript with Claude API and write BookMention rows."""
    logger.info("[analyze_content] Starting — video_id=%s (attempt %d/%d)",
                video_id, self.request.retries + 1, self.max_retries + 1)
    try:
        from app.services.analysis import extract_books

        with Session(sync_engine) as session:
            video = _get_video(session, video_id)
            transcript = video.transcript or ""
            post_type = video.post_type or "VIDEO"
            video.job_status = "ANALYZING"
            session.add(video)
            session.commit()

        logger.info("[analyze_content] Transcript length=%d chars, post_type=%s", len(transcript), post_type)

        source_type = "OCR_IMAGE" if post_type == "PHOTO" else "TRANSCRIPT"
        logger.info("[analyze_content] Extracting books (source_type=%s)…", source_type)
        book_data_list = extract_books(transcript, source_type)
        logger.info("[analyze_content] %d book(s) extracted", len(book_data_list))

        with Session(sync_engine) as session:
            video = _get_video(session, video_id)

            for book_data in book_data_list:
                logger.debug("[analyze_content] Saving book mention: title=%r, author=%r, sentiment=%s",
                             book_data["title"], book_data.get("author"), book_data["sentiment"])
                mention = BookMention(
                    video_id=video.id,
                    title=book_data["title"],
                    author=book_data.get("author"),
                    sentiment=book_data["sentiment"],
                    evidence=book_data.get("evidence"),
                    source_type=source_type,
                )
                session.add(mention)

            video.job_status = "COMPLETE"
            session.add(video)
            session.commit()

        logger.info("[analyze_content] Done — video_id=%s, status=COMPLETE, books_saved=%d",
                    video_id, len(book_data_list))
        return video_id

    except Exception as exc:
        logger.warning("[analyze_content] Failed (attempt %d): %s — will retry",
                       self.request.retries + 1, exc)
        _fail_video(video_id, str(exc))
        raise self.retry(exc=exc)
