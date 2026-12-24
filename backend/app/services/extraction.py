import re
from pathlib import Path
from typing import Any, Dict, List

import fitz  # PyMuPDF

from app.services.cv_service import inspect_and_preprocess_image, run_visual_damage_detection
from app.services.llm_provider import get_llm_provider
from app.services.ocr_service import run_ocr_on_image_file, run_ocr_on_pdf

DATE_PATTERNS = [
    re.compile(r"\b(\d{4}-\d{2}-\d{2})\b"),
    re.compile(r"\b(\d{1,2}/\d{1,2}/\d{4})\b"),
    re.compile(
        r"\b((?:January|February|March|April|May|June|July|August|September|October|November|December|"
        r"Jan|Feb|Mar|Apr|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec)\.?\s+\d{1,2}(?:,\s*\d{4})?)\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\b(\d{1,2}\s+(?:January|February|March|April|May|June|July|August|September|October|November|December|"
        r"Jan|Feb|Mar|Apr|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec)\.?(?:\s+\d{4})?)\b",
        re.IGNORECASE,
    ),
]

DAMAGE_KEYWORDS = [
    "crack", "cracked", "damage", "damaged", "undamaged", "leak", "leaking",
    "water stain", "stain", "mold", "mould", "damp", "peeling", "hole", "dent",
    "scratch", "broken", "missing", "repair", "repaired", "plaster", "paint",
    "wall", "ceiling", "floor", "fixture", "window", "door", "bedroom",
    "kitchen", "bathroom", "living room", "balcony", "invoice", "defect",
]


def extract_candidate_dates(text: str) -> List[Dict[str, str]]:
    found: List[Dict[str, str]] = []
    seen = set()
    for pattern in DATE_PATTERNS:
        for match in pattern.finditer(text):
            raw_date = match.group(1).strip()
            norm = raw_date.lower()
            if norm in seen:
                continue
            seen.add(norm)
            start = max(0, match.start() - 30)
            end = min(len(text), match.end() + 30)
            snippet = text[start:end].replace("\n", " ").strip()
            found.append({"raw": raw_date, "context": snippet})
    return found


def extract_damage_mentions(text: str) -> List[str]:
    if not text:
        return []
    sentences = re.split(r"(?<=[.!?])\s+|\n+", text)
    mentions: List[str] = []
    seen = set()
    for sent in sentences:
        cleaned = sent.strip()
        if len(cleaned) < 6:
            continue
        low = cleaned.lower()
        if any(kw in low for kw in DAMAGE_KEYWORDS):
            if low not in seen:
                seen.add(low)
                mentions.append(cleaned[:300])
    return mentions[:25]


def _enrich_with_llm(base_result: Dict[str, Any], evidence_meta: Dict[str, Any]) -> Dict[str, Any]:
    text = (base_result.get("raw_text") or "").strip()
    if not text:
        return base_result

    provider = get_llm_provider()
    outcome = provider.extract_structured(text, evidence_meta)

    base_result["provider_name"] = outcome.provider
    base_result["model_name"] = outcome.model
    base_result["machine_confidence_note"] = outcome.note

    if outcome.status == "SUCCESS" and outcome.payload:
        base_result["document_summary"] = outcome.payload.document_summary
        base_result["structured_payload"] = outcome.payload.model_dump()
        base_result["extraction_method"] = f"{base_result['extraction_method']}+llm"
        if outcome.payload.candidate_dates and not base_result.get("candidate_dates"):
            base_result["candidate_dates"] = outcome.payload.candidate_dates
        if outcome.payload.damage_descriptions:
            existing = list(base_result.get("damage_mentions") or [])
            for d in outcome.payload.damage_descriptions:
                if d not in existing:
                    existing.append(d)
            base_result["damage_mentions"] = existing[:25]
    elif outcome.status == "FAILED":
        prev_err = base_result.get("error_message")
        llm_err = f"LLM assistance failed (deterministic text preserved): {outcome.error_message}"
        base_result["error_message"] = f"{prev_err} | {llm_err}" if prev_err else llm_err

    return base_result


def extract_from_pdf(file_path: Path, evidence_meta: Dict[str, Any] | None = None) -> Dict[str, Any]:
    """Extract selectable text with PyMuPDF; fall back to OCR for scanned PDFs."""
    try:
        doc = fitz.open(str(file_path))
        page_texts: List[str] = []
        for page_num in range(len(doc)):
            page = doc.load_page(page_num)
            page_texts.append(page.get_text("text") or "")
        page_count = len(doc)
        doc.close()

        full_text = "\n\n".join(t.strip() for t in page_texts if t.strip()).strip()
        if full_text:
            result = {
                "extraction_method": "pymupdf_text",
                "status": "SUCCESS",
                "raw_text": full_text,
                "candidate_dates": extract_candidate_dates(full_text),
                "damage_mentions": extract_damage_mentions(full_text),
                "image_metadata": {"page_count": page_count},
                "error_message": None,
                "is_user_provided": False,
                "ocr_used": False,
                "ocr_limitations": None,
                "cv_status": "NOT_APPLICABLE",
                "provider_name": "pymupdf",
                "model_name": None,
                "document_summary": None,
                "structured_payload": None,
                "machine_confidence_note": "Deterministic PyMuPDF text extraction. Verify against original document.",
            }
            return _enrich_with_llm(result, evidence_meta or {})

        # Scanned PDF — attempt OCR fallback
        ocr_res = run_ocr_on_pdf(file_path)
        if ocr_res["status"] == "SUCCESS" and ocr_res["text"]:
            result = {
                "extraction_method": "pymupdf_ocr_fallback",
                "status": "PARTIAL",  # OCR always merits human verification
                "raw_text": ocr_res["text"],
                "candidate_dates": extract_candidate_dates(ocr_res["text"]),
                "damage_mentions": extract_damage_mentions(ocr_res["text"]),
                "image_metadata": {"page_count": page_count, "ocr_pages": ocr_res.get("page_texts", [])},
                "error_message": None,
                "is_user_provided": False,
                "ocr_used": True,
                "ocr_limitations": ocr_res["limitations"],
                "cv_status": "NOT_APPLICABLE",
                "provider_name": "tesseract_ocr",
                "model_name": None,
                "document_summary": None,
                "structured_payload": None,
                "machine_confidence_note": ocr_res["limitations"],
            }
            return _enrich_with_llm(result, evidence_meta or {})

        return {
            "extraction_method": "pymupdf_text",
            "status": "PARTIAL" if ocr_res["status"] in ("UNAVAILABLE", "PARTIAL") else "FAILED",
            "raw_text": "",
            "candidate_dates": [],
            "damage_mentions": [],
            "image_metadata": {"page_count": page_count},
            "error_message": ocr_res.get("error_message") or (
                "No selectable text found in PDF. " + (ocr_res.get("limitations") or "Manual review required.")
            ),
            "is_user_provided": False,
            "ocr_used": ocr_res.get("ocr_used", False),
            "ocr_limitations": ocr_res.get("limitations"),
            "cv_status": "NOT_APPLICABLE",
            "provider_name": "pymupdf",
            "model_name": None,
            "document_summary": None,
            "structured_payload": None,
            "machine_confidence_note": "Manual review required because document text could not be extracted.",
        }
    except Exception as exc:
        return {
            "extraction_method": "pymupdf_text",
            "status": "FAILED",
            "raw_text": None,
            "candidate_dates": [],
            "damage_mentions": [],
            "image_metadata": None,
            "error_message": f"PDF text extraction failed: {exc}",
            "is_user_provided": False,
            "ocr_used": False,
            "ocr_limitations": None,
            "cv_status": "NOT_APPLICABLE",
            "provider_name": "pymupdf",
            "model_name": None,
            "document_summary": None,
            "structured_payload": None,
            "machine_confidence_note": "Extraction failed; original file preserved.",
        }


def extract_from_image(
    file_path: Path,
    manual_observations: str | None = None,
    evidence_meta: Dict[str, Any] | None = None,
) -> Dict[str, Any]:
    """Validate image, extract Pillow metadata, check CV hook, and optionally run OCR."""
    try:
        metadata = inspect_and_preprocess_image(file_path)
        cv_outcome = run_visual_damage_detection(file_path)
        ocr_res = run_ocr_on_image_file(file_path)

        has_obs = bool(manual_observations and manual_observations.strip())
        combined_text = manual_observations.strip() if has_obs else (ocr_res["text"] if ocr_res["status"] == "SUCCESS" else "")

        return {
            "extraction_method": "image_metadata_manual",
            "status": "MANUAL_ONLY",
            "raw_text": combined_text or None,
            "candidate_dates": extract_candidate_dates(combined_text) if combined_text else [],
            "damage_mentions": extract_damage_mentions(combined_text) if combined_text else [],
            "image_metadata": metadata,
            "error_message": None,
            "is_user_provided": has_obs,
            "ocr_used": ocr_res.get("ocr_used", False),
            "ocr_limitations": ocr_res.get("limitations"),
            "cv_status": cv_outcome["cv_status"],
            "provider_name": "pillow_metadata",
            "model_name": None,
            "document_summary": None,
            "structured_payload": None,
            "machine_confidence_note": cv_outcome["message"],
        }
    except Exception as exc:
        return {
            "extraction_method": "image_metadata_manual",
            "status": "FAILED",
            "raw_text": None,
            "candidate_dates": [],
            "damage_mentions": [],
            "image_metadata": None,
            "error_message": f"Image validation/metadata inspection failed: {exc}",
            "is_user_provided": False,
            "ocr_used": False,
            "ocr_limitations": None,
            "cv_status": "UNAVAILABLE",
            "provider_name": "pillow_metadata",
            "model_name": None,
            "document_summary": None,
            "structured_payload": None,
            "machine_confidence_note": "Image inspection failed; original file preserved.",
        }


def run_extraction(
    file_path: Path,
    mime_type: str,
    manual_observations: str | None = None,
    evidence_meta: Dict[str, Any] | None = None,
) -> Dict[str, Any]:
    ext = file_path.suffix.lower()
    if mime_type == "application/pdf" or ext == ".pdf":
        return extract_from_pdf(file_path, evidence_meta=evidence_meta)
    if mime_type.startswith("image/") or ext in (".jpg", ".jpeg", ".png"):
        return extract_from_image(file_path, manual_observations=manual_observations, evidence_meta=evidence_meta)
    return {
        "extraction_method": "unsupported",
        "status": "FAILED",
        "raw_text": None,
        "candidate_dates": [],
        "damage_mentions": [],
        "image_metadata": None,
        "error_message": f"Unsupported media type '{mime_type}' for extraction.",
        "is_user_provided": False,
        "ocr_used": False,
        "ocr_limitations": None,
        "cv_status": "UNAVAILABLE",
        "provider_name": "none",
        "model_name": None,
        "document_summary": None,
        "structured_payload": None,
        "machine_confidence_note": None,
    }
