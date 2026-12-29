"""
Lightweight, non-destructive SQLite schema migration helper.

Preserves existing records in `data/dapcr.db` while adding new columns introduced
in the v2 product completion upgrade.
"""

from sqlalchemy import inspect, text
from sqlalchemy.engine import Engine


def _add_column_if_missing(engine: Engine, table_name: str, column_name: str, ddl_type: str) -> None:
    inspector = inspect(engine)
    if table_name not in inspector.get_table_names():
        return
    existing_cols = {c["name"] for c in inspector.get_columns(table_name)}
    if column_name in existing_cols:
        return
    with engine.begin() as conn:
        conn.execute(text(f"ALTER TABLE {table_name} ADD COLUMN {column_name} {ddl_type}"))


def run_schema_upgrades(engine: Engine) -> None:
    # Properties
    _add_column_if_missing(engine, "properties", "owner_id", "INTEGER")

    # Evidence
    _add_column_if_missing(engine, "evidence", "investigation_id", "INTEGER")
    _add_column_if_missing(engine, "evidence", "uploaded_by_id", "INTEGER")
    _add_column_if_missing(engine, "evidence", "review_status", "VARCHAR(50) DEFAULT 'PENDING_REVIEW'")
    _add_column_if_missing(engine, "evidence", "reviewed_by_id", "INTEGER")
    _add_column_if_missing(engine, "evidence", "review_notes", "TEXT")
    _add_column_if_missing(engine, "evidence", "reviewed_at", "DATETIME")
    _add_column_if_missing(engine, "evidence", "sha256_checksum", "VARCHAR(64)")

    # Extraction results
    _add_column_if_missing(engine, "extraction_results", "provider_name", "VARCHAR(120)")
    _add_column_if_missing(engine, "extraction_results", "model_name", "VARCHAR(120)")
    _add_column_if_missing(engine, "extraction_results", "document_summary", "TEXT")
    _add_column_if_missing(engine, "extraction_results", "structured_payload", "JSON")
    _add_column_if_missing(engine, "extraction_results", "ocr_used", "BOOLEAN DEFAULT 0")
    _add_column_if_missing(engine, "extraction_results", "ocr_limitations", "TEXT")
    _add_column_if_missing(engine, "extraction_results", "cv_status", "VARCHAR(80) DEFAULT 'UNAVAILABLE'")
    _add_column_if_missing(engine, "extraction_results", "machine_confidence_note", "TEXT")
    _add_column_if_missing(engine, "extraction_results", "human_review_status", "VARCHAR(50) DEFAULT 'PENDING_REVIEW'")
    _add_column_if_missing(engine, "extraction_results", "reviewed_text", "TEXT")

    # Condition claims
    _add_column_if_missing(engine, "condition_claims", "extraction_method", "VARCHAR(100) DEFAULT 'manual'")
    _add_column_if_missing(engine, "condition_claims", "source_passage", "TEXT")
    _add_column_if_missing(engine, "condition_claims", "machine_confidence", "VARCHAR(50)")
    _add_column_if_missing(engine, "condition_claims", "human_review_status", "VARCHAR(50) DEFAULT 'PENDING_REVIEW'")
    _add_column_if_missing(engine, "condition_claims", "reviewer_notes", "TEXT")
    _add_column_if_missing(engine, "condition_claims", "original_description", "TEXT")

    # Contradictions
    _add_column_if_missing(engine, "contradictions", "detection_rule", "VARCHAR(120)")
    _add_column_if_missing(engine, "contradictions", "reviewer_annotations", "TEXT")
    _add_column_if_missing(engine, "contradictions", "reviewed_by_id", "INTEGER")
    _add_column_if_missing(engine, "contradictions", "reviewed_at", "DATETIME")

    # Recommendations
    _add_column_if_missing(engine, "recommendations", "status", "VARCHAR(40) DEFAULT 'OPEN'")
    _add_column_if_missing(engine, "recommendations", "reviewer_notes", "TEXT")

    # Audit logs
    _add_column_if_missing(engine, "audit_logs", "user_id", "INTEGER")
    _add_column_if_missing(engine, "audit_logs", "user_email", "VARCHAR(255)")

    # Investigation-level data isolation (additive, nullable for safe legacy reconciliation)
    for tbl in (
        "condition_claims",
        "condition_events",
        "evidence_relationships",
        "contradictions",
        "recommendations",
        "dispute_reports",
        "review_records",
        "audit_logs",
    ):
        _add_column_if_missing(engine, tbl, "investigation_id", "INTEGER")
