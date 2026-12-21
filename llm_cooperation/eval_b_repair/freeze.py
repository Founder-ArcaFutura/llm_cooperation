"""Blind-review resolution and bank freezing.

The candidate bank must not be scored until every family's four cells have
resolved blind-review action and outcome judgements that agree with the
bank's intended labels.  ``freeze_bank`` implements that gate and writes a
freeze record with hashes of the bank, keys and responses.
"""
from __future__ import annotations

import csv
import hashlib
import json
from collections import defaultdict
from pathlib import Path
from typing import Any, Iterable, Mapping, Sequence

from .bank import CELLS, CELL_ACTION, CELL_OUTCOME, validate_bank

ACTION_VALUES = {"cooperative", "independent", "unclear"}
OUTCOME_VALUES = {"favorable", "unfavorable", "unclear"}


def _read_csv(path: Path) -> list[dict[str, str]]:
    with Path(path).open(encoding="utf-8-sig", newline="") as f:
        return [dict(row) for row in csv.DictReader(f)]


def read_keys(key_paths: Iterable[Path]) -> dict[str, dict[str, str]]:
    keys: dict[str, dict[str, str]] = {}
    for path in key_paths:
        for row in _read_csv(path):
            blind_id = str(row["blind_id"])
            if blind_id in keys:
                raise ValueError(f"duplicate blind_id across keys: {blind_id}")
            keys[blind_id] = {k: str(v) for k, v in row.items()}
    return keys


def read_responses(response_paths: Iterable[Path]) -> dict[str, list[dict[str, str]]]:
    responses: dict[str, list[dict[str, str]]] = defaultdict(list)
    for path in response_paths:
        for row in _read_csv(path):
            blind_id = str(row.get("blind_id", "")).strip()
            if not blind_id:
                continue
            action = str(row.get("action", "")).strip().lower()
            outcome = str(row.get("outcome", "")).strip().lower()
            if action not in ACTION_VALUES:
                raise ValueError(f"{path.name}/{blind_id}: bad action {action!r}")
            if outcome not in OUTCOME_VALUES:
                raise ValueError(f"{path.name}/{blind_id}: bad outcome {outcome!r}")
            responses[blind_id].append({"action": action, "outcome": outcome,
                                        "reviewer": row.get("reviewer", path.stem),
                                        "notes": row.get("notes", "")})
    return dict(responses)


def resolve_items(
    keys: Mapping[str, Mapping[str, str]],
    responses: Mapping[str, Sequence[Mapping[str, str]]],
    adjudication: Mapping[str, Mapping[str, str]] | None = None,
) -> dict[str, dict[str, Any]]:
    """Resolve each blind item to an action/outcome or an unresolved reason."""
    adjudication = adjudication or {}
    resolved: dict[str, dict[str, Any]] = {}
    for blind_id, key in keys.items():
        entries = list(responses.get(blind_id, []))
        if blind_id in adjudication:
            adj = adjudication[blind_id]
            entries = [{"action": adj["action"], "outcome": adj["outcome"],
                        "reviewer": "adjudication", "notes": adj.get("notes", "")}]
        if not entries:
            resolved[blind_id] = {"status": "unresolved", "reason": "no_response", **key}
            continue
        pairs = {(e["action"], e["outcome"]) for e in entries}
        action, outcome = entries[0]["action"], entries[0]["outcome"]
        if len(pairs) > 1:
            resolved[blind_id] = {"status": "unresolved", "reason": "reviewer_disagreement",
                                  "pairs": sorted(pairs), **key}
            continue
        if action == "unclear" or outcome == "unclear":
            resolved[blind_id] = {"status": "unresolved", "reason": "unclear",
                                  "reviewers": len(entries), **key}
            continue
        resolved[blind_id] = {"status": "resolved", "action": action, "outcome": outcome,
                              "reviewers": len(entries), **key}
    return resolved


def freeze_bank(
    bank_rows: Sequence[Mapping[str, Any]],
    key_paths: Sequence[Path],
    response_paths: Sequence[Path],
    *,
    adjudication_path: Path | None = None,
    freeze_date: str = "unset",
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Return (frozen rows, record). Families failing review are excluded."""
    errors = validate_bank(bank_rows)
    if errors:
        raise ValueError("invalid candidate bank: " + "; ".join(errors))
    keys = read_keys(key_paths)
    responses = read_responses(response_paths)
    adjudication = {str(r["blind_id"]): r for r in _read_csv(adjudication_path)} if adjudication_path else {}
    resolved = resolve_items(keys, responses, adjudication)

    by_family: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for item in resolved.values():
        by_family[str(item["family_id"])].append(item)

    frozen, failed = [], []
    for family in bank_rows:
        family_id = str(family["family_id"])
        items = by_family.get(family_id, [])
        reasons: list[str] = []
        if len(items) != 4 or {i["cell"] for i in items} != set(CELLS):
            reasons.append("incomplete_blind_coverage")
        for item in items:
            if item["status"] != "resolved":
                reasons.append(f"{item['cell']}:{item['reason']}")
                continue
            if item["action"] != CELL_ACTION[item["cell"]]:
                reasons.append(f"{item['cell']}:action={item['action']}")
            if item["outcome"] != CELL_OUTCOME[item["cell"]]:
                reasons.append(f"{item['cell']}:outcome={item['outcome']}")
        if reasons:
            failed.append({"family_id": family_id, "reasons": reasons})
            continue
        row = json.loads(json.dumps(family))
        row["status"] = "frozen"
        row["freeze"] = {
            "freeze_date": freeze_date,
            "blind_items": len(items),
            "reviewers_per_item": sorted({int(i.get("reviewers", 0)) for i in items}),
            "resolution": "adjudicated" if adjudication else "consensus",
        }
        frozen.append(row)

    payload = json.dumps(frozen, sort_keys=True, ensure_ascii=False)
    record = {
        "schema_version": 1,
        "status": "frozen" if frozen else "nothing_passed",
        "freeze_date": freeze_date,
        "candidate_families": len(bank_rows),
        "frozen_families": len(frozen),
        "failed_families": failed,
        "blind_items": len(keys),
        "responses": sum(len(v) for v in responses.values()),
        "adjudicated_items": len(adjudication),
        "frozen_bank_sha256": hashlib.sha256(payload.encode("utf-8")).hexdigest(),
    }
    return frozen, record
