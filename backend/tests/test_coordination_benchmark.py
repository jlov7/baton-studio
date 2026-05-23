from __future__ import annotations

from pathlib import Path

from baton_substrate.research.coordination_benchmark import render_markdown, run_benchmark


FIXTURE = Path(__file__).resolve().parents[2] / "benchmarks" / "coordination" / "tasks.json"


def test_coordination_benchmark_ranks_baton_above_baselines() -> None:
    report = run_benchmark(FIXTURE)
    scores = report["protocol_scores"]

    assert (
        scores["baton_substrate"]["aggregate_score"] > scores["message_passing"]["aggregate_score"]
    )
    assert scores["message_passing"]["aggregate_score"] > scores["scratchpad"]["aggregate_score"]
    assert scores["baton_substrate"]["negative_control_delta"] == 0.0


def test_coordination_benchmark_report_preserves_claim_boundary() -> None:
    markdown = render_markdown(run_benchmark(FIXTURE))

    assert "not an independent human or live-agent evaluation" in markdown
    assert "| baton_substrate |" in markdown
