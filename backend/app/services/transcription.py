"""
Audio transcription using faster-whisper (self-hosted, CPU mode).
"""

import os
import tempfile

import yt_dlp

from app.config import settings


def transcribe_audio(url: str) -> str:
    """
    Download audio from a TikTok video URL using yt-dlp, then transcribe
    with faster-whisper. Returns the full transcript as a plain-text string.

    The audio file is deleted after transcription regardless of outcome.
    """
    from faster_whisper import WhisperModel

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

        model = WhisperModel(
            settings.WHISPER_MODEL,
            device="cpu",
            compute_type="int8",
        )

        segments, _info = model.transcribe(audio_file, beam_size=5)
        transcript = " ".join(segment.text.strip() for segment in segments)
        return transcript.strip()

    finally:
        # Clean up temp directory
        import shutil

        shutil.rmtree(tmp_dir, ignore_errors=True)
