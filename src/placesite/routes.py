from __future__ import annotations

from flask import Blueprint, abort, current_app, request, send_file

from .extensions import db
from .models import ImageEntry, User
from .services.composite import composite_path, refresh_composite
from .services.storage import build_filename, download_image, save_bytes


api = Blueprint("api", __name__)


def _load_api_key() -> str | None:
    header_value = request.headers.get("X-API-Key")
    if header_value:
        return header_value.strip()
    authorization = request.headers.get("Authorization", "")
    if authorization.startswith("Bearer "):
        return authorization.removeprefix("Bearer ").strip()
    return None


def _require_user() -> User:
    api_key = _load_api_key()
    if not api_key:
        abort(401, description="Missing API key.")

    for user in User.query.all():
        if user.check_api_key(api_key):
            return user

    abort(401, description="Invalid API key.")


def _coerce_int_field(
    payload: dict,
    field_name: str,
    required: bool = False,
) -> int | None:
    value = payload.get(field_name)
    if value is None:
        if required:
            abort(400, description=f"Missing required field: {field_name}.")
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        abort(400, description=f"Field {field_name} must be an integer.")


def _coerce_float_field(payload: dict, field_name: str) -> float | None:
    value = payload.get(field_name)
    if value is None:
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        abort(400, description=f"Field {field_name} must be numeric.")


@api.post("/images")
def create_image_entry() -> tuple[dict, int]:
    user = _require_user()
    payload = request.get_json(silent=True) or {}

    image_url = payload.get("image_url")
    if not image_url:
        abort(400, description="Missing required field: image_url.")

    xpos = _coerce_int_field(payload, "xpos", required=True)
    ypos = _coerce_int_field(payload, "ypos", required=True)
    width = _coerce_int_field(payload, "width")
    height = _coerce_int_field(payload, "height")
    absolute_width = _coerce_int_field(payload, "absolute_width")
    absolute_height = _coerce_int_field(payload, "absolute_height")
    relative_width = _coerce_float_field(payload, "relative_width")
    relative_height = _coerce_float_field(payload, "relative_height")

    image_bytes, content_type = download_image(image_url)
    filename = build_filename(image_url, content_type)
    upload_folder = current_app.config["UPLOAD_FOLDER"]
    file_path = save_bytes(upload_folder, filename, image_bytes)

    image_entry = ImageEntry(
        user_id=user.id,
        image_url=image_url,
        file_path=str(file_path),
        xpos=xpos,
        ypos=ypos,
        width=width,
        height=height,
        relative_width=relative_width,
        relative_height=relative_height,
        absolute_width=absolute_width,
        absolute_height=absolute_height,
    )

    db.session.add(image_entry)
    db.session.commit()

    images = ImageEntry.query.order_by(
        ImageEntry.created_at.asc(),
        ImageEntry.id.asc(),
    ).all()
    composite_file = refresh_composite(current_app, images)

    return (
        {
            "id": image_entry.id,
            "image_url": image_entry.image_url,
            "file_path": image_entry.file_path,
            "composite_path": str(composite_file),
        },
        201,
    )


@api.get("/composite")
def latest_composite() -> object:
    image_file = composite_path(current_app)
    if not image_file.exists():
        abort(404, description="No composite has been generated yet.")
    return send_file(image_file, mimetype="image/png")
