from __future__ import annotations

import json
from functools import lru_cache
from importlib import resources
from types import MappingProxyType
from typing import Any, Final, Mapping

from jsonschema import Draft202012Validator

TAXONOMY_RESOURCE: Final = "event_taxonomy.json"


class EventTaxonomyError(ValueError):
    pass


class EventPayloadError(EventTaxonomyError):
    pass


@lru_cache
def load_event_taxonomy() -> Mapping[str, Any]:
    resource = resources.files("baton_substrate.contracts").joinpath(TAXONOMY_RESOURCE)
    data = json.loads(resource.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise EventTaxonomyError("Event taxonomy root must be an object")
    events = data.get("events")
    if not isinstance(events, dict) or not events:
        raise EventTaxonomyError("Event taxonomy must define events")
    return MappingProxyType(data)


def event_specs() -> Mapping[str, Mapping[str, Any]]:
    raw_events = load_event_taxonomy()["events"]
    if not isinstance(raw_events, dict):
        raise EventTaxonomyError("Event taxonomy events must be an object")
    return MappingProxyType(
        {str(event_type): spec for event_type, spec in raw_events.items() if isinstance(spec, dict)}
    )


def event_names() -> tuple[str, ...]:
    return tuple(sorted(event_specs()))


def event_spec(event_type: str) -> Mapping[str, Any]:
    specs = event_specs()
    spec = specs.get(event_type)
    if spec is None:
        raise EventTaxonomyError(f"Unknown event type: {event_type}")
    return spec


def validate_event_payload(event_type: str, payload: Mapping[str, Any]) -> None:
    spec = event_spec(event_type)
    schema = spec.get("payload_schema")
    if not isinstance(schema, dict):
        raise EventTaxonomyError(f"Event {event_type} is missing payload_schema")

    validator = Draft202012Validator(schema)
    errors = sorted(validator.iter_errors(dict(payload)), key=lambda err: list(err.path))
    if errors:
        first = errors[0]
        path = ".".join(str(part) for part in first.path) or "<root>"
        raise EventPayloadError(f"Invalid payload for {event_type} at {path}: {first.message}")


class _EventTypes:
    def __getattr__(self, name: str) -> str:
        namespace, separator, suffix = name.lower().partition("_")
        if not separator or not suffix:
            raise AttributeError(name)
        event_type = f"{namespace}.{suffix}"
        try:
            event_spec(event_type)
        except EventTaxonomyError as exc:
            raise AttributeError(name) from exc
        return event_type


EventTypes: Final = _EventTypes()
