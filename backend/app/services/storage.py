import mimetypes
import tempfile
import uuid
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator, Tuple

from fastapi import HTTPException, UploadFile, status

from app.config import settings

EXTENSION_MIME_MAP = {
    ".pdf": "application/pdf",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".png": "image/png",
}

S3_PREFIX = "s3://"


def is_s3_uri(path_str: str | None) -> bool:
    return bool(path_str and path_str.startswith(S3_PREFIX))


def _parse_s3_uri(uri: str) -> Tuple[str, str]:
    without_prefix = uri[len(S3_PREFIX):]
    bucket, _, key = without_prefix.partition("/")
    if not bucket or not key:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Invalid object storage URI.",
        )
    return bucket, key


def _get_s3_client():
    import boto3
    from botocore.config import Config

    client_kwargs = {
        "aws_access_key_id": settings.AWS_ACCESS_KEY_ID,
        "aws_secret_access_key": settings.AWS_SECRET_ACCESS_KEY,
        "region_name": settings.AWS_REGION or "us-east-1",
        # Path-style addressing is required by Neon Object Storage and most S3-compatible providers
        "config": Config(s3={"addressing_style": "path"}, signature_version="s3v4"),
    }
    if settings.AWS_ENDPOINT_URL_S3:
        client_kwargs["endpoint_url"] = settings.AWS_ENDPOINT_URL_S3.rstrip("/")
    return boto3.client("s3", **client_kwargs)


def get_storage_status_info() -> dict:
    if settings.use_s3_storage:
        return {
            "backend": "s3",
            "bucket": settings.S3_BUCKET_NAME,
            "endpoint": settings.AWS_ENDPOINT_URL_S3 or "aws-default",
            "note": "Persistent S3-compatible object storage active (Neon Object Storage compatible).",
        }
    return {
        "backend": "local",
        "upload_dir": str(settings.resolved_upload_dir),
        "report_dir": str(settings.resolved_report_dir),
        "note": "Local filesystem storage active (development/persistent-disk mode).",
    }


def validate_file_extension(filename: str) -> str:
    ext = Path(filename or "").suffix.lower()
    if ext not in settings.ALLOWED_EXTENSIONS:
        allowed = ", ".join(settings.ALLOWED_EXTENSIONS)
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported file format '{ext or 'none'}'. Allowed formats: {allowed}.",
        )
    return ext


def detect_mime_type(ext: str, content_type: str | None) -> str:
    if ext in EXTENSION_MIME_MAP:
        return EXTENSION_MIME_MAP[ext]
    guessed, _ = mimetypes.guess_type(f"file{ext}")
    return guessed or content_type or "application/octet-stream"


def save_bytes(key: str, content: bytes, content_type: str, is_report: bool = False) -> str:
    """
    Persist raw bytes to S3 object storage when configured, otherwise to local disk.
    Returns an `s3://<bucket>/<key>` URI or an absolute local file path string.
    """
    clean_key = key.lstrip("/").replace("\\", "/")
    if settings.use_s3_storage:
        client = _get_s3_client()
        client.put_object(
            Bucket=settings.S3_BUCKET_NAME,
            Key=clean_key,
            Body=content,
            ContentType=content_type,
        )
        return f"{S3_PREFIX}{settings.S3_BUCKET_NAME}/{clean_key}"

    root = settings.resolved_report_dir if is_report else settings.resolved_upload_dir
    rel = clean_key[len("reports/"):] if is_report and clean_key.startswith("reports/") else clean_key
    dest = (root / rel).resolve()
    dest.relative_to(root.resolve())  # safety check
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(content)
    return str(dest)


async def save_upload_file(upload_file: UploadFile, property_id: int) -> Tuple[str, str, int, str]:
    """
    Validate and save an uploaded evidence file to persistent storage (S3 or local disk).
    Returns (stored_filename, storage_ref_or_path, file_size_bytes, mime_type).
    """
    ext = validate_file_extension(upload_file.filename or "")
    content = await upload_file.read()
    size = len(content)

    if size == 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded file is empty.",
        )

    if size > settings.max_upload_bytes:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"File exceeds maximum allowed size of {settings.MAX_UPLOAD_SIZE_MB} MB.",
        )

    # Light magic-byte sanity check so renamed executables are rejected
    if ext == ".pdf" and not content.startswith(b"%PDF"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="File extension is .pdf but content does not appear to be a valid PDF document.",
        )
    if ext in (".jpg", ".jpeg") and not content.startswith(b"\xff\xd8"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="File extension is JPEG but content does not appear to be a valid JPEG image.",
        )
    if ext == ".png" and not content.startswith(b"\x89PNG\r\n\x1a\n"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="File extension is .png but content does not appear to be a valid PNG image.",
        )

    stored_filename = f"p{property_id}_{uuid.uuid4().hex}{ext}"
    mime_type = detect_mime_type(ext, upload_file.content_type)
    object_key = f"uploads/property_{property_id}/{stored_filename}"
    if not settings.use_s3_storage:
        object_key = f"property_{property_id}/{stored_filename}"

    storage_ref = save_bytes(object_key, content, mime_type, is_report=False)
    return stored_filename, storage_ref, size, mime_type


def resolve_safe_file_path(file_path_str: str, is_report: bool = False) -> Path:
    """Resolve a local file path and ensure it exists inside the configured storage root."""
    candidate = Path(file_path_str).resolve()
    root = (settings.resolved_report_dir if is_report else settings.resolved_upload_dir).resolve()
    try:
        candidate.relative_to(root)
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access to requested file path is not permitted.",
        )
    if not candidate.exists() or not candidate.is_file():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Evidence file not found on disk.",
        )
    return candidate


def read_stored_bytes(file_path_str: str, is_report: bool = False) -> bytes:
    """Read file bytes from S3 object storage or verified local disk."""
    if is_s3_uri(file_path_str):
        bucket, key = _parse_s3_uri(file_path_str)
        client = _get_s3_client()
        try:
            obj = client.get_object(Bucket=bucket, Key=key)
            return obj["Body"].read()
        except Exception as exc:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"File could not be retrieved from object storage: {exc}",
            )
    return resolve_safe_file_path(file_path_str, is_report=is_report).read_bytes()


@contextmanager
def materialize_temp_file(file_path_str: str, suffix: str = "") -> Iterator[Path]:
    """
    Yield a local Path for extraction libraries (PyMuPDF, Pillow, Tesseract).
    If the record is stored in S3, downloads to a temp file and removes it on exit.
    """
    if not is_s3_uri(file_path_str):
        yield resolve_safe_file_path(file_path_str)
        return

    data = read_stored_bytes(file_path_str)
    with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
        tmp.write(data)
        tmp_path = Path(tmp.name)
    try:
        yield tmp_path
    finally:
        try:
            tmp_path.unlink(missing_ok=True)
        except OSError:
            pass
