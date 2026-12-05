"""Saving uploaded product images to local disk.

Flagged for the team: this is the minimal helper from the spec. It may get centralised later.

Safety rules built in:
  * the file type is decided by the file's real first bytes, never by its name,
  * the client's file name is never used in the path (no path tricks possible),
  * files over MAX_IMAGE_BYTES are refused.
"""

import asyncio
from pathlib import Path

from fastapi import HTTPException, UploadFile, status

from app.core.config import settings

MAX_IMAGE_BYTES = 5 * 1024 * 1024  # 5 MB
_CHUNK = 64 * 1024


def _detect_extension(head: bytes) -> str | None:
    if head.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png"
    if head.startswith(b"\xff\xd8\xff"):
        return "jpg"
    if head[:4] == b"RIFF" and head[8:12] == b"WEBP":
        return "webp"
    return None


def _write(folder: Path, product_id: int, ext: str, data: bytes) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    new_file = folder / f"{product_id}.{ext}"
    new_file.write_bytes(data)
    for old in folder.glob(f"{product_id}.*"):
        if old.name != new_file.name:
            old.unlink()  # an earlier image with a different extension


async def save_upload_file(file: UploadFile, product_id: int) -> str:
    """Save the image as uploads/products/{id}.{ext}; return the path to store in the DB."""
    data = bytearray()
    while chunk := await file.read(_CHUNK):
        data.extend(chunk)
        if len(data) > MAX_IMAGE_BYTES:
            raise HTTPException(
                status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                detail=f"Image is too large (maximum {MAX_IMAGE_BYTES // (1024 * 1024)} MB)",
            )
    ext = _detect_extension(bytes(data[:16]))
    if ext is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="File must be a PNG, JPEG or WebP image",
        )
    folder = Path(settings.upload_dir) / "products"
    # File writing blocks, so it runs in a worker thread (the server stays responsive).
    await asyncio.to_thread(_write, folder, product_id, ext, bytes(data))
    return f"uploads/products/{product_id}.{ext}"
