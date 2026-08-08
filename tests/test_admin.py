from __future__ import annotations

from placesite.extensions import db
from placesite.models import User


def admin_headers() -> dict[str, str]:
    """Return the admin authentication headers used in tests."""
    return {"X-Admin-Key": "admin-secret"}


def test_admin_can_create_list_fetch_and_delete_users(client, app):
    """Admin endpoints should manage users by both ID and username."""
    create_response = client.post(
        "/admin/users",
        json={"username": "alice"},
        headers=admin_headers(),
    )

    assert create_response.status_code == 201
    created = create_response.get_json()
    assert created["username"] == "alice"
    assert created["api_key"]

    list_response = client.get("/admin/users", headers=admin_headers())
    assert list_response.status_code == 200
    assert list_response.get_json()["users"][0]["username"] == "alice"

    fetch_by_id = client.get(f"/admin/users/{created['id']}", headers=admin_headers())
    assert fetch_by_id.status_code == 200
    assert fetch_by_id.get_json()["username"] == "alice"

    fetch_by_name = client.get("/admin/users/alice", headers=admin_headers())
    assert fetch_by_name.status_code == 200
    assert fetch_by_name.get_json()["id"] == created["id"]

    delete_response = client.delete("/admin/users/alice", headers=admin_headers())
    assert delete_response.status_code == 200
    assert delete_response.get_json()["deleted"] is True

    with app.app_context():
        assert db.session.get(User, created["id"]) is None


def test_admin_can_view_and_revoke_user_keys(client, app):
    """Key endpoints should expose and revoke the stored hash."""
    with app.app_context():
        user = User(username="bob")
        user.set_api_key("bob-secret")
        db.session.add(user)
        db.session.commit()
        db.session.refresh(user)

    fetch_key_by_name = client.get("/admin/users/bob/key", headers=admin_headers())
    assert fetch_key_by_name.status_code == 200
    assert fetch_key_by_name.get_json()["user"]["api_key_hash"]

    revoke_by_id = client.delete(f"/admin/users/{user.id}/key", headers=admin_headers())
    assert revoke_by_id.status_code == 200
    assert revoke_by_id.get_json()["user"]["api_key_hash"] is None

    with app.app_context():
        stored = db.session.get(User, user.id)
        assert stored is not None
        assert stored.api_key_hash is None


def test_admin_routes_require_admin_key(client):
    """Admin endpoints should reject requests without admin credentials."""
    response = client.get("/admin/users")
    assert response.status_code == 401