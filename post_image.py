#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import os
import sys
from urllib import error, request


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Post an image URL to the PlaceSite /images endpoint.",
    )
    parser.add_argument("image_url", help="URL of the image to submit")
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

    payload: dict[str, object] = {
        "image_url": args.image_url,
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

    data = json.dumps(payload).encode("utf-8")
    req = request.Request(
        args.endpoint,
        data=data,
        method="POST",
        headers={
            "Content-Type": "application/json",
            "Accept": "application/json",
            "X-API-Key": args.api_key,
        },
    )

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