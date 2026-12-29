"""End-to-end API integration tests for the authenticated DAPCR v2 backend."""

import io
import os
import sys
import tempfile
from pathlib import Path

from reportlab.pdfgen import canvas

_TMP = tempfile.mkdtemp(prefix="dapcr_v2_e2e_")
os.environ["DATA_DIR"] = _TMP
os.environ["SEED_SAMPLE_DATA"] = "true"
os.environ["SEED_DEMO_USERS"] = "true"

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from fastapi.testclient import TestClient
from app.main import app


def _make_pdf_bytes(lines):
    buf = io.BytesIO()
    c = canvas.Canvas(buf)
    y = 750
    for line in lines:
        c.drawString(50, y, line)
        y -= 20
    c.save()
    return buf.getvalue()


def test_full_end_to_end_authenticated_workflow():
    with TestClient(app) as client:
        # Health & system info
        h = client.get("/health")
        assert h.status_code == 200
        assert h.json()["status"] == "ok"

        info = client.get("/api/v1/system/info").json()
        assert "llm" in info and "ocr" in info and "cv" in info

        # Sign in as Administrator
        login = client.post("/api/v1/auth/login", json={
            "email": "admin@dapcr.io",
            "password": "AdminPass123!",
        })
        assert login.status_code == 200
        headers = {"Authorization": f"Bearer {login.json()['access_token']}"}

        # Seeded sample dataset verification
        dash = client.get("/api/v1/dashboard/summary", headers=headers)
        assert dash.status_code == 200
        ds = dash.json()
        assert ds["total_properties"] >= 1
        assert ds["total_evidence"] >= 5
        assert ds["detected_contradictions"] >= 1

        props = client.get("/api/v1/properties", headers=headers).json()
        assert any("Greenwood Residency" in p["name"] for p in props)
        seed_prop_id = next(p["id"] for p in props if "Greenwood Residency" in p["name"])

        # Seeded unknown date remains null
        seed_tl = client.get(f"/api/v1/properties/{seed_prop_id}/timeline", headers=headers).json()
        assert any(e["is_date_unknown"] and e["event_date"] is None for e in seed_tl)

        # 1. Create a new property
        r = client.post("/api/v1/properties", headers=headers, json={
            "name": "Oakwood Terrace — Unit 12",
            "address": "12 Oakwood Lane, Denver, CO",
            "property_type": "Townhouse",
            "description": "End-to-end automated test case.",
        })
        assert r.status_code == 201
        pid = r.json()["id"]

        # 2. Upload evidence PDF
        pdf1 = _make_pdf_bytes([
            "Tenant Statement - January 3, 2025",
            "The ceiling stain in the living room existed before move-in.",
        ])
        up1 = client.post(
            f"/api/v1/properties/{pid}/evidence",
            headers=headers,
            files={"file": ("tenant_ceiling.pdf", pdf1, "application/pdf")},
            data={
                "evidence_category": "Complaint",
                "source_stakeholder": "Tenant",
                "description": "Tenant claims ceiling stain pre-dated occupancy.",
                "claimed_event_date": "2025-01-03",
            },
        )
        assert up1.status_code == 201
        ev1_id = up1.json()["id"]

        # 3. Extract PDF text
        ext1 = client.post(f"/api/v1/evidence/{ev1_id}/extract", headers=headers)
        assert ext1.status_code == 200
        assert ext1.json()["processing_status"] == "EXTRACTED"
        assert "ceiling stain" in ext1.json()["extraction"]["raw_text"].lower()

        # Upload second evidence PDF (unknown date omitted)
        pdf2 = _make_pdf_bytes([
            "Owner Statement",
            "The living room ceiling was undamaged before move-in.",
        ])
        up2 = client.post(
            f"/api/v1/properties/{pid}/evidence",
            headers=headers,
            files={"file": ("owner_ceiling.pdf", pdf2, "application/pdf")},
            data={
                "evidence_category": "Other",
                "source_stakeholder": "Property owner",
                "description": "Owner claims living room ceiling was undamaged.",
            },
        )
        assert up2.status_code == 201
        assert up2.json()["claimed_event_date"] is None
        ev2_id = up2.json()["id"]

        # 4. Create structured claims
        assert client.post(f"/api/v1/properties/{pid}/claims", headers=headers, json={
            "source_evidence_id": ev1_id,
            "claimant": "Tenant",
            "location": "Living room ceiling",
            "condition_type": "Water stain",
            "polarity": "PRESENT",
            "description": "Ceiling stain existed before occupancy.",
            "claimed_event_date": "2025-01-03",
        }).status_code == 201

        assert client.post(f"/api/v1/properties/{pid}/claims", headers=headers, json={
            "source_evidence_id": ev2_id,
            "claimant": "Property owner",
            "location": "Living room ceiling",
            "condition_type": "Water stain",
            "polarity": "ABSENT",
            "description": "Living room ceiling was undamaged before occupancy.",
        }).status_code == 201

        # 5-9. Run DAPCR analysis engine
        an = client.post(f"/api/v1/properties/{pid}/analyze", headers=headers)
        assert an.status_code == 200
        an_data = an.json()
        assert an_data["contradictions_count"] >= 1
        assert an_data["relationships_count"] >= 1
        assert an_data["events_count"] == 2
        assert an_data["recommendations_count"] >= 1

        # 10. Generate & download PDF dispute report
        rep = client.post(f"/api/v1/properties/{pid}/reports", headers=headers, json={"title": "E2E Dispute Report"})
        assert rep.status_code == 201
        rep_id = rep.json()["id"]
        assert "does not establish legal responsibility" in rep.json()["disclaimer"]

        pdf_resp = client.get(f"/api/v1/reports/{rep_id}/download", headers=headers)
        assert pdf_resp.status_code == 200
        assert pdf_resp.headers["content-type"] == "application/pdf"
        assert pdf_resp.content.startswith(b"%PDF")

        # Archive property
        arch = client.delete(f"/api/v1/properties/{pid}", headers=headers)
        assert arch.status_code == 200
        assert arch.json()["status"] == "ARCHIVED"
