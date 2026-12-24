# DAPCR — Property Condition Evidence Intelligence Platform (v2.0)

An AI-assisted, RBAC-protected **Property Condition Evidence Intelligence** platform built around a two-layer architecture:

1. **Evidence Intelligence Layer** (`llm_provider.py`, `ocr_service.py`, `cv_service.py`, `extraction.py`) — extracts candidate facts from PDFs/images while preserving original files, provenance, and explicit failure/unavailability states.
2. **DAPCR Reconstruction Layer** (`dapcr.py`) — pure, deterministic, independently testable 8-stage rule engine that analyses claims, detects contradictions, reconstructs chronological timelines (separating unknown dates), explains qualitative uncertainty, and recommends missing evidence.

> **Disclaimer:** This platform performs automated evidence organisation and rule-based analysis. It does not establish legal responsibility, determine liability, or replace independent professional assessment. Automated visual damage detection on photographs is explicitly marked **unavailable** unless a validated CV model endpoint is configured.

---

## Local Demonstration Accounts (For Local Testing Only)

All passwords are stored securely as **bcrypt** hashes. Demo users are assigned to the fictional **Greenwood Residency — Apartment 204** (`INV-01-01`) investigation.

| Role | Email | Password |
| :--- | :--- | :--- |
| Administrator | `admin@dapcr.io` | `AdminPass123!` |
| Property Manager / Reviewer | `reviewer@dapcr.io` | `ReviewPass123!` |
| Property Owner | `owner@dapcr.io` | `OwnerPass123!` |
| Inspector | `inspector@dapcr.io` | `InspectPass123!` |
| Tenant | `tenant@dapcr.io` | `TenantPass123!` |

Override `JWT_SECRET_KEY` and disable `SEED_DEMO_USERS` in production deployments.

---

## Key Capabilities

- **Real Authentication & RBAC**: JWT bearer auth, bcrypt hashing, expiration validation, `/auth/me`, protected frontend routes, centralized role permission matrix, and backend property-level access enforcement.
- **Public Product Landing Page**: Explains Problem → Solution → DAPCR Methodology → 6-step investigative workflow with Light & Dark themes.
- **Human Review & Audit Trail**: Reviewers can approve, edit, or reject evidence extractions and claims while preserving original machine-extracted text; all decisions are logged in `review_records` and `audit_logs`.
- **Interactive Relationship Graph**: Grounded SVG node-link graph connecting Stakeholders, Evidence/Maintenance, Claims, Events, and Locations (`SUPPORTS`, `CONTRADICTS`, `DOCUMENTS_REPAIR`, `INSUFFICIENT`, `LOCATED_AT`, `REFERS_TO`).
- **Modular LLM / OCR / CV Interfaces**:
  - **LLM**: Provider-independent interface (`none | openai_compatible | openai | ollama`) with Pydantic JSON validation, timeouts, retries, and graceful deterministic fallback.
  - **OCR**: Tesseract CLI fallback for scanned PDFs / image documents with explicit unavailability reporting when Tesseract is absent.
  - **Computer Vision**: Separates Pillow technical metadata from visual damage detection (marked `UNAVAILABLE` unless configured).
- **Non-Destructive Schema Migrations**: `backend/app/migrations.py` upgrades existing SQLite databases in place without wiping records.

---

## Running Locally

### Backend
```powershell
cd backend
.\.venv\Scripts\uvicorn.exe app.main:app --reload --port 8000
```
- Swagger API Docs: `http://127.0.0.1:8000/docs`
- Health Check: `http://127.0.0.1:8000/health`

### Frontend
```powershell
cd frontend
npm run dev
```
Open `http://localhost:5173`.

### Automated Tests
```powershell
.\backend\.venv\Scripts\pytest.exe backend\tests -v
```
All 6 test suites verify auth, bcrypt hashing, JWT validation, RBAC, property-level access, OCR/LLM fallbacks, human review auditing, pure DAPCR logic, and full end-to-end PDF report generation.

---

## Known Limitations & Configuration Notes

- **LLM Extraction**: Disabled by default (`LLM_PROVIDER=none`). Configure `LLM_PROVIDER`, `LLM_BASE_URL`, `LLM_API_KEY`, and `LLM_MODEL` in `backend/.env` to enable structured AI-assisted extraction. Never expose API keys in frontend `.env` files.
- **OCR**: Requires a local `tesseract` binary installed on the host. When absent, scanned PDFs are clearly marked `MANUAL_REVIEW_REQUIRED` rather than silently marked successful.
- **Computer Vision**: Automated visual damage detection is intentionally marked `UNAVAILABLE`. Image uploads perform integrity validation, Pillow technical metadata extraction, and user-provided observation recording.
