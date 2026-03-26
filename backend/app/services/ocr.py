"""
OCR text extraction from TikTok photo slideshow images using PaddleOCR.
"""

import os
import shutil
import tempfile

import yt_dlp
from PIL import Image


def extract_text_from_images(url: str) -> str:
    """
    Download slide images from a TikTok photo post using yt-dlp, run
    PaddleOCR on each slide, and return the concatenated OCR text with
    slide separators.

    The temp directory is deleted after processing regardless of outcome.
    """
    from paddleocr import PaddleOCR

    tmp_dir = tempfile.mkdtemp()

    try:
        ydl_opts = {
            "format": "best",
            "outtmpl": os.path.join(tmp_dir, "slide_%(autonumber)s.%(ext)s"),
            "quiet": True,
            "no_warnings": True,
        }

        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            ydl.download([url])

        # Find all downloaded image files, sorted
        image_extensions = {".jpg", ".jpeg", ".png", ".webp"}
        image_files = sorted(
            [
                os.path.join(tmp_dir, f)
                for f in os.listdir(tmp_dir)
                if os.path.splitext(f)[1].lower() in image_extensions
            ]
        )

        if not image_files:
            return ""

        ocr = PaddleOCR(use_angle_cls=True, lang="en", show_log=False)
        slide_texts = []

        for i, img_path in enumerate(image_files, start=1):
            # Normalize to RGB JPEG (handles RGBA PNGs etc.)
            normalized_path = os.path.join(tmp_dir, f"norm_{i}.jpg")
            with Image.open(img_path) as img:
                rgb_img = img.convert("RGB")
                rgb_img.save(normalized_path, "JPEG")

            result = ocr.ocr(normalized_path, cls=True)
            lines = []
            if result:
                for page in result:
                    if page:
                        for line in page:
                            if line and len(line) >= 2:
                                text_info = line[1]
                                if text_info and text_info[0]:
                                    lines.append(text_info[0])

            slide_text = "\n".join(lines)
            slide_texts.append(f"[Slide {i}]\n{slide_text}")

        return "\n\n".join(slide_texts)

    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)
