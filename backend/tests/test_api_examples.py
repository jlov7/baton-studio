from __future__ import annotations

from baton_substrate.examples.api_examples import run_api_examples


async def test_api_examples_execute_against_isolated_app(tmp_path) -> None:
    report = await run_api_examples(tmp_path / "api-examples.json")

    assert report["ok"] is True
    assert len(report["examples"]) == 9
    assert {example["status_code"] for example in report["examples"]} == {200}
    assert any(example["path"].endswith("/patches?limit=3") for example in report["examples"])
    assert any(example["path"].endswith("/events?limit=3") for example in report["examples"])
    assert report["examples"][-1]["response"]["content_type"] == "application/zip"
