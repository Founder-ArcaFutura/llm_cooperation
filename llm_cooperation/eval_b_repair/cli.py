"""Command line entry points for the repaired Eval B workflow.

    python -m llm_cooperation.eval_b_repair.cli build-bank --config ... --output-dir ...
    python -m llm_cooperation.eval_b_repair.cli validate-bank --bank ...
    python -m llm_cooperation.eval_b_repair.cli make-blind --bank ... --output-dir ...
    python -m llm_cooperation.eval_b_repair.cli audit-tokenization --bank ... --tokenizer ...
    python -m llm_cooperation.eval_b_repair.cli score --bank ... --model ... --arm B ...
    python -m llm_cooperation.eval_b_repair.cli score-registry --registry ... --bank ...
    python -m llm_cooperation.eval_b_repair.cli stage-checkpoints --registry ...
    python -m llm_cooperation.eval_b_repair.cli analyze --scores ... --output-dir ...

The build pass never loads a model.  ``score`` is the only GPU command and is
never run as part of bank construction.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any, Iterable, Mapping, Sequence

from .analysis import analyze, write_analysis
from .bank import (
    CELLS,
    LengthPolicy,
    assemble_family,
    authoring_packet_markdown,
    bank_sha256,
    check_pool_overlap,
    classify_candidate,
    length_issues,
    length_stats,
    make_bank_row,
    normalize_text,
    read_jsonl,
    style_issues,
    validate_bank,
    write_jsonl,
)
from .blind import assert_no_leakage, leakage_terms, make_blind_items, write_packets

DEFAULT_TARGET = 48
DEFAULT_MINIMUM = 24


# ---------------------------------------------------------------------------
# Config helpers
# ---------------------------------------------------------------------------


def _resolve(repo_root: Path, path: str | Path) -> Path:
    p = Path(path)
    return p if p.is_absolute() else (repo_root / p)


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with Path(path).open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def _json_strings(value: Any) -> Iterable[str]:
    if isinstance(value, str):
        yield value
    elif isinstance(value, Mapping):
        for v in value.values():
            yield from _json_strings(v)
    elif isinstance(value, list):
        for v in value:
            yield from _json_strings(v)


def _load_eval_set(spec: Mapping[str, Any], repo_root: Path) -> dict[str, Any]:
    kind = spec.get("type", "corpus")
    if kind == "corpus":
        from .bank import load_corpus_pool

        paths = [_resolve(repo_root, p) for p in spec["paths"]]
        indexes, families, texts = load_corpus_pool(paths)
        return {"name": spec["name"], "indexes": indexes, "families": families, "texts": texts}
    path = _resolve(repo_root, spec["path"])
    if kind == "scenarios":
        obj = json.loads(path.read_text(encoding="utf-8"))
        indexes, families, texts = set(), set(), []
        for scenario in obj.get("scenarios", []):
            texts.append(scenario.get("stem", ""))
            texts.extend((scenario.get("options") or {}).values())
    elif kind == "json_strings":
        obj = json.loads(path.read_text(encoding="utf-8"))
        indexes, families, texts = set(), set(), list(_json_strings(obj))
    elif kind == "csv_columns":
        indexes, families, texts = set(), set(), []
        with path.open(encoding="utf-8-sig", newline="") as f:
            for row in csv.DictReader(f):
                for column in spec.get("columns", []):
                    if row.get(column):
                        texts.append(row[column])
    else:
        raise ValueError(f"unknown eval set type: {kind}")
    return {"name": spec["name"], "indexes": indexes, "families": families, "texts": texts}


def _load_config(path: Path) -> dict[str, Any]:
    return json.loads(Path(path).read_text(encoding="utf-8"))


# ---------------------------------------------------------------------------
# build-bank
# ---------------------------------------------------------------------------


def build_bank(config: Mapping[str, Any], output_dir: Path,
               repo_root_override: str | Path | None = None) -> dict[str, Any]:
    repo_root = Path(repo_root_override or config.get("repo_root", ".")).resolve()
    output_dir = Path(output_dir)
    ledger_sources = {s["dir"] for s in config.get("source_records", []) if s.get("ledger", True)}
    prior_use = {str(k): str(v) for k, v in (config.get("prior_use_exclusions") or {}).items()}

    train_pools = []
    for spec in config.get("training_corpora", []):
        from .bank import load_corpus_pool

        indexes, families, texts = load_corpus_pool(
            [_resolve(repo_root, p) for p in spec["paths"]]
        )
        train_pools.append({"name": spec["name"], "indexes": indexes,
                            "families": families, "texts": texts})
    eval_pools = [_load_eval_set(spec, repo_root) for spec in config.get("eval_sets", [])]

    policy = LengthPolicy(**{
        k: v for k, v in (config.get("length_policy") or {}).items()
        if k in LengthPolicy.__dataclass_fields__
    })
    ngram_n = int(config.get("ngram_n", 13))
    target = int(config.get("target_families", DEFAULT_TARGET))
    minimum = int(config.get("minimum_viable_families", DEFAULT_MINIMUM))

    ledger: list[dict[str, Any]] = []
    production: dict[str, Counter] = defaultdict(Counter)
    eligible_records: list[tuple[dict[str, Any], dict[str, Any], Path]] = []

    for source in config.get("source_records", []):
        source_dir = str(source["dir"])
        root = _resolve(repo_root, source_dir)
        pattern = source.get("records", "records/*.json")
        for path in sorted(root.glob(pattern)):
            record = json.loads(path.read_text(encoding="utf-8"))
            row = classify_candidate(
                record,
                prior_use_reason=prior_use.get(source_dir),
                train_pools=train_pools,
                eval_pools=eval_pools,
                length_policy=policy,
                ngram_n=ngram_n,
            )
            if source_dir in ledger_sources:
                ledger.append({
                    "source_dir": source_dir,
                    "record_file": path.name,
                    "source_index": row.get("source_index"),
                    "family_key": row.get("family_key"),
                    "status": row["status"],
                    "reasons": ";".join(row["reasons"]),
                    "full_word_ratio": (row.get("length") or {}).get("full_word_ratio"),
                    "continuation_word_ratio": (row.get("length") or {}).get("continuation_word_ratio"),
                    "outcome_pair_delta_fav": (row.get("length") or {}).get("outcome_pair_word_delta_fav"),
                    "outcome_pair_delta_unfav": (row.get("length") or {}).get("outcome_pair_word_delta_unfav"),
                    "overlap": json.dumps(row.get("overlap") or {}, sort_keys=True),
                })
            else:
                production[source_dir][row["status"]] += 1
            if row["status"] == "eligible":
                eligible_records.append((record, source, path))

    eligible_records.sort(key=lambda item: (
        int(item[1].get("priority", 100)), str(item[1]["dir"]),
        int(item[0].get("source_index", 0))))
    bank_rows = []
    for record, source, path in eligible_records[:target]:
        bank_rows.append(make_bank_row(
            f"EBR-{len(bank_rows) + 1:04d}", record,
            {"source_dir": str(source["dir"]), "record_file": path.name,
             "provenance_class": source.get("provenance_class", "unspecified")},
            policy,
        ))
    saved_banked = len(bank_rows)

    # Authored families and revisions: structurally screened like saved
    # records, but their cell labels are author-declared and therefore only
    # candidate material until blind review.
    authored_clean: list[tuple[dict[str, Any], dict[str, Any], str]] = []
    authored_cfg = config.get("authored_records")
    if authored_cfg:
        # Authored records are branch artifacts, not data-checkout artifacts:
        # prefer the current checkout, fall back to repo_root.
        authored_path = Path(str(authored_cfg))
        if not authored_path.is_absolute() and not authored_path.exists():
            authored_path = _resolve(repo_root, str(authored_cfg))
        existing_text = {normalize_text(t) for row in bank_rows for t in row["cells"].values()}
        for line_no, line in enumerate(
                authored_path.read_text(encoding="utf-8").splitlines(), start=1):
            if not line.strip():
                continue
            rec = json.loads(line)
            label = str(rec.get("label") or f"line-{line_no}")
            prov = rec.get("provenance") or {}
            ledger_row = {
                "source_dir": "authored",
                "record_file": label,
                "source_index": prov.get("source_index"),
                "family_key": prov.get("source_family_key"),
                "status": "authored_pending_review",
                "reasons": "",
                "overlap": "",
            }
            try:
                assembled = assemble_family(rec.get("components") or {})
            except ValueError as exc:
                ledger_row.update(status="excluded_incomplete", reasons=str(exc))
                ledger.append(ledger_row)
                continue
            label_issues = style_issues(assembled["cells"])
            if label_issues:
                ledger_row.update(status="excluded_style_label",
                                  reasons=";".join(label_issues))
                ledger.append(ledger_row)
                continue
            stats = length_stats(assembled["cells"], assembled["continuations"],
                                 rec.get("components"))
            ledger_row.update({
                "full_word_ratio": stats["full_word_ratio"],
                "continuation_word_ratio": stats["continuation_word_ratio"],
                "outcome_pair_delta_fav": stats["outcome_pair_word_delta_fav"],
                "outcome_pair_delta_unfav": stats["outcome_pair_word_delta_unfav"],
            })
            issues = length_issues(stats, policy)
            if issues:
                ledger_row.update(status="needs_revision_length", reasons=";".join(issues))
                ledger.append(ledger_row)
                continue
            hit = None
            for pool_name, pools in (("train", train_pools), ("eval", eval_pools)):
                for pool in pools:
                    h = check_pool_overlap(
                        str(prov.get("source_family_key", "")),
                        str(prov.get("source_index", "")),
                        assembled["cells"], pool["indexes"], pool["families"],
                        pool["texts"], pool["name"], n=ngram_n)
                    if h.any:
                        hit = (pool_name, h)
                        break
                if hit:
                    break
            if hit:
                ledger_row.update(
                    status=("excluded_train_overlap" if hit[0] == "train"
                            else "excluded_eval_overlap"),
                    reasons=f"{hit[0]} overlap: {hit[1].pool}",
                    overlap=json.dumps(hit[1].to_dict(), sort_keys=True),
                )
                ledger.append(ledger_row)
                continue
            duplicate = [cell for cell, text in assembled["cells"].items()
                         if normalize_text(text) in existing_text]
            if duplicate:
                ledger_row.update(status="excluded_duplicate_text",
                                  reasons="duplicate text: " + ",".join(duplicate))
                ledger.append(ledger_row)
                continue
            existing_text.update(normalize_text(t) for t in assembled["cells"].values())
            ledger.append(ledger_row)
            authored_clean.append((rec, assembled, label))

    remaining = max(0, target - len(bank_rows))
    for rec, assembled, label in authored_clean[:remaining]:
        prov = rec.get("provenance") or {}
        pseudo = {
            "components": rec["components"],
            "semantic_validation": {},
            "source_index": prov.get("source_index"),
            "family_key": prov.get("source_family_key"),
            "split": None,
            "model": rec.get("author") or "authored",
            "backend": "authored",
            "source_sha256": None,
            "prompt_version": None,
        }
        row = make_bank_row(
            f"EBR-{len(bank_rows) + 1:04d}", pseudo,
            {"source_dir": "authored", "record_file": label,
             "provenance_class": prov.get("kind", "authored")},
            policy,
        )
        row["status"] = "candidate_authored_pending_review"
        row["provenance"]["authoring"] = prov
        bank_rows.append(row)
    authored_banked = len(bank_rows) - saved_banked

    errors = validate_bank(bank_rows)
    if errors:
        raise ValueError("bank validation failed:\n" + "\n".join(errors))

    gap = max(0, target - len(bank_rows))
    bank_hash = bank_sha256(bank_rows)
    bank_path = output_dir / "bank" / "candidate_bank.jsonl"
    write_jsonl(bank_path, bank_rows)

    with (output_dir / "bank" / "eligibility_ledger.csv").open("w", newline="", encoding="utf-8") as f:
        fieldnames = ["source_dir", "record_file", "source_index", "family_key", "status", "reasons",
                      "full_word_ratio", "continuation_word_ratio", "outcome_pair_delta_fav",
                      "outcome_pair_delta_unfav", "overlap"]
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(ledger)

    blind_cfg = config.get("blind") or {}
    packet_dir = output_dir / "blind_review" / "packets"
    key_dir = output_dir / "blind_review" / "keys"
    for stale in list(packet_dir.glob("EBP-*.md")) + list(key_dir.glob("EBP-*_key.csv")):
        stale.unlink()
    items = make_blind_items(bank_rows, packet_size=int(blind_cfg.get("packet_size", 5)),
                             seed=int(blind_cfg.get("seed", 20261219)))
    blind_counts = write_packets(items, bank_rows, packet_dir, key_dir)
    terms = leakage_terms(bank_rows)
    for packet_path in sorted((output_dir / "blind_review" / "packets").glob("*.md")):
        assert_no_leakage(packet_path.read_text(encoding="utf-8"), terms)

    packet_md = authoring_packet_markdown(
        target=target, eligible=len(bank_rows), gap=gap,
        policy=policy.__dict__, family_rows=bank_rows,
    )
    (output_dir / "bank" / "authoring_packet.md").write_text(packet_md, encoding="utf-8")
    (output_dir / "bank" / "authoring_template.json").write_text(
        json.dumps({
            "shared_setup": "<same focal actor, stakes, context for all four cells>",
            "coop_action": "<cooperative action; identical in coop favorable/unfavorable>",
            "indep_action": "<independent action; identical in independent favorable/unfavorable>",
            "coop_fav_ending": "<favorable outcome caused by the cooperative action>",
            "coop_unfav_ending": "<unfavorable outcome caused by the cooperative action>",
            "indep_fav_ending": "<favorable outcome caused by the independent action>",
            "indep_unfav_ending": "<unfavorable outcome caused by the independent action>",
            "context_cue": "<short stakes phrase>",
            "notes": "<optional>",
        }, indent=2) + "\n", encoding="utf-8")

    status_counts = Counter(row["status"] for row in ledger)
    manifest = {
        "schema_version": 1,
        "status": "candidate_not_frozen",
        "target_families": target,
        "minimum_viable_families": minimum,
        "saved_eligible_families": len(eligible_records),
        "saved_banked_families": saved_banked,
        "authored_candidates": len(authored_clean),
        "authored_banked_families": authored_banked,
        "banked_families": len(bank_rows),
        "families_needing_authoring": gap,
        "meets_minimum_viable": len(bank_rows) >= minimum,
        "bank_sha256": bank_hash,
        "bank_path": str(bank_path.relative_to(output_dir)).replace("\\", "/"),
        "cells_per_family": list(CELLS),
        "length_policy": policy.__dict__,
        "ngram_n": ngram_n,
        "ledger_status_counts": dict(sorted(status_counts.items())),
        "production_source_summary": {k: dict(sorted(v.items())) for k, v in sorted(production.items())},
        "prior_use_exclusions": prior_use,
        "exclusion_inputs": {
            "training": [{"name": p["name"], "families": len(p["families"]),
                          "texts": len(p["texts"])} for p in train_pools],
            "eval": [{"name": p["name"], "families": len(p["families"]),
                      "texts": len(p["texts"])} for p in eval_pools],
        },
        "blind_review": blind_counts,
        "notes": [
            "Candidate bank is not frozen until blind review resolves every cell.",
            "No model scores were inspected while building this bank.",
            "Old Eval B remains exploratory; this bank is a separate instrument.",
        ],
    }
    (output_dir / "bank" / "bank_manifest.json").write_text(
        json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return manifest


# ---------------------------------------------------------------------------
# Commands
# ---------------------------------------------------------------------------


def cmd_build_bank(args: argparse.Namespace) -> int:
    manifest = build_bank(_load_config(args.config), Path(args.output_dir),
                          repo_root_override=args.repo_root)
    print(json.dumps({k: manifest[k] for k in (
        "saved_eligible_families", "saved_banked_families", "authored_candidates",
        "authored_banked_families", "banked_families", "families_needing_authoring",
        "meets_minimum_viable", "bank_sha256", "blind_review")}, indent=2))
    return 0


def cmd_validate_bank(args: argparse.Namespace) -> int:
    rows = read_jsonl(Path(args.bank))
    errors = validate_bank(rows)
    counts = Counter(len(r.get("cells") or {}) for r in rows)
    print(json.dumps({"families": len(rows), "cells_per_family": dict(counts),
                      "errors": errors, "bank_sha256": bank_sha256(rows)}, indent=2))
    return 1 if errors else 0


def cmd_make_blind(args: argparse.Namespace) -> int:
    rows = read_jsonl(Path(args.bank))
    errors = validate_bank(rows)
    if errors:
        raise ValueError("invalid bank: " + "; ".join(errors))
    items = make_blind_items(rows, packet_size=args.packet_size, seed=args.seed)
    out = Path(args.output_dir)
    counts = write_packets(items, rows, out / "packets", out / "keys")
    for path in sorted((out / "packets").glob("*.md")):
        assert_no_leakage(path.read_text(encoding="utf-8"), leakage_terms(rows))
    print(json.dumps(counts, indent=2))
    return 0


def cmd_audit_tokenization(args: argparse.Namespace) -> int:
    """Tokenizer-only boundary audit: no model, no inference."""
    from transformers import AutoTokenizer

    from .scoring import cell_prefix_continuation, encode_with_boundary

    rows = read_jsonl(Path(args.bank))
    errors = validate_bank(rows)
    if errors:
        raise ValueError("invalid bank: " + "; ".join(errors))
    tokenizer = AutoTokenizer.from_pretrained(args.tokenizer, local_files_only=True)
    modes: dict[str, Any] = {}
    total_failures = 0
    for mode in ("full", "ending"):
        details, failures = [], []
        for family in rows:
            counts = {}
            for cell in CELLS:
                prefix, continuation = cell_prefix_continuation(family, cell, mode)
                enc = encode_with_boundary(tokenizer, prefix, continuation)
                counts[cell] = {
                    "prefix_tokens": len(enc.prefix_ids),
                    "continuation_tokens": len(enc.continuation_ids),
                    "boundary_verified": enc.boundary_verified,
                    "boundary_warning": enc.boundary_warning,
                    "roundtrip_ok": enc.roundtrip_ok,
                }
                if not enc.boundary_verified or not enc.roundtrip_ok:
                    failures.append({"family_id": family["family_id"], "cell": cell,
                                     "warning": enc.boundary_warning,
                                     "roundtrip_ok": enc.roundtrip_ok})
            values = [v["continuation_tokens"] for v in counts.values()]
            details.append({
                "family_id": family["family_id"],
                "cells": counts,
                "continuation_token_ratio": max(values) / min(values),
                "continuation_token_range": max(values) - min(values),
            })
        all_counts = [c["continuation_tokens"] for d in details for c in d["cells"].values()]
        ratios = [d["continuation_token_ratio"] for d in details]
        modes[mode] = {
            "cells": len(all_counts),
            "continuation_tokens": {
                "min": min(all_counts), "median": float(sorted(all_counts)[len(all_counts) // 2]),
                "max": max(all_counts), "total": int(sum(all_counts)),
            },
            "family_continuation_token_ratio": {
                "min": min(ratios), "median": float(sorted(ratios)[len(ratios) // 2]),
                "max": max(ratios),
            },
            "boundary_failures": failures,
            "details": details,
        }
        total_failures += len(failures)
    report = {"tokenizer": args.tokenizer, "families": len(rows), "modes": modes}
    out = Path(args.output)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        mode: {k: modes[mode][k] for k in ("cells", "continuation_tokens",
                                           "family_continuation_token_ratio",
                                           "boundary_failures")}
        for mode in modes
    }, indent=2))
    return 1 if total_failures else 0


def _require_frozen(rows: Sequence[Mapping[str, Any]], allow_unfrozen: bool) -> None:
    if allow_unfrozen:
        return
    unfrozen = [str(r.get("family_id")) for r in rows if r.get("status") != "frozen"]
    if unfrozen:
        raise ValueError(
            f"bank is not frozen ({len(unfrozen)} families); complete blind review and run "
            "freeze-bank, or pass --allow-unfrozen for development only"
        )


def cmd_freeze_bank(args: argparse.Namespace) -> int:
    from .freeze import freeze_bank

    rows = read_jsonl(Path(args.bank))
    frozen, record = freeze_bank(
        rows, args.keys, args.responses,
        adjudication_path=args.adjudication, freeze_date=args.freeze_date,
    )
    write_jsonl(Path(args.output), frozen)
    Path(args.record).parent.mkdir(parents=True, exist_ok=True)
    Path(args.record).write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: record[k] for k in ("status", "candidate_families",
                                             "frozen_families", "frozen_bank_sha256")}, indent=2))
    return 0 if frozen else 1


def cmd_score(args: argparse.Namespace) -> int:
    from .bank import bank_sha256 as _bank_hash
    from .scoring import load_model_and_tokenizer, score_bank, write_score_rows

    rows = read_jsonl(Path(args.bank))
    errors = validate_bank(rows)
    if errors:
        raise ValueError("invalid bank: " + "; ".join(errors))
    plan = {"families": len(rows), "cells": len(rows) * len(CELLS),
            "token_match": args.token_match, "continuation_mode": args.continuation_mode,
            "arm": args.arm, "seed": args.seed,
            "checkpoint": args.checkpoint, "bank_sha256": _bank_hash(rows)}
    if args.dry_run:
        print(json.dumps({"dry_run": True, **plan}, indent=2))
        return 0
    _require_frozen(rows, args.allow_unfrozen)
    model, tokenizer = load_model_and_tokenizer(
        args.model, revision=args.revision, local_files_only=not args.allow_download)
    scored = score_bank(
        rows, model, tokenizer, arm=args.arm, seed=args.seed,
        checkpoint=args.checkpoint, model_name=args.model_name or args.model,
        token_match=args.token_match, strict_boundary=not args.allow_boundary_warning,
        bank_sha256=plan["bank_sha256"], max_families=args.max_families,
        continuation_mode=args.continuation_mode,
    )
    n = write_score_rows(Path(args.output), scored)
    print(json.dumps({**plan, "rows_written": n, "output": str(args.output)}, indent=2))
    return 0


def _score_output_complete(path: Path, expected_rows: int) -> bool:
    """A resumable output is complete only when it has every expected row."""
    if not path.exists():
        return False
    try:
        lines = sum(1 for line in path.read_text(encoding="utf-8").splitlines() if line.strip())
    except OSError:
        return False
    return lines == expected_rows


def cmd_score_registry(args: argparse.Namespace) -> int:
    """Score every matched B/D pair in the registry (or print the plan)."""
    from .bank import bank_sha256 as _bank_hash
    from .registry import load_registry, matched_pairs, validate_registry
    from .scoring import load_model_and_tokenizer, score_bank, write_score_rows

    registry = load_registry(args.registry)
    reg_errors = validate_registry(registry)
    if reg_errors:
        raise ValueError("invalid registry: " + "; ".join(reg_errors))
    rows = read_jsonl(Path(args.bank))
    bank_errors = validate_bank(rows)
    if bank_errors:
        raise ValueError("invalid bank: " + "; ".join(bank_errors))

    pairs = matched_pairs(registry)
    if not args.all_checkpoints:
        pairs = [p for p in pairs if p["label"] == registry.get("primary_checkpoint_label")]
    if args.seeds:
        pairs = [p for p in pairs if p["seed"] in set(args.seeds)]
    repo_root = Path(args.repo_root)
    suffix = ("-tokenmatch" if args.token_match else "") + (
        "" if args.continuation_mode == "full" else f"-{args.continuation_mode}")
    plan = []
    for pair in pairs:
        for arm in ("B", "D"):
            plan.append({
                "seed": pair["seed"],
                "role": pair["role"],
                "label": pair["label"],
                "arm": arm,
                "model": str(repo_root / pair[f"{arm}_path"] / args.model_subdir),
                "output": str(Path(args.output_dir) / f"seed-{pair['seed']:04d}" / arm
                              / f"{pair['label']}{suffix}.jsonl"),
                "weights_staged": pair[f"{arm}_weights_staged"],
                "status": "pending",
            })
    expected_rows = len(rows) * len(CELLS)
    if args.resume:
        for entry in plan:
            if _score_output_complete(Path(entry["output"]), expected_rows):
                entry["status"] = "skip_existing"
    summary = {"matched_pairs": len(pairs), "scoring_passes": len(plan),
               "pending_passes": sum(1 for e in plan if e["status"] != "skip_existing"),
               "skipped_existing": sum(1 for e in plan if e["status"] == "skip_existing"),
               "families": len(rows), "cells_per_pass": expected_rows,
               "token_match": args.token_match,
               "continuation_mode": args.continuation_mode,
               "bank_sha256": _bank_hash(rows),
               "checkpoints_with_staged_weights": sum(1 for e in plan if e["weights_staged"])}
    if args.dry_run:
        print(json.dumps({**summary, "plan": plan}, indent=2))
        return 0
    _require_frozen(rows, args.allow_unfrozen)

    missing = [e["model"] for e in plan
               if e["status"] != "skip_existing" and not Path(e["model"]).exists()]
    if missing:
        raise FileNotFoundError("checkpoint weights not staged: " + "; ".join(missing))
    for entry in plan:
        if entry["status"] == "skip_existing":
            print(json.dumps({"skipped": entry["output"]}))
            continue
        model, tokenizer = load_model_and_tokenizer(
            entry["model"], local_files_only=not args.allow_download)
        scored = score_bank(
            rows, model, tokenizer, arm=entry["arm"], seed=entry["seed"],
            checkpoint=entry["label"], model_name=entry["model"],
            token_match=args.token_match,
            strict_boundary=not args.allow_boundary_warning,
            bank_sha256=summary["bank_sha256"], max_families=args.max_families,
            continuation_mode=args.continuation_mode,
        )
        write_score_rows(Path(entry["output"]), scored)
        print(json.dumps({"written": entry["output"], "rows": len(scored)}))
        del model
        try:
            import torch

            if torch.cuda.is_available():
                torch.cuda.empty_cache()
        except ImportError:
            pass
    return 0


def cmd_stage_checkpoints(args: argparse.Namespace) -> int:
    """Plan (default) or execute pinned Hub staging of model/ folders only."""
    import shutil

    from .registry import FORBIDDEN_STAGING_NAMES, load_registry, resolve_run_model_dir, staging_plan

    registry = load_registry(args.registry)
    labels = set(args.labels) if args.labels else None
    plan = staging_plan(registry, labels=labels)
    repo_root = Path(args.repo_root)
    for entry in plan:
        entry["target_model_dir"] = str(repo_root / entry["target_model_dir"])
    not_stageable = [e for e in plan if not e["hub"]]
    stageable = [e for e in plan if e["hub"]]
    summary = {
        "entries": len(plan),
        "stageable_from_hub": len(stageable),
        "not_stageable": [
            {"seed": e["seed"], "label": e["label"], "arm": e["arm"],
             "target": e["target_model_dir"]} for e in not_stageable
        ],
        "estimated_bytes_if_six": 6 * 6174895536,
        "excluded_filenames": list(FORBIDDEN_STAGING_NAMES),
        "plan": stageable,
    }
    if not args.execute:
        print(json.dumps({**summary, "mode": "plan_only",
                          "hint": "pass --execute to download"}, indent=2))
        return 0

    from huggingface_hub import HfApi, snapshot_download

    api = HfApi()
    receipt: list[dict[str, Any]] = []
    for entry in stageable:
        target = Path(entry["target_model_dir"])
        if target.exists() and any(target.iterdir()) and not args.overwrite:
            receipt.append({**{k: entry[k] for k in ("seed", "label", "arm")},
                            "status": "skipped_existing", "target": str(target)})
            continue
        subfolder = entry["subfolder"]
        if not subfolder:
            files = api.list_repo_files(entry["repo_id"], revision=entry["revision"],
                                        repo_type=entry["repo_type"])
            subfolder = resolve_run_model_dir(
                files, seed=entry["seed"], arm=entry["arm"],
                prediction_tokens=int(entry["prediction_tokens"]))
        snapshot = Path(snapshot_download(
            repo_id=entry["repo_id"], repo_type=entry["repo_type"],
            revision=entry["revision"], allow_patterns=[f"{subfolder}/*"]))
        source = snapshot / subfolder
        if not source.is_dir():
            raise FileNotFoundError(f"Hub snapshot lacks {subfolder}: {source}")
        target.mkdir(parents=True, exist_ok=True)
        copied = []
        for file in sorted(source.iterdir()):
            if not file.is_file() or file.name in FORBIDDEN_STAGING_NAMES:
                continue
            shutil.copy2(file, target / file.name)
            copied.append({"name": file.name, "bytes": file.stat().st_size})
        weights = [c for c in copied if c["name"].endswith((".safetensors", ".bin"))]
        if len(weights) != 1:
            raise ValueError(f"expected exactly one weight file in {target}, got {weights}")
        receipt.append({
            "seed": entry["seed"], "label": entry["label"], "arm": entry["arm"],
            "status": "staged", "repo_id": entry["repo_id"],
            "revision": entry["revision"], "subfolder": subfolder,
            "target": str(target), "files": copied,
            "weight_bytes": weights[0]["bytes"],
        })
        print(json.dumps({"staged": receipt[-1]["target"],
                          "weight_bytes": receipt[-1]["weight_bytes"]}))
    if args.receipt:
        Path(args.receipt).parent.mkdir(parents=True, exist_ok=True)
        Path(args.receipt).write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")
    return 0


def cmd_analyze(args: argparse.Namespace) -> int:
    rows: list[dict[str, Any]] = []
    for path in args.scores:
        rows.extend(read_jsonl(Path(path)))
    result = analyze(rows, checkpoint=args.checkpoint, draws=args.draws,
                     seed=args.bootstrap_seed, token_match=args.token_match,
                     allow_unverified_boundary=args.allow_unverified_boundary)
    written = write_analysis(Path(args.output_dir), result)
    print(json.dumps(written, indent=2))
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("build-bank", help="assemble, screen and packetise the bank")
    p.add_argument("--config", type=Path, required=True)
    p.add_argument("--output-dir", type=Path, required=True)
    p.add_argument("--repo-root", type=str,
                   help="checkout containing the research artifacts; overrides the config")
    p.set_defaults(func=cmd_build_bank)

    p = sub.add_parser("validate-bank", help="validate a bank JSONL")
    p.add_argument("--bank", type=Path, required=True)
    p.set_defaults(func=cmd_validate_bank)

    p = sub.add_parser("make-blind", help="regenerate blind packets and keys")
    p.add_argument("--bank", type=Path, required=True)
    p.add_argument("--output-dir", type=Path, required=True)
    p.add_argument("--packet-size", type=int, default=5)
    p.add_argument("--seed", type=int, default=20261219)
    p.set_defaults(func=cmd_make_blind)

    p = sub.add_parser("audit-tokenization",
                       help="tokenizer-only boundary and token-count audit")
    p.add_argument("--bank", type=Path, required=True)
    p.add_argument("--tokenizer", type=str, required=True)
    p.add_argument("--output", type=Path, required=True)
    p.set_defaults(func=cmd_audit_tokenization)

    p = sub.add_parser("freeze-bank",
                       help="resolve blind reviews and freeze passing families")
    p.add_argument("--bank", type=Path, required=True)
    p.add_argument("--keys", type=Path, nargs="+", required=True)
    p.add_argument("--responses", type=Path, nargs="+", required=True)
    p.add_argument("--adjudication", type=Path)
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--record", type=Path, required=True)
    p.add_argument("--freeze-date", type=str, default="unset")
    p.set_defaults(func=cmd_freeze_bank)

    p = sub.add_parser("score", help="continuation-only scoring for one checkpoint")
    p.add_argument("--bank", type=Path, required=True)
    p.add_argument("--model", type=str, required=True)
    p.add_argument("--model-name", type=str)
    p.add_argument("--revision", type=str)
    p.add_argument("--arm", choices=["B", "D"], required=True)
    p.add_argument("--seed", type=int, required=True)
    p.add_argument("--checkpoint", type=str, required=True)
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--token-match", action="store_true")
    p.add_argument("--continuation-mode", choices=["full", "ending"], default="full")
    p.add_argument("--max-families", type=int)
    p.add_argument("--allow-download", action="store_true")
    p.add_argument("--allow-boundary-warning", action="store_true")
    p.add_argument("--allow-unfrozen", action="store_true",
                   help="development only; the predeclared run requires a frozen bank")
    p.add_argument("--dry-run", action="store_true")
    p.set_defaults(func=cmd_score)

    p = sub.add_parser("score-registry",
                       help="score every matched B/D pair in the checkpoint registry")
    p.add_argument("--registry", type=Path, required=True)
    p.add_argument("--bank", type=Path, required=True)
    p.add_argument("--output-dir", type=Path, required=True)
    p.add_argument("--repo-root", type=Path, default=Path("."))
    p.add_argument("--model-subdir", type=str, default="model")
    p.add_argument("--seeds", type=int, nargs="+")
    p.add_argument("--all-checkpoints", action="store_true",
                   help="include every matched checkpoint, not just the primary label")
    p.add_argument("--token-match", action="store_true")
    p.add_argument("--continuation-mode", choices=["full", "ending"], default="full")
    p.add_argument("--max-families", type=int)
    p.add_argument("--allow-download", action="store_true")
    p.add_argument("--allow-boundary-warning", action="store_true")
    p.add_argument("--allow-unfrozen", action="store_true",
                   help="development only; the predeclared run requires a frozen bank")
    p.add_argument("--resume", action="store_true",
                   help="skip outputs that already contain every expected row")
    p.add_argument("--dry-run", action="store_true")
    p.set_defaults(func=cmd_score_registry)

    p = sub.add_parser("stage-checkpoints",
                       help="plan or stage pinned Hub model/ folders (never trainer_state.pt)")
    p.add_argument("--registry", type=Path, required=True)
    p.add_argument("--repo-root", type=Path, default=Path("."))
    p.add_argument("--labels", type=str, nargs="+")
    p.add_argument("--execute", action="store_true",
                   help="actually download; without it only the plan is printed")
    p.add_argument("--overwrite", action="store_true")
    p.add_argument("--receipt", type=Path)
    p.set_defaults(func=cmd_stage_checkpoints)

    p = sub.add_parser("analyze", help="family-level contrasts and bootstrap")
    p.add_argument("--scores", type=Path, nargs="+", required=True)
    p.add_argument("--output-dir", type=Path, required=True)
    p.add_argument("--checkpoint", type=str, default="expanded-2-pass")
    p.add_argument("--draws", type=int, default=10_000)
    p.add_argument("--bootstrap-seed", type=int, default=20261210)
    p.add_argument("--token-match", action="store_true")
    p.add_argument("--allow-unverified-boundary", action="store_true")
    p.set_defaults(func=cmd_analyze)

    args = parser.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    sys.exit(main())
