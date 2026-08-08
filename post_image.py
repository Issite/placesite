#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import mimetypes
import os
import sys
from pathlib import Path
from urllib.parse import urlparse
from urllib import error, request
import uuid

from dotenv import load_dotenv

# Load environment variables from .env file
ROOT = Path(__file__).resolve().parent
load_dotenv(ROOT / ".env")


def _is_url(value: str) -> bool:
    parsed = urlparse(value)
    return parsed.scheme in {"http", "https"} and bool(parsed.netloc)


def _build_multipart_body(
    fields: dict[str, object],
    file_field_name: str,
    file_path: Path,
) -> tuple[bytes, str]:
    boundary = f"----placesite{uuid.uuid4().hex}"
    content_type = mimetypes.guess_type(file_path.name)[0] or "application/octet-stream"
    body_parts: list[bytes] = []

    for field_name, value in fields.items():
        body_parts.extend(
            [
                f"--{boundary}\r\n".encode(),
                f'Content-Disposition: form-data; name="{field_name}"\r\n'.encode(),
                b"\r\n",
                str(value).encode(),
                b"\r\n",
            ]
        )

    file_bytes = file_path.read_bytes()
    body_parts.extend(
        [
            f"--{boundary}\r\n".encode(),
            (
                f'Content-Disposition: form-data; name="{file_field_name}"; '
                f'filename="{file_path.name}"\r\n'
            ).encode(),
            f"Content-Type: {content_type}\r\n".encode(),
            b"\r\n",
            file_bytes,
            b"\r\n",
            f"--{boundary}--\r\n".encode(),
        ]
    )

    return b"".join(body_parts), boundary


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Post an image URL or upload a local image file to PlaceSite.",
    )
    parser.add_argument(
        "source",
        nargs="?",
        help="Image URL or local file path (a local file path uploads the file)",
    )
    parser.add_argument(
        "--endpoint",
        default=os.environ.get("PLACESITE_ENDPOINT", "http://127.0.0.1:5000/images"),
        help="Target API endpoint (default: %(default)s)",
    )
    parser.add_argument(
        "--api-key",
        default=os.environ.get("PLACESITE_API_KEY"),
        help="API key for X-API-Key authentication (or set PLACESITE_API_KEY)",
    )
    parser.add_argument("--file", dest="file_path", help="Local image file to upload")
    parser.add_argument(
        "--image-url",
        dest="image_url",
        help="Explicit image URL to submit instead of uploading a file",
    )
    parser.add_argument("--xpos", type=int, default=0, help="Horizontal position")
    parser.add_argument("--ypos", type=int, default=0, help="Vertical position")
    parser.add_argument("--width", type=int, help="Optional width override")
    parser.add_argument("--height", type=int, help="Optional height override")
    parser.add_argument(
        "--absolute-width",
        type=int,
        dest="absolute_width",
        help="Optional absolute width override",
    )
    parser.add_argument(
        "--absolute-height",
        type=int,
        dest="absolute_height",
        help="Optional absolute height override",
    )
    parser.add_argument(
        "--relative-width",
        type=float,
        dest="relative_width",
        help="Optional relative width override",
    )
    parser.add_argument(
        "--relative-height",
        type=float,
        dest="relative_height",
        help="Optional relative height override",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()

    if not args.api_key:
        print(
            "error: missing API key; pass --api-key or set PLACESITE_API_KEY",
            file=sys.stderr,
        )
        return 2

    source_file: Path | None = None
    image_url: str | None = None

    if args.file_path:
        source_file = Path(args.file_path)
    elif args.image_url:
        image_url = args.image_url
    elif args.source:
        source_path = Path(args.source)
        if source_path.exists():
            source_file = source_path
        elif _is_url(args.source):
            image_url = args.source
        else:
            print(
                "error: source must be a local file path or an http(s) URL",
                file=sys.stderr,
            )
            return 2
    else:
        print(
            "error: provide a source image path/URL, --file, or --image-url",
            file=sys.stderr,
        )
        return 2

    payload: dict[str, object] = {
        "xpos": args.xpos,
        "ypos": args.ypos,
    }

    for field in (
        "width",
        "height",
        "absolute_width",
        "absolute_height",
        "relative_width",
        "relative_height",
    ):
        value = getattr(args, field)
        if value is not None:
            payload[field] = value

    headers = {
        "Accept": "application/json",
        "X-API-Key": args.api_key,
    }

    if source_file is not None:
        if not source_file.exists():
            print(f"error: file not found: {source_file}", file=sys.stderr)
            return 2

        multipart_payload, boundary = _build_multipart_body(payload, "image", source_file)
        headers["Content-Type"] = f"multipart/form-data; boundary={boundary}"
        data = multipart_payload
    else:
        payload["image_url"] = image_url
        data = json.dumps(payload).encode("utf-8")
        headers["Content-Type"] = "application/json"

    req = request.Request(args.endpoint, data=data, method="POST", headers=headers)

    try:
        with request.urlopen(req) as response:
            body = response.read().decode("utf-8", errors="replace")
            if body:
                print(body)
            return 0
    except error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")
        print(f"error: {exc.code} {exc.reason}", file=sys.stderr)
        if body:
            print(body, file=sys.stderr)
        return 1
    except error.URLError as exc:
        print(f"error: {exc.reason}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())