from pathlib import Path
from typing import Protocol

import boto3

from app.core.config import Settings, get_settings
from app.core.errors import AppError


class ObjectStorage(Protocol):
    def save(self, key: str, data: bytes, content_type: str) -> None: ...

    def read(self, key: str) -> bytes: ...


class LocalStorage:
    def __init__(self, root: Path) -> None:
        self.root = root.resolve()
        self.root.mkdir(parents=True, exist_ok=True)

    def _path(self, key: str) -> Path:
        path = (self.root / key).resolve()
        if not path.is_relative_to(self.root):
            raise AppError("unsupported_file", "Storage key is invalid.", 400)
        return path

    def save(self, key: str, data: bytes, content_type: str) -> None:
        path = self._path(key)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)

    def read(self, key: str) -> bytes:
        path = self._path(key)
        if not path.is_file():
            raise AppError("not_found", "Document file is missing.", 404)
        return path.read_bytes()


class S3Storage:
    def __init__(self, settings: Settings) -> None:
        if not settings.s3_bucket or not settings.s3_endpoint:
            raise AppError("storage_unavailable", "S3 storage is not configured.", 500)
        self.bucket = settings.s3_bucket
        self.client = boto3.client(
            "s3",
            endpoint_url=settings.s3_endpoint,
            aws_access_key_id=settings.s3_access_key,
            aws_secret_access_key=settings.s3_secret_key,
            region_name=settings.s3_region,
        )

    def save(self, key: str, data: bytes, content_type: str) -> None:
        self.client.put_object(Bucket=self.bucket, Key=key, Body=data, ContentType=content_type)

    def read(self, key: str) -> bytes:
        response = self.client.get_object(Bucket=self.bucket, Key=key)
        return response["Body"].read()


class MalwareScanner(Protocol):
    def scan(self, data: bytes, filename: str) -> str:
        """Return a status string. Must not report clean unless an engine ran."""


class UnconfiguredScanner:
    def scan(self, data: bytes, filename: str) -> str:
        return "not_configured"


def get_storage() -> ObjectStorage:
    settings = get_settings()
    if settings.storage_backend == "s3":
        return S3Storage(settings)
    return LocalStorage(Path(settings.storage_local_path))


def get_scanner() -> MalwareScanner:
    return UnconfiguredScanner()
