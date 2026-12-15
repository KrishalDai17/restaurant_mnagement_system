# backend/tests/test_auth.py
# Unit and integration tests for authentication

import pytest
from fastapi.testclient import TestClient
from datetime import timedelta

from app.security.jwt import (
    hash_password, verify_password,
    create_access_token, create_refresh_token,
    verify_token, decode_token, is_token_expired,
)


class TestPasswordHashing:
    def test_hash_password_creates_different_hash_each_time(self):
        password = "SecurePass123!"
        hash1 = hash_password(password)
        hash2 = hash_password(password)
        assert hash1 != hash2  # bcrypt includes random salt

    def test_verify_correct_password(self):
        password = "SecurePass123!"
        hashed = hash_password(password)
        assert verify_password(password, hashed) is True

    def test_verify_incorrect_password(self):
        hashed = hash_password("SecurePass123!")
        assert verify_password("WrongPassword", hashed) is False

    def test_empty_password_handling(self):
        hashed = hash_password("validpassword123")
        assert verify_password("", hashed) is False


class TestJWTTokens:
    def test_create_access_token_contains_claims(self):
        data = {"sub": "user-123", "username": "john", "role": "waiter"}
        token = create_access_token(data)
        payload = decode_token(token)

        assert payload["sub"] == "user-123"
        assert payload["username"] == "john"
        assert payload["role"] == "waiter"
        assert payload["type"] == "access"
        assert "jti" in payload
        assert "exp" in payload

    def test_create_refresh_token_has_longer_expiry(self):
        data = {"sub": "user-123"}
        access = create_access_token(data, expires_delta=timedelta(minutes=30))
        refresh = create_refresh_token(data, expires_delta=timedelta(days=7))

        access_payload = decode_token(access)
        refresh_payload = decode_token(refresh)

        assert refresh_payload["exp"] > access_payload["exp"]
        assert refresh_payload["type"] == "refresh"

    def test_verify_token_rejects_wrong_type(self):
        data = {"sub": "user-123"}
        access_token = create_access_token(data)

        # Should fail when checking for refresh type
        result = verify_token(access_token, token_type="refresh")
        assert result is None

    def test_verify_token_accepts_correct_type(self):
        data = {"sub": "user-123"}
        access_token = create_access_token(data)

        result = verify_token(access_token, token_type="access")
        assert result is not None
        assert result["sub"] == "user-123"

    def test_decode_invalid_token_returns_none(self):
        result = decode_token("invalid.token.string")
        assert result is None

    def test_expired_token_is_detected(self):
        data = {"sub": "user-123"}
        token = create_access_token(data, expires_delta=timedelta(seconds=-10))
        assert is_token_expired(token) is True

    def test_fresh_token_is_not_expired(self):
        data = {"sub": "user-123"}
        token = create_access_token(data, expires_delta=timedelta(minutes=30))
        assert is_token_expired(token) is False


class TestRolePermissions:
    """Tests for RBAC permission checking logic"""

    def test_super_admin_has_all_permissions(self):
        from app.security.permissions import CurrentUser

        user = CurrentUser(
            id="1", username="admin", email="admin@test.com", role="super_admin"
        )
        assert user.has_permission("user.delete") is True
        assert user.has_permission("order.create") is True
        assert user.is_super_admin() is True

    def test_waiter_cannot_access_admin_permissions(self):
        from app.security.permissions import CurrentUser

        user = CurrentUser(
            id="2", username="waiter1", email="waiter@test.com", role="waiter"
        )
        assert user.has_permission("order.create") is True
        assert user.has_permission("user.delete") is False
        assert user.has_permission("inventory.edit") is False

    def test_kitchen_can_update_order_status(self):
        from app.security.permissions import CurrentUser

        user = CurrentUser(
            id="3", username="chef1", email="chef@test.com", role="kitchen"
        )
        assert user.has_permission("kitchen.update_status") is True
        assert user.has_permission("cashier.process_payment") is False

    def test_cashier_can_process_payments(self):
        from app.security.permissions import CurrentUser

        user = CurrentUser(
            id="4", username="cashier1", email="cashier@test.com", role="cashier"
        )
        assert user.has_permission("cashier.process_payment") is True
        assert user.has_permission("kitchen.update_status") is False

    def test_has_any_permission(self):
        from app.security.permissions import CurrentUser

        user = CurrentUser(id="5", username="m1", email="m@test.com", role="manager")
        assert user.has_any_permission(["user.delete", "order.view"]) is True
        assert user.has_any_permission(["user.delete", "user.create"]) is False

    def test_waiter_table_access_control(self):
        from app.security.permissions import check_waiter_table_access, CurrentUser

        waiter = CurrentUser(id="10", username="w1", email="w@test.com", role="waiter")
        admin = CurrentUser(id="99", username="a1", email="a@test.com", role="super_admin")

        # Waiter can only access their own assigned table
        assert check_waiter_table_access(waiter, "10") is True
        assert check_waiter_table_access(waiter, "20") is False

        # Admin can access any table
        assert check_waiter_table_access(admin, "10") is True
        assert check_waiter_table_access(admin, "999") is True
