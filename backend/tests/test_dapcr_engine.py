"""Pure unit tests for the independently testable DAPCR engine."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.services.dapcr import ClaimRecord, EvidenceRecord, run_dapcr_analysis


def test_greenwood_contradiction_and_unknown_date():
    evidence = [
        EvidenceRecord(
            id=1, evidence_code="E001", original_filename="tenant.pdf",
            evidence_category="Complaint", source_stakeholder="Tenant",
            description="Crack existed before occupancy.", claimed_event_date="2025-01-01",
            date_label="January 1",
        ),
        EvidenceRecord(
            id=2, evidence_code="E002", original_filename="owner.pdf",
            evidence_category="Other", source_stakeholder="Property owner",
            description="Wall was undamaged before occupancy.", claimed_event_date="2025-01-02",
            date_label="January 2",
        ),
        EvidenceRecord(
            id=3, evidence_code="E003", original_filename="inspector.pdf",
            evidence_category="Inspection report", source_stakeholder="Inspector",
            description="Initial inspection exists, but the relevant wall photograph is missing.",
            claimed_event_date="2025-01-05", date_label="January 5",
        ),
        EvidenceRecord(
            id=4, evidence_code="E004", original_filename="invoice.pdf",
            evidence_category="Repair invoice", source_stakeholder="Maintenance team",
            description="Mentions repair of a bedroom wall crack.", claimed_event_date=None,
        ),
        EvidenceRecord(
            id=5, evidence_code="E005", original_filename="photo.png",
            evidence_category="Photograph", source_stakeholder="Tenant",
            description="Shows visible crack on the bedroom wall.", claimed_event_date="2025-01-10",
            date_label="January 10",
        ),
    ]
    claims = [
        ClaimRecord(
            id=1, claim_code="CL001", source_evidence_id=1, claimant="Tenant",
            location="Bedroom wall", condition_type="Wall crack", polarity="PRESENT",
            description="The bedroom wall was already cracked before occupancy.",
            claimed_event_date="2025-01-01",
        ),
        ClaimRecord(
            id=2, claim_code="CL002", source_evidence_id=2, claimant="Property owner",
            location="Bedroom wall", condition_type="Wall crack", polarity="ABSENT",
            description="The bedroom wall was undamaged before occupancy.",
            claimed_event_date="2025-01-02",
        ),
        ClaimRecord(
            id=3, claim_code="CL003", source_evidence_id=3, claimant="Inspector",
            location="Bedroom wall", condition_type="Wall crack", polarity="UNKNOWN",
            description="Initial inspection photograph is missing.",
            claimed_event_date="2025-01-05",
        ),
        ClaimRecord(
            id=4, claim_code="CL004", source_evidence_id=4, claimant="Maintenance team",
            location="Bedroom wall", condition_type="Wall crack", polarity="REPAIRED",
            description="Repair of a bedroom wall crack.", claimed_event_date=None,
        ),
        ClaimRecord(
            id=5, claim_code="CL005", source_evidence_id=5, claimant="Tenant",
            location="Bedroom wall", condition_type="Wall crack", polarity="PRESENT",
            description="Visible crack on the bedroom wall.", claimed_event_date="2025-01-10",
        ),
    ]

    result = run_dapcr_analysis(evidence, claims)

    assert len(result["stage_summary"]) == 8

    # Condition disagreement + stakeholder disagreement detected
    cats = {c["category"] for c in result["contradictions"]}
    assert "CONDITION_DISAGREEMENT" in cats
    assert "STAKEHOLDER_DISAGREEMENT" in cats

    cond_contra = next(c for c in result["contradictions"] if c["category"] == "CONDITION_DISAGREEMENT")
    assert cond_contra["severity"] == "HIGH"
    assert 1 in cond_contra["evidence_ids"]
    assert 2 in cond_contra["evidence_ids"]

    # Unknown date MUST stay unknown and separated
    unknown_events = [e for e in result["events"] if e["is_date_unknown"]]
    assert len(unknown_events) == 1
    assert unknown_events[0]["event_date"] is None
    assert unknown_events[0]["status"] == "UNVERIFIED"
    assert unknown_events[0]["uncertainty_level"] == "HIGH"

    # Contradicted claims MUST NOT be collapsed
    contradicted_events = [e for e in result["events"] if e["status"] == "CONTRADICTED"]
    assert len(contradicted_events) >= 2

    # Recommendations generated
    rec_types = " ".join(r["suggested_evidence_type"].lower() for r in result["recommendations"])
    assert "inspection" in rec_types
    assert "photograph" in rec_types
    assert "repair" in rec_types or "maintenance" in rec_types


def test_unrelated_locations_do_not_contradict():
    evidence = [
        EvidenceRecord(id=1, evidence_code="E001", original_filename="a.pdf", evidence_category="Complaint",
                       source_stakeholder="Tenant", description="Kitchen sink leak."),
        EvidenceRecord(id=2, evidence_code="E002", original_filename="b.pdf", evidence_category="Other",
                       source_stakeholder="Property owner", description="Balcony railing undamaged."),
    ]
    claims = [
        ClaimRecord(id=1, claim_code="CL001", source_evidence_id=1, claimant="Tenant",
                    location="Kitchen sink", condition_type="Leak", polarity="PRESENT",
                    description="Leak under kitchen sink."),
        ClaimRecord(id=2, claim_code="CL002", source_evidence_id=2, claimant="Property owner",
                    location="Balcony railing", condition_type="Rust", polarity="ABSENT",
                    description="Balcony railing is undamaged."),
    ]
    result = run_dapcr_analysis(evidence, claims)
    cats = {c["category"] for c in result["contradictions"]}
    assert "CONDITION_DISAGREEMENT" not in cats
    assert "STAKEHOLDER_DISAGREEMENT" not in cats
    assert "LOCATION_CONFLICT" not in cats
