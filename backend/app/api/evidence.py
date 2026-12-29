from pathlib import Path
import json
from datetime import datetime, timezone
from typing import List, Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Response, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Evidence, ExtractionResult, Property, ReviewRecord, User
from app.schemas import EvidenceObservationUpdate, EvidenceOut, EvidenceReviewUpdate
from app.security import (
    assert_property_access,
    get_accessible_property_ids,
    get_current_user,
    require_permission,
)
from app.services.analysis_service import log_audit
from app.services.extraction import run_extraction
from app.services.storage import (
    is_s3_uri,
    materialize_temp_file,
    read_stored_bytes,
    resolve_safe_file_path,
    save_upload_file,
)

router = APIRouter(tags=["Evidence"])


@router.get("/evidence", response_model=List[EvidenceOut])
def list_all_evidence(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    accessible = get_accessible_property_ids(db, user)
    q = db.query(Evidence)
    if accessible is not None:
        if not accessible:
            return []
        q = q.filter(Evidence.property_id.in_(accessible))
    return q.order_by(Evidence.upload_timestamp.desc()).all()


@router.get("/properties/{property_id}/evidence", response_model=List[EvidenceOut])
def list_property_evidence(
    property_id: int,
    investigation_id: Optional[int] = Query(None),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    assert_property_access(db, user, property_id)
    prop = db.query(Property).filter(Property.id == property_id).first()
    if not prop:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Property not found.")
    q = db.query(Evidence).filter(Evidence.property_id == property_id)
    if investigation_id is not None:
        q = q.filter(Evidence.investigation_id == investigation_id)
    return q.order_by(Evidence.id.asc()).all()


@router.post("/properties/{property_id}/evidence", response_model=EvidenceOut, status_code=status.HTTP_201_CREATED)
async def upload_evidence(
    property_id: int,
    file: UploadFile = File(...),
    evidence_category: str = Form("Other"),
    source_stakeholder: str = Form("Other"),
    description: Optional[str] = Form(None),
    claimed_event_date: Optional[str] = Form(None),
    date_label: Optional[str] = Form(None),
    manual_observations: Optional[str] = Form(None),
    tags: Optional[str] = Form(None),
    investigation_id: Optional[int] = Form(None),
    user: User = Depends(require_permission("evidence:upload")),
    db: Session = Depends(get_db),
):
    assert_property_access(db, user, property_id)
    prop = db.query(Property).filter(Property.id == property_id).first()
    if not prop:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Property not found.")

    # Validate investigation belongs to the specified property
    if investigation_id is not None:
        from app.models import Investigation
        inv = (
            db.query(Investigation)
            .filter(Investigation.id == investigation_id, Investigation.property_id == property_id)
            .first()
        )
        if not inv:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Specified investigation does not belong to this property.",
            )

    stored_filename, abs_path, size, mime_type = await save_upload_file(file, property_id)

    # Compute SHA-256 checksum for byte integrity verification & duplicate detection
    import hashlib
    from app.services.storage import is_s3_uri, read_stored_bytes
    file_bytes = read_stored_bytes(abs_path)
    checksum = hashlib.sha256(file_bytes).hexdigest()

    existing_dup = (
        db.query(Evidence)
        .filter(Evidence.property_id == property_id, Evidence.sha256_checksum == checksum)
        .first()
    )
    if existing_dup:
        # Clean up newly stored duplicate file so no orphaned files remain
        if not is_s3_uri(abs_path):
            try:
                Path(abs_path).unlink(missing_ok=True)
            except OSError:
                pass
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Duplicate file detected: identical content already uploaded as {existing_dup.evidence_code} ({existing_dup.original_filename}).",
        )

    parsed_tags: List[str] = []
    if tags and tags.strip():
        try:
            maybe_list = json.loads(tags)
            if isinstance(maybe_list, list):
                parsed_tags = [str(t).strip() for t in maybe_list if str(t).strip()]
        except json.JSONDecodeError:
            parsed_tags = [t.strip() for t in tags.split(",") if t.strip()]

    clean_date = claimed_event_date.strip() if claimed_event_date and claimed_event_date.strip() else None
    clean_label = date_label.strip() if date_label and date_label.strip() else None

    # Generate collision-safe evidence code from highest existing numeric suffix
    import re
    existing_codes = [
        row.evidence_code for row in db.query(Evidence.evidence_code).filter(Evidence.property_id == property_id).all()
        if row.evidence_code
    ]
    max_num = 0
    for code in existing_codes:
        m = re.search(r"(\d+)$", code)
        if m:
            max_num = max(max_num, int(m.group(1)))
    evidence_code = f"E{max_num + 1:03d}"

    ev = Evidence(
        evidence_code=evidence_code,
        property_id=property_id,
        investigation_id=investigation_id,
        uploaded_by_id=user.id,
        original_filename=file.filename or stored_filename,
        stored_filename=stored_filename,
        file_path=abs_path,
        file_size=size,
        mime_type=mime_type,
        sha256_checksum=checksum,
        evidence_category=evidence_category.strip() or "Other",
        source_stakeholder=source_stakeholder.strip() or "Other",
        description=description.strip() if description and description.strip() else None,
        claimed_event_date=clean_date,
        date_label=clean_label,
        processing_status="UPLOADED",
        manual_observations=manual_observations.strip() if manual_observations and manual_observations.strip() else None,
        tags=parsed_tags,
        review_status="PENDING_REVIEW",
    )
    db.add(ev)
    db.flush()

    log_audit(
        db,
        action="EVIDENCE_UPLOADED",
        entity_type="evidence",
        property_id=property_id,
        entity_id=ev.id,
        user_id=user.id,
        user_email=user.email,
        message=f"Uploaded evidence {evidence_code} ({ev.original_filename}) for '{prop.name}'.",
        details={"category": ev.evidence_category, "stakeholder": ev.source_stakeholder},
    )
    db.commit()
    db.refresh(ev)
    return ev


@router.get("/evidence/{evidence_id}", response_model=EvidenceOut)
def get_evidence(
    evidence_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ev = db.query(Evidence).filter(Evidence.id == evidence_id).first()
    if not ev:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Evidence record not found.")
    assert_property_access(db, user, ev.property_id)
    return ev


@router.get("/evidence/{evidence_id}/file")
def download_evidence_file(
    evidence_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ev = db.query(Evidence).filter(Evidence.id == evidence_id).first()
    if not ev:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Evidence record not found.")
    assert_property_access(db, user, ev.property_id)
    if is_s3_uri(ev.file_path):
        data = read_stored_bytes(ev.file_path)
        return Response(
            content=data,
            media_type=ev.mime_type,
            headers={"Content-Disposition": f'inline; filename="{ev.original_filename}"'},
        )
    path = resolve_safe_file_path(ev.file_path)
    return FileResponse(
        path=str(path),
        media_type=ev.mime_type,
        filename=ev.original_filename,
        headers={"Content-Disposition": f'inline; filename="{ev.original_filename}"'},
    )


@router.post("/evidence/{evidence_id}/extract", response_model=EvidenceOut)
def extract_evidence(
    evidence_id: int,
    user: User = Depends(require_permission("evidence:extract")),
    db: Session = Depends(get_db),
):
    ev = db.query(Evidence).filter(Evidence.id == evidence_id).first()
    if not ev:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Evidence record not found.")
    assert_property_access(db, user, ev.property_id)

    suffix = Path(ev.original_filename or "").suffix.lower()
    with materialize_temp_file(ev.file_path, suffix=suffix) as path:
        result = run_extraction(
            path,
            ev.mime_type,
            manual_observations=ev.manual_observations,
            evidence_meta={
                "category": ev.evidence_category,
                "stakeholder": ev.source_stakeholder,
                "filename": ev.original_filename,
            },
        )

    existing = db.query(ExtractionResult).filter(ExtractionResult.evidence_id == ev.id).first()
    if existing:
        existing.extraction_method = result["extraction_method"]
        existing.status = result["status"]
        existing.raw_text = result["raw_text"]
        existing.candidate_dates = result["candidate_dates"]
        existing.damage_mentions = result["damage_mentions"]
        existing.image_metadata = result["image_metadata"]
        existing.error_message = result["error_message"]
        existing.is_user_provided = result["is_user_provided"]
        existing.provider_name = result.get("provider_name")
        existing.model_name = result.get("model_name")
        existing.document_summary = result.get("document_summary")
        existing.structured_payload = result.get("structured_payload")
        existing.ocr_used = result.get("ocr_used", False)
        existing.ocr_limitations = result.get("ocr_limitations")
        existing.cv_status = result.get("cv_status", "UNAVAILABLE")
        existing.machine_confidence_note = result.get("machine_confidence_note")
    else:
        db.add(
            ExtractionResult(
                evidence_id=ev.id,
                extraction_method=result["extraction_method"],
                status=result["status"],
                raw_text=result["raw_text"],
                candidate_dates=result["candidate_dates"],
                damage_mentions=result["damage_mentions"],
                image_metadata=result["image_metadata"],
                error_message=result["error_message"],
                is_user_provided=result["is_user_provided"],
                provider_name=result.get("provider_name"),
                model_name=result.get("model_name"),
                document_summary=result.get("document_summary"),
                structured_payload=result.get("structured_payload"),
                ocr_used=result.get("ocr_used", False),
                ocr_limitations=result.get("ocr_limitations"),
                cv_status=result.get("cv_status", "UNAVAILABLE"),
                machine_confidence_note=result.get("machine_confidence_note"),
                human_review_status="PENDING_REVIEW",
            )
        )

    if result["status"] == "SUCCESS":
        ev.processing_status = "EXTRACTED"
    elif result["status"] in ("PARTIAL", "MANUAL_ONLY"):
        ev.processing_status = "MANUAL_REVIEW_REQUIRED"
    else:
        ev.processing_status = "FAILED"

    log_audit(
        db,
        action="EVIDENCE_EXTRACTED",
        entity_type="evidence",
        property_id=ev.property_id,
        entity_id=ev.id,
        user_id=user.id,
        user_email=user.email,
        message=f"Extraction completed for {ev.evidence_code}: status={result['status']} ({result['extraction_method']}).",
    )
    db.commit()
    db.refresh(ev)
    return ev


@router.put("/evidence/{evidence_id}/observations", response_model=EvidenceOut)
def update_evidence_observations(
    evidence_id: int,
    payload: EvidenceObservationUpdate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ev = db.query(Evidence).filter(Evidence.id == evidence_id).first()
    if not ev:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Evidence record not found.")
    assert_property_access(db, user, ev.property_id)

    if payload.manual_observations is not None:
        ev.manual_observations = payload.manual_observations.strip() or None
    if payload.tags is not None:
        ev.tags = [t.strip() for t in payload.tags if t.strip()]

    if ev.mime_type.startswith("image/"):
        suffix = Path(ev.original_filename or "").suffix.lower()
        with materialize_temp_file(ev.file_path, suffix=suffix) as path:
            result = run_extraction(path, ev.mime_type, manual_observations=ev.manual_observations)
        existing = db.query(ExtractionResult).filter(ExtractionResult.evidence_id == ev.id).first()
        if existing:
            existing.raw_text = result["raw_text"]
            existing.candidate_dates = result["candidate_dates"]
            existing.damage_mentions = result["damage_mentions"]
            existing.image_metadata = result["image_metadata"]
            existing.is_user_provided = result["is_user_provided"]
            existing.status = result["status"]
            existing.cv_status = result.get("cv_status", "UNAVAILABLE")
        else:
            db.add(
                ExtractionResult(
                    evidence_id=ev.id,
                    extraction_method=result["extraction_method"],
                    status=result["status"],
                    raw_text=result["raw_text"],
                    candidate_dates=result["candidate_dates"],
                    damage_mentions=result["damage_mentions"],
                    image_metadata=result["image_metadata"],
                    error_message=result["error_message"],
                    is_user_provided=result["is_user_provided"],
                    cv_status=result.get("cv_status", "UNAVAILABLE"),
                    provider_name="pillow_metadata",
                    machine_confidence_note=result.get("machine_confidence_note"),
                )
            )
        ev.processing_status = "MANUAL_REVIEW_REQUIRED"

    log_audit(
        db,
        action="OBSERVATIONS_UPDATED",
        entity_type="evidence",
        property_id=ev.property_id,
        entity_id=ev.id,
        user_id=user.id,
        user_email=user.email,
        message=f"Updated user-provided observations/tags for {ev.evidence_code}.",
    )
    db.commit()
    db.refresh(ev)
    return ev


@router.post("/evidence/{evidence_id}/review", response_model=EvidenceOut)
def review_evidence(
    evidence_id: int,
    payload: EvidenceReviewUpdate,
    user: User = Depends(require_permission("evidence:review")),
    db: Session = Depends(get_db),
):
    """
    Human reviewer approves, edits, or rejects extracted information.
    Original machine-extracted `raw_text` is ALWAYS preserved.
    """
    ev = db.query(Evidence).filter(Evidence.id == evidence_id).first()
    if not ev:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Evidence record not found.")
    assert_property_access(db, user, ev.property_id)

    prev_status = ev.review_status
    ev.review_status = payload.decision
    ev.reviewed_by_id = user.id
    ev.review_notes = payload.review_notes
    ev.reviewed_at = datetime.now(timezone.utc)

    prev_text = None
    if ev.extraction:
        prev_text = ev.extraction.reviewed_text or ev.extraction.raw_text
        ev.extraction.human_review_status = payload.decision
        if payload.reviewed_text is not None:
            ev.extraction.reviewed_text = payload.reviewed_text

    db.add(
        ReviewRecord(
            property_id=ev.property_id,
            entity_type="evidence",
            entity_id=ev.id,
            reviewer_id=user.id,
            reviewer_email=user.email,
            decision=payload.decision,
            previous_value={"review_status": prev_status, "text": prev_text},
            new_value={"review_status": payload.decision, "reviewed_text": payload.reviewed_text},
            notes=payload.review_notes,
        )
    )
    log_audit(
        db,
        action="EVIDENCE_REVIEWED",
        entity_type="evidence",
        property_id=ev.property_id,
        entity_id=ev.id,
        user_id=user.id,
        user_email=user.email,
        message=f"Reviewer marked {ev.evidence_code} as {payload.decision}.",
    )
    db.commit()
    db.refresh(ev)
    return ev
