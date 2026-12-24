"""Regression tests for the shared access-code API gate."""

import jwt
import pytest
from fastapi.routing import APIRoute
from fastapi.testclient import TestClient


class TestAccessCodeAuth:
    @pytest.mark.parametrize(
        "method, path",
        [
            ("GET", "/api/providers"),
            ("POST", "/api/sessions"),
            ("POST", "/api/sessions/test-session/docs"),
            ("POST", "/api/sessions/test-session/manual-doc"),
            ("POST", "/api/sessions/test-session/questionnaire"),
            ("POST", "/api/sessions/test-session/process"),
            ("GET", "/api/sessions/test-session/status"),
            ("GET", "/api/sessions/test-session/stream"),
            ("GET", "/api/sessions/test-session/answers"),
            ("PATCH", "/api/sessions/test-session/answers/q-1"),
            ("GET", "/api/sessions/test-session/export/excel"),
            ("GET", "/api/sessions/test-session/export/pdf"),
            ("GET", "/api/audit"),
            ("GET", "/api/audit/supabase"),
            ("GET", "/api/sessions/test-session/summary"),
        ],
    )
    def test_every_business_route_rejects_missing_code(self, client, method, path):
        with TestClient(client.app) as unauthenticated:
            response = unauthenticated.request(method, path)
        assert response.status_code == 401
        assert response.json()["detail"] == "Authorization header required"

    def test_wrong_code_is_rejected(self, client):
        response = client.post(
            "/api/sessions",
            headers={"Authorization": "Bearer wrong-code"},
        )
        assert response.status_code == 401
        assert response.json()["detail"] == "Invalid access code"

    def test_code_verification_endpoint_is_public(self, client):
        with TestClient(client.app) as unauthenticated:
            valid = unauthenticated.post(
                "/api/auth/access-code",
                json={"code": "test-access-code"},
            )
            invalid = unauthenticated.post(
                "/api/auth/access-code",
                json={"code": "wrong-code"},
            )
        assert valid.status_code == 200
        assert valid.json() == {"ok": True}
        assert invalid.status_code == 401

    def test_missing_server_code_fails_closed(self, client, monkeypatch):
        import main

        monkeypatch.setattr(main, "_ACCESS_CODE", None)
        response = client.get("/api/providers")
        assert response.status_code == 503
        assert response.json()["detail"] == "ACCESS_CODE is not configured on this server"

    def test_health_remains_public(self, client):
        with TestClient(client.app) as unauthenticated:
            response = unauthenticated.get("/health")
        assert response.status_code == 200

    def test_jwt_auth_remains_an_alternative(self, client, monkeypatch):
        import main

        secret = "test-jwt-secret-with-at-least-32-bytes"
        monkeypatch.setattr(main, "_AUTH_ENABLED", True)
        monkeypatch.setattr(main, "_SUPABASE_JWT_SECRET", secret)
        monkeypatch.setattr(main, "_ACCESS_CODE", None)
        token = jwt.encode(
            {"sub": "test-user", "aud": "authenticated"},
            secret,
            algorithm="HS256",
        )
        with TestClient(client.app) as unauthenticated:
            response = unauthenticated.get(
                "/api/providers",
                headers={"Authorization": f"Bearer {token}"},
            )
        assert response.status_code == 200

    def test_all_business_routes_declare_auth(self, client):
        import main

        public_paths = {"/health", "/api/auth/access-code", "/api/auth/verify"}
        for route in client.app.routes:
            if not isinstance(route, APIRoute) or route.path in public_paths:
                continue
            dependants = [route.dependant]
            while dependants:
                dependant = dependants.pop()
                if dependant.call is main.verify_token:
                    break
                dependants.extend(dependant.dependencies)
            else:
                raise AssertionError(f"{route.path} does not declare verify_token")
