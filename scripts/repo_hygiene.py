#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import re
import subprocess
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]

SECRET_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("aws_access_key_id", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("github_token", re.compile(r"\bgh[pousr]_[A-Za-z0-9_]{36,}\b")),
    ("openai_api_key", re.compile(r"\bsk-(?:proj-)?[A-Za-z0-9_-]{20,}\b")),
    ("google_api_key", re.compile(r"\bAIza[0-9A-Za-z_-]{35}\b")),
    ("slack_token", re.compile(r"\bxox[baprs]-[0-9A-Za-z-]{20,}\b")),
    ("private_key", re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----")),
)

IGNORED_SECRET_PATHS = {
    "frontend/pnpm-lock.yaml",
    "backend/uv.lock",
    "mcp_server/uv.lock",
}

ALLOWED_ACTION_REFS: dict[str, set[str]] = {
    "actions/checkout": {"v6"},
    "actions/setup-node": {"v6"},
    "actions/upload-artifact": {"v7"},
    "astral-sh/setup-uv": {"v7"},
    "pnpm/action-setup": {"v6"},
}

MARKDOWN_LINK_PATTERN = re.compile(r"(?<!!)\[[^\]]+\]\(([^)]+)\)|!\[[^\]]*\]\(([^)]+)\)")
ACTION_USES_PATTERN = re.compile(r"uses:\s*([^\s#]+)")


@dataclass(frozen=True)
class HygieneFinding:
    kind: str
    path: str
    line: int
    message: str


def _git_files() -> list[str]:
    completed = subprocess.run(
        ["git", "ls-files"],
        cwd=ROOT,
        check=True,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
    )
    return [line for line in completed.stdout.splitlines() if line]


def _read_text(path: Path) -> str | None:
    try:
        raw = path.read_bytes()
    except OSError:
        return None
    if b"\x00" in raw:
        return None
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError:
        return None


def _scan_secrets(files: list[str]) -> list[HygieneFinding]:
    findings: list[HygieneFinding] = []
    for rel_path in files:
        if rel_path in IGNORED_SECRET_PATHS:
            continue
        text = _read_text(ROOT / rel_path)
        if text is None:
            continue
        for line_number, line in enumerate(text.splitlines(), start=1):
            for name, pattern in SECRET_PATTERNS:
                if pattern.search(line):
                    findings.append(
                        HygieneFinding(
                            kind="secret",
                            path=rel_path,
                            line=line_number,
                            message=f"matched high-signal secret pattern: {name}",
                        )
                    )
    return findings


def _target_from_markdown(raw_target: str) -> str:
    target = raw_target.strip()
    if target.startswith("<") and target.endswith(">"):
        target = target[1:-1]
    if " " in target:
        target = target.split(" ", 1)[0]
    return target


def _is_external_link(target: str) -> bool:
    return bool(re.match(r"^(?:https?|mailto|tel):", target)) or target.startswith("#")


def _scan_markdown_links(files: list[str]) -> list[HygieneFinding]:
    findings: list[HygieneFinding] = []
    markdown_files = [path for path in files if path.endswith(".md")]
    for rel_path in markdown_files:
        path = ROOT / rel_path
        text = _read_text(path)
        if text is None:
            continue
        for line_number, line in enumerate(text.splitlines(), start=1):
            for match in MARKDOWN_LINK_PATTERN.finditer(line):
                raw_target = match.group(1) or match.group(2) or ""
                target = _target_from_markdown(raw_target)
                if _is_external_link(target):
                    continue
                target_path, _, _anchor = target.partition("#")
                if not target_path:
                    continue
                candidate = (path.parent / target_path).resolve()
                try:
                    candidate.relative_to(ROOT)
                except ValueError:
                    findings.append(
                        HygieneFinding(
                            kind="docs_link",
                            path=rel_path,
                            line=line_number,
                            message=f"local link escapes repository: {target}",
                        )
                    )
                    continue
                if not candidate.exists():
                    findings.append(
                        HygieneFinding(
                            kind="docs_link",
                            path=rel_path,
                            line=line_number,
                            message=f"local link target does not exist: {target}",
                        )
                    )
    return findings


def _scan_workflow_actions(files: list[str]) -> list[HygieneFinding]:
    findings: list[HygieneFinding] = []
    workflows = [
        path
        for path in files
        if path.startswith(".github/workflows/") and path.endswith((".yml", ".yaml"))
    ]
    for rel_path in workflows:
        text = _read_text(ROOT / rel_path)
        if text is None:
            continue
        for line_number, line in enumerate(text.splitlines(), start=1):
            match = ACTION_USES_PATTERN.search(line)
            if not match:
                continue
            spec = match.group(1).strip().strip("'\"")
            action, separator, ref = spec.partition("@")
            if not separator or not ref:
                findings.append(
                    HygieneFinding(
                        kind="workflow_action",
                        path=rel_path,
                        line=line_number,
                        message=f"action must include an explicit version ref: {spec}",
                    )
                )
                continue
            allowed_refs = ALLOWED_ACTION_REFS.get(action)
            if allowed_refs is None:
                findings.append(
                    HygieneFinding(
                        kind="workflow_action",
                        path=rel_path,
                        line=line_number,
                        message=f"action is not in the repo allowlist: {action}",
                    )
                )
                continue
            if ref not in allowed_refs:
                findings.append(
                    HygieneFinding(
                        kind="workflow_action",
                        path=rel_path,
                        line=line_number,
                        message=f"action {action} uses {ref}; allowed refs: {sorted(allowed_refs)}",
                    )
                )
    return findings


def run_hygiene() -> dict[str, Any]:
    files = _git_files()
    findings = [
        *_scan_secrets(files),
        *_scan_markdown_links(files),
        *_scan_workflow_actions(files),
    ]
    counts = {
        "tracked_files": len(files),
        "secret_findings": sum(1 for finding in findings if finding.kind == "secret"),
        "docs_link_findings": sum(1 for finding in findings if finding.kind == "docs_link"),
        "workflow_action_findings": sum(
            1 for finding in findings if finding.kind == "workflow_action"
        ),
    }
    return {
        "schema_version": 1,
        "ok": not findings,
        "counts": counts,
        "findings": [asdict(finding) for finding in findings],
        "claim_boundary": (
            "Deterministic tracked-file hygiene checks for high-signal secrets, local Markdown "
            "links, and allowlisted GitHub Actions refs. This is not a substitute for hosted "
            "secret scanning or container vulnerability scanning."
        ),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Run deterministic Baton repo hygiene checks.")
    parser.add_argument("--out", type=Path, default=None)
    args = parser.parse_args()

    report = run_hygiene()
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
