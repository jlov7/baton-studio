#!/usr/bin/env python3
from __future__ import annotations

import argparse
import asyncio
import gzip
import json
import statistics
import time
from collections.abc import Awaitable, Callable
from pathlib import Path
from typing import Any

from httpx import AsyncClient, Response

from baton_substrate.examples.api_examples import _example_client

ROOT = Path(__file__).resolve().parents[1]

FRONTEND_BUDGETS = {
    "total_js_gzip_bytes": 1_100_000,
    "largest_js_gzip_bytes": 350_000,
    "total_js_raw_bytes": 3_500_000,
}

BACKEND_P95_BUDGET_MS = {
    "GET /health": 50.0,
    "GET /missions/{id}": 100.0,
    "GET /missions/{id}/agents": 100.0,
    "GET /missions/{id}/world": 200.0,
    "GET /missions/{id}/causal/graph": 200.0,
    "GET /missions/{id}/events?limit=25": 150.0,
    "POST /missions/{id}/export": 300.0,
}
DEMO_START_MAX_MS = 6_000.0


def _percentile(values: list[float], percentile: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    index = min(len(ordered) - 1, max(0, round((percentile / 100) * (len(ordered) - 1))))
    return ordered[index]


def _frontend_bundle_profile() -> dict[str, Any]:
    chunks_dir = ROOT / "frontend" / ".next" / "static" / "chunks"
    js_files = sorted(chunks_dir.rglob("*.js"))
    if not js_files:
        raise RuntimeError("No frontend JavaScript chunks found. Run frontend build first.")

    chunks: list[dict[str, Any]] = []
    for path in js_files:
        raw = path.read_bytes()
        chunks.append(
            {
                "file": str(path.relative_to(ROOT / "frontend")),
                "raw_bytes": len(raw),
                "gzip_bytes": len(gzip.compress(raw)),
            }
        )

    total_raw = sum(int(chunk["raw_bytes"]) for chunk in chunks)
    total_gzip = sum(int(chunk["gzip_bytes"]) for chunk in chunks)
    largest = max(chunks, key=lambda chunk: int(chunk["gzip_bytes"]))
    failures = []
    if total_raw > FRONTEND_BUDGETS["total_js_raw_bytes"]:
        failures.append("total raw JS exceeds budget")
    if total_gzip > FRONTEND_BUDGETS["total_js_gzip_bytes"]:
        failures.append("total gzip JS exceeds budget")
    if int(largest["gzip_bytes"]) > FRONTEND_BUDGETS["largest_js_gzip_bytes"]:
        failures.append("largest gzip JS chunk exceeds budget")

    return {
        "ok": not failures,
        "budgets": FRONTEND_BUDGETS,
        "actual": {
            "chunk_count": len(chunks),
            "total_js_raw_bytes": total_raw,
            "total_js_gzip_bytes": total_gzip,
            "largest_js_chunk": largest,
        },
        "failures": failures,
    }


async def _timed(
    label: str,
    iterations: int,
    call: Callable[[], Awaitable[Response]],
) -> dict[str, Any]:
    samples: list[float] = []
    status_codes: list[int] = []
    response_bytes: list[int] = []
    for _ in range(iterations):
        started = time.perf_counter()
        response = await call()
        elapsed_ms = (time.perf_counter() - started) * 1000
        response.raise_for_status()
        samples.append(elapsed_ms)
        status_codes.append(response.status_code)
        response_bytes.append(len(response.content))
    budget_ms = BACKEND_P95_BUDGET_MS.get(label, DEMO_START_MAX_MS)
    p95_ms = _percentile(samples, 95)
    return {
        "label": label,
        "iterations": iterations,
        "status_codes": status_codes,
        "median_ms": round(statistics.median(samples), 3),
        "p95_ms": round(p95_ms, 3),
        "max_ms": round(max(samples), 3),
        "min_ms": round(min(samples), 3),
        "response_bytes_median": int(statistics.median(response_bytes)),
        "budget_p95_ms": budget_ms,
        "ok": p95_ms <= budget_ms,
    }


async def _backend_api_profile() -> dict[str, Any]:
    async with _example_client() as client:
        health = await _timed("GET /health", 10, lambda: client.get("/health"))
        demo_started = time.perf_counter()
        demo = await client.post("/demo/start")
        demo_elapsed_ms = (time.perf_counter() - demo_started) * 1000
        demo.raise_for_status()
        mission_id = str(demo.json()["mission_id"])

        endpoint_specs: list[tuple[str, int, Callable[[AsyncClient], Awaitable[Response]]]] = [
            ("GET /missions/{id}", 5, lambda c: c.get(f"/missions/{mission_id}")),
            ("GET /missions/{id}/agents", 5, lambda c: c.get(f"/missions/{mission_id}/agents")),
            ("GET /missions/{id}/world", 5, lambda c: c.get(f"/missions/{mission_id}/world")),
            (
                "GET /missions/{id}/causal/graph",
                5,
                lambda c: c.get(f"/missions/{mission_id}/causal/graph"),
            ),
            (
                "GET /missions/{id}/events?limit=25",
                5,
                lambda c: c.get(f"/missions/{mission_id}/events?limit=25"),
            ),
            (
                "POST /missions/{id}/export",
                3,
                lambda c: c.post(f"/missions/{mission_id}/export"),
            ),
        ]
        endpoints = [health]
        for label, iterations, call in endpoint_specs:
            endpoints.append(await _timed(label, iterations, lambda call=call: call(client)))

    demo_start = {
        "label": "POST /demo/start",
        "iterations": 1,
        "max_ms": round(demo_elapsed_ms, 3),
        "budget_max_ms": DEMO_START_MAX_MS,
        "ok": demo_elapsed_ms <= DEMO_START_MAX_MS,
    }
    return {
        "ok": all(endpoint["ok"] for endpoint in endpoints) and demo_start["ok"],
        "mission_id": mission_id,
        "demo_start": demo_start,
        "endpoints": endpoints,
    }


async def _build_report() -> dict[str, Any]:
    frontend = _frontend_bundle_profile()
    backend = await _backend_api_profile()
    return {
        "schema_version": 1,
        "ok": frontend["ok"] and backend["ok"],
        "frontend": frontend,
        "backend": backend,
        "claim_boundary": (
            "Local deterministic performance smoke profile for frontend bundle size and "
            "in-process backend API latency. This is not production load testing or SLO proof."
        ),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Write Baton Studio performance profile.")
    parser.add_argument("--out", type=Path, default=ROOT / "dist" / "performance-profile.json")
    args = parser.parse_args()

    report = asyncio.run(_build_report())
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
