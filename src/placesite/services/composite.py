from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING, Iterable

from PIL import Image

if TYPE_CHECKING:
    from flask import Flask
    from ..models import ImageEntry


def composite_path(app: "Flask") -> Path:
    """Return the filesystem `Path` for the application's latest composite.

    Uses the Flask application configuration key `COMPOSITE_FOLDER` and
    appends a fixed filename `latest.png`.
    """
    return Path(app.config["COMPOSITE_FOLDER"]) / "latest.png"


def _resolve_pixel_size(
    width: int | None,
    height: int | None,
    source_size: tuple[int, int],
) -> tuple[int, int] | None:
    """Resolve pixel dimensions while preserving aspect ratio when needed."""
    source_width, source_height = source_size

    if width is None and height is None:
        return None
    if width is None:
        assert height is not None
        width = max(1, round(height * source_width / source_height))
    elif height is None:
        height = max(1, round(width * source_height / source_width))

    return max(1, width), max(1, height)


def _resolve_relative_size(
    relative_width: float | None,
    relative_height: float | None,
    source_size: tuple[int, int],
) -> tuple[int, int] | None:
    """Resolve scale factors while preserving aspect ratio when needed."""
    source_width, source_height = source_size

    if relative_width is None and relative_height is None:
        return None

    scale = relative_width if relative_width is not None else relative_height
    assert scale is not None
    width = max(1, round(source_width * scale))
    height = max(1, round(source_height * scale))

    if relative_width is not None and relative_height is not None:
        width = max(1, round(source_width * relative_width))
        height = max(1, round(source_height * relative_height))

    return width, height


def _target_size(
    entry: "ImageEntry",
    source_size: tuple[int, int],
) -> tuple[int, int]:
    """Compute the target width and height for an image entry.

    Size fields are resolved in priority order: `width`/`height`, then
    `absolute_width`/`absolute_height`, then `relative_width`/
    `relative_height`. When only one dimension is provided in a pair, the
    missing side is derived from the source image's aspect ratio. When both are
    provided, the image is stretched to the requested size.
    """
    target_size = _resolve_pixel_size(entry.width, entry.height, source_size)
    if target_size is not None:
        return target_size

    target_size = _resolve_pixel_size(
        entry.absolute_width,
        entry.absolute_height,
        source_size,
    )
    if target_size is not None:
        return target_size

    target_size = _resolve_relative_size(
        entry.relative_width,
        entry.relative_height,
        source_size,
    )
    if target_size is not None:
        return target_size

    return source_size


def refresh_composite(app: "Flask", images: Iterable["ImageEntry"]) -> Path:
    """Build and save a composite image from ordered image entries.

    Given a Flask app and an iterable of `ImageEntry` objects (ordered), this
    function loads each entry's image, resizes it according to entry sizing
    rules, pastes them into a single RGBA canvas at their configured
    positions, writes the `latest.png` file under the composite folder, and
    returns the `Path` to the written file.
    """
    output_path = composite_path(app)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    entries = list(images)
    if not entries:
        canvas = Image.new("RGBA", (1, 1), (0, 0, 0, 0))
        canvas.save(output_path, format="PNG")
        return output_path

    prepared: list[tuple[object, Image.Image, int, int]] = []
    max_width = 1
    max_height = 1

    for entry in entries:
        with Image.open(entry.file_path) as source_image:
            converted = source_image.convert("RGBA")
            target_width, target_height = _target_size(entry, converted.size)
            if (target_width, target_height) != converted.size:
                converted = converted.resize((target_width, target_height))
            prepared.append((entry, converted, target_width, target_height))
            max_width = max(max_width, entry.xpos + target_width)
            max_height = max(max_height, entry.ypos + target_height)

    canvas = Image.new("RGBA", (max_width, max_height), (0, 0, 0, 0))
    for entry, prepared_image, _, _ in prepared:
        canvas.paste(prepared_image, (entry.xpos, entry.ypos), prepared_image)

    canvas.save(output_path, format="PNG")
    return output_path
