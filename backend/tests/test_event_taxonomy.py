from __future__ import annotations

import re
from pathlib import Path

import pytest

from baton_substrate.event_taxonomy import (
    EventPayloadError,
    EventTaxonomyError,
    EventTypes,
    event_names,
    event_specs,
    validate_event_payload,
)


def test_event_taxonomy_examples_validate() -> None:
    for event_type, spec in event_specs().items():
        example = spec.get("example_payload")
        assert isinstance(example, dict), f"{event_type} must define an example payload"
        validate_event_payload(event_type, example)


def test_event_taxonomy_rejects_missing_required_payload_fields() -> None:
    for event_type, spec in event_specs().items():
        schema = spec["payload_schema"]
        assert isinstance(schema, dict)
        required = schema.get("required", [])
        assert required, f"{event_type} must require at least one payload field"
        example = dict(spec["example_payload"])
        example.pop(required[0])

        with pytest.raises(EventPayloadError):
            validate_event_payload(event_type, example)


def test_event_taxonomy_rejects_unknown_event_types() -> None:
    with pytest.raises(EventTaxonomyError, match="Unknown event type"):
        validate_event_payload("mission.unregistered", {})


def test_event_type_namespace_is_backed_by_taxonomy() -> None:
    assert EventTypes.MISSION_CREATED == "mission.created"
    assert EventTypes.CAUSAL_EDGE_ADDED == "causal.edge_added"

    with pytest.raises(AttributeError):
        getattr(EventTypes, "MISSION_NOT_REAL")


def test_backend_event_literals_are_registered() -> None:
    services_dir = Path(__file__).resolve().parents[1] / "baton_substrate" / "services"
    literals: set[str] = set()
    pattern = re.compile(r'"((?:mission|agent|baton|patch|causal|energy)\.[a-z_]+)"')
    for path in services_dir.glob("*.py"):
        literals.update(pattern.findall(path.read_text(encoding="utf-8")))

    assert literals.issubset(set(event_names()))


def test_taxonomy_contains_only_stable_event_domains() -> None:
    domains: dict[str, list[str]] = {}
    for event_type in event_names():
        domain = event_type.split(".", 1)[0]
        domains.setdefault(domain, []).append(event_type)

    assert set(domains) == {"agent", "baton", "causal", "energy", "mission", "patch"}
    assert all(events for events in domains.values())
