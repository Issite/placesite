#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import os
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from urllib import error, request
from urllib.parse import urljoin

from dotenv import load_dotenv

# Load environment variables from .env file
ROOT = Path(__file__).resolve().parent
load_dotenv(ROOT / ".env")


@dataclass(slots=True)
class ApiResult:
    status_code: int
    content_type: str
    body: str


def _build_url(base_url: str, path: str) -> str:
    return urljoin(base_url.rstrip("/") + "/", path.lstrip("/"))


def _default_base_url() -> str:
    return os.environ.get("PLACESITE_ADMIN_ENDPOINT", "http://127.0.0.1:5000")


def _default_admin_key() -> str | None:
    return os.environ.get("PLACESITE_ADMIN_KEY")


def _request_json(
    method: str,
    base_url: str,
    path: str,
    admin_key: str,
    payload: dict[str, Any] | None = None,
) -> ApiResult:
    headers = {
        "Accept": "application/json",
        "Content-Type": "application/json",
        "X-Admin-Key": admin_key,
    }
    data = None if payload is None else json.dumps(payload).encode("utf-8")
    req = request.Request(
        _build_url(base_url, path),
        data=data,
        method=method,
        headers=headers,
    )

    with request.urlopen(req) as response:
        body = response.read().decode("utf-8", errors="replace")
        return ApiResult(
            status_code=response.status,
            content_type=response.headers.get("Content-Type", ""),
            body=body,
        )


def _print_body(result: ApiResult) -> None:
    body = result.body.strip()
    if not body:
        return

    if "application/json" in result.content_type.lower():
        try:
            parsed = json.loads(body)
        except json.JSONDecodeError:
            print(body)
            return
        print(json.dumps(parsed, indent=2, sort_keys=False))
        return

    print(body)


def _print_error(exc: error.HTTPError) -> int:
    body = exc.read().decode("utf-8", errors="replace").strip()
    print(f"error: {exc.code} {exc.reason}", file=sys.stderr)
    if body:
        try:
            parsed = json.loads(body)
        except json.JSONDecodeError:
            print(body, file=sys.stderr)
        else:
            formatted = json.dumps(parsed, indent=2, sort_keys=False)
            print(formatted, file=sys.stderr)
    return 1


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Interact with the PlaceSite admin API.",
    )
    parser.add_argument(
        "--base-url",
        default=_default_base_url(),
        help="Base server URL (default: %(default)s)",
    )
    parser.add_argument(
        "--admin-key",
        default=_default_admin_key(),
        help=(
            "Admin API key for X-Admin-Key authentication "
            "(or set PLACESITE_ADMIN_KEY)"
        ),
    )

    subparsers = parser.add_subparsers(dest="command", required=True)

    subparsers.add_parser("list-users", help="List all users")

    create_user = subparsers.add_parser("create-user", help="Create a user")
    create_user.add_argument("username", help="Username for the new user")
    create_user.add_argument(
        "--api-key",
        dest="api_key",
        help="Explicit API key to store instead of generating one",
    )

    get_user = subparsers.add_parser(
        "get-user",
        help="Fetch a user by ID or username",
    )
    get_user.add_argument("identifier", help="Numeric ID or username")

    delete_user = subparsers.add_parser(
        "delete-user",
        help="Delete a user by ID or username",
    )
    delete_user.add_argument("identifier", help="Numeric ID or username")

    get_key = subparsers.add_parser(
        "get-key",
        help="Fetch the stored API key hash",
    )
    get_key.add_argument("identifier", help="Numeric ID or username")

    revoke_key = subparsers.add_parser(
        "revoke-key",
        help="Revoke a user's API key",
    )
    revoke_key.add_argument("identifier", help="Numeric ID or username")

    return parser.parse_args()


def main() -> int:
    args = parse_args()

    if not args.admin_key:
        print(
            "error: missing admin key; pass --admin-key or set "
            "PLACESITE_ADMIN_KEY",
            file=sys.stderr,
        )
        return 2

    try:
        if args.command == "list-users":
            result = _request_json(
                "GET",
                args.base_url,
                "/admin/users",
                args.admin_key,
            )
        elif args.command == "create-user":
            payload: dict[str, Any] = {"username": args.username}
            if args.api_key:
                payload["api_key"] = args.api_key
            result = _request_json(
                "POST",
                args.base_url,
                "/admin/users",
                args.admin_key,
                payload,
            )
        elif args.command == "get-user":
            result = _request_json(
                "GET",
                args.base_url,
                f"/admin/users/{args.identifier}",
                args.admin_key,
            )
        elif args.command == "delete-user":
            result = _request_json(
                "DELETE",
                args.base_url,
                f"/admin/users/{args.identifier}",
                args.admin_key,
            )
        elif args.command == "get-key":
            result = _request_json(
                "GET",
                args.base_url,
                f"/admin/users/{args.identifier}/key",
                args.admin_key,
            )
        elif args.command == "revoke-key":
            result = _request_json(
                "DELETE",
                args.base_url,
                f"/admin/users/{args.identifier}/key",
                args.admin_key,
            )
        else:
            raise AssertionError(f"Unsupported command: {args.command}")
    except error.HTTPError as exc:
        return _print_error(exc)
    except error.URLError as exc:
        print(f"error: {exc.reason}", file=sys.stderr)
        return 1

    _print_body(result)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
