#!/usr/bin/env python3
from __future__ import annotations

import os
import sys
from pathlib import Path

from dotenv import load_dotenv

# Load environment variables from .env file
ROOT = Path(__file__).resolve().parent
load_dotenv(ROOT / ".env")

# Ensure `src` is on sys.path so the `placesite` package can be imported
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from placesite import create_app  # type: ignore


def main() -> None:
    """Create the Flask app and run the development server.

    Reads configuration from environment variables (PORT and FLASK_DEBUG)
    and starts the Flask development server bound to 0.0.0.0.
    """
    app = create_app()
    port = int(os.environ.get("PORT", "5000"))
    debug = os.environ.get("FLASK_DEBUG", "0") in ("1", "true", "True")
    app.run(host="0.0.0.0", port=port, debug=debug)


if __name__ == "__main__":
    main()
