"""Tests for authentication, JWT, RBAC, property-level access, OCR/LLM fallbacks, and human review."""

import io
import os
import sys
import tempfile
from pathlib import Path

from reportlab.pdfgen import canvas

_TMP = tempfile.mkdtemp(prefix="dapcr_v2_auth_test_")
os.environ["DATA_DIR"] = _TMP
os.environ["SEED_SAMPLE_DATA"] = "true"
os.environ["SEED_DEMO_USERS"] = "true"
os.environ["LLM_PROVIDER"] = "none"

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from fastapi.testclient import TestClient
from app.main import app
from app.database import SessionLocal
from app.models import User, ReviewRecord
from app.services.llm_provider import UnavailableLLMProvider, OpenAICompatibleLLMProvider


def _login(client: TestClient, email: str, password: str) -> dict:
    r = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert r.status_code == 200, r.text
    return r.json()


def _headers(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


def _make_blank_pdf() -> bytes:
    """Create a PDF with zero selectable text to simulate a scanned PDF."""
    buf = io.BytesIO()
    c = canvas.Canvas(buf)
    c.rect(50, 50, 100, 100, fill=1)
    c.save()
    return buf.getvalue()


def test_auth_protected_routes_and_password_hashing():
    with TestClient(app) as client:
        # Unauthenticated requests MUST be rejected
        assert client.get("/api/v1/properties").status_code == 401
        assert client.get("/api/v1/dashboard/summary").status_code == 401
        assert client.get("/api/v1/auth/me").status_code == 401

        # Invalid login
        assert client.post("/api/v1/auth/login", json={
            "email": "admin@dapcr.io", "password": "wrong-password"
        }).status_code == 401

        # Register new user
        reg = client.post("/api/v1/auth/register", json={
            "full_name": "New Tenant User",
            "email": "newtenant@example.com",
            "password": "StrongPassword123!",
            "role": "TENANT",
        })
        assert reg.status_code == 201
        reg_token = reg.json()["access_token"]
        assert client.get("/api/v1/auth/me", headers=_headers(reg_token)).status_code == 200

        # Duplicate email rejected
        dup = client.post("/api/v1/auth/register", json={
            "full_name": "Dup User",
            "email": "newtenant@example.com",
            "password": "StrongPassword123!",
            "role": "TENANT",
        })
        assert dup.status_code == 409

        # Password MUST be hashed (bcrypt), never plaintext
        db = SessionLocal()
        try:
            u = db.query(User).filter(User.email == "newtenant@example.com").first()
            assert u is not None
            assert u.password_hash != "StrongPassword123!"
            assert u.password_hash.startswith("$2")
        finally:
            db.close()

        # Invalid token rejected
        assert client.get("/api/v1/auth/me", headers=_headers("invalid.jwt.token")).status_code == 401


def test_rbac_and_property_level_access():
    with TestClient(app) as client:
        admin_tok = _login(client, "admin@dapcr.io", "AdminPass123!")["access_token"]
        tenant_tok = _login(client, "tenant@dapcr.io", "TenantPass123!")["access_token"]

        # Unassigned brand-new tenant cannot see Greenwood Residency
        outsider_tok = _login(client, "newtenant@example.com", "StrongPassword123!")["access_token"]
        assert client.get("/api/v1/properties", headers=_headers(outsider_tok)).json() == []

        props = client.get("/api/v1/properties", headers=_headers(admin_tok)).json()
        assert len(props) >= 1
        greenwood_id = props[0]["id"]

        # Property-level access denied for unassigned user
        assert client.get(f"/api/v1/properties/{greenwood_id}", headers=_headers(outsider_tok)).status_code == 403
        assert client.get(f"/api/v1/properties/{greenwood_id}/evidence", headers=_headers(outsider_tok)).status_code == 403

        # Tenant RBAC restrictions: cannot manage users, archive property, or run review
        assert client.get("/api/v1/admin/users", headers=_headers(tenant_tok)).status_code == 403
        assert client.delete(f"/api/v1/properties/{greenwood_id}", headers=_headers(tenant_tok)).status_code == 403

        # Admin CAN list users
        assert client.get("/api/v1/admin/users", headers=_headers(admin_tok)).status_code == 200


def test_ocr_llm_fallback_and_human_review_audit():
    with TestClient(app) as client:
        # Pure LLM provider fallback checks
        unavail = UnavailableLLMProvider()
        assert not unavail.is_configured()
        assert unavail.extract_structured("sample text", {}).status == "UNAVAILABLE"

        misconf = OpenAICompatibleLLMProvider(base_url="", api_key="", model="")
        assert misconf.extract_structured("sample text", {}).status == "UNAVAILABLE"

        rev_tok = _login(client, "reviewer@dapcr.io", "ReviewPass123!")["access_token"]
        props = client.get("/api/v1/properties", headers=_headers(rev_tok)).json()
        gid = props[0]["id"]

        # Upload blank scanned PDF -> must NOT silently be marked EXTRACTED
        up = client.post(
            f"/api/v1/properties/{gid}/evidence",
            headers=_headers(rev_tok),
            files={"file": ("scanned_blank.pdf", _make_blank_pdf(), "application/pdf")},
            data={"evidence_category": "Inspection report", "source_stakeholder": "Inspector"},
        )
        assert up.status_code == 201
        ev_id = up.json()["id"]

        ext = client.post(f"/api/v1/evidence/{ev_id}/extract", headers=_headers(rev_tok))
        assert ext.status_code == 200
        assert ext.json()["processing_status"] in ("MANUAL_REVIEW_REQUIRED", "FAILED")

        # Human review preserves original extraction and writes ReviewRecord
        rev = client.post(
            f"/api/v1/evidence/{ev_id}/review",
            headers=_headers(rev_tok),
            json={
                "decision": "EDITED",
                "review_notes": "Scanned page manually transcribed.",
                "reviewed_text": "Manual transcription: bedroom wall shows hairline crack.",
            },
        )
        assert rev.status_code == 200
        assert rev.json()["review_status"] == "EDITED"
        assert rev.json()["extraction"]["reviewed_text"] == "Manual transcription: bedroom wall shows hairline crack."

        # Verify graph endpoint returns grounded nodes & edges
        g = client.get(f"/api/v1/properties/{gid}/graph", headers=_headers(rev_tok))
        assert g.status_code == 200
        assert len(g.json()["nodes"]) > 0
        assert len(g.json()["edges"]) > 0

        # Verify immutable ReviewRecord exists
        reviews = client.get(f"/api/v1/properties/{gid}/reviews", headers=_headers(rev_tok))
        assert reviews.status_code == 200
        assert len(reviews.json()) >= 1
