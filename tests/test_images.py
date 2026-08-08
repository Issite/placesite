from __future__ import annotations

from io import BytesIO
from datetime import datetime, timezone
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


def read_composite_image(app):
    """Open the generated composite image in RGBA mode for assertions."""
    with app.app_context():
        with Image.open(composite_path(app)) as composite:
            return composite.convert("RGBA")


def test_create_image_entry_and_refreshes_composite(
    client,
    app,
    user,
    monkeypatch,
):
    """Creating an image entry should persist the file and refresh the composite."""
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


def test_create_image_entry_accepts_multipart_upload(
    client,
    app,
    user,
    monkeypatch,
):
    """Multipart uploads should store the file without downloading from a URL."""
    def unexpected_download(_image_url: str):
        raise AssertionError("download_image should not be called for uploads")

    monkeypatch.setattr("placesite.routes.download_image", unexpected_download)

    response = client.post(
        "/images",
        data={
            "image": (BytesIO(make_png_bytes()), "local-image.png"),
            "xpos": "4",
            "ypos": "5",
        },
        headers={
            "X-API-Key": "secret-key",
        },
        content_type="multipart/form-data",
    )

    assert response.status_code == 201

    with app.app_context():
        payload = response.get_json()
        entry = db.session.get(ImageEntry, payload["id"])
        assert entry is not None
        assert entry.image_url == "upload://local-image.png"
        assert entry.xpos == 4
        assert entry.ypos == 5
        assert Path(entry.file_path).exists()
        assert composite_path(app).exists()


def test_composite_places_images_at_top_left_corner(
    client,
    app,
    user,
    monkeypatch,
):
    """Composite output should place the first image at its configured offset."""
    monkeypatch.setattr("placesite.routes.download_image", fake_download_image)

    client.post(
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

    assert user.username == "tester"

    composite = read_composite_image(app)

    assert composite.size == (1920, 1080)
    assert composite.getpixel((2, 3)) == (255, 0, 0, 255)
    assert composite.getpixel((1, 3)) == (255, 255, 255, 255)
    assert composite.getpixel((2, 2)) == (255, 255, 255, 255)

# REmoved because aspect ratio is set in env file and not in the test. The test is no longer valid.
"""
def test_composite_preserves_aspect_ratio_for_one_sided_absolute_size(
    client,
    app,
    user,
    monkeypatch,
):
    \"\"\"A single absolute dimension should preserve the source aspect ratio.\"\"\"
    def download_wide_image(_image_url: str):
        \"\"\"Return a wide PNG so resize behavior can be verified.\"\"\"
        return make_png_bytes(size=(4, 2)), "image/png"

    monkeypatch.setattr("placesite.routes.download_image", download_wide_image)

    client.post(
        "/images",
        json={
            "image_url": "https://example.com/image.png",
            "xpos": 0,
            "ypos": 0,
            "absolute_width": 8,
        },
        headers={
            "X-API-Key": "secret-key",
        },
    )

    assert user.username == "tester"

    composite = read_composite_image(app)

    assert composite.size == (8, 4)
    assert composite.getpixel((7, 3)) == (255, 0, 0, 255)
"""

def test_composite_stretches_when_both_absolute_dimensions_are_set(
    client,
    app,
    user,
    monkeypatch,
):
    """Two absolute dimensions should force the image to stretch."""
    def download_wide_image(_image_url: str):
        """Return a wide PNG so stretch behavior can be verified."""
        return make_png_bytes(size=(4, 2)), "image/png"

    monkeypatch.setattr("placesite.routes.download_image", download_wide_image)

    client.post(
        "/images",
        json={
            "image_url": "https://example.com/image.png",
            "xpos": 0,
            "ypos": 0,
            "absolute_width": 8,
            "absolute_height": 10,
        },
        headers={
            "X-API-Key": "secret-key",
        },
    )

    assert user.username == "tester"

    composite = read_composite_image(app)

    assert composite.size == (1920, 1080)
    assert composite.getpixel((7, 9)) == (255, 0, 0, 255)
    assert composite.getpixel((8, 9)) == (255, 255, 255, 255)

# Removed because aspect ratio is set in env file and not in the test. The test is no longer valid.
"""
def test_composite_preserves_aspect_ratio_for_one_sided_relative_size(
    client,
    app,
    user,
    monkeypatch,
):
    \"\"\"A single relative dimension should preserve the source aspect ratio.\"\"\"
    def download_wide_image(_image_url: str):
        \"\"\"Return a wide PNG so relative resize behavior can be verified.\"\"\"
        return make_png_bytes(size=(4, 2)), "image/png"

    monkeypatch.setattr("placesite.routes.download_image", download_wide_image)

    client.post(
        "/images",
        json={
            "image_url": "https://example.com/image.png",
            "xpos": 0,
            "ypos": 0,
            "relative_width": 2.0,
        },
        headers={
            "X-API-Key": "secret-key",
        },
    )

    assert user.username == "tester"

    composite = read_composite_image(app)

    assert composite.size == (8, 4)
    assert composite.getpixel((7, 3)) == (255, 0, 0, 255)
"""

def test_create_image_entry_orders_composite_by_sequence_id(
    client,
    app,
    user,
    monkeypatch,
):
    """Composite refresh should process image entries in ID order."""
    timestamps = iter(
        [
            datetime(2026, 8, 7, 12, 0, tzinfo=timezone.utc),
            datetime(2026, 8, 7, 11, 59, tzinfo=timezone.utc),
        ]
    )
    captured_ids: list[int] = []

    class FrozenDateTime:
        """Freeze `datetime.now` so IDs can be assigned deterministically."""

        @staticmethod
        def now(_tz=None):
            """Return the next frozen timestamp from the test sequence."""
            return next(timestamps)

    def fake_refresh_composite(_app, images):
        """Capture the image IDs used to regenerate the composite."""
        captured_ids[:] = [entry.id for entry in images]
        return composite_path(app)

    monkeypatch.setattr("placesite.models.datetime", FrozenDateTime)
    refresh_composite_target = "placesite.routes.refresh_composite"
    monkeypatch.setattr(refresh_composite_target, fake_refresh_composite)
    monkeypatch.setattr("placesite.routes.download_image", fake_download_image)

    first_response = client.post(
        "/images",
        json={
            "image_url": "https://example.com/first.png",
            "xpos": 0,
            "ypos": 0,
        },
        headers={
            "X-API-Key": "secret-key",
        },
    )
    second_response = client.post(
        "/images",
        json={
            "image_url": "https://example.com/second.png",
            "xpos": 1,
            "ypos": 1,
        },
        headers={
            "X-API-Key": "secret-key",
        },
    )

    assert first_response.status_code == 201
    assert second_response.status_code == 201
    assert captured_ids == [1, 2]


def test_root_serves_latest_composite(
    client,
    app,
    user,
    monkeypatch,
):
    """The root route should serve the generated composite image."""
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
    assert response.mimetype == "text/html"
    assert "<img" in response.get_data(as_text=True)
    assert "/composite.png" in response.get_data(as_text=True)
    assert user.username == "tester"
    assert composite_path(app).exists()

    image_response = client.get("/composite.png")

    assert image_response.status_code == 200
    assert image_response.mimetype == "image/png"


def test_missing_api_key_rejected(client):
    """Requests without an API key should be rejected with 401."""
    response = client.post(
        "/images",
        json={
            "image_url": "https://example.com/image.png",
            "xpos": 0,
            "ypos": 0,
        },
    )

    assert response.status_code == 401
