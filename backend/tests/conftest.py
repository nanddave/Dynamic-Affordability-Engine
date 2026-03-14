from __future__ import annotations

import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from backend.app.bin_lookup import BinLookup
from backend.app.main import create_app
from backend.app.pine_client import FixturePineClient
from backend.app.store import SessionStore


FIXTURE_ROOT = Path(__file__).resolve().parent / "fixtures"


def load_json(*parts: str) -> dict | list:
    return json.loads((FIXTURE_ROOT.joinpath(*parts)).read_text())


@pytest.fixture
def load_json_fixture():
    return load_json


@pytest.fixture
def store(tmp_path: Path) -> SessionStore:
    session_store = SessionStore(tmp_path / "test.sqlite3")
    return session_store


@pytest.fixture
def bin_lookup() -> BinLookup:
    return BinLookup(FIXTURE_ROOT / "bin" / "demo_bins.json")


@pytest.fixture
def pine_client() -> FixturePineClient:
    return FixturePineClient(FIXTURE_ROOT / "pine", mode="live")


@pytest.fixture
def client(store: SessionStore, bin_lookup: BinLookup, pine_client: FixturePineClient) -> TestClient:
    app = create_app(store=store, bin_lookup=bin_lookup, pine_client=pine_client)
    return TestClient(app)
