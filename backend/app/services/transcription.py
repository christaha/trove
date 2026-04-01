"""
Audio transcription using faster-whisper (self-hosted, CPU mode).
"""

import logging
import os
import tempfile

import yt_dlp

from app.config import settings

logger = logging.getLogger(__name__)


def transcribe_audio(url: str) -> str:
    """
    Download audio from a TikTok video URL using yt-dlp, then transcribe
    with faster-whisper. Returns the full transcript as a plain-text string.

    The audio file is deleted after transcription regardless of outcome.
    """
    from faster_whisper import WhisperModel

    logger.info("[transcribe_audio] Starting audio download, url=%s", url)
    tmp_dir = tempfile.mkdtemp()
    audio_path = os.path.join(tmp_dir, "audio.%(ext)s")

    try:
        ydl_opts = {
            "format": "bestaudio/best",
            "outtmpl": audio_path,
            "quiet": True,
            "no_warnings": True,
            "postprocessors": [
                {
                    "key": "FFmpegExtractAudio",
                    "preferredcodec": "wav",
                    "preferredquality": "192",
                }
            ],
        }

        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            ydl.download([url])

        # Find the downloaded file
        downloaded_files = [
            os.path.join(tmp_dir, f)
            for f in os.listdir(tmp_dir)
            if os.path.isfile(os.path.join(tmp_dir, f))
        ]
        if not downloaded_files:
            raise RuntimeError("yt-dlp did not produce an audio file")

        audio_file = downloaded_files[0]
        audio_size_kb = os.path.getsize(audio_file) // 1024
        logger.info("[transcribe_audio] Audio downloaded — file=%s, size=%d KB",
                    os.path.basename(audio_file), audio_size_kb)

        logger.info("[transcribe_audio] Loading Whisper model=%s (device=cpu, compute_type=int8)",
                    settings.WHISPER_MODEL)
        model = WhisperModel(
            settings.WHISPER_MODEL,
            device="cpu",
            compute_type="int8",
        )

        logger.info("[transcribe_audio] Transcribing audio…")
        segments, _info = model.transcribe(audio_file, beam_size=5)
        transcript = " ".join(segment.text.strip() for segment in segments)
        transcript = transcript.strip()
        logger.info("[transcribe_audio] Transcription complete — length=%d chars, ~%d words",
                    len(transcript), len(transcript.split()))
        return transcript

    finally:
        # Clean up temp directory
        import shutil

        logger.debug("[transcribe_audio] Cleaning up temp dir=%s", tmp_dir)
        shutil.rmtree(tmp_dir, ignore_errors=True)
