from __future__ import annotations

import mimetypes
import uuid
from pathlib import Path
from urllib.parse import urlparse

import requests


def download_image(image_url: str, timeout: int = 20) -> tuple[bytes, str | None]:
    """Download an image from `image_url` and return its bytes and MIME type.

    Raises for non-2xx responses. Returns a tuple `(content_bytes, content_type)`
    where `content_type` may be `None` if the response did not include the
    `Content-Type` header.
    """
    response = requests.get(image_url, timeout=timeout)
    response.raise_for_status()
    content_type = response.headers.get("Content-Type")
    return response.content, content_type


def build_filename(image_url: str, content_type: str | None) -> str:
    """Create a unique filename for an image download.

    Uses the response `content_type` to guess a suitable file extension, and
    falls back to the URL path suffix or `.img` when unknown. The returned
    filename is a UUID hex string with the chosen suffix.
    """
    suffix = None
    if content_type:
        suffix = mimetypes.guess_extension(content_type.split(";", 1)[0].strip())
    if not suffix:
        suffix = Path(urlparse(image_url).path).suffix or ".img"
    return f"{uuid.uuid4().hex}{suffix}"


def save_bytes(target_folder: str | Path, filename: str, data: bytes) -> Path:
    """Persist raw `data` bytes to `target_folder/filename` and return Path.

    Ensures the target folder exists before writing. Returns the `Path` of
    the written file.
    """
    folder = Path(target_folder)
    folder.mkdir(parents=True, exist_ok=True)
    file_path = folder / filename
    file_path.write_bytes(data)
    return file_path
