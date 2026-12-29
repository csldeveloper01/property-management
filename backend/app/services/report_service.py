import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    HRFlowable,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)
from sqlalchemy.orm import Session

from app.config import settings
from app.models import (
    ConditionClaim,
    ConditionEvent,
    Contradiction,
    DisputeReport,
    Evidence,
    Property,
    Recommendation,
)
from app.services.analysis_service import execute_property_analysis, log_audit

REPORT_DISCLAIMER = (
    "This report presents automated evidence organisation and analysis. "
    "It does not establish legal responsibility, determine liability or replace "
    "independent professional assessment."
)


def _safe_xml(text: Any) -> str:
    if text is None:
        return ""
    return (
        str(text)
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
    )


def build_report_snapshot(db: Session, prop: Property, investigation_id: int | None = None) -> Dict[str, Any]:
    ev_q = db.query(Evidence).filter(Evidence.property_id == prop.id)
    cl_q = db.query(ConditionClaim).filter(ConditionClaim.property_id == prop.id)
    evt_q = db.query(ConditionEvent).filter(ConditionEvent.property_id == prop.id)
    ct_q = db.query(Contradiction).filter(Contradiction.property_id == prop.id)
    rec_q = db.query(Recommendation).filter(Recommendation.property_id == prop.id)

    if investigation_id is not None:
        ev_q = ev_q.filter(Evidence.investigation_id == investigation_id)
        cl_q = cl_q.filter(ConditionClaim.investigation_id == investigation_id)
        evt_q = evt_q.filter(ConditionEvent.investigation_id == investigation_id)
        ct_q = ct_q.filter(Contradiction.investigation_id == investigation_id)
        rec_q = rec_q.filter(Recommendation.investigation_id == investigation_id)

    evidence_rows: List[Evidence] = ev_q.order_by(Evidence.id.asc()).all()
    claim_rows: List[ConditionClaim] = cl_q.order_by(ConditionClaim.id.asc()).all()
    event_rows: List[ConditionEvent] = evt_q.order_by(ConditionEvent.id.asc()).all()
    contra_rows: List[Contradiction] = ct_q.order_by(Contradiction.id.asc()).all()
    rec_rows: List[Recommendation] = rec_q.order_by(Recommendation.id.asc()).all()

    ev_code_by_id = {e.id: (e.evidence_code or f"E{e.id:03d}") for e in evidence_rows}

    evidence_inventory = [
        {
            "id": e.id,
            "code": e.evidence_code or f"E{e.id:03d}",
            "filename": e.original_filename,
            "category": e.evidence_category,
            "stakeholder": e.source_stakeholder,
            "description": e.description or "",
            "claimed_event_date": e.claimed_event_date,
            "date_label": e.date_label or (e.claimed_event_date or "Unknown date"),
            "processing_status": e.processing_status,
            "manual_observations": e.manual_observations or "",
        }
        for e in evidence_rows
    ]

    extracted_information = []
    for e in evidence_rows:
        ext = e.extraction
        extracted_information.append({
            "evidence_code": e.evidence_code or f"E{e.id:03d}",
            "filename": e.original_filename,
            "method": ext.extraction_method if ext else "Not yet extracted",
            "status": ext.status if ext else "PENDING",
            "is_user_provided": ext.is_user_provided if ext else False,
            "raw_text_excerpt": (ext.raw_text[:600] + ("..." if len(ext.raw_text) > 600 else ""))
            if (ext and ext.raw_text)
            else "",
            "candidate_dates": ext.candidate_dates if (ext and ext.candidate_dates) else [],
            "damage_mentions": ext.damage_mentions if (ext and ext.damage_mentions) else [],
            "error_message": ext.error_message if ext else None,
        })

    claims = [
        {
            "id": c.id,
            "code": c.claim_code or f"CL{c.id:03d}",
            "source_evidence_code": ev_code_by_id.get(c.source_evidence_id, f"E{c.source_evidence_id:03d}"),
            "claimant": c.claimant,
            "location": c.location,
            "condition_type": c.condition_type,
            "polarity": c.polarity,
            "description": c.description,
            "claimed_event_date": c.claimed_event_date,
            "date_label": c.date_label or (c.claimed_event_date or "Unknown date"),
        }
        for c in claim_rows
    ]

    contradictions = [
        {
            "code": ct.contradiction_code or f"C{ct.id:03d}",
            "category": ct.category,
            "severity": ct.severity,
            "title": ct.title,
            "explanation": ct.explanation,
            "evidence_codes": [ev_code_by_id.get(eid, f"E{eid:03d}") for eid in (ct.evidence_ids or [])],
            "location": ct.location,
            "condition_type": ct.condition_type,
            "resolution_status": ct.resolution_status,
        }
        for ct in contra_rows
    ]

    timeline = [
        {
            "code": ev.event_code or f"EV{ev.id:03d}",
            "title": ev.title,
            "description": ev.description,
            "location": ev.location,
            "condition_type": ev.condition_type,
            "event_date": ev.event_date,
            "date_label": "Unknown date" if ev.is_date_unknown else (ev.date_label or ev.event_date),
            "is_date_unknown": ev.is_date_unknown,
            "status": ev.status,
            "uncertainty_level": ev.uncertainty_level,
            "uncertainty_explanation": ev.uncertainty_explanation,
            "explanation": ev.explanation,
            "supporting_evidence_codes": [ev_code_by_id.get(i, f"E{i:03d}") for i in (ev.supporting_evidence_ids or [])],
            "contradicting_evidence_codes": [ev_code_by_id.get(i, f"E{i:03d}") for i in (ev.contradicting_evidence_ids or [])],
        }
        for ev in event_rows
    ]

    unverified_events = [e for e in timeline if e["status"] in ("UNVERIFIED", "CONTRADICTED")]

    uncertainty_explanations = [
        {
            "event_code": e["code"],
            "title": e["title"],
            "status": e["status"],
            "uncertainty_level": e["uncertainty_level"],
            "explanation": e["uncertainty_explanation"],
        }
        for e in timeline
    ]

    recommendations = [
        {
            "code": r.recommendation_code or f"R{r.id:03d}",
            "suggested_evidence_type": r.suggested_evidence_type,
            "priority": r.priority,
            "reason": r.reason,
            "expected_relevance": r.expected_relevance,
            "related_event_code": r.related_event_code,
        }
        for r in rec_rows
    ]

    contradicted_cnt = sum(1 for e in timeline if e["status"] == "CONTRADICTED")
    unverified_cnt = sum(1 for e in timeline if e["status"] == "UNVERIFIED")
    high_contra_cnt = sum(1 for c in contradictions if c["severity"] == "HIGH")

    summary_text = (
        f"This DAPCR investigation covers {prop.name} ({prop.address}). "
        f"It analyses {len(evidence_inventory)} evidence record(s) and {len(claims)} structured condition claim(s), "
        f"identifying {len(contradictions)} contradiction/gap finding(s) ({high_contra_cnt} high severity), "
        f"{contradicted_cnt} contradicted event(s), {unverified_cnt} unverified event(s), "
        f"and {len(recommendations)} additional evidence recommendation(s)."
    )

    return {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "property": {
            "id": prop.id,
            "name": prop.name,
            "address": prop.address,
            "property_type": prop.property_type,
            "description": prop.description or "",
            "status": prop.status,
        },
        "investigation_summary": {
            "summary_text": summary_text,
            "total_evidence": len(evidence_inventory),
            "total_claims": len(claims),
            "total_contradictions": len(contradictions),
            "high_severity_contradictions": high_contra_cnt,
            "total_events": len(timeline),
            "contradicted_events": contradicted_cnt,
            "unverified_events": unverified_cnt,
            "total_recommendations": len(recommendations),
        },
        "evidence_inventory": evidence_inventory,
        "extracted_information": extracted_information,
        "condition_claims": claims,
        "contradictions": contradictions,
        "reconstructed_timeline": timeline,
        "unverified_events": unverified_events,
        "uncertainty_explanations": uncertainty_explanations,
        "recommendations": recommendations,
        "disclaimer": REPORT_DISCLAIMER,
    }


def render_report_pdf(snapshot: Dict[str, Any], report_code: str, title: str, output_path: Path) -> None:
    """Render a clean, professional, explainable PDF dispute report using ReportLab."""
    doc = SimpleDocTemplate(
        str(output_path),
        pagesize=A4,
        leftMargin=16 * mm,
        rightMargin=16 * mm,
        topMargin=16 * mm,
        bottomMargin=18 * mm,
        title=title,
    )
    styles = getSampleStyleSheet()
    navy = colors.HexColor("#1E3A5F")
    slate = colors.HexColor("#475569")
    light_bg = colors.HexColor("#F1F5F9")
    border_col = colors.HexColor("#CBD5E1")
    red_bg = colors.HexColor("#FEF2F2")
    amber_bg = colors.HexColor("#FFFBEB")

    title_style = ParagraphStyle("TitleStyle", parent=styles["Heading1"], fontSize=18, textColor=navy, spaceAfter=4)
    subtitle_style = ParagraphStyle("SubTitle", parent=styles["Normal"], fontSize=9.5, textColor=slate, spaceAfter=10)
    h2_style = ParagraphStyle("H2Style", parent=styles["Heading2"], fontSize=12.5, textColor=navy, spaceBefore=12, spaceAfter=5)
    body_style = ParagraphStyle("BodyStyle", parent=styles["Normal"], fontSize=9, leading=12.5, textColor=colors.HexColor("#1E293B"))
    small_style = ParagraphStyle("SmallStyle", parent=styles["Normal"], fontSize=8, leading=10.5, textColor=slate)

    story: List[Any] = []

    # Header
    story.append(Paragraph("DAPCR Property Condition Dispute Report", subtitle_style))
    story.append(Paragraph(_safe_xml(title), title_style))
    story.append(
        Paragraph(
            f"Report Code: <b>{_safe_xml(report_code)}</b> &nbsp;|&nbsp; Generated: {_safe_xml(snapshot['generated_at'][:19].replace('T', ' '))} UTC",
            small_style,
        )
    )
    story.append(Spacer(1, 6))
    story.append(HRFlowable(width="100%", thickness=1.5, color=navy))
    story.append(Spacer(1, 8))

    # 1. Property Information
    prop = snapshot["property"]
    story.append(Paragraph("1. Property Information", h2_style))
    prop_data = [
        ["Property Name", _safe_xml(prop["name"]), "Property Type", _safe_xml(prop["property_type"])],
        ["Address", _safe_xml(prop["address"]), "Status", _safe_xml(prop["status"])],
    ]
    t = Table(prop_data, colWidths=[30 * mm, 66 * mm, 28 * mm, 54 * mm])
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (0, -1), light_bg),
        ("BACKGROUND", (2, 0), (2, -1), light_bg),
        ("TEXTCOLOR", (0, 0), (-1, -1), colors.HexColor("#0F172A")),
        ("FONTSIZE", (0, 0), (-1, -1), 8.5),
        ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
        ("FONTNAME", (2, 0), (2, -1), "Helvetica-Bold"),
        ("GRID", (0, 0), (-1, -1), 0.5, border_col),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("PADDING", (0, 0), (-1, -1), 5),
    ]))
    story.append(t)

    # 2. Investigation Summary
    inv = snapshot["investigation_summary"]
    story.append(Paragraph("2. Investigation Summary", h2_style))
    story.append(Paragraph(_safe_xml(inv["summary_text"]), body_style))
    story.append(Spacer(1, 5))
    kpi_data = [
        ["Evidence", "Claims", "Contradictions", "High Severity", "Unverified/Contested", "Recommendations"],
        [
            str(inv["total_evidence"]),
            str(inv["total_claims"]),
            str(inv["total_contradictions"]),
            str(inv["high_severity_contradictions"]),
            str(inv["contradicted_events"] + inv["unverified_events"]),
            str(inv["total_recommendations"]),
        ],
    ]
    kt = Table(kpi_data, colWidths=[26 * mm, 24 * mm, 30 * mm, 28 * mm, 38 * mm, 32 * mm])
    kt.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), navy),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTNAME", (0, 1), (-1, 1), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, 0), 7.5),
        ("FONTSIZE", (0, 1), (-1, 1), 11),
        ("GRID", (0, 0), (-1, -1), 0.5, border_col),
        ("PADDING", (0, 0), (-1, -1), 5),
    ]))
    story.append(kt)

    # 3. Evidence Inventory
    story.append(Paragraph("3. Evidence Inventory", h2_style))
    if snapshot["evidence_inventory"]:
        ev_rows = [["Code", "Filename", "Category", "Stakeholder", "Claimed Date", "Status"]]
        for e in snapshot["evidence_inventory"]:
            ev_rows.append([
                _safe_xml(e["code"]),
                Paragraph(_safe_xml(e["filename"]), small_style),
                _safe_xml(e["category"]),
                _safe_xml(e["stakeholder"]),
                _safe_xml(e["date_label"]),
                _safe_xml(e["processing_status"]),
            ])
        et = Table(ev_rows, colWidths=[16 * mm, 46 * mm, 32 * mm, 28 * mm, 30 * mm, 26 * mm], repeatRows=1)
        et.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), light_bg),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, -1), 7.8),
            ("GRID", (0, 0), (-1, -1), 0.4, border_col),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("PADDING", (0, 0), (-1, -1), 4),
        ]))
        story.append(et)
    else:
        story.append(Paragraph("No evidence records attached.", body_style))

    # 4. Extracted Information
    story.append(Paragraph("4. Extracted Information Summary", h2_style))
    for ext in snapshot["extracted_information"]:
        tag = " (User-provided)" if ext["is_user_provided"] else ""
        story.append(
            Paragraph(
                f"<b>{_safe_xml(ext['evidence_code'])}</b> — {_safe_xml(ext['filename'])} "
                f"[Method: {_safe_xml(ext['method'])}{tag} | Status: {_safe_xml(ext['status'])}]",
                body_style,
            )
        )
        if ext["raw_text_excerpt"]:
            story.append(Paragraph(_safe_xml(ext["raw_text_excerpt"]), small_style))
        if ext["error_message"]:
            story.append(Paragraph(f"Note: {_safe_xml(ext['error_message'])}", small_style))
        story.append(Spacer(1, 3))

    # 5. Condition Claims
    story.append(Paragraph("5. Condition Claims", h2_style))
    if snapshot["condition_claims"]:
        c_rows = [["Code", "Source", "Claimant", "Location", "Condition", "Date", "Description"]]
        for c in snapshot["condition_claims"]:
            c_rows.append([
                _safe_xml(c["code"]),
                _safe_xml(c["source_evidence_code"]),
                _safe_xml(c["claimant"]),
                _safe_xml(c["location"]),
                _safe_xml(c["condition_type"]),
                _safe_xml(c["date_label"]),
                Paragraph(_safe_xml(c["description"]), small_style),
            ])
        ct = Table(c_rows, colWidths=[14 * mm, 14 * mm, 22 * mm, 26 * mm, 24 * mm, 22 * mm, 56 * mm], repeatRows=1)
        ct.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), light_bg),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, -1), 7.5),
            ("GRID", (0, 0), (-1, -1), 0.4, border_col),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("PADDING", (0, 0), (-1, -1), 3.5),
        ]))
        story.append(ct)

    # 6. Detected Contradictions
    story.append(Paragraph("6. Detected Contradictions", h2_style))
    if snapshot["contradictions"]:
        for ct_item in snapshot["contradictions"]:
            ev_refs = ", ".join(ct_item["evidence_codes"]) or "None"
            box_data = [[
                Paragraph(
                    f"<b>{_safe_xml(ct_item['code'])} [{_safe_xml(ct_item['severity'])}] — "
                    f"{_safe_xml(ct_item['category'])}</b><br/>"
                    f"{_safe_xml(ct_item['title'])}<br/>"
                    f"{_safe_xml(ct_item['explanation'])}<br/>"
                    f"<font color='#475569'>Linked Evidence: {_safe_xml(ev_refs)}</font>",
                    small_style,
                )
            ]]
            bt = Table(box_data, colWidths=[178 * mm])
            bt.setStyle(TableStyle([
                ("BACKGROUND", (0, 0), (-1, -1), red_bg if ct_item["severity"] == "HIGH" else amber_bg),
                ("BOX", (0, 0), (-1, -1), 0.6, border_col),
                ("PADDING", (0, 0), (-1, -1), 6),
            ]))
            story.append(bt)
            story.append(Spacer(1, 4))
    else:
        story.append(Paragraph("No contradictions detected by current rules.", body_style))

    # 7. Reconstructed Condition Timeline
    story.append(Paragraph("7. Reconstructed Condition Timeline", h2_style))
    if snapshot["reconstructed_timeline"]:
        tl_rows = [["Event", "Date", "Location", "Status", "Uncertainty", "Evidence", "Explanation"]]
        for ev in snapshot["reconstructed_timeline"]:
            refs = ", ".join(sorted(set(ev["supporting_evidence_codes"] + ev["contradicting_evidence_codes"])))
            tl_rows.append([
                _safe_xml(ev["code"]),
                _safe_xml(ev["date_label"]),
                _safe_xml(ev["location"]),
                _safe_xml(ev["status"]),
                _safe_xml(ev["uncertainty_level"]),
                _safe_xml(refs),
                Paragraph(_safe_xml(ev["explanation"]), small_style),
            ])
        tlt = Table(tl_rows, colWidths=[14 * mm, 24 * mm, 25 * mm, 26 * mm, 20 * mm, 18 * mm, 51 * mm], repeatRows=1)
        tlt.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), light_bg),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, -1), 7.3),
            ("GRID", (0, 0), (-1, -1), 0.4, border_col),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("PADDING", (0, 0), (-1, -1), 3.5),
        ]))
        story.append(tlt)

    # 8. Unverified / Contradicted Events
    story.append(Paragraph("8. Unverified and Contested Events", h2_style))
    if snapshot["unverified_events"]:
        for u in snapshot["unverified_events"]:
            story.append(
                Paragraph(
                    f"• <b>{_safe_xml(u['code'])} ({_safe_xml(u['status'])})</b> — "
                    f"{_safe_xml(u['title'])} [Date: {_safe_xml(u['date_label'])}]: {_safe_xml(u['explanation'])}",
                    body_style,
                )
            )
    else:
        story.append(Paragraph("All reconstructed events are currently supported.", body_style))

    # 9. Uncertainty Explanations
    story.append(Paragraph("9. Uncertainty Explanations (Qualitative)", h2_style))
    for ue in snapshot["uncertainty_explanations"]:
        story.append(
            Paragraph(
                f"• <b>{_safe_xml(ue['event_code'])} — {_safe_xml(ue['uncertainty_level'])} Uncertainty:</b> "
                f"{_safe_xml(ue['explanation'])}",
                small_style,
            )
        )
        story.append(Spacer(1, 2))

    # 10. Additional Evidence Recommendations
    story.append(Paragraph("10. Additional Evidence Recommendations", h2_style))
    if snapshot["recommendations"]:
        r_rows = [["Code", "Priority", "Suggested Evidence", "Reason", "Expected Relevance"]]
        for r in snapshot["recommendations"]:
            r_rows.append([
                _safe_xml(r["code"]),
                _safe_xml(r["priority"]),
                Paragraph(_safe_xml(r["suggested_evidence_type"]), small_style),
                Paragraph(_safe_xml(r["reason"]), small_style),
                Paragraph(_safe_xml(r["expected_relevance"]), small_style),
            ])
        rt = Table(r_rows, colWidths=[14 * mm, 18 * mm, 40 * mm, 50 * mm, 56 * mm], repeatRows=1)
        rt.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), light_bg),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, -1), 7.5),
            ("GRID", (0, 0), (-1, -1), 0.4, border_col),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("PADDING", (0, 0), (-1, -1), 3.5),
        ]))
        story.append(rt)

    # 11. System Limitations and Review Disclaimer
    story.append(Paragraph("11. System Limitations and Review Disclaimer", h2_style))
    disc_table = Table([[Paragraph(_safe_xml(snapshot["disclaimer"]), body_style)]], colWidths=[178 * mm])
    disc_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), light_bg),
        ("BOX", (0, 0), (-1, -1), 1.0, navy),
        ("PADDING", (0, 0), (-1, -1), 8),
    ]))
    story.append(disc_table)

    doc.build(story)


def generate_dispute_report(
    db: Session,
    prop: Property,
    custom_title: str | None = None,
    investigation_id: int | None = None,
) -> DisputeReport:
    # Ensure analysis reflects latest evidence/claims within scope
    ev_cnt_q = db.query(ConditionEvent).filter(ConditionEvent.property_id == prop.id)
    cl_cnt_q = db.query(ConditionClaim).filter(ConditionClaim.property_id == prop.id)
    if investigation_id is not None:
        ev_cnt_q = ev_cnt_q.filter(ConditionEvent.investigation_id == investigation_id)
        cl_cnt_q = cl_cnt_q.filter(ConditionClaim.investigation_id == investigation_id)
    if ev_cnt_q.count() == 0 and cl_cnt_q.count() > 0:
        execute_property_analysis(db, prop, investigation_id=investigation_id)

    snapshot = build_report_snapshot(db, prop, investigation_id=investigation_id)
    report_count = db.query(DisputeReport).filter(DisputeReport.property_id == prop.id).count()
    report_code = f"REP-{prop.id:02d}-{report_count + 1:03d}"
    title = custom_title.strip() if custom_title and custom_title.strip() else f"Dispute Evidence Report — {prop.name}"

    import tempfile
    from app.services.storage import save_bytes

    pdf_filename = f"{report_code}_{uuid.uuid4().hex[:8]}.pdf"
    with tempfile.NamedTemporaryFile(delete=False, suffix=".pdf") as tmp:
        tmp_path = Path(tmp.name)
    try:
        render_report_pdf(snapshot, report_code, title, tmp_path)
        pdf_bytes = tmp_path.read_bytes()
    finally:
        tmp_path.unlink(missing_ok=True)

    stored_pdf_ref = save_bytes(f"reports/{pdf_filename}", pdf_bytes, "application/pdf", is_report=True)

    report = DisputeReport(
        report_code=report_code,
        property_id=prop.id,
        investigation_id=investigation_id,
        title=title,
        summary_text=snapshot["investigation_summary"]["summary_text"],
        report_snapshot=snapshot,
        pdf_path=stored_pdf_ref,
        disclaimer=REPORT_DISCLAIMER,
    )
    db.add(report)
    db.flush()

    log_audit(
        db,
        action="REPORT_GENERATED",
        entity_type="report",
        property_id=prop.id,
        investigation_id=investigation_id,
        entity_id=report.id,
        message=f"Generated dispute report {report_code} for '{prop.name}'.",
    )
    db.commit()
    db.refresh(report)
    return report
