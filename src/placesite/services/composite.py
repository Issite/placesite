from __future__ import annotations

from pathlib import Path

from PIL import Image


def composite_path(app) -> Path:
    return Path(app.config["COMPOSITE_FOLDER"]) / "latest.png"


def _target_size(entry, source_size: tuple[int, int]) -> tuple[int, int]:
    source_width, source_height = source_size

    width = entry.width if entry.width is not None else entry.absolute_width
    height = entry.height if entry.height is not None else entry.absolute_height

    if entry.relative_width is not None:
        width = max(1, round(source_width * entry.relative_width))
    if entry.relative_height is not None:
        height = max(1, round(source_height * entry.relative_height))

    return width or source_width, height or source_height


def refresh_composite(app, images) -> Path:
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
