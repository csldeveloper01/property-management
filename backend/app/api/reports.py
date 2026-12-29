from pathlib import Path
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db
from app.models import DisputeReport, Property, User
from app.schemas import ReportCreate, ReportOut
from app.security import (
    assert_property_access,
    get_accessible_property_ids,
    get_current_user,
    require_permission,
)
from app.services.report_service import generate_dispute_report
from app.services.storage import is_s3_uri, read_stored_bytes, resolve_safe_file_path

router = APIRouter(tags=["Reports"])


@router.get("/reports", response_model=List[ReportOut])
def list_all_reports(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    accessible = get_accessible_property_ids(db, user)
    q = db.query(DisputeReport)
    if accessible is not None:
        if not accessible:
            return []
        q = q.filter(DisputeReport.property_id.in_(accessible))
    return q.order_by(DisputeReport.generated_at.desc()).all()


@router.get("/properties/{property_id}/reports", response_model=List[ReportOut])
def list_property_reports(
    property_id: int,
    investigation_id: Optional[int] = Query(None),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    assert_property_access(db, user, property_id)
    prop = db.query(Property).filter(Property.id == property_id).first()
    if not prop:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Property not found.")
    q = db.query(DisputeReport).filter(DisputeReport.property_id == property_id)
    if investigation_id is not None:
        q = q.filter(DisputeReport.investigation_id == investigation_id)
    return q.order_by(DisputeReport.generated_at.desc()).all()


@router.post("/properties/{property_id}/reports", response_model=ReportOut, status_code=status.HTTP_201_CREATED)
def create_report(
    property_id: int,
    payload: Optional[ReportCreate] = None,
    investigation_id: Optional[int] = Query(None),
    user: User = Depends(require_permission("reports:generate")),
    db: Session = Depends(get_db),
):
    assert_property_access(db, user, property_id)
    prop = db.query(Property).filter(Property.id == property_id).first()
    if not prop:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Property not found.")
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
    custom_title = payload.title if payload else None
    return generate_dispute_report(db, prop, custom_title=custom_title, investigation_id=investigation_id)


@router.get("/reports/{report_id}", response_model=ReportOut)
def get_report(
    report_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    report = db.query(DisputeReport).filter(DisputeReport.id == report_id).first()
    if not report:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Report not found.")
    assert_property_access(db, user, report.property_id)
    return report


@router.get("/reports/{report_id}/download")
def download_report(
    report_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    report = db.query(DisputeReport).filter(DisputeReport.id == report_id).first()
    if not report or not report.pdf_path:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Report PDF not found.")
    assert_property_access(db, user, report.property_id)

    filename = f"{report.report_code or f'report_{report.id}'}.pdf"
    if is_s3_uri(report.pdf_path):
        data = read_stored_bytes(report.pdf_path, is_report=True)
        return Response(
            content=data,
            media_type="application/pdf",
            headers={"Content-Disposition": f'attachment; filename="{filename}"'},
        )

    pdf_path = resolve_safe_file_path(report.pdf_path, is_report=True)
    return FileResponse(
        path=str(pdf_path),
        media_type="application/pdf",
        filename=filename,
    )
