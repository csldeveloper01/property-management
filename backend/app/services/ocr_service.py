"""
OCR fallback service for scanned PDFs and image-based documents.

Uses local Tesseract CLI if installed on the host.
Never silently fabricates OCR text or marks unreadable documents as successful.
"""

from __future__ import annotations

import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Any, Dict, List

import fitz  # PyMuPDF

from app.config import settings


def _find_tesseract_binary() -> str | None:
    if settings.TESSERACT_CMD and Path(settings.TESSERACT_CMD).exists():
        return settings.TESSERACT_CMD
    return shutil.which("tesseract")


def get_ocr_status_info() -> Dict[str, Any]:
    binary = _find_tesseract_binary()
    available = bool(settings.OCR_ENABLED and binary)
    return {
        "enabled": settings.OCR_ENABLED,
        "available": available,
        "engine": "tesseract" if available else None,
        "language": settings.OCR_LANGUAGE,
        "note": (
            "Local Tesseract OCR is available for scanned PDFs and image documents."
            if available
            else "Tesseract OCR binary is not installed on this host. Scanned PDFs will be flagged for manual review."
        ),
    }


def run_ocr_on_image_file(image_path: Path) -> Dict[str, Any]:
    binary = _find_tesseract_binary()
    if not settings.OCR_ENABLED or not binary:
        return {
            "status": "UNAVAILABLE",
            "text": "",
            "ocr_used": False,
            "limitations": (
                "OCR engine (Tesseract) is not available on this host. "
                "Document text could not be automatically read; manual review is required."
            ),
            "error_message": None,
        }

    try:
        proc = subprocess.run(
            [binary, str(image_path), "stdout", "-l", settings.OCR_LANGUAGE],
            capture_output=True,
            text=True,
            timeout=45,
        )
        if proc.returncode != 0:
            return {
                "status": "FAILED",
                "text": "",
                "ocr_used": True,
                "limitations": "OCR execution returned a non-zero exit code.",
                "error_message": (proc.stderr or "Tesseract OCR failed").strip()[:400],
            }
        text = (proc.stdout or "").strip()
        if not text:
            return {
                "status": "PARTIAL",
                "text": "",
                "ocr_used": True,
                "limitations": "OCR ran but detected no readable text on the image.",
                "error_message": None,
            }
        return {
            "status": "SUCCESS",
            "text": text,
            "ocr_used": True,
            "limitations": "OCR output may contain recognition errors; verify against original file.",
            "error_message": None,
        }
    except Exception as exc:
        return {
            "status": "FAILED",
            "text": "",
            "ocr_used": True,
            "limitations": "OCR execution failed before completion.",
            "error_message": str(exc)[:400],
        }


def run_ocr_on_pdf(pdf_path: Path, max_pages: int = 10) -> Dict[str, Any]:
    binary = _find_tesseract_binary()
    if not settings.OCR_ENABLED or not binary:
        return {
            "status": "UNAVAILABLE",
            "text": "",
            "ocr_used": False,
            "page_texts": [],
            "limitations": (
                "OCR engine (Tesseract) is not installed on this host. "
                "This scanned PDF requires manual review or Tesseract installation."
            ),
            "error_message": None,
        }

    page_results: List[Dict[str, Any]] = []
    combined: List[str] = []
    try:
        doc = fitz.open(str(pdf_path))
        total_pages = min(len(doc), max_pages)
        with tempfile.TemporaryDirectory(prefix="dapcr_ocr_") as tmp:
            for idx in range(total_pages):
                page = doc.load_page(idx)
                pix = page.get_pixmap(dpi=200)
                img_path = Path(tmp) / f"page_{idx + 1}.png"
                pix.save(str(img_path))
                res = run_ocr_on_image_file(img_path)
                page_results.append({"page": idx + 1, "status": res["status"], "char_count": len(res["text"])})
                if res["text"]:
                    combined.append(f"[Page {idx + 1} OCR]\n{res['text']}")
        doc.close()

        full_text = "\n\n".join(combined).strip()
        if not full_text:
            return {
                "status": "PARTIAL",
                "text": "",
                "ocr_used": True,
                "page_texts": page_results,
                "limitations": "OCR scanned pages but found no readable text. Manual review required.",
                "error_message": None,
            }
        return {
            "status": "SUCCESS",
            "text": full_text,
            "ocr_used": True,
            "page_texts": page_results,
            "limitations": (
                f"OCR processed {total_pages} page(s). Text may contain recognition errors "
                f"and must be verified against the original PDF."
            ),
            "error_message": None,
        }
    except Exception as exc:
        return {
            "status": "FAILED",
            "text": "",
            "ocr_used": True,
            "page_texts": page_results,
            "limitations": "PDF OCR fallback encountered an error.",
            "error_message": str(exc)[:400],
        }
