from __future__ import annotations

from pathlib import Path

import pytest

from placesite import create_app
from placesite.extensions import db
from placesite.models import User


@pytest.fixture(name="app")
def flask_app_fixture(tmp_path: Path):
    """Pytest fixture that creates a Flask app configured for testing.

    Sets up temporary instance, uploads, and composite directories and an
    in-memory SQLite database for isolated tests.
    """
    instance_dir = tmp_path / "instance"
    upload_dir = tmp_path / "uploads"
    composite_dir = tmp_path / "composites"
    database_path = tmp_path / "test.sqlite"

    flask_app = create_app(
        {
            "TESTING": True,
            "ADMIN_API_KEY": "admin-secret",
            "SQLALCHEMY_DATABASE_URI": f"sqlite:///{database_path}",
            "UPLOAD_FOLDER": str(upload_dir),
            "COMPOSITE_FOLDER": str(composite_dir),
            "INSTANCE_PATH": str(instance_dir),
        }
    )

    with flask_app.app_context():
        db.drop_all()
        db.create_all()

    yield flask_app

    with flask_app.app_context():
        db.session.remove()
        db.drop_all()


@pytest.fixture()
def client(app):
    """Return a test client for the Flask application fixture."""
    return app.test_client()


@pytest.fixture()
def user(app):
    """Provide a test `User` account with a preset API key.

    Yields the created user and ensures database cleanup after the test.
    """
    with app.app_context():
        account = User(username="tester")
        account.set_api_key("secret-key")
        db.session.add(account)
        db.session.commit()
        db.session.refresh(account)
        yield account
        db.session.remove()
