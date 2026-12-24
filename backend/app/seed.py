"""
Seed module creating:
  1. Demo user accounts for all 5 RBAC roles (local demonstration only)
  2. Fictional demonstration dataset: Greenwood Residency — Apartment 204
     Investigation: INV-01-01 (Bedroom wall crack dispute)
     Evidence: E001 - E005 (real PDF files and a real PNG image saved on disk)
"""

from pathlib import Path
from typing import List

from PIL import Image, ImageDraw
from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas
from sqlalchemy.orm import Session

from app.config import settings
from app.models import (
    ConditionClaim,
    Evidence,
    ExtractionResult,
    Investigation,
    Property,
    PropertyAssignment,
    User,
)
from app.security import (
    ROLE_ADMIN,
    ROLE_INSPECTOR,
    ROLE_OWNER,
    ROLE_REVIEWER,
    ROLE_TENANT,
    hash_password,
)
from app.services.analysis_service import execute_property_analysis, log_audit
from app.services.extraction import run_extraction


DEMO_USERS = [
    ("Alex Admin", "admin@dapcr.io", "AdminPass123!", ROLE_ADMIN),
    ("Jordan Reviewer", "reviewer@dapcr.io", "ReviewPass123!", ROLE_REVIEWER),
    ("Morgan Owner", "owner@dapcr.io", "OwnerPass123!", ROLE_OWNER),
    ("Taylor Inspector", "inspector@dapcr.io", "InspectPass123!", ROLE_INSPECTOR),
    ("Casey Tenant", "tenant@dapcr.io", "TenantPass123!", ROLE_TENANT),
]


def _create_synthetic_pdf(file_path: Path, title: str, lines: List[str]) -> None:
    file_path.parent.mkdir(parents=True, exist_ok=True)
    c = canvas.Canvas(str(file_path), pagesize=letter)
    width, height = letter
    c.setFont("Helvetica-Bold", 14)
    c.drawString(54, height - 60, title)
    c.setFont("Helvetica", 9)
    c.drawString(54, height - 78, "Fictional Demonstration Evidence — DAPCR Property Condition Intelligence")
    c.line(54, height - 86, width - 54, height - 86)
    y = height - 115
    c.setFont("Helvetica", 11)
    for line in lines:
        c.drawString(54, y, line)
        y -= 18
        if y < 60:
            c.showPage()
            c.setFont("Helvetica", 11)
            y = height - 60
    c.save()


def _create_synthetic_wall_image(file_path: Path) -> None:
    file_path.parent.mkdir(parents=True, exist_ok=True)
    img = Image.new("RGB", (900, 600), color=(238, 236, 230))
    draw = ImageDraw.Draw(img)
    draw.rectangle([0, 480, 900, 600], fill=(195, 185, 170))
    draw.line([(0, 480), (900, 480)], fill=(150, 140, 128), width=4)
    draw.rectangle([60, 60, 260, 310], outline=(165, 160, 152), width=3, fill=(216, 224, 232))
    crack_points = [(460, 130), (478, 175), (470, 220), (495, 265), (510, 315), (502, 360), (532, 415)]
    draw.line(crack_points, fill=(65, 60, 58), width=4)
    draw.line([(478, 175), (515, 200), (535, 212)], fill=(85, 80, 78), width=2)
    draw.line([(510, 315), (482, 340)], fill=(85, 80, 78), width=2)
    draw.rectangle([20, 515, 880, 580], fill=(23, 36, 58))
    draw.text((40, 530), "SYNTHETIC DEMO IMAGE — E005: Bedroom Wall Crack (Tenant Photograph, Claimed Date: Jan 10)", fill=(255, 255, 255))
    draw.text((40, 552), "Note: No automated AI visual damage detection is performed. Observations are user-provided.", fill=(156, 175, 194))
    img.save(str(file_path), format="PNG")


def seed_demo_users(db: Session) -> dict[str, User]:
    users_by_role: dict[str, User] = {}
    for full_name, email, password, role in DEMO_USERS:
        existing = db.query(User).filter(User.email == email).first()
        if existing:
            users_by_role[role] = existing
            continue
        u = User(
            full_name=full_name,
            email=email,
            password_hash=hash_password(password),
            role=role,
            is_active=True,
        )
        db.add(u)
        db.flush()
        users_by_role[role] = u
    db.commit()
    return users_by_role


def ensure_seed_assignments_and_investigation(db: Session, users_by_role: dict[str, User]) -> None:
    """Attach demo users and a default Investigation to Greenwood Residency without erasing existing data."""
    prop = db.query(Property).order_by(Property.id.asc()).first()
    if not prop:
        return

    owner = users_by_role.get(ROLE_OWNER)
    if owner and not prop.owner_id:
        prop.owner_id = owner.id

    for role, u in users_by_role.items():
        if role == ROLE_ADMIN:
            continue
        exists = (
            db.query(PropertyAssignment)
            .filter(PropertyAssignment.property_id == prop.id, PropertyAssignment.user_id == u.id)
            .first()
        )
        if not exists:
            db.add(
                PropertyAssignment(
                    property_id=prop.id,
                    user_id=u.id,
                    assignment_role=role,
                )
            )

    inv = db.query(Investigation).filter(Investigation.property_id == prop.id).first()
    if not inv:
        reviewer = users_by_role.get(ROLE_REVIEWER)
        inv = Investigation(
            investigation_code=f"INV-{prop.id:02d}-01",
            property_id=prop.id,
            title="Bedroom Wall Crack Dispute",
            description=(
                "Investigation examining conflicting owner and tenant statements regarding "
                "whether the bedroom wall crack existed prior to occupancy, alongside incomplete "
                "inspection photos and an undated maintenance invoice."
            ),
            status="IN_REVIEW",
            lead_reviewer_id=reviewer.id if reviewer else None,
        )
        db.add(inv)
        db.flush()

        # Link existing evidence to this investigation
        for ev in db.query(Evidence).filter(Evidence.property_id == prop.id, Evidence.investigation_id.is_(None)).all():
            ev.investigation_id = inv.id

    db.commit()


def seed_sample_dataset(db: Session) -> bool:
    users_by_role: dict[str, User] = {}
    if settings.SEED_DEMO_USERS:
        users_by_role = seed_demo_users(db)

    if db.query(Property).count() > 0:
        if users_by_role:
            ensure_seed_assignments_and_investigation(db, users_by_role)
        return False

    owner = users_by_role.get(ROLE_OWNER)
    prop = Property(
        name="Greenwood Residency — Apartment 204",
        address="204 Greenwood Avenue, Maple District, Austin, TX 78704",
        property_type="Apartment",
        description="Fictional demonstration investigation: Bedroom wall crack dispute between incoming tenant and property owner.",
        status="ACTIVE",
        owner_id=owner.id if owner else None,
    )
    db.add(prop)
    db.flush()

    upload_dir = settings.resolved_upload_dir / f"property_{prop.id}"
    upload_dir.mkdir(parents=True, exist_ok=True)

    e1_path = upload_dir / "seed_E001_tenant_statement.pdf"
    _create_synthetic_pdf(
        e1_path,
        "E001 — Tenant Written Statement",
        [
            "Property: Greenwood Residency — Apartment 204",
            "Stakeholder: Tenant",
            "Claimed Event Date: 2025-01-01 (January 1)",
            "",
            "Statement:",
            "Upon moving into Apartment 204, I noticed an existing crack on the bedroom wall.",
            "The crack existed on the bedroom wall before tenant occupancy began.",
        ],
    )
    e2_path = upload_dir / "seed_E002_owner_statement.pdf"
    _create_synthetic_pdf(
        e2_path,
        "E002 — Property Owner Statement",
        [
            "Property: Greenwood Residency — Apartment 204",
            "Stakeholder: Property owner",
            "Claimed Event Date: 2025-01-02 (January 2)",
            "",
            "Statement:",
            "The bedroom wall was undamaged before occupancy and handed over in good condition.",
            "There was no visible crack on the bedroom wall prior to tenant move-in.",
        ],
    )
    e3_path = upload_dir / "seed_E003_inspector_report.pdf"
    _create_synthetic_pdf(
        e3_path,
        "E003 — Initial Inspection Report",
        [
            "Property: Greenwood Residency — Apartment 204",
            "Stakeholder: Inspector",
            "Document Date: 2025-01-05 (January 5)",
            "",
            "Findings:",
            "An initial inspection record exists for Apartment 204.",
            "However, the relevant bedroom wall photograph is missing from the inspection packet.",
        ],
    )
    e4_path = upload_dir / "seed_E004_maintenance_invoice.pdf"
    _create_synthetic_pdf(
        e4_path,
        "E004 — Maintenance Repair Invoice",
        [
            "Property: Greenwood Residency — Apartment 204",
            "Stakeholder: Maintenance team",
            "Event Date: Unknown (date omitted on submitted copy)",
            "",
            "Line Item:",
            "Repair of a bedroom wall crack including plaster patching and paint touch-up.",
        ],
    )
    e5_path = upload_dir / "seed_E005_tenant_photograph.png"
    _create_synthetic_wall_image(e5_path)

    evidence_specs = [
        ("E001", "tenant_statement_jan01.pdf", e1_path, "application/pdf", "Complaint", "Tenant",
         "Tenant statement asserting the crack existed on the bedroom wall before occupancy.", "2025-01-01", "January 1", None,
         ["tenant", "pre-occupancy", "bedroom wall", "crack"]),
        ("E002", "owner_statement_jan02.pdf", e2_path, "application/pdf", "Other", "Property owner",
         "Owner statement asserting the bedroom wall was undamaged before occupancy.", "2025-01-02", "January 2", None,
         ["owner", "pre-occupancy", "undamaged", "bedroom wall"]),
        ("E003", "initial_inspection_report_jan05.pdf", e3_path, "application/pdf", "Inspection report", "Inspector",
         "Initial inspection exists, but the relevant bedroom wall photograph is missing.", "2025-01-05", "January 5", None,
         ["inspection", "missing photograph", "bedroom wall"]),
        ("E004", "maintenance_invoice_undated.pdf", e4_path, "application/pdf", "Repair invoice", "Maintenance team",
         "Maintenance invoice mentions repair of a bedroom wall crack. Event date is unknown.", None, None, None,
         ["repair", "invoice", "unknown date", "bedroom wall"]),
        ("E005", "tenant_bedroom_wall_crack_jan10.png", e5_path, "image/png", "Photograph", "Tenant",
         "Tenant photograph showing a visible crack on the bedroom wall.", "2025-01-10", "January 10",
         "User-provided observation: Visible diagonal crack extending down the bedroom wall surface near the window.",
         ["photograph", "visible crack", "bedroom wall"]),
    ]

    from app.services.storage import save_bytes

    ev_by_code = {}
    for code, orig, fpath, mime, cat, stakeholder, desc, date_iso, label, obs, tags in evidence_specs:
        file_bytes = fpath.read_bytes()
        if settings.use_s3_storage:
            stored_ref = save_bytes(f"uploads/property_{prop.id}/{fpath.name}", file_bytes, mime, is_report=False)
        else:
            stored_ref = str(fpath.resolve())

        ev = Evidence(
            evidence_code=code,
            property_id=prop.id,
            original_filename=orig,
            stored_filename=fpath.name,
            file_path=stored_ref,
            file_size=len(file_bytes),
            mime_type=mime,
            evidence_category=cat,
            source_stakeholder=stakeholder,
            description=desc,
            claimed_event_date=date_iso,
            date_label=label,
            processing_status="UPLOADED",
            manual_observations=obs,
            tags=tags,
            review_status="PENDING_REVIEW",
        )
        db.add(ev)
        db.flush()

        ext_res = run_extraction(fpath, mime, manual_observations=obs)
        db.add(
            ExtractionResult(
                evidence_id=ev.id,
                extraction_method=ext_res["extraction_method"],
                status=ext_res["status"],
                raw_text=ext_res["raw_text"],
                candidate_dates=ext_res["candidate_dates"],
                damage_mentions=ext_res["damage_mentions"],
                image_metadata=ext_res["image_metadata"],
                error_message=ext_res["error_message"],
                is_user_provided=ext_res["is_user_provided"],
                provider_name=ext_res.get("provider_name"),
                model_name=ext_res.get("model_name"),
                ocr_used=ext_res.get("ocr_used", False),
                ocr_limitations=ext_res.get("ocr_limitations"),
                cv_status=ext_res.get("cv_status", "UNAVAILABLE"),
                machine_confidence_note=ext_res.get("machine_confidence_note"),
                human_review_status="PENDING_REVIEW",
            )
        )
        ev.processing_status = "EXTRACTED" if ext_res["status"] == "SUCCESS" else (
            "MANUAL_REVIEW_REQUIRED" if ext_res["status"] in ("PARTIAL", "MANUAL_ONLY") else "FAILED"
        )
        ev_by_code[code] = ev

    claims_specs = [
        ("CL001", "E001", "Tenant", "Bedroom wall", "Wall crack", "PRESENT",
         "The bedroom wall was already cracked before occupancy.", "2025-01-01", "January 1"),
        ("CL002", "E002", "Property owner", "Bedroom wall", "Wall crack", "ABSENT",
         "The bedroom wall was undamaged before occupancy.", "2025-01-02", "January 2"),
        ("CL003", "E003", "Inspector", "Bedroom wall", "Wall crack", "UNKNOWN",
         "Initial inspection exists, but the relevant bedroom wall photograph is missing.", "2025-01-05", "January 5"),
        ("CL004", "E004", "Maintenance team", "Bedroom wall", "Wall crack", "REPAIRED",
         "Maintenance invoice mentions repair of a bedroom wall crack with no documented date.", None, None),
        ("CL005", "E005", "Tenant", "Bedroom wall", "Wall crack", "PRESENT",
         "Visible crack observed on the bedroom wall in tenant-submitted photograph.", "2025-01-10", "January 10"),
    ]
    for code, ev_c, claimant, loc, ctype, polarity, desc, dt, lbl in claims_specs:
        db.add(
            ConditionClaim(
                claim_code=code,
                property_id=prop.id,
                source_evidence_id=ev_by_code[ev_c].id,
                claimant=claimant,
                location=loc,
                condition_type=ctype,
                polarity=polarity,
                description=desc,
                original_description=desc,
                claimed_event_date=dt,
                date_label=lbl,
                extraction_method="pymupdf_text" if ev_c != "E005" else "manual",
                human_review_status="PENDING_REVIEW",
            )
        )

    log_audit(
        db,
        action="SAMPLE_DATASET_SEEDED",
        entity_type="property",
        property_id=prop.id,
        entity_id=prop.id,
        message="Seeded fictional demonstration dataset: Greenwood Residency — Apartment 204 (E001–E005).",
    )
    db.commit()

    if users_by_role:
        ensure_seed_assignments_and_investigation(db, users_by_role)

    execute_property_analysis(db, prop)
    return True
