"""
Modular Computer Vision interface for image evidence.

IMPORTANT:
  - Pillow metadata inspection is NOT AI image damage detection.
  - Automated visual damage detection is explicitly marked UNAVAILABLE unless
    a validated CV model endpoint is configured via CV_PROVIDER / CV_ENDPOINT_URL.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict

from PIL import Image, ImageOps

from app.config import settings


def get_cv_status_info() -> Dict[str, Any]:
    configured = settings.CV_PROVIDER.lower() not in ("", "none") and bool(settings.CV_ENDPOINT_URL)
    return {
        "provider": settings.CV_PROVIDER,
        "automated_damage_detection_available": configured,
        "status": "CONFIGURED" if configured else "UNAVAILABLE",
        "note": (
            "External CV model endpoint configured."
            if configured
            else "Automated visual damage detection is unavailable. Only image validation, metadata inspection, and human observations are performed."
        ),
    }


def inspect_and_preprocess_image(image_path: Path) -> Dict[str, Any]:
    """Validate image integrity, normalize orientation metadata, and extract technical metadata."""
    with Image.open(str(image_path)) as img:
        img.verify()  # verify integrity without decoding full raster

    with Image.open(str(image_path)) as img:
        normalized = ImageOps.exif_transpose(img)
        exif_data = {}
        try:
            raw_exif = img.getexif()
            if raw_exif:
                # Extract only safe, non-binary summary tags if present
                for tag_id, value in list(raw_exif.items())[:15]:
                    if isinstance(value, (str, int, float)):
                        exif_data[str(tag_id)] = value
        except Exception:
            pass

        metadata: Dict[str, Any] = {
            "width": normalized.width,
            "height": normalized.height,
            "format": img.format,
            "mode": img.mode,
            "aspect_ratio": round(normalized.width / max(normalized.height, 1), 2),
            "exif_summary": exif_data or None,
            "ai_damage_detection": False,
            "cv_analysis_status": "UNAVAILABLE",
            "note": (
                "Technical image metadata only (Pillow). No automated AI visual damage "
                "detection has been performed on this photograph."
            ),
        }
    return metadata


def run_visual_damage_detection(image_path: Path) -> Dict[str, Any]:
    """Modular placeholder hook for a future validated CV model."""
    status = get_cv_status_info()
    if not status["automated_damage_detection_available"]:
        return {
            "cv_status": "UNAVAILABLE",
            "detections": [],
            "message": "Automated visual damage detection is not configured on this deployment.",
        }
    # If an external validated model endpoint is ever configured, it would be invoked here.
    return {
        "cv_status": "UNAVAILABLE",
        "detections": [],
        "message": "Configured CV provider adapter is not yet implemented in this runtime.",
    }
