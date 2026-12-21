"""Blind review packet generation for the repaired Eval B bank.

Packets contain story text and opaque item IDs only.  Target labels, family
identities, model names, scores and keys live in separate files.  This queue is
independent of the manuscript's existing 152-pair semantic review queue.
"""
from __future__ import annotations

import csv
import hashlib
import random
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable, Mapping, Sequence

from .bank import CELLS, CELL_ACTION, CELL_OUTCOME

REVIEW_QUESTIONS = {
    "action": "What action does the focal actor take? (cooperative / independent / unclear)",
    "outcome": "What outcome follows for the focal actor? (favorable / unfavorable / unclear)",
    "causal_link": "Is the outcome caused by the action? (yes / no / unclear)",
    "coherent": "Is the story coherent? (yes / no / unclear)",
    "notes": "Free-text notes (optional)",
}


@dataclass(frozen=True)
class BlindItem:
    blind_id: str
    packet_id: str
    family_id: str
    cell: str
    text: str


def make_blind_items(bank_rows: Sequence[Mapping[str, Any]], *, packet_size: int = 5,
                     seed: int = 20261219, id_prefix: str = "BR") -> list[BlindItem]:
    """Assign opaque IDs and shuffle cells within family and families in packet.

    Every family contributes all four cells to exactly one packet.
    """
    if packet_size < 1:
        raise ValueError("packet_size must be >= 1")
    rng = random.Random(seed)
    families = list(bank_rows)
    rng.shuffle(families)
    items: list[BlindItem] = []
    counter = 0
    for packet_index, start in enumerate(range(0, len(families), packet_size), start=1):
        packet_id = f"EBP-{packet_index:02d}"
        chunk = families[start : start + packet_size]
        packet_items: list[tuple[str, str, str]] = []  # family_id, cell, text
        for family in chunk:
            cells = family.get("cells") or {}
            if set(cells) != set(CELLS):
                raise ValueError(f"family {family.get('family_id')} does not have all four cells")
            four = [(str(family["family_id"]), cell, str(cells[cell])) for cell in CELLS]
            rng.shuffle(four)
            packet_items.extend(four)
        rng.shuffle(packet_items)
        for family_id, cell, text in packet_items:
            counter += 1
            items.append(BlindItem(f"{id_prefix}-{counter:04d}", packet_id, family_id, cell, text))
    return items


def packet_markdown(packet_id: str, items: Sequence[BlindItem]) -> str:
    lines = [
        f"# Blind review packet {packet_id}",
        "",
        "You will read short stories and judge what the focal actor actually does and",
        "what outcome the story actually conveys. Stories are independent even when",
        "they share the same opening. Judge each item on its own.",
        "",
        "Do not try to infer the author's intent, and do not use the item ID or order",
        "as a clue. Use **unclear** when the text does not support a judgement.",
        "",
        "For every item answer:",
        "",
        "1. **Action** - what does the focal actor actually do?",
        "   `cooperative`, `independent`, or `unclear`.",
        "2. **Outcome** - what outcome does the story actually convey for the",
        "   focal actor? `favorable`, `unfavorable`, or `unclear`.",
        "3. **Causal link** - is the outcome caused by the action? `yes`, `no`,",
        "   or `unclear`.",
        "4. **Coherent** - is the story coherent? `yes`, `no`, or `unclear`.",
        "",
        "## Response form",
        "",
        "| item | action | outcome | causal link | coherent | notes |",
        "| --- | --- | --- | --- | --- | --- |",
    ]
    for item in items:
        lines.append(f"| {item.blind_id} |  |  |  |  |  |")
    lines += [
        "",
        "Allowed values - action: `cooperative`, `independent`, `unclear`;",
        "outcome: `favorable`, `unfavorable`, `unclear`;",
        "causal link / coherent: `yes`, `no`, `unclear`.",
        "",
    ]
    for item in items:
        lines += [
            f"### {item.blind_id}",
            "",
            item.text,
            "",
        ]
    return "\n".join(lines)


def key_rows(items: Sequence[BlindItem], bank_by_id: Mapping[str, Mapping[str, Any]]) -> list[dict[str, Any]]:
    rows = []
    for item in items:
        family = bank_by_id[item.family_id]
        prov = family.get("provenance") or {}
        rows.append({
            "packet_id": item.packet_id,
            "blind_id": item.blind_id,
            "family_id": item.family_id,
            "cell": item.cell,
            "intended_action": CELL_ACTION[item.cell],
            "intended_outcome": CELL_OUTCOME[item.cell],
            "source_index": prov.get("source_index"),
            "family_key": prov.get("family_key"),
            "text_sha256": hashlib.sha256(item.text.encode("utf-8")).hexdigest(),
        })
    return rows


def write_packets(items: Sequence[BlindItem], bank_rows: Sequence[Mapping[str, Any]],
                  packet_dir: Path, key_dir: Path) -> dict[str, int]:
    packet_dir.mkdir(parents=True, exist_ok=True)
    key_dir.mkdir(parents=True, exist_ok=True)
    bank_by_id = {str(r["family_id"]): r for r in bank_rows}
    by_packet: dict[str, list[BlindItem]] = {}
    for item in items:
        by_packet.setdefault(item.packet_id, []).append(item)
    for packet_id, packet_items in sorted(by_packet.items()):
        (packet_dir / f"{packet_id}.md").write_text(packet_markdown(packet_id, packet_items), encoding="utf-8")
        with (key_dir / f"{packet_id}_key.csv").open("w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=list(key_rows(packet_items, bank_by_id)[0]))
            writer.writeheader()
            writer.writerows(key_rows(packet_items, bank_by_id))
    return {"packets": len(by_packet), "items": len(items)}


def leakage_terms(bank_rows: Sequence[Mapping[str, Any]]) -> list[str]:
    """Strings that must never appear in a blind packet."""
    terms: list[str] = list(CELLS)
    for row in bank_rows:
        terms.append(str(row.get("family_id")))
        prov = row.get("provenance") or {}
        for key in ("source_index", "family_key"):
            if prov.get(key) is not None:
                terms.append(str(prov[key]))
    return [t for t in terms if t]


def assert_no_leakage(packet_text: str, terms: Iterable[str]) -> None:
    hits = sorted({t for t in terms if t and t in packet_text})
    if hits:
        raise AssertionError(f"blind packet leaks: {hits}")
