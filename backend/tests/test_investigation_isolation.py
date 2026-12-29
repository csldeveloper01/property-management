"""Tests verifying strict investigation-level data isolation under a single property."""

import io
import os
import sys
import tempfile
from pathlib import Path

from reportlab.pdfgen import canvas

_TMP = tempfile.mkdtemp(prefix="dapcr_inv_iso_")
os.environ["DATA_DIR"] = _TMP
os.environ["SEED_SAMPLE_DATA"] = "true"
os.environ["SEED_DEMO_USERS"] = "true"

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from fastapi.testclient import TestClient
from app.main import app


def _pdf(text: str) -> bytes:
    buf = io.BytesIO()
    c = canvas.Canvas(buf)
    c.drawString(50, 750, text)
    c.save()
    return buf.getvalue()


def _login_admin(client: TestClient) -> dict:
    r = client.post("/api/v1/auth/login", json={"email": "admin@dapcr.io", "password": "AdminPass123!"})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def test_multi_investigation_strict_isolation():
    with TestClient(app) as client:
        h = _login_admin(client)

        # Create one property with two investigations
        p1 = client.post("/api/v1/properties", headers=h, json={
            "name": "Multi-Case Plaza",
            "address": "10 Isolation Blvd, Austin, TX",
            "property_type": "Apartment",
        }).json()["id"]

        p2 = client.post("/api/v1/properties", headers=h, json={
            "name": "Other Property",
            "address": "20 Separate St, Austin, TX",
            "property_type": "House",
        }).json()["id"]

        inv_a = client.post(f"/api/v1/properties/{p1}/investigations", headers=h, json={
            "title": "Investigation A — Bedroom Wall Crack",
        }).json()["id"]

        inv_b = client.post(f"/api/v1/properties/{p1}/investigations", headers=h, json={
            "title": "Investigation B — Kitchen Water Leak",
        }).json()["id"]

        # Upload evidence to Investigation A (conflicting owner vs tenant claims)
        ea1 = client.post(
            f"/api/v1/properties/{p1}/evidence", headers=h,
            files={"file": ("inv_a_tenant.pdf", _pdf("Inv A Tenant: bedroom wall cracked before move-in"), "application/pdf")},
            data={"evidence_category": "Complaint", "source_stakeholder": "Tenant", "investigation_id": str(inv_a)},
        ).json()["id"]
        ea2 = client.post(
            f"/api/v1/properties/{p1}/evidence", headers=h,
            files={"file": ("inv_a_owner.pdf", _pdf("Inv A Owner: bedroom wall undamaged before move-in"), "application/pdf")},
            data={"evidence_category": "Other", "source_stakeholder": "Property owner", "investigation_id": str(inv_a)},
        ).json()["id"]

        # Upload evidence to Investigation B (single kitchen leak claim)
        eb1 = client.post(
            f"/api/v1/properties/{p1}/evidence", headers=h,
            files={"file": ("inv_b_leak.pdf", _pdf("Inv B Tenant: kitchen sink leaking under cabinet"), "application/pdf")},
            data={"evidence_category": "Complaint", "source_stakeholder": "Tenant", "investigation_id": str(inv_b)},
        ).json()["id"]

        # Cross-property investigation attachment MUST be rejected (400)
        bad_prop = client.post(
            f"/api/v1/properties/{p2}/evidence", headers=h,
            files={"file": ("wrong_prop.pdf", _pdf("Cross property attempt"), "application/pdf")},
            data={"evidence_category": "Other", "source_stakeholder": "Tenant", "investigation_id": str(inv_a)},
        )
        assert bad_prop.status_code == 400

        # Claims strictly scoped to each investigation
        ca1 = client.post(f"/api/v1/properties/{p1}/claims", headers=h, json={
            "source_evidence_id": ea1, "investigation_id": inv_a,
            "claimant": "Tenant", "location": "Bedroom wall", "condition_type": "Wall crack",
            "polarity": "PRESENT", "description": "Bedroom wall was already cracked.",
        })
        assert ca1.status_code == 201
        ca2 = client.post(f"/api/v1/properties/{p1}/claims", headers=h, json={
            "source_evidence_id": ea2, "investigation_id": inv_a,
            "claimant": "Property owner", "location": "Bedroom wall", "condition_type": "Wall crack",
            "polarity": "ABSENT", "description": "Bedroom wall was undamaged.",
        })
        assert ca2.status_code == 201
        cb1 = client.post(f"/api/v1/properties/{p1}/claims", headers=h, json={
            "source_evidence_id": eb1, "investigation_id": inv_b,
            "claimant": "Tenant", "location": "Kitchen sink", "condition_type": "Leak",
            "polarity": "PRESENT", "description": "Kitchen sink is leaking.",
        })
        assert cb1.status_code == 201

        # Cross-investigation claim/evidence association MUST be rejected (400)
        cross_claim = client.post(f"/api/v1/properties/{p1}/claims", headers=h, json={
            "source_evidence_id": eb1, "investigation_id": inv_a,
            "claimant": "Tenant", "location": "Kitchen sink", "condition_type": "Leak",
            "polarity": "PRESENT", "description": "Attempted cross-investigation leak.",
        })
        assert cross_claim.status_code == 400

        # Run analysis on Investigation B first, then Investigation A
        res_b = client.post(f"/api/v1/properties/{p1}/analyze?investigation_id={inv_b}", headers=h).json()
        res_a = client.post(f"/api/v1/properties/{p1}/analyze?investigation_id={inv_a}", headers=h).json()

        assert res_a["events_count"] == 2
        assert res_b["events_count"] == 1
        assert res_a["contradictions_count"] >= 1

        # Verify Investigation B's results were NOT modified or wiped by running A
        tl_b = client.get(f"/api/v1/properties/{p1}/timeline?investigation_id={inv_b}", headers=h).json()
        tl_a = client.get(f"/api/v1/properties/{p1}/timeline?investigation_id={inv_a}", headers=h).json()
        assert len(tl_b) == 1
        assert tl_b[0]["location"] == "Kitchen sink"
        assert len(tl_a) == 2
        assert all(e["location"] == "Bedroom wall" for e in tl_a)

        # Verify cross-property query with inv_a is rejected (400)
        assert client.get(f"/api/v1/properties/{p2}/timeline?investigation_id={inv_a}", headers=h).status_code == 400

        # Verify investigation-scoped Dispute Report contains ONLY Investigation A's records
        rep_a = client.post(
            f"/api/v1/properties/{p1}/reports?investigation_id={inv_a}",
            headers=h,
            json={"title": "Investigation A Report"},
        )
        assert rep_a.status_code == 201
        snap_a = rep_a.json()["report_snapshot"]
        assert snap_a["investigation_summary"]["total_evidence"] == 2
        assert all(e["location"] == "Bedroom wall" for e in snap_a["reconstructed_timeline"])

        rep_b = client.post(
            f"/api/v1/properties/{p1}/reports?investigation_id={inv_b}",
            headers=h,
            json={"title": "Investigation B Report"},
        )
        assert rep_b.status_code == 201
        snap_b = rep_b.json()["report_snapshot"]
        assert snap_b["investigation_summary"]["total_evidence"] == 1
        assert snap_b["reconstructed_timeline"][0]["location"] == "Kitchen sink"
