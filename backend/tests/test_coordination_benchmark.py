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


def test_coordination_benchmark_includes_adversarial_negative_controls() -> None:
    report = run_benchmark(FIXTURE)
    tasks = {task["task_id"]: task for task in report["task_results"]}

    for task_id in (
        "invalid_claim_rejected_by_boundary",
        "conflicting_causal_chain_requires_human_resolution",
        "misleading_energy_budget_single_actor",
    ):
        assert tasks[task_id]["is_negative_control"] is True

    assert report["protocol_scores"]["baton_substrate"]["tasks"] == 6


def test_coordination_benchmark_report_preserves_claim_boundary() -> None:
    markdown = render_markdown(run_benchmark(FIXTURE))

    assert "not an independent human or live-agent evaluation" in markdown
    assert "| baton_substrate |" in markdown
