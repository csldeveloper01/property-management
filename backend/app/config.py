from pathlib import Path
from typing import List
from pydantic_settings import BaseSettings, SettingsConfigDict


BASE_DIR = Path(__file__).resolve().parent.parent.parent  # workspace root by default


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    APP_NAME: str = "DAPCR — Property Condition Evidence Intelligence"
    APP_VERSION: str = "2.0.0"
    ENVIRONMENT: str = "development"

    # Storage paths — local disk fallback for development
    DATA_DIR: str = str(BASE_DIR / "data")
    DATABASE_URL: str = ""
    UPLOAD_DIR: str = ""
    REPORT_DIR: str = ""

    # S3-compatible object storage (Neon Object Storage, R2, AWS S3)
    # When S3_BUCKET_NAME + credentials are set, uploads and reports are stored in S3 instead of local disk.
    S3_BUCKET_NAME: str = ""
    AWS_ENDPOINT_URL_S3: str = ""
    AWS_ACCESS_KEY_ID: str = ""
    AWS_SECRET_ACCESS_KEY: str = ""
    AWS_REGION: str = "us-east-1"

    # Upload limits
    MAX_UPLOAD_SIZE_MB: int = 20
    ALLOWED_EXTENSIONS: List[str] = [".pdf", ".jpg", ".jpeg", ".png"]

    # CORS
    CORS_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173,http://localhost:3000"

    # Authentication & Security (override JWT_SECRET_KEY in production!)
    JWT_SECRET_KEY: str = "dev-only-change-me-in-production-dapcr-secret-key-2026"
    JWT_ALGORITHM: str = "HS256"
    JWT_EXPIRE_MINUTES: int = 480  # 8 hours

    # Modular LLM Provider Configuration (backend-only; NEVER exposed to frontend)
    LLM_PROVIDER: str = "none"  # none | openai_compatible | ollama
    LLM_API_KEY: str = ""
    LLM_BASE_URL: str = ""
    LLM_MODEL: str = ""
    LLM_TIMEOUT_SECONDS: int = 30
    LLM_MAX_RETRIES: int = 1

    # OCR Configuration (Tesseract fallback when installed on host)
    OCR_ENABLED: bool = True
    OCR_LANGUAGE: str = "eng"
    TESSERACT_CMD: str = ""

    # Computer Vision Configuration (modular interface; unavailable until a validated model is configured)
    CV_PROVIDER: str = "none"  # none | custom_http
    CV_ENDPOINT_URL: str = ""
    CV_API_KEY: str = ""

    # Auto seed sample dataset & demo users on empty DB
    SEED_SAMPLE_DATA: bool = True
    SEED_DEMO_USERS: bool = True

    @property
    def resolved_data_dir(self) -> Path:
        p = Path(self.DATA_DIR).resolve()
        p.mkdir(parents=True, exist_ok=True)
        return p

    @property
    def resolved_upload_dir(self) -> Path:
        p = Path(self.UPLOAD_DIR).resolve() if self.UPLOAD_DIR else self.resolved_data_dir / "uploads"
        p.mkdir(parents=True, exist_ok=True)
        return p

    @property
    def resolved_report_dir(self) -> Path:
        p = Path(self.REPORT_DIR).resolve() if self.REPORT_DIR else self.resolved_data_dir / "reports"
        p.mkdir(parents=True, exist_ok=True)
        return p

    @property
    def use_s3_storage(self) -> bool:
        return bool(
            self.S3_BUCKET_NAME.strip()
            and self.AWS_ACCESS_KEY_ID.strip()
            and self.AWS_SECRET_ACCESS_KEY.strip()
        )

    @property
    def resolved_database_url(self) -> str:
        if self.DATABASE_URL:
            url = self.DATABASE_URL.strip()
            # SQLAlchemy 2.0 requires postgresql:// instead of legacy postgres://
            if url.startswith("postgres://"):
                url = "postgresql://" + url[len("postgres://"):]
            return url
        db_path = (self.resolved_data_dir / "dapcr.db").resolve()
        return f"sqlite:///{db_path.as_posix()}"

    @property
    def cors_origin_list(self) -> List[str]:
        raw = self.CORS_ORIGINS.strip()
        if not raw:
            return []
        if raw == "*":
            return ["*"]
        return [o.strip() for o in raw.split(",") if o.strip()]

    @property
    def max_upload_bytes(self) -> int:
        return self.MAX_UPLOAD_SIZE_MB * 1024 * 1024


settings = Settings()
