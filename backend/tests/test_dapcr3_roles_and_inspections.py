"""DAPCR 3.0 acceptance tests: Scenario A (Admin propagation + revocation) & Scenario B (Inspector workflow)."""

import os
import sys
import tempfile
from pathlib import Path

_TMP = tempfile.mkdtemp(prefix="dapcr3_roles_")
os.environ["DATA_DIR"] = _TMP
os.environ["SEED_SAMPLE_DATA"] = "true"
os.environ["SEED_DEMO_USERS"] = "true"

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from fastapi.testclient import TestClient
from app.main import app


def _login(client: TestClient, email: str, password: str) -> tuple[dict, dict]:
    r = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert r.status_code == 200, r.text
    data = r.json()
    return {"Authorization": f"Bearer {data['access_token']}"}, data["user"]


def test_scenario_a_admin_propagation_and_revocation():
    with TestClient(app) as client:
        admin_h, _ = _login(client, "admin@dapcr.io", "AdminPass123!")

        # Register a brand new owner user
        reg = client.post("/api/v1/auth/register", json={
            "full_name": "Dana Owner",
            "email": "dana.owner@example.com",
            "password": "OwnerPassword123!",
            "role": "PROPERTY_OWNER",
        })
        assert reg.status_code == 201
        owner_id = reg.json()["user"]["id"]
        owner_h = {"Authorization": f"Bearer {reg.json()['access_token']}"}

        # Admin creates a new property
        prop = client.post("/api/v1/properties", headers=admin_h, json={
            "name": "Riverview Loft 3B",
            "address": "3B Riverview Rd, Austin, TX",
            "property_type": "Apartment",
        })
        assert prop.status_code == 201
        pid = prop.json()["id"]

        # Before assignment: owner sees 0 properties and gets 403 on direct ID access
        assert client.get("/api/v1/properties", headers=owner_h).json() == []
        assert client.get(f"/api/v1/properties/{pid}", headers=owner_h).status_code == 403

        # Admin assigns owner to property
        asgn = client.post(f"/api/v1/properties/{pid}/assignments", headers=admin_h, json={
            "user_id": owner_id,
            "assignment_role": "PROPERTY_OWNER",
        })
        assert asgn.status_code == 201

        # After assignment: owner immediately sees property & updated dashboard metrics
        owner_props = client.get("/api/v1/properties", headers=owner_h).json()
        assert len(owner_props) == 1 and owner_props[0]["id"] == pid
        assert client.get("/api/v1/dashboard/summary", headers=owner_h).json()["total_properties"] == 1

        # Admin REVOKES assignment -> access immediately removed
        rev = client.delete(f"/api/v1/properties/{pid}/assignments/{owner_id}", headers=admin_h)
        assert rev.status_code == 200
        assert client.get("/api/v1/properties", headers=owner_h).json() == []
        assert client.get(f"/api/v1/properties/{pid}", headers=owner_h).status_code == 403


def test_scenario_b_full_inspector_workflow_and_security():
    with TestClient(app) as client:
        admin_h, _ = _login(client, "admin@dapcr.io", "AdminPass123!")
        rev_h, _ = _login(client, "reviewer@dapcr.io", "ReviewPass123!")
        insp_h, insp_user = _login(client, "inspector@dapcr.io", "InspectPass123!")

        props = client.get("/api/v1/properties", headers=admin_h).json()
        pid = next(p["id"] for p in props if "Greenwood Residency" in p["name"])

        # Security: Inspector CANNOT self-assign an inspection (403)
        self_assign = client.post("/api/v1/inspections", headers=insp_h, json={
            "property_id": pid,
            "inspector_id": insp_user["id"],
            "title": "Unauthorized self-assignment",
        })
        assert self_assign.status_code == 403

        # Admin assigns a field inspection to the Inspector
        ins = client.post("/api/v1/inspections", headers=admin_h, json={
            "property_id": pid,
            "inspector_id": insp_user["id"],
            "title": "Bedroom Wall Crack Physical Inspection",
            "instructions": "Verify crack length and lighting conditions.",
        })
        assert ins.status_code == 201
        ins_id = ins.json()["id"]
        assert ins.json()["status"] == "ASSIGNED"

        # Inspector saves draft
        draft = client.put(f"/api/v1/inspections/{ins_id}/draft", headers=insp_h, json={
            "inspection_date": "2026-12-29",
            "observations": "Observed diagonal hairline crack ~40cm on bedroom east wall.",
            "status": "DRAFT",
        })
        assert draft.status_code == 200
        assert draft.json()["status"] == "DRAFT"

        # Inspector submits inspection
        sub = client.post(f"/api/v1/inspections/{ins_id}/submit", headers=insp_h)
        assert sub.status_code == 200
        assert sub.json()["status"] == "SUBMITTED"

        # Security: Inspector CANNOT approve their own inspection (403)
        self_rev = client.post(f"/api/v1/inspections/{ins_id}/review", headers=insp_h, json={
            "decision": "ACCEPTED",
        })
        assert self_rev.status_code == 403

        # Reviewer requests revision with feedback
        req_rev = client.post(f"/api/v1/inspections/{ins_id}/review", headers=rev_h, json={
            "decision": "REVISION_REQUIRED",
            "review_feedback": "Please include ruler scale observation.",
        })
        assert req_rev.status_code == 200
        assert req_rev.json()["status"] == "REVISION_REQUIRED"

        # Inspector updates draft and resubmits
        upd = client.put(f"/api/v1/inspections/{ins_id}/draft", headers=insp_h, json={
            "observations": "Observed 40cm diagonal hairline crack measured with steel ruler.",
            "status": "DRAFT",
        })
        assert upd.status_code == 200
        resub = client.post(f"/api/v1/inspections/{ins_id}/submit", headers=insp_h)
        assert resub.status_code == 200 and resub.json()["status"] == "SUBMITTED"

        # Reviewer accepts and marks completed
        acc = client.post(f"/api/v1/inspections/{ins_id}/review", headers=rev_h, json={
            "decision": "ACCEPTED",
            "review_feedback": "Verified and complete.",
        })
        assert acc.status_code == 200 and acc.json()["status"] == "ACCEPTED"

        done = client.post(f"/api/v1/inspections/{ins_id}/review", headers=rev_h, json={
            "decision": "COMPLETED",
        })
        assert done.status_code == 200 and done.json()["status"] == "COMPLETED"
