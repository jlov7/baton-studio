from __future__ import annotations

from baton_substrate.config import Settings


def test_settings_parse_comma_separated_cors_origins(monkeypatch) -> None:
    monkeypatch.setenv("BATON_CORS_ORIGINS", "http://localhost:3000, http://127.0.0.1:3000")

    assert Settings().cors_origins == ["http://localhost:3000", "http://127.0.0.1:3000"]
