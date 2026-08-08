"Test"

from __future__ import annotations

import importlib
import os
from pathlib import Path

from flask import Flask, Response, abort, send_file

from .config import DefaultConfig
from .extensions import db
from .routes import api
from .services.composite import composite_path


def create_app(test_config: dict | None = None) -> Flask:
    """Create and configure the Flask application instance.

    This sets default configuration values, creates instance folders for
    uploads and composites, initializes extensions (database), and registers
    the API blueprint. When `test_config` is provided it overrides defaults
    for testing.
    """
    app = Flask(__name__, instance_relative_config=True)

    instance_path = Path(app.instance_path)
    uploads_path = instance_path / "uploads"
    composites_path = instance_path / "composites"
    database_path = instance_path / "placesite.sqlite"

    app.config.from_mapping(
        SECRET_KEY=os.environ.get("SECRET_KEY", "dev"),
        ADMIN_API_KEY=os.environ.get("ADMIN_API_KEY"),
        SQLALCHEMY_DATABASE_URI=os.environ.get(
            "DATABASE_URL",
            f"sqlite:///{database_path}",
        ),
        SQLALCHEMY_TRACK_MODIFICATIONS=False,
        UPLOAD_FOLDER=str(uploads_path),
        COMPOSITE_FOLDER=str(composites_path),
    )
    app.config.from_object(DefaultConfig)

    if test_config is not None:
        app.config.update(test_config)

    uploads_path.mkdir(parents=True, exist_ok=True)
    composites_path.mkdir(parents=True, exist_ok=True)

    db.init_app(app)

    with app.app_context():
        importlib.import_module(".models", __name__)
        db.create_all()

    app.register_blueprint(api)

    @app.get("/")
    def index() -> object:
        """Serve an HTML page that displays the latest composite image."""
        html = """<!DOCTYPE html>
    <html lang="en">
    <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>PlaceSite</title>
    <style>
        html, body {
        margin: 0;
        width: 100%;
        height: 100%;
        background: #ffffff;
        overflow: hidden;
        }
        body {
        display: flex;
        align-items: stretch;
        justify-content: center;
        }
        img {
        display: block;
        width: 100vw;
        height: 100vh;
        object-fit: cover;
        background: #ffffff;
        }
    </style>
    </head>
    <body>
    <img src="/composite.png" alt="Latest composite">
    </body>
    </html>
    """
        return Response(html, mimetype="text/html")

    @app.get("/composite.png")
    def composite_image() -> object:
        """Serve the latest composite PNG image from the composite folder."""
        image_file = composite_path(app)
        if not image_file.exists():
            abort(404, description="No composite has been generated yet.")
        return send_file(image_file, mimetype="image/png")

    return app
