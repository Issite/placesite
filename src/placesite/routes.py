from __future__ import annotations

from flask import Blueprint, abort, current_app, request, send_file

from .extensions import db
from .models import ImageEntry, User
from .services.composite import composite_path, refresh_composite
from .services.storage import build_filename, download_image, save_bytes


api = Blueprint("api", __name__)


def _load_api_key() -> str | None:
    """Extract an API key from request headers.

    Looks for `X-API-Key` header first, then an `Authorization: Bearer <key>`
    header and returns the key string if present. Returns `None` when no key
    is found.
    """
    header_value = request.headers.get("X-API-Key")
    if header_value:
        return header_value.strip()
    authorization = request.headers.get("Authorization", "")
    if authorization.startswith("Bearer "):
        return authorization.removeprefix("Bearer ").strip()
    return None


def _require_user() -> User:
    """Validate the request API key and return the matching `User`.

    If no API key is provided or no user matches the provided key, aborts the
    request with a 401 error.
    """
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
    """Read and coerce an integer field from a JSON payload.

    If `required` is True and the field is missing, abort with 400. If the
    value cannot be converted to `int`, abort with 400.
    """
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
    """Read and coerce a numeric (float) field from a JSON payload.

    Returns `None` when the field is missing. Aborts with 400 if conversion
    to `float` fails.
    """
    value = payload.get(field_name)
    if value is None:
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        abort(400, description=f"Field {field_name} must be numeric.")


def _payload_and_upload() -> tuple[dict, object | None]:
    """Read request data from JSON or multipart form submissions.

    Returns a tuple of the parsed form payload and an uploaded file object when
    the request includes a multipart image file named `image`.
    """
    if request.files:
        return request.form.to_dict(), request.files.get("image")
    return request.get_json(silent=True) or {}, None


@api.post("/images")
def create_image_entry() -> tuple[dict, int]:
    """Create a new ImageEntry from a JSON payload and refresh composite.

    Expects JSON containing `image_url`, `xpos`, `ypos` and optional sizing
    fields, or multipart form data containing an `image` upload and placement
    fields. Downloads or stores the image, saves it to the upload folder,
    creates a database entry, regenerates the composite, and returns the
    created resource representation with HTTP 201.
    """
    user = _require_user()
    payload, uploaded_file = _payload_and_upload()

    if uploaded_file is not None:
        if not uploaded_file.filename:
            abort(400, description="Missing uploaded filename.")
        image_bytes = uploaded_file.read()
        content_type = uploaded_file.mimetype or uploaded_file.content_type
        image_source = payload.get("image_url") or f"upload://{uploaded_file.filename}"
    else:
        image_source = payload.get("image_url")
        if not image_source:
            abort(400, description="Missing required field: image_url.")

        image_bytes, content_type = download_image(image_source)

    xpos = _coerce_int_field(payload, "xpos", required=True)
    ypos = _coerce_int_field(payload, "ypos", required=True)
    width = _coerce_int_field(payload, "width")
    height = _coerce_int_field(payload, "height")
    absolute_width = _coerce_int_field(payload, "absolute_width")
    absolute_height = _coerce_int_field(payload, "absolute_height")
    relative_width = _coerce_float_field(payload, "relative_width")
    relative_height = _coerce_float_field(payload, "relative_height")

    filename = build_filename(str(image_source), content_type)
    upload_folder = current_app.config["UPLOAD_FOLDER"]
    file_path = save_bytes(upload_folder, filename, image_bytes)

    image_entry = ImageEntry(
        user_id=user.id,
        image_url=str(image_source),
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

    images = ImageEntry.query.order_by(ImageEntry.id.asc()).all()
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
    """Return the most recently generated composite image.

    Serves the `latest.png` file from the configured composite folder or
    returns a 404 when none exists.
    """
    image_file = composite_path(current_app)
    if not image_file.exists():
        abort(404, description="No composite has been generated yet.")
    return send_file(image_file, mimetype="image/png")
