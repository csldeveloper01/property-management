from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import analysis, auth, dashboard, evidence, inspections, investigations, properties, reports
from app.config import settings
from app.database import Base, SessionLocal, engine
from app.migrations import run_schema_upgrades
from app.seed import seed_sample_dataset
from app.services.cv_service import get_cv_status_info
from app.services.llm_provider import get_llm_status_info
from app.services.ocr_service import get_ocr_status_info
from app.services.storage import get_storage_status_info


@asynccontextmanager
async def lifespan(_app: FastAPI):
    _ = settings.resolved_data_dir
    _ = settings.resolved_upload_dir
    _ = settings.resolved_report_dir

    # Create any new tables & non-destructively add new columns to existing SQLite DB
    Base.metadata.create_all(bind=engine)
    run_schema_upgrades(engine)

    if settings.SEED_SAMPLE_DATA or settings.SEED_DEMO_USERS:
        db = SessionLocal()
        try:
            seed_sample_dataset(db)
        finally:
            db.close()
    yield


app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description=(
        "AI-assisted, RBAC-protected Property Condition Evidence Intelligence Platform "
        "powered by the deterministic DAPCR engine."
    ),
    lifespan=lifespan,
)

origins = settings.cors_origin_list
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins if origins else ["*"],
    allow_credentials=("*" not in origins),
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health", tags=["Health"])
def health_check():
    return {
        "status": "ok",
        "service": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "environment": settings.ENVIRONMENT,
    }


@app.get("/api/v1/system/info", tags=["Health"])
def system_info():
    return {
        "app_name": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "environment": settings.ENVIRONMENT,
        "allowed_extensions": settings.ALLOWED_EXTENSIONS,
        "max_upload_size_mb": settings.MAX_UPLOAD_SIZE_MB,
        "analysis_mode": "Deterministic rule-based DAPCR engine (separate from AI extraction layer)",
        "llm": get_llm_status_info(),
        "ocr": get_ocr_status_info(),
        "cv": get_cv_status_info(),
        "storage": get_storage_status_info(),
        "ai_damage_detection": get_cv_status_info()["automated_damage_detection_available"],
        "disclaimer": (
            "This system performs automated evidence organisation and rule-based analysis. "
            "It does not establish legal responsibility, determine liability, or fabricate extracted evidence."
        ),
    }


API_PREFIX = "/api/v1"
app.include_router(auth.router, prefix=API_PREFIX)
app.include_router(dashboard.router, prefix=API_PREFIX)
app.include_router(properties.router, prefix=API_PREFIX)
app.include_router(investigations.router, prefix=API_PREFIX)
app.include_router(inspections.router, prefix=API_PREFIX)
app.include_router(evidence.router, prefix=API_PREFIX)
app.include_router(analysis.router, prefix=API_PREFIX)
app.include_router(reports.router, prefix=API_PREFIX)
