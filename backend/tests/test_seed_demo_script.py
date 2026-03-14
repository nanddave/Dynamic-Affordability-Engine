from __future__ import annotations

import importlib.util
from pathlib import Path


def _load_seed_module():
    script_path = Path(__file__).resolve().parents[2] / "scripts" / "seed_demo.py"
    spec = importlib.util.spec_from_file_location("seed_demo_script", script_path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_seed_demo_is_idempotent(tmp_path) -> None:
    seed_module = _load_seed_module()
    db_path = tmp_path / "demo.sqlite3"

    first_count = seed_module.seed_demo(db_path)
    second_count = seed_module.seed_demo(db_path)

    assert first_count == 45
    assert second_count == 45
