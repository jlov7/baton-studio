from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class ProtocolScore:
    protocol: str
    tasks: int
    conflict_reduction: float
    stale_detection: float
    replay_usefulness: float
    efficiency: float
    aggregate_score: float
    negative_control_delta: float


def _read_json(path: Path) -> dict[str, Any]:
    data = json.loads(path.read_text())
    if not isinstance(data, dict):
        raise ValueError("benchmark fixture root must be an object")
    return data


def _string_list(value: object, label: str) -> list[str]:
    if not isinstance(value, list) or any(not isinstance(item, str) for item in value):
        raise ValueError(f"{label} must be an array of strings")
    return list(value)


def _conflict_groups(task: dict[str, Any]) -> list[set[str]]:
    raw_groups = task.get("conflict_groups", [])
    if not isinstance(raw_groups, list):
        raise ValueError("conflict_groups must be an array")
    groups: list[set[str]] = []
    for index, raw_group in enumerate(raw_groups):
        group = set(_string_list(raw_group, f"conflict_groups[{index}]"))
        if len(group) < 2:
            raise ValueError(f"conflict_groups[{index}] must contain at least two claim IDs")
        groups.append(group)
    return groups


def _rate(numerator: int, denominator: int) -> float:
    return 1.0 if denominator == 0 else numerator / denominator


def _protocols(tasks: list[dict[str, Any]]) -> list[str]:
    protocols: set[str] = set()
    for task in tasks:
        raw_outcomes = task.get("protocol_outcomes")
        if not isinstance(raw_outcomes, dict) or not raw_outcomes:
            raise ValueError(f"{task.get('task_id', '<unknown>')} must define protocol_outcomes")
        protocols.update(raw_outcomes)
    return sorted(protocols)


def _task_score(task: dict[str, Any], protocol: str) -> dict[str, float]:
    outcomes = task["protocol_outcomes"]
    if protocol not in outcomes:
        raise ValueError(f"{task['task_id']} missing outcome for {protocol}")
    outcome = outcomes[protocol]
    if not isinstance(outcome, dict):
        raise ValueError(f"{task['task_id']} outcome for {protocol} must be an object")

    accepted_claims = set(_string_list(outcome.get("accepted_claim_ids", []), "accepted_claim_ids"))
    flagged_stale = set(
        _string_list(outcome.get("flagged_stale_claim_ids", []), "flagged_stale_claim_ids")
    )
    replay_events = set(_string_list(outcome.get("replay_event_ids", []), "replay_event_ids"))
    detected_conflicts = {
        frozenset(group)
        for group in (
            set(_string_list(item, "detected_conflicts[]"))
            for item in outcome.get("detected_conflicts", [])
        )
    }
    expected_conflicts = {frozenset(group) for group in _conflict_groups(task)}
    invalidated_claims = set(
        _string_list(task.get("invalidated_claim_ids", []), "invalidated_claim_ids")
    )
    useful_replay_events = set(
        _string_list(task.get("useful_replay_event_ids", []), "useful_replay_event_ids")
    )

    unresolved_conflicts = sum(1 for group in expected_conflicts if group <= accepted_claims)
    detected_expected_conflicts = len(detected_conflicts & expected_conflicts)
    if expected_conflicts:
        conflict_reduction = 1.0 - _rate(unresolved_conflicts, len(expected_conflicts))
        conflict_reduction = max(
            conflict_reduction, _rate(detected_expected_conflicts, len(expected_conflicts))
        )
    else:
        conflict_reduction = 1.0

    stale_detection = _rate(len(flagged_stale & invalidated_claims), len(invalidated_claims))
    replay_usefulness = _rate(len(replay_events & useful_replay_events), len(useful_replay_events))

    coordination_steps = outcome.get("coordination_steps")
    max_steps = task.get("max_reasonable_steps")
    if not isinstance(coordination_steps, int) or coordination_steps <= 0:
        raise ValueError(f"{task['task_id']} {protocol}.coordination_steps must be positive")
    if not isinstance(max_steps, int) or max_steps <= 0:
        raise ValueError(f"{task['task_id']}.max_reasonable_steps must be positive")
    efficiency = max(0.0, min(1.0, 1.0 - ((coordination_steps - 1) / max_steps)))

    aggregate = (
        conflict_reduction * 0.35
        + stale_detection * 0.30
        + replay_usefulness * 0.20
        + efficiency * 0.15
    )

    return {
        "conflict_reduction": conflict_reduction,
        "stale_detection": stale_detection,
        "replay_usefulness": replay_usefulness,
        "efficiency": efficiency,
        "aggregate_score": aggregate,
    }


def run_benchmark(fixture_path: Path) -> dict[str, Any]:
    fixture = _read_json(fixture_path)
    if fixture.get("schema_version") != 1:
        raise ValueError("benchmark fixture schema_version must be 1")
    tasks = fixture.get("tasks")
    if not isinstance(tasks, list) or not tasks:
        raise ValueError("benchmark fixture must include tasks")
    typed_tasks = [task for task in tasks if isinstance(task, dict)]
    if len(typed_tasks) != len(tasks):
        raise ValueError("every benchmark task must be an object")

    protocols = _protocols(typed_tasks)
    by_protocol: dict[str, ProtocolScore] = {}
    task_results: list[dict[str, Any]] = []
    for task in typed_tasks:
        per_task = {protocol: _task_score(task, protocol) for protocol in protocols}
        task_results.append(
            {
                "task_id": task["task_id"],
                "category": task["category"],
                "is_negative_control": bool(task.get("is_negative_control", False)),
                "protocols": per_task,
            }
        )

    for protocol in protocols:
        relevant = [result["protocols"][protocol] for result in task_results]
        negative_controls = [
            result["protocols"][protocol]["aggregate_score"]
            for result in task_results
            if result["is_negative_control"]
        ]
        baton_controls = [
            result["protocols"]["baton_substrate"]["aggregate_score"]
            for result in task_results
            if result["is_negative_control"] and "baton_substrate" in result["protocols"]
        ]
        control_delta = 0.0
        if negative_controls and baton_controls:
            control_delta = abs(
                sum(negative_controls) / len(negative_controls)
                - sum(baton_controls) / len(baton_controls)
            )

        by_protocol[protocol] = ProtocolScore(
            protocol=protocol,
            tasks=len(relevant),
            conflict_reduction=sum(item["conflict_reduction"] for item in relevant) / len(relevant),
            stale_detection=sum(item["stale_detection"] for item in relevant) / len(relevant),
            replay_usefulness=sum(item["replay_usefulness"] for item in relevant) / len(relevant),
            efficiency=sum(item["efficiency"] for item in relevant) / len(relevant),
            aggregate_score=sum(item["aggregate_score"] for item in relevant) / len(relevant),
            negative_control_delta=control_delta,
        )

    scores = {
        protocol: {
            "tasks": score.tasks,
            "conflict_reduction": round(score.conflict_reduction, 4),
            "stale_detection": round(score.stale_detection, 4),
            "replay_usefulness": round(score.replay_usefulness, 4),
            "efficiency": round(score.efficiency, 4),
            "aggregate_score": round(score.aggregate_score, 4),
            "negative_control_delta": round(score.negative_control_delta, 4),
        }
        for protocol, score in sorted(
            by_protocol.items(),
            key=lambda item: item[1].aggregate_score,
            reverse=True,
        )
    }
    return {
        "schema_version": 1,
        "fixture": str(fixture_path),
        "claim_boundary": (
            "Deterministic symbolic coordination benchmark; not an independent human or live-agent evaluation."
        ),
        "protocol_scores": scores,
        "task_results": task_results,
    }


def render_markdown(report: dict[str, Any]) -> str:
    lines = [
        "# Coordination Benchmark Report",
        "",
        f"Claim boundary: {report['claim_boundary']}",
        "",
        "| Protocol | Aggregate | Conflict | Stale | Replay | Efficiency | Negative Control Delta |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for protocol, score in report["protocol_scores"].items():
        lines.append(
            "| "
            + " | ".join(
                [
                    protocol,
                    f"{score['aggregate_score']:.4f}",
                    f"{score['conflict_reduction']:.4f}",
                    f"{score['stale_detection']:.4f}",
                    f"{score['replay_usefulness']:.4f}",
                    f"{score['efficiency']:.4f}",
                    f"{score['negative_control_delta']:.4f}",
                ]
            )
            + " |"
        )
    lines.extend(
        [
            "",
            "This report is designed to make future live-agent and independent reproduction work concrete. It should not be cited as proof that Baton Studio improves real teams.",
            "",
        ]
    )
    return "\n".join(lines)
