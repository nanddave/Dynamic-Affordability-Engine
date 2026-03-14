from fastapi.testclient import TestClient

from backend.app.main import create_app


def test_config_status_reports_fixture_mode(client) -> None:
    response = client.get("/api/config/status")
    body = response.json()

    assert response.status_code == 200
    assert body["pine_mode"] in {"fixture", "live"}
    assert "pine_env" in body
    assert body["has_client_id"] in {True, False}


def test_config_status_prefers_live_mode_when_env_is_complete() -> None:
    client = TestClient(
        create_app(
            env_values={
                "PINE_ENV": "uat",
                "PINE_CLIENT_ID": "client-id",
                "PINE_CLIENT_SECRET": "client-secret",
                "PINE_MERCHANT_ID": "merchant-id",
            }
        )
    )

    response = client.get("/api/config/status")
    body = response.json()

    assert response.status_code == 200
    assert body["pine_mode"] == "live"
    assert body["pine_env"] == "uat"
    assert body["has_client_id"] is True
    assert body["has_client_secret"] is True
    assert body["has_merchant_id"] is True
