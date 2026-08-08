from __future__ import annotations

from io import BytesIO
from pathlib import Path

from PIL import Image

from placesite.extensions import db
from placesite.models import ImageEntry
from placesite.services.composite import composite_path


def make_png_bytes(
    color: tuple[int, int, int, int] = (255, 0, 0, 255),
    size: tuple[int, int] = (4, 4),
) -> bytes:
    """Create a small in-memory PNG image and return its bytes.

    Useful for tests that need predictable image content without network
    access.
    """
    image = Image.new("RGBA", size, color)
    buffer = BytesIO()
    image.save(buffer, format="PNG")
    return buffer.getvalue()


def fake_download_image(_image_url: str):
    """A test replacement for `download_image` that returns a PNG payload.

    Ignores the input URL and returns a small red PNG and the MIME type.
    """
    return make_png_bytes(), "image/png"


def test_create_image_entry_and_refreshes_composite(
    client,
    app,
    user,
    monkeypatch,
):
    monkeypatch.setattr("placesite.routes.download_image", fake_download_image)

    response = client.post(
        "/images",
        json={
            "image_url": "https://example.com/image.png",
            "xpos": 2,
            "ypos": 3,
        },
        headers={
            "X-API-Key": "secret-key",
        },
    )

    assert response.status_code == 201
    assert user.username == "tester"

    with app.app_context():
        payload = response.get_json()
        entry = db.session.get(ImageEntry, payload["id"])
        assert entry is not None
        assert entry.xpos == 2
        assert entry.ypos == 3
        assert Path(entry.file_path).exists()
        assert composite_path(app).exists()


def test_root_serves_latest_composite(
    client,
    app,
    user,
    monkeypatch,
):
    monkeypatch.setattr("placesite.routes.download_image", fake_download_image)

    client.post(
        "/images",
        json={
            "image_url": "https://example.com/image.png",
            "xpos": 0,
            "ypos": 0,
        },
        headers={
            "X-API-Key": "secret-key",
        },
    )

    response = client.get("/")

    assert response.status_code == 200
    assert response.mimetype == "image/png"
    assert user.username == "tester"
    assert composite_path(app).exists()


def test_missing_api_key_rejected(client):
    response = client.post(
        "/images",
        json={
            "image_url": "https://example.com/image.png",
            "xpos": 0,
            "ypos": 0,
        },
    )

    assert response.status_code == 401
