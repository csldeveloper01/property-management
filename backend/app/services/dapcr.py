"""
DAPCR — Disagreement-Aware Property Condition Reconstruction Engine (Simplified, Explainable MVP).

Pure Python module with NO FastAPI or database dependencies so it can be unit-tested independently.

Processing Stages:
  1. Evidence normalisation
  2. Claim grouping
  3. Evidence relationship analysis
  4. Contradiction detection
  5. Chronological reconstruction
  6. Event support assessment
  7. Uncertainty explanation (qualitative LOW / MEDIUM / HIGH — NOT statistical probabilities)
  8. Additional evidence recommendation
"""

from __future__ import annotations

import re
from collections import defaultdict
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple


# -------------------- Pure Input Dataclasses --------------------

@dataclass
class EvidenceRecord:
    id: int
    evidence_code: str
    original_filename: str
    evidence_category: str
    source_stakeholder: str
    description: str = ""
    claimed_event_date: Optional[str] = None
    date_label: Optional[str] = None
    processing_status: str = "UPLOADED"
    extracted_text: str = ""
    manual_observations: str = ""
    tags: List[str] = field(default_factory=list)


@dataclass
class ClaimRecord:
    id: int
    claim_code: str
    source_evidence_id: int
    claimant: str
    location: str
    condition_type: str
    polarity: str  # PRESENT, ABSENT, REPAIRED, UNKNOWN
    description: str
    claimed_event_date: Optional[str] = None
    date_label: Optional[str] = None


# -------------------- Normalisation Helpers --------------------

_POLARITY_ABSENT_TERMS = (
    "undamaged", "no crack", "no damage", "no defect", "intact", "good condition",
    "unbroken", "absent", "not present", "free of damage", "no visible damage",
)
_POLARITY_REPAIRED_TERMS = (
    "repaired", "repair of", "fixed", "patched", "restored", "maintenance invoice",
    "rectified", "remediated",
)
_POLARITY_PRESENT_TERMS = (
    "crack", "cracked", "damage", "damaged", "visible crack", "leak", "stain",
    "mold", "mould", "damp", "hole", "broken", "defect", "peeling",
)
_MISSING_PHOTO_TERMS = (
    "missing", "not attached", "unavailable", "no photograph", "photo missing",
    "photograph is missing", "without photograph", "lacks photograph",
)


def _norm_text(value: str | None) -> str:
    if not value:
        return ""
    cleaned = re.sub(r"[^a-z0-9\s]", " ", value.lower())
    return re.sub(r"\s+", " ", cleaned).strip()


def _infer_polarity(declared_polarity: str, description: str) -> str:
    if declared_polarity in ("PRESENT", "ABSENT", "REPAIRED"):
        return declared_polarity
    low = _norm_text(description)
    if any(t in low for t in _POLARITY_ABSENT_TERMS):
        return "ABSENT"
    if any(t in low for t in _POLARITY_REPAIRED_TERMS):
        return "REPAIRED"
    if any(t in low for t in _POLARITY_PRESENT_TERMS):
        return "PRESENT"
    return "UNKNOWN"


def _normalise_location(location: str) -> str:
    norm = _norm_text(location)
    # Remove trivial articles/prepositions so "the bedroom wall" == "bedroom wall"
    tokens = [t for t in norm.split() if t not in ("the", "a", "an", "of", "in", "on", "at")]
    return " ".join(tokens)


def _normalise_condition(condition_type: str) -> str:
    norm = _norm_text(condition_type)
    # Basic stem alignment for common nouns
    norm = norm.replace("cracks", "crack").replace("stains", "stain").replace("leaks", "leak")
    norm = norm.replace("defects", "defect").replace("damages", "damage")
    tokens = [t for t in norm.split() if t not in ("the", "a", "an", "of", "issue", "report")]
    return " ".join(tokens)


def _date_sort_key(date_str: Optional[str]) -> Tuple[int, str]:
    """Known ISO dates sort chronologically; unknown dates stay separated at the end."""
    if date_str and re.match(r"^\d{4}-\d{2}-\d{2}$", date_str):
        return (0, date_str)
    return (1, "9999-99-99")


def _display_date(date_str: Optional[str], date_label: Optional[str]) -> str:
    if date_label:
        return f"{date_label} ({date_str})" if date_str and date_label != date_str else date_label
    if date_str:
        return date_str
    return "Unknown date"


def _is_owner_tenant_pair(a: str, b: str) -> bool:
    pair = {_norm_text(a), _norm_text(b)}
    has_owner = any("owner" in s or "landlord" in s for s in pair)
    has_tenant = any("tenant" in s or "occupant" in s for s in pair)
    return has_owner and has_tenant


def _has_missing_photo_note(ev: EvidenceRecord) -> bool:
    combined = _norm_text(f"{ev.description} {ev.extracted_text} {ev.manual_observations}")
    return any(term in combined for term in _MISSING_PHOTO_TERMS)


# -------------------- Main DAPCR Pipeline --------------------

def run_dapcr_analysis(
    evidence_list: List[EvidenceRecord],
    claim_list: List[ClaimRecord],
) -> Dict[str, Any]:
    """
    Execute the deterministic 8-stage DAPCR pipeline and return structured, explainable results.
    """
    stage_summary: List[Dict[str, Any]] = []

    # STAGE 1: Evidence normalisation
    ev_by_id: Dict[int, EvidenceRecord] = {}
    normalised_ev_text: Dict[int, str] = {}
    for ev in evidence_list:
        ev_by_id[ev.id] = ev
        normalised_ev_text[ev.id] = _norm_text(
            f"{ev.description} {ev.extracted_text} {ev.manual_observations} {' '.join(ev.tags or [])}"
        )
    stage_summary.append({
        "stage": 1,
        "name": "Evidence normalisation",
        "detail": f"Normalised {len(evidence_list)} evidence record(s) without fabricating missing dates.",
    })

    # STAGE 2: Claim grouping (by normalised location + condition_type)
    normalised_claims: List[Dict[str, Any]] = []
    groups: Dict[Tuple[str, str], List[Dict[str, Any]]] = defaultdict(list)

    for c in claim_list:
        ev = ev_by_id.get(c.source_evidence_id)
        loc_key = _normalise_location(c.location)
        cond_key = _normalise_condition(c.condition_type)
        polarity = _infer_polarity(c.polarity, c.description)
        effective_date = c.claimed_event_date or (ev.claimed_event_date if ev else None)
        effective_label = c.date_label or (ev.date_label if ev else None)

        nc = {
            "claim": c,
            "evidence": ev,
            "loc_key": loc_key,
            "cond_key": cond_key,
            "polarity": polarity,
            "effective_date": effective_date,
            "effective_label": effective_label,
            "is_date_unknown": effective_date is None,
        }
        normalised_claims.append(nc)
        groups[(loc_key, cond_key)].append(nc)

    stage_summary.append({
        "stage": 2,
        "name": "Claim grouping",
        "detail": f"Grouped {len(claim_list)} structured claim(s) into {len(groups)} location/condition group(s).",
    })

    # STAGE 3 & 4: Evidence relationship analysis + Contradiction detection
    relationships: List[Dict[str, Any]] = []
    contradictions: List[Dict[str, Any]] = []
    rel_dedup = set()
    contra_dedup = set()

    def add_rel(
        source_type: str,
        source_id: int,
        target_type: Optional[str],
        target_id: Optional[int],
        rel_type: str,
        explanation: str,
    ):
        key = (source_type, source_id, target_type, target_id, rel_type)
        if key in rel_dedup:
            return
        rel_dedup.add(key)
        relationships.append({
            "source_type": source_type,
            "source_id": source_id,
            "target_type": target_type,
            "target_id": target_id,
            "relationship_type": rel_type,
            "explanation": explanation,
        })

    def add_contra(
        category: str,
        severity: str,
        title: str,
        explanation: str,
        claim_ids: List[int],
        evidence_ids: List[int],
        location: Optional[str],
        condition_type: Optional[str],
    ):
        key = (category, tuple(sorted(set(claim_ids))), tuple(sorted(set(evidence_ids))))
        if key in contra_dedup:
            return
        contra_dedup.add(key)
        code = f"C{len(contradictions) + 1:03d}"
        contradictions.append({
            "contradiction_code": code,
            "category": category,
            "severity": severity,
            "title": title,
            "explanation": explanation,
            "claim_ids": sorted(set(claim_ids)),
            "evidence_ids": sorted(set(evidence_ids)),
            "location": location,
            "condition_type": condition_type,
            "resolution_status": "OPEN",
        })

    # First, link each claim to its own source evidence accurately
    for nc in normalised_claims:
        c: ClaimRecord = nc["claim"]
        ev: Optional[EvidenceRecord] = nc["evidence"]
        if not ev:
            continue
        if ev.evidence_category.lower() in ("repair invoice", "maintenance record") or nc["polarity"] == "REPAIRED":
            add_rel(
                "evidence", ev.id, "claim", c.id, "DOCUMENTS_REPAIR",
                f"{ev.evidence_code} ({ev.evidence_category}) documents repair/maintenance activity related to claim {c.claim_code}.",
            )
        elif _has_missing_photo_note(ev):
            add_rel(
                "evidence", ev.id, "claim", c.id, "INSUFFICIENT",
                f"{ev.evidence_code} references an inspection but notes missing photographic evidence for '{c.location}'.",
            )
        else:
            add_rel(
                "evidence", ev.id, "claim", c.id, "SUPPORTS",
                f"{ev.evidence_code} ({ev.source_stakeholder}) is the direct source record asserting claim {c.claim_code}.",
            )

    # Pairwise comparisons within the same (location, condition_type) group
    for (loc_key, cond_key), group_items in groups.items():
        if not group_items:
            continue
        display_loc = group_items[0]["claim"].location
        display_cond = group_items[0]["claim"].condition_type

        for i in range(len(group_items)):
            for j in range(i + 1, len(group_items)):
                a = group_items[i]
                b = group_items[j]
                ca: ClaimRecord = a["claim"]
                cb: ClaimRecord = b["claim"]
                eva: Optional[EvidenceRecord] = a["evidence"]
                evb: Optional[EvidenceRecord] = b["evidence"]

                ev_ids = [x for x in (ca.source_evidence_id, cb.source_evidence_id) if x is not None]

                # 1. Conflicting condition descriptions (PRESENT vs ABSENT)
                if {a["polarity"], b["polarity"]} == {"PRESENT", "ABSENT"}:
                    owner_tenant = _is_owner_tenant_pair(ca.claimant, cb.claimant)
                    severity = "HIGH"
                    add_rel(
                        "claim", ca.id, "claim", cb.id, "CONTRADICTS",
                        f"{ca.claim_code} ({ca.claimant}: {a['polarity']}) conflicts with "
                        f"{cb.claim_code} ({cb.claimant}: {b['polarity']}) regarding {display_cond} at {display_loc}.",
                    )
                    if eva and evb and eva.id != evb.id:
                        add_rel(
                            "evidence", eva.id, "evidence", evb.id, "CONTRADICTS",
                            f"{eva.evidence_code} and {evb.evidence_code} present opposing statements on {display_cond} at {display_loc}.",
                        )

                    add_contra(
                        category="CONDITION_DISAGREEMENT",
                        severity=severity,
                        title=f"Conflicting condition claims for {display_loc} ({display_cond})",
                        explanation=(
                            f"{ca.claimant} ({ca.claim_code}) states: \"{ca.description}\" "
                            f"while {cb.claimant} ({cb.claim_code}) states: \"{cb.description}\". "
                            f"These statements assert opposite conditions ({a['polarity']} vs {b['polarity']}) "
                            f"for the same location ('{display_loc}') and condition type ('{display_cond}')."
                        ),
                        claim_ids=[ca.id, cb.id],
                        evidence_ids=ev_ids,
                        location=display_loc,
                        condition_type=display_cond,
                    )

                    # Also record explicit Owner vs Tenant disagreement if applicable
                    if owner_tenant:
                        add_contra(
                            category="STAKEHOLDER_DISAGREEMENT",
                            severity="HIGH",
                            title=f"Owner vs. Tenant disagreement on {display_loc}",
                            explanation=(
                                f"Direct dispute between {ca.claimant} and {cb.claimant} over {display_cond} "
                                f"at {display_loc}. Neither claim can be collapsed into an uncontested fact "
                                f"without independent dated verification."
                            ),
                            claim_ids=[ca.id, cb.id],
                            evidence_ids=ev_ids,
                            location=display_loc,
                            condition_type=display_cond,
                        )

                # 2. Same polarity corroboration (only if distinct evidence records)
                elif a["polarity"] == b["polarity"] and a["polarity"] in ("PRESENT", "ABSENT"):
                    if ca.source_evidence_id != cb.source_evidence_id:
                        add_rel(
                            "claim", ca.id, "claim", cb.id, "SUPPORTS",
                            f"{ca.claim_code} and {cb.claim_code} both indicate {a['polarity']} for {display_cond} at {display_loc}.",
                        )

                # 3. Repair relationship to condition claims
                elif "REPAIRED" in (a["polarity"], b["polarity"]):
                    rep = a if a["polarity"] == "REPAIRED" else b
                    other = b if a["polarity"] == "REPAIRED" else a
                    add_rel(
                        "claim", rep["claim"].id, "claim", other["claim"].id, "DOCUMENTS_REPAIR",
                        f"Repair record claim {rep['claim'].claim_code} relates to {display_cond} at {display_loc} "
                        f"referenced by {other['claim'].claim_code}.",
                    )

                # 4. Conflicting event dates on claims describing repair vs presence or same condition with large gap
                da = a["effective_date"]
                db = b["effective_date"]
                if da and db and da != db:
                    if {a["polarity"], b["polarity"]} == {"REPAIRED", "PRESENT"}:
                        add_contra(
                            category="DATE_CONFLICT",
                            severity="MEDIUM",
                            title=f"Conflicting event dates for {display_loc} ({display_cond})",
                            explanation=(
                                f"{ca.claim_code} is dated {_display_date(da, a['effective_label'])} "
                                f"while {cb.claim_code} is dated {_display_date(db, b['effective_label'])} "
                                f"for {display_cond} at {display_loc}. Sequence of damage versus repair requires verification."
                            ),
                            claim_ids=[ca.id, cb.id],
                            evidence_ids=ev_ids,
                            location=display_loc,
                            condition_type=display_cond,
                        )
                    elif a["polarity"] == "ABSENT" and b["polarity"] == "PRESENT" and da > db:
                        add_contra(
                            category="DATE_CONFLICT",
                            severity="MEDIUM",
                            title=f"Chronological tension: undamaged claim dated after damage claim",
                            explanation=(
                                f"{ca.claim_code} (ABSENT) is dated {_display_date(da, a['effective_label'])} "
                                f"which is later than {cb.claim_code} (PRESENT) dated {_display_date(db, b['effective_label'])}."
                            ),
                            claim_ids=[ca.id, cb.id],
                            evidence_ids=ev_ids,
                            location=display_loc,
                            condition_type=display_cond,
                        )

        # 5. Flag uncorroborated single-source repair/damage claims or missing dates
        if len(group_items) == 1:
            only = group_items[0]
            oc: ClaimRecord = only["claim"]
            add_rel(
                "claim", oc.id, None, None, "INSUFFICIENT",
                f"{oc.claim_code} has no corroborating evidence from another independent source.",
            )
            add_contra(
                category="UNCORROBORATED_CLAIM",
                severity="LOW",
                title=f"Uncorroborated claim at {display_loc} ({display_cond})",
                explanation=(
                    f"Only a single claim ({oc.claim_code} by {oc.claimant}) addresses {display_cond} "
                    f"at {display_loc}. Additional independent evidence is needed."
                ),
                claim_ids=[oc.id],
                evidence_ids=[oc.source_evidence_id],
                location=display_loc,
                condition_type=display_cond,
            )

    # Check for LOCATION_CONFLICT across same condition type when one is a broad/different location phrasing
    by_condition: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    for nc in normalised_claims:
        by_condition[nc["cond_key"]].append(nc)

    for cond_key, items in by_condition.items():
        distinct_locs = sorted({i["loc_key"] for i in items if i["loc_key"]})
        if len(distinct_locs) > 1:
            # Only flag if location strings share at least one meaningful word (potential mismatch, not unrelated rooms)
            for i in range(len(distinct_locs)):
                for j in range(i + 1, len(distinct_locs)):
                    wa = set(distinct_locs[i].split())
                    wb = set(distinct_locs[j].split())
                    if wa & wb and wa != wb:
                        rel_claims = [x for x in items if x["loc_key"] in (distinct_locs[i], distinct_locs[j])]
                        add_contra(
                            category="LOCATION_CONFLICT",
                            severity="MEDIUM",
                            title=f"Potential location discrepancy for {items[0]['claim'].condition_type}",
                            explanation=(
                                f"Related claims reference slightly different locations "
                                f"('{distinct_locs[i]}' vs '{distinct_locs[j]}') for the same condition type."
                            ),
                            claim_ids=[x["claim"].id for x in rel_claims],
                            evidence_ids=[x["claim"].source_evidence_id for x in rel_claims],
                            location=f"{distinct_locs[i]} / {distinct_locs[j]}",
                            condition_type=items[0]["claim"].condition_type,
                        )

    stage_summary.append({
        "stage": 3,
        "name": "Evidence relationship analysis",
        "detail": f"Generated {len(relationships)} explainable relationship link(s).",
    })
    stage_summary.append({
        "stage": 4,
        "name": "Contradiction detection",
        "detail": f"Detected {len(contradictions)} potential contradiction(s) using deterministic rules.",
    })

    # STAGE 5, 6, 7: Chronological reconstruction, Event support assessment, Uncertainty explanation
    events: List[Dict[str, Any]] = []
    # Keep contradictory claims visible as separate events so disagreements are NEVER collapsed
    # into a single uncontested fact.
    group_contradiction_map: Dict[Tuple[str, str], List[Dict[str, Any]]] = defaultdict(list)
    for contra in contradictions:
        if contra["category"] in ("CONDITION_DISAGREEMENT", "STAKEHOLDER_DISAGREEMENT", "DATE_CONFLICT"):
            key = (_normalise_location(contra["location"]), _normalise_condition(contra["condition_type"]))
            group_contradiction_map[key].append(contra)

    sorted_claims = sorted(
        normalised_claims,
        key=lambda x: (_date_sort_key(x["effective_date"]), x["claim"].id),
    )

    for nc in sorted_claims:
        c: ClaimRecord = nc["claim"]
        ev: Optional[EvidenceRecord] = nc["evidence"]
        gkey = (nc["loc_key"], nc["cond_key"])
        group_items = groups[gkey]

        # Supporting vs contradicting evidence IDs for this claim
        supp_ids: List[int] = [c.source_evidence_id]
        contra_ids: List[int] = []
        for other in group_items:
            if other["claim"].id == c.id:
                continue
            if {nc["polarity"], other["polarity"]} == {"PRESENT", "ABSENT"}:
                contra_ids.append(other["claim"].source_evidence_id)
            elif nc["polarity"] == other["polarity"] and nc["polarity"] in ("PRESENT", "ABSENT"):
                supp_ids.append(other["claim"].source_evidence_id)
        supp_ids = sorted(set(supp_ids))
        contra_ids = sorted(set(contra_ids))

        # Check if source evidence notes missing photo or is unverified inspection
        missing_photo = bool(ev and _has_missing_photo_note(ev))
        is_repair = nc["polarity"] == "REPAIRED" or (
            ev is not None and ev.evidence_category.lower() in ("repair invoice", "maintenance record")
        )
        is_unknown_date = nc["is_date_unknown"]

        # Deterministic Event Support Status
        if contra_ids:
            status = "CONTRADICTED"
            status_explanation = (
                f"Directly contradicted by {len(contra_ids)} opposing evidence record(s) "
                f"for '{c.location}' ({c.condition_type}). Preserved as contested."
            )
        elif missing_photo or is_unknown_date or (is_repair and len(supp_ids) == 1 and is_unknown_date):
            status = "UNVERIFIED"
            reasons = []
            if missing_photo:
                reasons.append("referenced inspection photograph is missing")
            if is_unknown_date:
                reasons.append("event date is unknown")
            status_explanation = (
                f"Cannot be verified independently because " + " and ".join(reasons) + "."
            )
        elif len(supp_ids) >= 2:
            status = "SUPPORTED"
            status_explanation = (
                f"Supported by {len(supp_ids)} corroborating evidence record(s) with no direct contradictions detected."
            )
        else:
            status = "PARTIALLY_SUPPORTED"
            status_explanation = (
                "Supported by a single traceable source record, but lacks independent corroboration from a second source."
            )

        # Qualitative Uncertainty Assessment (NOT Bayesian probabilities)
        factors = {
            "evidence_completeness": "Low" if missing_photo else ("Moderate" if len(supp_ids) == 1 else "Good"),
            "supporting_evidence_count": len(supp_ids),
            "conflicting_evidence_count": len(contra_ids),
            "date_reliability": "Unknown (no date provided)" if is_unknown_date else "Claimed/Documented date present",
            "source_traceability": f"Linked to {ev.evidence_code}" if ev else "Missing source link",
        }
        uncertainty_reasons: List[str] = []
        if contra_ids:
            uncertainty_reasons.append("conflicting stakeholder claims exist")
        if is_unknown_date:
            uncertainty_reasons.append("event date is unknown and cannot be placed chronologically")
        if missing_photo:
            uncertainty_reasons.append("underlying photographic documentation is reported missing")
        if len(supp_ids) < 2 and not contra_ids:
            uncertainty_reasons.append("only one supporting evidence source is currently available")

        if contra_ids or is_unknown_date or missing_photo:
            uncertainty_level = "HIGH"
        elif len(supp_ids) == 1:
            uncertainty_level = "MEDIUM"
        else:
            uncertainty_level = "LOW"

        if uncertainty_reasons:
            uncertainty_explanation = (
                f"{uncertainty_level.title()} uncertainty (qualitative indicator): "
                + "; ".join(uncertainty_reasons)
                + ". This is a rule-based assessment, not a statistical probability."
            )
        else:
            uncertainty_explanation = (
                "Low uncertainty (qualitative indicator): multiple traceable records align with dated provenance "
                "and no conflicts were detected. This is a rule-based assessment, not a statistical probability."
            )

        events.append({
            "event_code": f"EV{len(events) + 1:03d}",
            "title": f"{c.claimant}: {c.condition_type} ({c.location})",
            "description": c.description,
            "location": c.location,
            "condition_type": c.condition_type,
            "event_date": nc["effective_date"],
            "date_label": nc["effective_label"],
            "is_date_unknown": is_unknown_date,
            "status": status,
            "uncertainty_level": uncertainty_level,
            "uncertainty_explanation": uncertainty_explanation,
            "uncertainty_factors": factors,
            "supporting_evidence_ids": supp_ids,
            "contradicting_evidence_ids": contra_ids,
            "related_claim_ids": [c.id],
            "explanation": status_explanation,
        })

    known_count = sum(1 for e in events if not e["is_date_unknown"])
    unknown_count = sum(1 for e in events if e["is_date_unknown"])
    stage_summary.append({
        "stage": 5,
        "name": "Chronological reconstruction",
        "detail": f"Reconstructed {known_count} dated event(s) and kept {unknown_count} unknown-date event(s) separated.",
    })
    stage_summary.append({
        "stage": 6,
        "name": "Event support assessment",
        "detail": "Assigned SUPPORTED / PARTIALLY_SUPPORTED / CONTRADICTED / UNVERIFIED using deterministic rules.",
    })
    stage_summary.append({
        "stage": 7,
        "name": "Uncertainty explanation",
        "detail": "Computed qualitative LOW / MEDIUM / HIGH uncertainty indicators with factor-level explanations.",
    })

    # STAGE 8: Additional evidence recommendations (rule-based)
    recommendations: List[Dict[str, Any]] = []
    rec_dedup = set()

    def add_rec(
        suggested_type: str,
        related_claim_ids: List[int],
        related_event_code: Optional[str],
        priority: str,
        reason: str,
        expected_relevance: str,
    ):
        key = (suggested_type, tuple(sorted(set(related_claim_ids))))
        if key in rec_dedup:
            return
        rec_dedup.add(key)
        recommendations.append({
            "recommendation_code": f"R{len(recommendations) + 1:03d}",
            "suggested_evidence_type": suggested_type,
            "related_claim_ids": sorted(set(related_claim_ids)),
            "related_event_code": related_event_code,
            "priority": priority,
            "reason": reason,
            "expected_relevance": expected_relevance,
        })

    # Rule A: Missing initial inspection photographs
    for ev in evidence_list:
        if _has_missing_photo_note(ev):
            related = [nc["claim"].id for nc in normalised_claims if nc["claim"].source_evidence_id == ev.id]
            ev_code = next((e["event_code"] for e in events if related and related[0] in e["related_claim_ids"]), None)
            add_rec(
                suggested_type="Dated initial inspection photographs",
                related_claim_ids=related,
                related_event_code=ev_code,
                priority="HIGH",
                reason=f"Evidence {ev.evidence_code} indicates an initial inspection occurred, but the relevant photograph is missing.",
                expected_relevance=(
                    "If available, dated baseline photographs may help verify whether the condition existed before occupancy. "
                    "(Availability is not guaranteed.)"
                ),
            )

    # Rule B: Conflicting condition descriptions -> independent / subsequent inspection
    for contra in contradictions:
        if contra["category"] == "CONDITION_DISAGREEMENT":
            ev_code = next(
                (e["event_code"] for e in events if any(cid in e["related_claim_ids"] for cid in contra["claim_ids"])),
                None,
            )
            add_rec(
                suggested_type="Subsequent independent inspection report",
                related_claim_ids=contra["claim_ids"],
                related_event_code=ev_code,
                priority="HIGH",
                reason=f"Unresolved condition disagreement ({contra['contradiction_code']}) regarding {contra.get('location')}.",
                expected_relevance=(
                    "An objective third-party inspection may assess current condition severity, age indicators, and consistency "
                    "with stakeholder accounts. (Availability is not guaranteed.)"
                ),
            )
        elif contra["category"] == "DATE_CONFLICT":
            add_rec(
                suggested_type="Original dated maintenance records",
                related_claim_ids=contra["claim_ids"],
                related_event_code=None,
                priority="HIGH",
                reason=f"Conflicting event dates detected ({contra['contradiction_code']}).",
                expected_relevance=(
                    "Original work orders, signed service tickets, or timestamped logs may clarify the chronological order. "
                    "(Availability is not guaranteed.)"
                ),
            )

    # Rule C: Unknown repair / maintenance invoice date -> dated maintenance logs
    for ev in evidence_list:
        if ev.evidence_category.lower() in ("repair invoice", "maintenance record") and not ev.claimed_event_date:
            related = [nc["claim"].id for nc in normalised_claims if nc["claim"].source_evidence_id == ev.id]
            ev_code = next((e["event_code"] for e in events if related and related[0] in e["related_claim_ids"]), None)
            add_rec(
                suggested_type="Dated repair invoice or maintenance log",
                related_claim_ids=related,
                related_event_code=ev_code,
                priority="HIGH",
                reason=f"Maintenance/repair evidence {ev.evidence_code} has an unknown event date, preventing chronological placement.",
                expected_relevance=(
                    "A dated receipt, contractor dispatch log, or payment record could establish whether repair happened "
                    "before or after the reported condition. (Availability is not guaranteed.)"
                ),
            )

    # Rule D: Unverified or contradicted claims lacking physical verification
    for e in events:
        if e["status"] in ("UNVERIFIED", "CONTRADICTED"):
            has_phys = any(
                "independent inspection" in r["suggested_evidence_type"].lower()
                and set(e["related_claim_ids"]).issubset(set(r["related_claim_ids"]))
                for r in recommendations
            )
            if not has_phys:
                add_rec(
                    suggested_type="Physical verification by qualified inspector",
                    related_claim_ids=e["related_claim_ids"],
                    related_event_code=e["event_code"],
                    priority="MEDIUM",
                    reason=f"Event {e['event_code']} is currently {e['status']} with {e['uncertainty_level']} uncertainty.",
                    expected_relevance=(
                        "Direct physical verification could reduce uncertainty regarding current damage extent. "
                        "(Availability is not guaranteed.)"
                    ),
                )

    stage_summary.append({
        "stage": 8,
        "name": "Additional evidence recommendation",
        "detail": f"Generated {len(recommendations)} rule-based evidence recommendation(s).",
    })

    return {
        "stage_summary": stage_summary,
        "events": events,
        "relationships": relationships,
        "contradictions": contradictions,
        "recommendations": recommendations,
    }
