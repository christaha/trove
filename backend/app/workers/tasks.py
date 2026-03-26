"""
Celery tasks for the Trove processing pipeline.

Chain: fetch_metadata → extract_content → analyze_content
"""

import uuid

from celery import chain
from sqlalchemy import create_engine
from sqlmodel import Session, select

from app.config import settings
from app.models.book_mention import BookMention
from app.models.video import Video
from app.workers.celery_app import celery_app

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
    with Session(sync_engine) as session:
        try:
            video = _get_video(session, video_id)
            video.job_status = "FAILED"
            video.job_error = error[:2000]
            session.add(video)
            session.commit()
        except Exception:
            pass


@celery_app.task(name="fetch_metadata", bind=True, max_retries=3, default_retry_delay=10)
def fetch_metadata(self, video_id: str) -> str:
    """Fetch TikTok metadata and detect post type, then chain to extract_content."""
    try:
        from app.services.ingestion import detect_post_type, fetch_oembed

        with Session(sync_engine) as session:
            video = _get_video(session, video_id)

            post_type, ydl_info = detect_post_type(video.tiktok_url)
            oembed = fetch_oembed(video.tiktok_url)

            video.post_type = post_type
            video.title = oembed.get("title") or (ydl_info or {}).get("title")
            video.author_name = oembed.get("author_name") or (ydl_info or {}).get("uploader")
            video.thumbnail_url = oembed.get("thumbnail_url")
            video.job_status = "TRANSCRIBING"

            session.add(video)
            session.commit()

        # Chain to next task
        chain(extract_content.si(video_id), analyze_content.si(video_id)).delay()
        return video_id

    except Exception as exc:
        _fail_video(video_id, str(exc))
        raise self.retry(exc=exc)


@celery_app.task(name="extract_content", bind=True, max_retries=3, default_retry_delay=10)
def extract_content(self, video_id: str) -> str:
    """Download and extract text content from the TikTok post."""
    try:
        with Session(sync_engine) as session:
            video = _get_video(session, video_id)
            tiktok_url = video.tiktok_url
            post_type = video.post_type

        if post_type == "PHOTO":
            from app.services.ocr import extract_text_from_images

            transcript = extract_text_from_images(tiktok_url)
        else:
            # Default to VIDEO path
            from app.services.transcription import transcribe_audio

            transcript = transcribe_audio(tiktok_url)

        with Session(sync_engine) as session:
            video = _get_video(session, video_id)
            video.transcript = transcript
            session.add(video)
            session.commit()

        return video_id

    except Exception as exc:
        _fail_video(video_id, str(exc))
        raise self.retry(exc=exc)


@celery_app.task(name="analyze_content", bind=True, max_retries=3, default_retry_delay=10)
def analyze_content(self, video_id: str) -> str:
    """Analyze transcript with Claude API and write BookMention rows."""
    try:
        from app.services.analysis import extract_books

        with Session(sync_engine) as session:
            video = _get_video(session, video_id)
            transcript = video.transcript or ""
            post_type = video.post_type or "VIDEO"
            video.job_status = "ANALYZING"
            session.add(video)
            session.commit()

        source_type = "OCR_IMAGE" if post_type == "PHOTO" else "TRANSCRIPT"
        book_data_list = extract_books(transcript, source_type)

        with Session(sync_engine) as session:
            video = _get_video(session, video_id)

            for book_data in book_data_list:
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

        return video_id

    except Exception as exc:
        _fail_video(video_id, str(exc))
        raise self.retry(exc=exc)
