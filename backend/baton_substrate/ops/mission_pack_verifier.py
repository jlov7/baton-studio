from __future__ import annotations

import hashlib
import io
import json
import zipfile
from collections import defaultdict
from collections.abc import Iterable, Mapping
from dataclasses import asdict, dataclass
from importlib import resources
from typing import Any

from jsonschema import Draft202012Validator
from pydantic import ValidationError

from baton_substrate.config import settings
from baton_substrate.event_taxonomy import validate_event_payload
from baton_substrate.models.common import Patch

CLAIM_BOUNDARY = (
    "Local deterministic mission-pack replay and invariant verification; not independent "
    "external review, not live-agent evaluation, and not a formal proof."
)


@dataclass(frozen=True)
class MissionPackReplayReport:
    ok: bool
    mission_id: str
    schema_version: int | None
    event_count: int
    patch_count: int
    entity_count: int
    causal_node_count: int
    causal_edge_count: int
    energy_account_count: int
    replay_digest: str
    failures: list[str]
    claim_boundary: str = CLAIM_BOUNDARY

    @property
    def failure_count(self) -> int:
        return len(self.failures)

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["failure_count"] = self.failure_count
        return data


def _read_pack(data: bytes) -> dict[str, Any]:
    try:
        with zipfile.ZipFile(io.BytesIO(data), "r") as archive:
            names = set(archive.namelist())
            if names != {"mission_pack.json"}:
                raise ValueError("mission pack must contain only mission_pack.json")
            info = archive.getinfo("mission_pack.json")
            if info.flag_bits & 0x1:
                raise ValueError("encrypted mission packs are not supported")
            if info.file_size > settings.max_mission_pack_bytes:
                raise ValueError("mission pack JSON exceeds upload size limit")
            raw = archive.read("mission_pack.json")
    except zipfile.BadZipFile as exc:
        raise ValueError("mission pack is not a valid zip file") from exc

    pack = json.loads(raw)
    if not isinstance(pack, dict):
        raise ValueError("mission pack root must be an object")
    return pack


def _path(error_path: Iterable[object]) -> str:
    parts = [str(part) for part in error_path]
    return ".".join(parts) if parts else "<root>"


def _schema_failures(pack: Mapping[str, Any]) -> list[str]:
    schema_resource = resources.files("baton_substrate.contracts").joinpath(
        "mission_pack.schema.json"
    )
    schema = json.loads(schema_resource.read_text())
    validator = Draft202012Validator(schema)
    return [
        f"{_path(error.absolute_path)}: {error.message}"
        for error in sorted(validator.iter_errors(dict(pack)), key=lambda item: list(item.path))
    ]


def _dict(value: Any, label: str, failures: list[str]) -> dict[str, Any]:
    if isinstance(value, dict):
        return value
    failures.append(f"{label} must be an object")
    return {}


def _list(value: Any, label: str, failures: list[str]) -> list[Any]:
    if isinstance(value, list):
        return value
    failures.append(f"{label} must be an array")
    return []


def _str(value: Any) -> str | None:
    return value if isinstance(value, str) else None


def _int(value: Any) -> int | None:
    return value if isinstance(value, int) else None


def _stable_digest(value: Mapping[str, Any]) -> str:
    encoded = json.dumps(value, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def _index_by(
    rows: Iterable[Any],
    key: str,
    label: str,
    failures: list[str],
) -> dict[str, dict[str, Any]]:
    indexed: dict[str, dict[str, Any]] = {}
    for index, row in enumerate(rows):
        item = _dict(row, f"{label}[{index}]", failures)
        item_key = _str(item.get(key))
        if not item_key:
            failures.append(f"{label}[{index}].{key} must be a non-empty string")
            continue
        if item_key in indexed:
            failures.append(f"{label}.{key} duplicate: {item_key}")
            continue
        indexed[item_key] = item
    return indexed


def _event_key(event: Mapping[str, Any]) -> tuple[str, str]:
    return str(event.get("ts", "")), str(event.get("event_id", ""))


def _validate_events(events: list[Any], failures: list[str]) -> list[dict[str, Any]]:
    event_rows: list[dict[str, Any]] = []
    seen_ids: set[str] = set()
    for index, row in enumerate(events):
        event = _dict(row, f"events[{index}]", failures)
        event_rows.append(event)
        event_id = _str(event.get("event_id"))
        event_type = _str(event.get("type"))
        payload = event.get("payload")
        if not event_id:
            failures.append(f"events[{index}].event_id must be a non-empty string")
        elif event_id in seen_ids:
            failures.append(f"events.event_id duplicate: {event_id}")
        else:
            seen_ids.add(event_id)
        if not event_type or not isinstance(payload, dict):
            failures.append(f"events[{index}] must include type and object payload")
            continue
        try:
            validate_event_payload(event_type, payload)
        except ValueError as exc:
            failures.append(f"events[{index}].payload: {exc}")

    event_order = [_event_key(event) for event in event_rows]
    if event_order != sorted(event_order):
        failures.append("events must be sorted by (ts, event_id) for deterministic replay")
    return event_rows


def _downstream(start: str, adjacency: Mapping[str, list[str]]) -> set[str]:
    visited: set[str] = set()
    queue = [start]
    invalidated: set[str] = set()
    while queue:
        current = queue.pop(0)
        if current in visited:
            continue
        visited.add(current)
        if current != start:
            invalidated.add(current)
        queue.extend(neighbor for neighbor in adjacency.get(current, []) if neighbor not in visited)
    return invalidated


def _validate_mission(
    events: list[dict[str, Any]], mission: Mapping[str, Any], failures: list[str]
) -> str:
    mission_id = _str(mission.get("mission_id")) or ""
    status = "idle"
    created_events = [event for event in events if event.get("type") == "mission.created"]
    if len(created_events) != 1:
        failures.append("mission replay requires exactly one mission.created event")
    elif created_events:
        payload = _dict(created_events[0].get("payload"), "mission.created.payload", failures)
        for key in ("title", "goal", "energy_budget"):
            if payload.get(key) != mission.get(key):
                failures.append(f"mission.created payload mismatch for {key}")

    for event in events:
        if event.get("type") == "mission.status_changed":
            payload = _dict(event.get("payload"), "mission.status_changed.payload", failures)
            next_status = _str(payload.get("status"))
            if next_status:
                status = next_status
    if status != mission.get("status"):
        failures.append(
            f"mission status replay mismatch: events produce {status!r}, pack has {mission.get('status')!r}"
        )
    return mission_id


def _validate_entities(
    entity_types: Mapping[str, dict[str, Any]],
    entities: Mapping[str, dict[str, Any]],
    versions: list[Any],
    failures: list[str],
) -> dict[str, list[dict[str, Any]]]:
    versions_by_entity: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for entity_id, entity in entities.items():
        type_name = _str(entity.get("type_name"))
        if type_name not in entity_types:
            failures.append(f"entity {entity_id} references unknown type {type_name!r}")

    for index, row in enumerate(versions):
        version = _dict(row, f"entity_versions[{index}]", failures)
        version_entity_id = _str(version.get("entity_id"))
        if not version_entity_id:
            failures.append(f"entity_versions[{index}].entity_id must be a non-empty string")
            continue
        if version_entity_id not in entities:
            failures.append(
                f"entity_versions[{index}] references missing entity {version_entity_id}"
            )
        versions_by_entity[version_entity_id].append(version)

    for entity_id, entity_versions in versions_by_entity.items():
        ordered = sorted(entity_versions, key=lambda item: int(item.get("version", 0)))
        expected_versions = list(range(1, len(ordered) + 1))
        actual_versions = [item.get("version") for item in ordered]
        if actual_versions != expected_versions:
            failures.append(
                f"entity {entity_id} versions must be contiguous from 1; got {actual_versions}"
            )
        replay_entity = entities.get(entity_id)
        if replay_entity and replay_entity.get("deleted_at") is not None:
            latest_value = ordered[-1].get("value") if ordered else {}
            if not isinstance(latest_value, dict) or latest_value.get("_deleted") is not True:
                failures.append(f"deleted entity {entity_id} must end with a deletion version")
    return versions_by_entity


def _validate_patches(
    patches: Mapping[str, dict[str, Any]],
    versions_by_entity: Mapping[str, list[dict[str, Any]]],
    events: list[dict[str, Any]],
    failures: list[str],
) -> None:
    commit_events: dict[str, dict[str, Any]] = {}
    propose_events: dict[str, dict[str, Any]] = {}
    for event in events:
        payload = _dict(event.get("payload"), f"{event.get('type')}.payload", failures)
        proposal_id = _str(payload.get("proposal_id"))
        if not proposal_id:
            continue
        if event.get("type") == "patch.committed":
            commit_events[proposal_id] = event
        elif event.get("type") in {"patch.proposed", "patch.rejected"}:
            propose_events[proposal_id] = event

    for proposal_id, patch_row in patches.items():
        raw_patch = _dict(patch_row.get("patch"), f"patches.{proposal_id}.patch", failures)
        try:
            patch = Patch.model_validate(raw_patch)
        except ValidationError as exc:
            failures.append(
                f"patch {proposal_id} does not match Patch model: {exc.errors()[0]['msg']}"
            )
            continue

        status = _str(patch_row.get("status"))
        if status in {"pending", "committed"} and proposal_id not in propose_events:
            failures.append(f"patch {proposal_id} missing patch.proposed event")
        if status == "rejected" and proposal_id not in propose_events:
            failures.append(f"patch {proposal_id} missing patch.rejected event")

        commit_event = commit_events.get(proposal_id)
        if status == "committed" and commit_event is None:
            failures.append(f"committed patch {proposal_id} missing patch.committed event")
            continue
        if status != "committed" and commit_event is not None:
            failures.append(f"non-committed patch {proposal_id} has patch.committed event")
            continue
        if commit_event is None:
            continue

        payload = _dict(commit_event.get("payload"), "patch.committed.payload", failures)
        new_versions = _list(payload.get("new_versions"), "patch.committed.new_versions", failures)
        changed_ids = {op.id for op in patch.ops}
        for index, row in enumerate(new_versions):
            new_version = _dict(row, f"patch.committed.new_versions[{index}]", failures)
            entity_id = _str(new_version.get("entity_id"))
            version_number = _int(new_version.get("version"))
            if not entity_id or entity_id not in changed_ids:
                failures.append(
                    f"patch {proposal_id} committed version references unexpected entity {entity_id!r}"
                )
                continue
            if new_version.get("deleted") is True:
                continue
            entity_versions = versions_by_entity.get(entity_id, [])
            if version_number not in {item.get("version") for item in entity_versions}:
                failures.append(
                    f"patch {proposal_id} committed entity {entity_id} version {version_number} "
                    "missing from entity_versions"
                )

    for proposal_id in commit_events:
        if proposal_id not in patches:
            failures.append(f"patch.committed event references unknown proposal {proposal_id}")


def _validate_causality(
    nodes: Mapping[str, dict[str, Any]],
    edges: Mapping[str, dict[str, Any]],
    events: list[dict[str, Any]],
    failures: list[str],
) -> None:
    edge_events: dict[str, dict[str, Any]] = {}
    for event in events:
        if event.get("type") != "causal.edge_added":
            continue
        payload = _dict(event.get("payload"), "causal.edge_added.payload", failures)
        edge_id = _str(payload.get("edge_id"))
        if edge_id:
            edge_events[edge_id] = event

    for edge_id, edge in edges.items():
        from_id = _str(edge.get("from_id"))
        to_id = _str(edge.get("to_id"))
        if from_id not in nodes:
            failures.append(f"causal edge {edge_id} references missing from_id {from_id!r}")
        if to_id not in nodes:
            failures.append(f"causal edge {edge_id} references missing to_id {to_id!r}")
        edge_event = edge_events.get(edge_id)
        if edge_event is None:
            failures.append(f"causal edge {edge_id} missing causal.edge_added event")
            continue
        payload = _dict(edge_event.get("payload"), "causal.edge_added.payload", failures)
        expected = {
            "from": edge.get("from_id"),
            "to": edge.get("to_id"),
            "type": edge.get("edge_type"),
        }
        actual = {key: payload.get(key) for key in expected}
        if actual != expected:
            failures.append(f"causal edge {edge_id} event payload does not match edge row")

    replay_adjacency: dict[str, list[str]] = defaultdict(list)
    invalidated_nodes: set[str] = set()
    for event in events:
        if event.get("type") == "causal.edge_added":
            payload = _dict(event.get("payload"), "causal.edge_added.payload", failures)
            from_id = _str(payload.get("from"))
            to_id = _str(payload.get("to"))
            if from_id and to_id:
                replay_adjacency[from_id].append(to_id)
            continue
        if event.get("type") != "causal.invalidated":
            continue
        payload = _dict(event.get("payload"), "causal.invalidated.payload", failures)
        source = _str(payload.get("source"))
        invalidated = payload.get("invalidated")
        if (
            not source
            or not isinstance(invalidated, list)
            or not all(isinstance(node_id, str) for node_id in invalidated)
        ):
            failures.append(
                "causal.invalidated payload must include source and string invalidated list"
            )
            continue
        expected_invalidated = _downstream(source, replay_adjacency)
        actual_invalidated = set(invalidated)
        if actual_invalidated != expected_invalidated:
            failures.append(
                f"causal invalidation from {source} replay mismatch: "
                f"events have {sorted(actual_invalidated)}, graph has {sorted(expected_invalidated)}"
            )
        invalidated_nodes.update(actual_invalidated)

    for node_id, node in nodes.items():
        status = _str(node.get("status"))
        if status == "stale" and node_id not in invalidated_nodes:
            failures.append(f"causal node {node_id} is stale without causal.invalidated provenance")
        if node_id in invalidated_nodes and status != "stale":
            failures.append(f"causal node {node_id} was invalidated but final status is {status!r}")


def _validate_energy(
    accounts: Mapping[str, dict[str, Any]],
    events: list[dict[str, Any]],
    failures: list[str],
) -> dict[str, int]:
    balances: dict[str, int] = {}
    for event in events:
        event_type = event.get("type")
        payload = _dict(event.get("payload"), f"{event_type}.payload", failures)
        if event_type == "energy.allocated":
            actor_id = _str(payload.get("actor_id"))
            amount = _int(payload.get("amount"))
            new_balance = _int(payload.get("new_balance"))
            if actor_id is None or amount is None or new_balance is None:
                failures.append("energy.allocated payload is not replayable")
                continue
            expected = balances.get(actor_id, 0) + amount
            if expected != new_balance:
                failures.append(
                    f"energy replay mismatch for {actor_id}: expected {expected}, event has {new_balance}"
                )
            balances[actor_id] = new_balance
        elif event_type == "energy.rebalanced":
            actor_ids = payload.get("actor_ids")
            mission_budget = _int(payload.get("mission_budget"))
            base_share = _int(payload.get("base_share"))
            if (
                not isinstance(actor_ids, list)
                or not all(isinstance(actor_id, str) for actor_id in actor_ids)
                or mission_budget is None
                or base_share is None
                or len(actor_ids) == 0
            ):
                failures.append("energy.rebalanced payload is not replayable")
                continue
            expected_base_share, remainder = divmod(mission_budget, len(actor_ids))
            if base_share != expected_base_share:
                failures.append(
                    f"energy.rebalanced base_share mismatch: expected {expected_base_share}, "
                    f"event has {base_share}"
                )
            for index, actor_id in enumerate(actor_ids):
                balances[actor_id] = expected_base_share + (1 if index < remainder else 0)
        elif event_type == "energy.spent":
            actor = _dict(event.get("actor"), "energy.spent.actor", failures)
            actor_id = _str(actor.get("actor_id"))
            amount = _int(payload.get("amount"))
            new_balance = _int(payload.get("new_balance"))
            if actor_id is None or amount is None or new_balance is None:
                failures.append("energy.spent payload is not replayable")
                continue
            expected = balances.get(actor_id, 0) - amount
            if expected < 0:
                failures.append(f"energy replay overspent {actor_id}: expected balance {expected}")
            if expected != new_balance:
                failures.append(
                    f"energy replay mismatch for {actor_id}: expected {expected}, event has {new_balance}"
                )
            balances[actor_id] = new_balance

    exported_balances: dict[str, int] = {}
    for actor_id, account in accounts.items():
        balance = _int(account.get("balance"))
        if balance is None:
            failures.append(f"energy account {actor_id} balance must be an integer")
            continue
        exported_balances[actor_id] = balance
    if balances != exported_balances:
        failures.append(
            f"energy replay final balances mismatch: events produce {balances}, "
            f"pack has {exported_balances}"
        )
    return balances


def _validate_baton(
    baton_state: Mapping[str, Any],
    events: list[dict[str, Any]],
    failures: list[str],
) -> str | None:
    holder: str | None = None
    saw_baton_event = False
    for event in events:
        event_type = event.get("type")
        if not isinstance(event_type, str) or not event_type.startswith("baton."):
            continue
        saw_baton_event = True
        payload = _dict(event.get("payload"), f"{event_type}.payload", failures)
        if event_type == "baton.claimed":
            holder = _str(payload.get("holder"))
        elif event_type in {"baton.transferred", "baton.timeout"}:
            holder = _str(payload.get("to")) or _str(payload.get("new_holder"))
        elif event_type == "baton.released":
            holder = _str(payload.get("new_holder"))

    exported_holder = baton_state.get("holder_actor_id")
    if saw_baton_event and holder != exported_holder:
        failures.append(
            f"baton replay holder mismatch: events produce {holder!r}, pack has {exported_holder!r}"
        )
    return holder


def verify_mission_pack_bytes(data: bytes) -> MissionPackReplayReport:
    failures: list[str] = []
    try:
        pack = _read_pack(data)
    except (json.JSONDecodeError, ValueError) as exc:
        failures.append(str(exc))
        return MissionPackReplayReport(
            ok=False,
            mission_id="",
            schema_version=None,
            event_count=0,
            patch_count=0,
            entity_count=0,
            causal_node_count=0,
            causal_edge_count=0,
            energy_account_count=0,
            replay_digest=_stable_digest({"failures": failures}),
            failures=failures,
        )

    failures.extend(_schema_failures(pack))
    mission = _dict(pack.get("mission"), "mission", failures)
    events = _validate_events(_list(pack.get("events"), "events", failures), failures)
    entity_types = _index_by(
        _list(pack.get("entity_types"), "entity_types", failures),
        "type_name",
        "entity_types",
        failures,
    )
    entities = _index_by(
        _list(pack.get("entities"), "entities", failures),
        "entity_id",
        "entities",
        failures,
    )
    patches = _index_by(
        _list(pack.get("patches"), "patches", failures),
        "proposal_id",
        "patches",
        failures,
    )
    nodes = _index_by(
        _list(pack.get("causal_nodes"), "causal_nodes", failures),
        "node_id",
        "causal_nodes",
        failures,
    )
    edges = _index_by(
        _list(pack.get("causal_edges"), "causal_edges", failures),
        "edge_id",
        "causal_edges",
        failures,
    )
    accounts = _index_by(
        _list(pack.get("energy_accounts"), "energy_accounts", failures),
        "actor_id",
        "energy_accounts",
        failures,
    )
    baton_state = _dict(pack.get("baton_state"), "baton_state", failures)

    mission_id = _validate_mission(events, mission, failures)
    versions_by_entity = _validate_entities(
        entity_types,
        entities,
        _list(pack.get("entity_versions"), "entity_versions", failures),
        failures,
    )
    _validate_patches(patches, versions_by_entity, events, failures)
    _validate_causality(nodes, edges, events, failures)
    energy_balances = _validate_energy(accounts, events, failures)
    baton_holder = _validate_baton(baton_state, events, failures)

    replay_state: dict[str, Any] = {
        "mission": {
            "mission_id": mission_id,
            "status": mission.get("status"),
            "energy_budget": mission.get("energy_budget"),
        },
        "events": [_event_key(event) + (str(event.get("type", "")),) for event in events],
        "entity_versions": {
            entity_id: [
                {"version": item.get("version"), "value": item.get("value")}
                for item in sorted(rows, key=lambda row: int(row.get("version", 0)))
            ]
            for entity_id, rows in sorted(versions_by_entity.items())
        },
        "causal": {
            "nodes": {
                node_id: node.get("status")
                for node_id, node in sorted(nodes.items(), key=lambda item: item[0])
            },
            "edges": sorted(
                (edge.get("from_id"), edge.get("to_id"), edge.get("edge_type"))
                for edge in edges.values()
            ),
        },
        "energy_balances": dict(sorted(energy_balances.items())),
        "baton_holder": baton_holder,
    }

    schema_version = _int(pack.get("schema_version"))
    return MissionPackReplayReport(
        ok=not failures,
        mission_id=mission_id,
        schema_version=schema_version,
        event_count=len(events),
        patch_count=len(patches),
        entity_count=len(entities),
        causal_node_count=len(nodes),
        causal_edge_count=len(edges),
        energy_account_count=len(accounts),
        replay_digest=_stable_digest(replay_state),
        failures=failures,
    )
