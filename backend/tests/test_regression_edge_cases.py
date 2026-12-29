"""Regression tests for edge cases: duplicates, corrupt uploads, 404s, and repeated analysis idempotency."""

import io
import os
import sys
import tempfile
from pathlib import Path

from reportlab.pdfgen import canvas

_TMP = tempfile.mkdtemp(prefix="dapcr_reg_")
os.environ["DATA_DIR"] = _TMP
os.environ["SEED_SAMPLE_DATA"] = "true"
os.environ["SEED_DEMO_USERS"] = "true"

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from fastapi.testclient import TestClient
from app.main import app


def _make_pdf_bytes(text: str) -> bytes:
    buf = io.BytesIO()
    c = canvas.Canvas(buf)
    c.drawString(50, 750, text)
    c.save()
    return buf.getvalue()


def _auth_headers(client: TestClient) -> dict:
    r = client.post("/api/v1/auth/login", json={"email": "admin@dapcr.io", "password": "AdminPass123!"})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def test_corrupt_unsupported_duplicate_uploads_and_404s():
    with TestClient(app) as client:
        headers = _auth_headers(client)

        # Create clean property
        prop = client.post("/api/v1/properties", headers=headers, json={
            "name": "Regression Test Property",
            "address": "100 Audit Way, Austin, TX",
            "property_type": "Apartment",
        })
        assert prop.status_code == 201
        pid = prop.json()["id"]

        # 1. Corrupt PDF (non-PDF bytes with .pdf extension) -> 400
        bad_pdf = client.post(
            f"/api/v1/properties/{pid}/evidence",
            headers=headers,
            files={"file": ("corrupt.pdf", b"not-a-real-pdf-file", "application/pdf")},
            data={"evidence_category": "Inspection report", "source_stakeholder": "Inspector"},
        )
        assert bad_pdf.status_code == 400

        # 2. Unsupported extension -> 400
        bad_ext = client.post(
            f"/api/v1/properties/{pid}/evidence",
            headers=headers,
            files={"file": ("malware.exe", b"MZ\x90\x00", "application/octet-stream")},
            data={"evidence_category": "Other", "source_stakeholder": "Other"},
        )
        assert bad_ext.status_code == 400

        # 3. Empty file -> 400
        empty_f = client.post(
            f"/api/v1/properties/{pid}/evidence",
            headers=headers,
            files={"file": ("empty.pdf", b"", "application/pdf")},
            data={"evidence_category": "Other", "source_stakeholder": "Other"},
        )
        assert empty_f.status_code == 400

        # 4. Valid PDF upload -> 201 with SHA-256 checksum
        pdf_bytes = _make_pdf_bytes("Regression evidence statement: crack on kitchen wall.")
        ok_up = client.post(
            f"/api/v1/properties/{pid}/evidence",
            headers=headers,
            files={"file": ("kitchen.pdf", pdf_bytes, "application/pdf")},
            data={"evidence_category": "Complaint", "source_stakeholder": "Tenant"},
        )
        assert ok_up.status_code == 201
        assert ok_up.json().get("sha256_checksum")

        # 5. Duplicate upload to SAME property -> 409 Conflict
        dup_up = client.post(
            f"/api/v1/properties/{pid}/evidence",
            headers=headers,
            files={"file": ("kitchen_copy.pdf", pdf_bytes, "application/pdf")},
            data={"evidence_category": "Complaint", "source_stakeholder": "Tenant"},
        )
        assert dup_up.status_code == 409

        # 6. Missing resources -> 404
        assert client.get("/api/v1/properties/999999", headers=headers).status_code == 404
        assert client.get("/api/v1/evidence/999999", headers=headers).status_code == 404
        assert client.get("/api/v1/reports/999999", headers=headers).status_code == 404
        assert client.post(
            "/api/v1/properties/999999/investigations",
            headers=headers,
            json={"title": "Orphaned Case"},
        ).status_code == 404


def test_repeated_dapcr_analysis_is_idempotent():
    with TestClient(app) as client:
        headers = _auth_headers(client)
        props = client.get("/api/v1/properties", headers=headers).json()
        pid = props[0]["id"]

        run1 = client.post(f"/api/v1/properties/{pid}/analyze", headers=headers).json()
        run2 = client.post(f"/api/v1/properties/{pid}/analyze", headers=headers).json()

        assert run1["events_count"] == run2["events_count"]
        assert run1["contradictions_count"] == run2["contradictions_count"]
        assert run1["relationships_count"] == run2["relationships_count"]
        assert run1["recommendations_count"] == run2["recommendations_count"]
