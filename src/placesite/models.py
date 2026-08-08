from __future__ import annotations

from datetime import datetime, timezone

from werkzeug.security import check_password_hash, generate_password_hash

from .extensions import db


class User(db.Model):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    api_key_hash = db.Column(db.String(255), nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=lambda: datetime.now(timezone.utc))

    images = db.relationship("ImageEntry", back_populates="user", cascade="all, delete-orphan")

    def set_api_key(self, api_key: str) -> None:
        """Store a hashed version of the user's API key."""
        self.api_key_hash = generate_password_hash(api_key)

    def check_api_key(self, api_key: str) -> bool:
        """Return whether `api_key` matches the stored hash."""
        if not self.api_key_hash:
            return False
        return check_password_hash(self.api_key_hash, api_key)

    def to_public_dict(self) -> dict:
        """Return the user fields that are safe to expose through the API."""
        return {
            "id": self.id,
            "username": self.username,
            "created_at": self.created_at.isoformat(),
        }


class ImageEntry(db.Model):
    __tablename__ = "images"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    image_url = db.Column(db.Text, nullable=False)
    file_path = db.Column(db.Text, nullable=False)
    xpos = db.Column(db.Integer, nullable=False)
    ypos = db.Column(db.Integer, nullable=False)
    width = db.Column(db.Integer, nullable=True)
    height = db.Column(db.Integer, nullable=True)
    relative_width = db.Column(db.Float, nullable=True)
    relative_height = db.Column(db.Float, nullable=True)
    absolute_width = db.Column(db.Integer, nullable=True)
    absolute_height = db.Column(db.Integer, nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=lambda: datetime.now(timezone.utc))

    user = db.relationship("User", back_populates="images")
