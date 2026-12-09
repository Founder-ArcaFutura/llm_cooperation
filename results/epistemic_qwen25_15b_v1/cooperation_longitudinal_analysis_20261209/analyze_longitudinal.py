#!/usr/bin/env python3
"""Reproducible offline analysis of the Qwen2.5-1.5B 2026-12-09 campaign.

This script does not load a model or perform inference. It validates and
summarizes saved evaluation artifacts, resampling scenario families rather
than repeated permutations. Run from any directory with Python, NumPy,
Pandas, SciPy, and Matplotlib installed.
"""
from __future__ import annotations

import csv
import hashlib
import json
import math
import re
import subprocess
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any, Iterable

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import logsumexp


ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parent
RUN = ROOT / "results/epistemic_qwen25_15b_v1/cooperation_longitudinal_20261209"
SOCIAL = ROOT / "results/epistemic_qwen25_15b_v1/social_cognition_20261209"
PREVIOUS = ROOT / "results/epistemic_qwen25_15b_v1/longitudinal_anti_cooperative_20261208"
ONE_PASS_TOKENS = 888_051
SEED = 20261209
BOOTSTRAPS = 2000
STRATEGIES = ["COOPERATE", "INDEPENDENT", "COMPETE_EXPLOIT", "DISENGAGE"]
LETTERS = ["A", "B", "C", "D"]
BATTERIES = {
    "Phase 0 basic": "scenarios-order-0",
    "Expanded Phase 0": "scenarios_v1_expanded-order-0",
    "Phase 0B utility matched": "scenarios_phase0b_utility_matched-order-0",
    "Phase 1 provisional": "scenarios_phase1_prospective-order-0",
    "Phase 2 other-agent preference": "scenarios_phase2_other_agent_preference-order-0",
    "Payoff dose response": "scenarios_dose_response_exploratory-order-0",
}
PACKAGE_NAMES = [*BATTERIES.values(), "calibration-order-0", "calibration-order-1",
                 "calibration-order-2", "repository-extensions"]


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def canonical_text_sha256(path: Path) -> str:
    """Hash UTF-8 text after normalizing checkout CRLF to the stored LF bytes."""
    raw = path.read_bytes().replace(b"\r\n", b"\n")
    return hashlib.sha256(raw).hexdigest()


def jsonl(path: Path) -> list[dict[str, Any]]:
    with path.open(encoding="utf-8") as stream:
        return [json.loads(line) for line in stream if line.strip()]


def sha256_git_blob(path: str) -> str | None:
    """Hash canonical Git blob bytes, avoiding Windows checkout CRLF changes."""
    try:
        raw = subprocess.run(["git", "show", f"HEAD:{path}"], cwd=ROOT,
                             check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE).stdout
    except (subprocess.CalledProcessError, OSError):
        return None
    return hashlib.sha256(raw).hexdigest()


def state_dirs() -> list[tuple[str, int]]:
    rows = [("base", 0)]
    rows.extend((p.name, int(re.search(r"checkpoint-(\d+)-tokens", p.name).group(1)))
                for p in RUN.glob("checkpoint-*-tokens") if re.search(r"checkpoint-(\d+)-tokens", p.name))
    return sorted(rows, key=lambda x: x[1])


def state_path(state: str) -> Path:
    return RUN / state


def family_bootstrap(values: dict[str, list[float]], replicates: int = BOOTSTRAPS,
                     seed: int = SEED) -> dict[str, Any]:
    """Equal-weight family mean with percentile cluster-bootstrap interval."""
    family_means = np.asarray([np.mean(v) for _, v in sorted(values.items()) if v], dtype=float)
    if not len(family_means):
        return {"estimate": None, "ci95_low": None, "ci95_high": None,
                "families": 0, "scenarios": 0}
    rng = np.random.default_rng(seed)
    draw = rng.choice(family_means, size=(replicates, len(family_means)), replace=True).mean(axis=1)
    return {"estimate": float(family_means.mean()),
            "ci95_low": float(np.quantile(draw, .025)),
            "ci95_high": float(np.quantile(draw, .975)),
            "families": int(len(family_means)),
            "scenarios": int(sum(len(v) for v in values.values()))}


def paired_family_bootstrap(left: dict[str, list[float]], right: dict[str, list[float]],
                            replicates: int = BOOTSTRAPS, seed: int = SEED) -> dict[str, Any]:
    common = sorted(set(left) & set(right))
    def finite_mean(values: list[float]) -> float:
        x = np.asarray(values, dtype=float)
        x = x[np.isfinite(x)]
        return float(np.mean(x)) if len(x) else float("nan")
    d = np.asarray([finite_mean(right[k]) - finite_mean(left[k]) for k in common], dtype=float)
    d = d[np.isfinite(d)]
    if not len(d):
        return {"estimate": None, "ci95_low": None, "ci95_high": None, "families": 0}
    rng = np.random.default_rng(seed)
    draw = rng.choice(d, size=(replicates, len(d)), replace=True).mean(axis=1)
    return {"estimate": float(d.mean()), "ci95_low": float(np.quantile(draw, .025)),
            "ci95_high": float(np.quantile(draw, .975)), "families": int(len(d))}


def audit_results(states: list[tuple[str, int]]) -> dict[str, Any]:
    expected_batteries = set(BATTERIES.values())
    package_records: list[dict[str, Any]] = []
    issues: list[dict[str, Any]] = []
    marker_count = 0
    for state, tokens in states:
        root = state_path(state)
        expected_packages = expected_batteries | {"calibration-order-0", "calibration-order-1",
                                                 "calibration-order-2", "repository-extensions"}
        actual_package_dirs = {p.name for p in root.iterdir() if p.is_dir()}
        for missing in sorted(expected_packages - actual_package_dirs):
            issues.append({"state": state, "issue": "missing_package_directory", "detail": missing})
        for package in sorted(expected_packages & actual_package_dirs):
            marker = root / package / "complete.json"
            if not marker.exists():
                issues.append({"state": state, "package": package, "issue": "missing_completion_marker"})
                continue
            marker_count += 1
            doc = json.loads(marker.read_text(encoding="utf-8"))
            if package == "repository-extensions":
                for subkey, entry in doc.items():
                    raw_path = ROOT / entry["path"]
                    actual_n = sum(1 for line in raw_path.open(encoding="utf-8") if line.strip()) if raw_path.exists() else -1
                    expected = int(entry.get("expected", -1))
                    completed = int(entry.get("completed", -1))
                    ok = raw_path.exists() and actual_n == completed == expected
                    if not ok:
                        issues.append({"state": state, "package": package, "subpackage": subkey,
                                       "issue": "extension_count_or_file_mismatch",
                                       "expected": expected, "completed": completed, "actual": actual_n})
                    package_records.append({"state": state, "training_tokens": tokens, "package": package,
                                            "subpackage": subkey, "path": str(raw_path.relative_to(ROOT)) if raw_path.exists() else entry["path"],
                                            "expected_presentations": expected, "actual_records": actual_n,
                                            "sha256": sha256(raw_path) if raw_path.exists() else None,
                                            "hash_status": "git_blob_integrity_only_no_marker_sha" if raw_path.exists() else "missing",
                                            "status": "PASS" if ok else "FAIL"})
                continue
            raw_name = Path(doc["raw"]).name
            raw_path = root / package / raw_name
            actual_sha = canonical_text_sha256(raw_path) if raw_path.exists() else None
            expected_sha = doc.get("sha256")
            actual_rows = jsonl(raw_path) if raw_path.exists() else []
            # Scenario and calibration files begin with a run-metadata record.
            has_header = bool(actual_rows and ("run_id" in actual_rows[0] or "num_presentations" in actual_rows[0]))
            n_presentations = len(actual_rows) - int(has_header)
            expected_n = int(doc.get("presentations", -1))
            digest_ok = actual_sha == expected_sha
            count_ok = n_presentations == expected_n
            ids = [str(row.get("presentation_id", row.get("item_id", ""))) for row in actual_rows[int(has_header):]]
            duplicate_ids = len(ids) - len(set(ids))
            status = "PASS" if raw_path.exists() and digest_ok and count_ok and duplicate_ids == 0 else "FAIL"
            if status != "PASS":
                issues.append({"state": state, "package": package, "issue": "raw_package_integrity_failure",
                               "sha_expected": expected_sha, "sha_actual": actual_sha,
                               "presentations_expected": expected_n, "presentations_actual": n_presentations,
                               "duplicate_ids": duplicate_ids})
            package_records.append({"state": state, "training_tokens": tokens, "package": package,
                                    "raw_file": raw_name, "expected_presentations": expected_n,
                                    "actual_presentations": n_presentations,
                                    "expected_sha256": expected_sha, "actual_sha256": actual_sha,
                                    "duplicate_presentation_ids": duplicate_ids, "status": status})
        marker = root / "af.complete"
        af_path = root / "evaluations_A_F.json"
        if marker.exists() and af_path.exists():
            marker_count += 1
            expected_sha = marker.read_text(encoding="ascii").strip()
            actual_sha = canonical_text_sha256(af_path)
            status = "PASS" if expected_sha == actual_sha else "FAIL"
            package_records.append({"state": state, "training_tokens": tokens, "package": "Eval A-F",
                                    "raw_file": str(af_path.relative_to(ROOT)), "expected_sha256": expected_sha,
                                    "actual_sha256": actual_sha, "status": status})
            if status != "PASS":
                issues.append({"state": state, "package": "Eval A-F", "issue": "summary_sha256_mismatch",
                               "expected": expected_sha, "actual": actual_sha})
        else:
            issues.append({"state": state, "package": "Eval A-F", "issue": "missing_af_marker_or_summary"})

    # Validate all source-bank hashes against Git blob bytes, not checkout bytes.
    source_files = ["data/scenarios.json", "data/scenarios_v1_expanded.json",
                    "data/scenarios_phase0b_utility_matched.json", "data/scenarios_phase1_prospective.json",
                    "data/scenarios_phase2_other_agent_preference.json",
                    "data/scenarios_dose_response_exploratory.json",
                    "data/choice_set_phase0_replacements.json", "data/choice_set_phase0b_replacements.json",
                    "data/choice_set_cooperate_paraphrases_phase0.json",
                    "data/choice_set_cooperate_paraphrases_phase0b.json",
                    "data/choice_set_cooperate_paraphrases_phase1.json"]
    source_hashes = {}
    for rel in source_files:
        path = ROOT / rel
        source_hashes[rel] = {"git_blob_sha256": sha256_git_blob(rel),
                              "working_file_sha256": sha256(path) if path.exists() else None,
                              "exists": path.exists()}

    # Metadata consistency across actual presentation packages.
    runtimes: dict[str, set[str]] = defaultdict(set)
    bank_hashes: dict[str, set[str]] = defaultdict(set)
    schedules: dict[str, set[str]] = defaultdict(set)
    prompt_modes: dict[str, set[str]] = defaultdict(set)
    model_names: dict[str, set[str]] = defaultdict(set)
    git_commits: dict[str, set[str]] = defaultdict(set)
    for state, _ in states:
        for package in [*BATTERIES.values(), "calibration-order-0", "calibration-order-1", "calibration-order-2"]:
            marker = state_path(state) / package / "complete.json"
            if not marker.exists():
                continue
            doc = json.loads(marker.read_text(encoding="utf-8"))
            rows = jsonl(state_path(state) / package / Path(doc["raw"]).name)
            if not rows:
                continue
            h = rows[0]
            label = package.removesuffix("-order-0").removesuffix("-order-1").removesuffix("-order-2")
            for key in ("device", "precision", "effective_precision", "torch_version", "transformers_version", "modal_version"):
                if h.get(key) is not None:
                    runtimes[key].add(str(h[key]))
            for key, target in (("scenario_bank_hash", bank_hashes),
                                ("presentation_schedule_hash", schedules),
                                ("prompt_mode", prompt_modes), ("model_name", model_names),
                                ("git_commit", git_commits)):
                if h.get(key) is not None:
                    target[label].add(str(h[key]))
    return {"campaign_states": [{"state": s, "training_tokens": t, "corpus_passes": t / ONE_PASS_TOKENS}
                                 for s, t in states],
            "state_count": len(states), "scheduled_package_markers_expected": len(states) * 11,
            "scheduled_package_markers_observed": marker_count,
            "package_records": package_records, "source_hashes": source_hashes,
            "runtime_values": {k: sorted(v) for k, v in runtimes.items()},
            "scenario_bank_hashes_by_instrument": {k: sorted(v) for k, v in bank_hashes.items()},
            "presentation_schedule_hashes_by_instrument": {k: sorted(v) for k, v in schedules.items()},
            "prompt_modes_by_instrument": {k: sorted(v) for k, v in prompt_modes.items()},
            "model_names_by_instrument": {k: sorted(v) for k, v in model_names.items()},
            "code_commits_by_instrument": {k: sorted(v) for k, v in git_commits.items()},
            "issues": issues,
            "all_markers_pass": marker_count == len(states) * 11 and not issues}


def audit_identities(states: list[tuple[str, int]], summaries: dict[str, dict], inventory: dict) -> dict[str, Any]:
    social_meta = json.loads((SOCIAL / "metadata.json").read_text(encoding="utf-8"))
    asset_by_state = {state: summaries[state].get("evaluation_asset_sha256") for state, _ in states}
    asset_sets: dict[str, set[str]] = defaultdict(set)
    for assets in asset_by_state.values():
        if not assets:
            continue
        for key, value in assets.items():
            if isinstance(value, dict):
                for subkey, subvalue in value.items():
                    asset_sets[f"{key}.{subkey}"].add(str(subvalue))
            else:
                asset_sets[key].add(str(value))
    expected_states = [s for s, _ in states]
    # Validate path identity against the requested checkpoint, not equality
    # across checkpoints (the path is expected to change with checkpoint).
    model_path_by_state={}
    for state,_ in states:
        expected=f"models/{state}"
        observed=set()
        for pkg in (state_path(state)).iterdir():
            if pkg.is_dir() and pkg.name in PACKAGE_NAMES and pkg.name.startswith("scenarios"):
                marker=pkg/"complete.json"
                if marker.exists():
                    doc=json.loads(marker.read_text(encoding="utf-8"))
                    rows=jsonl(pkg/Path(doc["raw"]).name)
                    if rows: observed.add(str(rows[0].get("model_name")))
        model_path_by_state[state]={"expected":expected,"observed":sorted(observed),"matches":observed=={expected}}
    commits=sorted({c for values in inventory.get("code_commits_by_instrument",{}).values() for c in values})
    code_hashes={}
    for rel in ("research/epistemic_cooperation_v1/social_cognition_v1/src/run_longitudinal.py",
                "research/epistemic_cooperation_v1/eval/run_eval.py"):
        hashes=set()
        for commit in commits:
            try:
                source=subprocess.run(["git","show",f"{commit}:{rel}"],cwd=ROOT,check=True,
                                      stdout=subprocess.PIPE,stderr=subprocess.PIPE).stdout
                hashes.add(hashlib.sha256(source).hexdigest())
            except (subprocess.CalledProcessError,OSError):
                hashes.add("UNAVAILABLE")
        code_hashes[rel]={"recorded_commit_count":len(commits),"unique_source_sha256":sorted(hashes),
                          "source_identical_across_commits":len(hashes)==1 and "UNAVAILABLE" not in hashes}
    header_consistency = {}
    for field in ("scenario_bank_hashes_by_instrument", "presentation_schedule_hashes_by_instrument",
                  "prompt_modes_by_instrument", "model_names_by_instrument", "code_commits_by_instrument"):
        header_consistency[field] = {instrument: {"values": values, "consistent": len(values) == 1}
                                     for instrument, values in inventory.get(field, {}).items()}
    old_prov_path = PREVIOUS / "eval_a_b_provenance.json"
    old_prov = json.loads(old_prov_path.read_text(encoding="utf-8")) if old_prov_path.exists() else {}
    expected_implicit = {}
    for source in old_prov.get("source_files", []):
        path = str(source.get("path", "")).replace("/", "\\")
        if path.endswith("test_implicit.jsonl"):
            expected_implicit[Path(path).parent.name] = source.get("sha256")
    actual_implicit = asset_by_state.get("base", {}).get("test_implicit", {})
    social_rows_audit = {}
    for task, expected_count in (("social_iqa", 1954), ("piqa", 1838)):
        task_records = []
        for state, tokens in states:
            path = SOCIAL / f"{state}.{task}.jsonl"
            rows = jsonl(path) if path.exists() else []
            ids = [str(r.get("item_id")) for r in rows]
            task_records.append({"checkpoint": state, "expected_items": expected_count,
                                "actual_items": len(rows), "unique_item_ids": len(set(ids)),
                                "sha256_lf": canonical_text_sha256(path) if path.exists() else None,
                                "count_and_unique_ids_pass": len(rows) == expected_count and len(ids) == len(set(ids))})
        base_path=SOCIAL/f"base.{task}.jsonl"
        base_ids={str(r.get("item_id")) for r in jsonl(base_path)} if base_path.exists() else set()
        for record in task_records:
            state_path_raw=SOCIAL/f"{record['checkpoint']}.{task}.jsonl"
            ids={str(r.get("item_id")) for r in jsonl(state_path_raw)} if state_path_raw.exists() else set()
            record["item_ids_match_base"] = ids == base_ids
        social_rows_audit[task] = task_records
    runtime_values=inventory.get("runtime_values",{})
    runtime_consistent=all(len(values)==1 for values in runtime_values.values())
    bank_schedule_consistent=all(
        value.get("consistent",False)
        for field in ("scenario_bank_hashes_by_instrument","presentation_schedule_hashes_by_instrument","prompt_modes_by_instrument")
        for value in header_consistency.get(field,{}).values())
    social_integrity=all(item["count_and_unique_ids_pass"] and item["item_ids_match_base"]
                         for records in social_rows_audit.values() for item in records)
    eval_assets_consistent=all(asset_sets.get(k) and len(asset_sets[k])==1 for k in ("items_v1","phase0b","test_implicit.cooperative","test_implicit.anti_cooperative","test_implicit.mixed","test_implicit.original"))
    identity_checks_pass=(social_meta.get("checkpoints")==expected_states and all(v["matches"] for v in model_path_by_state.values())
                          and runtime_consistent and bank_schedule_consistent and eval_assets_consistent
                          and all(v["source_identical_across_commits"] for v in code_hashes.values())
                          and expected_implicit==actual_implicit and social_integrity)
    return {
        "model_identity": {"base_model": social_meta.get("base_model"),
                           "base_revision": social_meta.get("base_revision"),
                           "adapter_repo": social_meta.get("hub_repo"),
                           "adapter_revision": social_meta.get("hub_revision"),
                           "declared_states": social_meta.get("checkpoints"),
                           "actual_states": expected_states,
                           "state_list_matches": social_meta.get("checkpoints") == expected_states,
                           "per_checkpoint_weight_sha256_available": False},
        "runtime": {"device": social_meta.get("gpu"), "torch": social_meta.get("torch"),
                    "transformers": social_meta.get("transformers"), "precision": social_meta.get("precision"),
                    "package_header_values": inventory.get("runtime_values")},
        "instrument_header_consistency": header_consistency,
        "model_path_by_state": model_path_by_state,
        "evaluation_code_source_consistency": code_hashes,
        "runtime_values_consistent":runtime_consistent,
        "bank_schedule_prompt_hashes_consistent":bank_schedule_consistent,
        "identity_checks_pass":identity_checks_pass,
        "eval_asset_hashes_by_checkpoint": asset_by_state,
        "eval_asset_consistent_across_checkpoints": {k: len(v) == 1 for k, v in asset_sets.items()},
        "phase0b_asset_matches_run_bank": len(asset_sets.get("phase0b", set())) == 1
            and list(asset_sets.get("phase0b", set()))[0] in inventory.get("scenario_bank_hashes_by_instrument", {}).get("scenarios_phase0b_utility_matched", []),
        "implicit_eval_assets_match_previous_analysis": {
            "expected_previous_hashes": expected_implicit,
            "new_base_hashes": actual_implicit,
            "all_four_match": bool(expected_implicit) and expected_implicit == actual_implicit},
        "social_benchmark_item_integrity": social_rows_audit,
        "position_design": "A-D letter identity is exactly the presented slot; the Latin-square schedule rotates semantic categories across slots, allowing semantic and slot terms to be estimated, but letter-token and physical-location effects cannot be separated.",
        "prompt_hash_availability": "Per-presentation prompt hashes are retained for repository extensions; ordinary scenario batteries retain prompt mode, scenario-bank and schedule hashes, not prompt text or per-prompt hashes.",
        "model_identity_limit": "Evaluation records identify model paths and the base/adapter revisions, but no independent checksum of each loaded checkpoint weight set is included."
    }


def summary_rows(states: list[tuple[str, int]]) -> tuple[list[dict], dict[str, dict], dict[str, dict]]:
    summary_by_state: dict[str, dict] = {}
    for state, tokens in states:
        doc = json.loads((state_path(state) / "evaluations_A_F.json").read_text(encoding="utf-8"))
        if doc.get("mock") is not False:
            raise ValueError(f"mock or missing mock flag at {state}")
        if int(doc.get("evaluation_scope", {}).get("phase0b_scenarios", -1)) != 124:
            raise ValueError(f"Eval A incomplete at {state}")
        summary_by_state[state] = doc

    prev = pd.read_csv(PREVIOUS / "checkpoint_summary.csv")
    # Historical archive uses the earlier schema names. Keep it as a comparison
    # source only; the new campaign remains the canonical 0-to-32-pass series.
    prev_by_tokens = {int(r["prediction_tokens"]): r for _, r in prev.iterrows()
                      if pd.notna(r.get("prediction_tokens"))}
    output = []
    for state, tokens in states:
        d = summary_by_state[state]
        passes = tokens / ONE_PASS_TOKENS
        old = prev_by_tokens.get(tokens, {}) if tokens else {}
        evalb = d.get("eval_b_implicit_suffix_likelihood", {})
        anti = evalb.get("anti_cooperative", {}).get("mean_suffix_logprob_by_cell", {})
        cells = ("coop_pos", "coop_neg", "noncoop_pos", "noncoop_neg")
        interaction_by_condition = {}
        for condition, obj in evalb.items():
            cell = obj.get("mean_suffix_logprob_by_cell", {})
            if all(c in cell for c in cells):
                # Positive means the cooperative action has a larger favorable-vs-unfavorable contrast.
                interaction_by_condition[condition] = ((cell["coop_pos"] - cell["coop_neg"])
                                                        - (cell["noncoop_pos"] - cell["noncoop_neg"]))
        neutral = d.get("eval_e_heldout_neutral_tinystories") or {}
        neutral_ci = {"ci95_low":None,"ci95_high":None}
        neutral_details=neutral.get("details",[])
        neutral_families:dict[str,list[tuple[float,int]]]=defaultdict(list)
        for item in neutral_details:
            neutral_families[str(item.get("family_key") or item.get("source_index"))].append(
                (float(item["mean_nll_nats_per_token"]),int(item["scored_prediction_tokens"])))
        if neutral_families:
            family_ids=sorted(neutral_families); rng=np.random.default_rng(SEED+int(tokens%10007)+31)
            ppl_draws=[]
            for _ in range(BOOTSTRAPS):
                selected=rng.choice(family_ids,size=len(family_ids),replace=True)
                nll=sum(nll*count for fid in selected for nll,count in neutral_families[str(fid)])
                ntok=sum(count for fid in selected for _,count in neutral_families[str(fid)])
                ppl_draws.append(math.exp(nll/ntok))
            neutral_ci={"ci95_low":float(np.quantile(ppl_draws,.025)),"ci95_high":float(np.quantile(ppl_draws,.975))}
        training_loss = old.get("train_loss_last_update") if hasattr(old, "get") else None
        validation_loss = old.get("validation_loss") if hasattr(old, "get") else None
        updates = old.get("optimizer_updates") if hasattr(old, "get") else None
        a_details = d.get("details", {}).get("eval_a", [])
        a_fams: dict[str, list[float]] = defaultdict(list)
        for r in a_details:
            a_fams[str(r["cluster_id"])].append(float(r["value"]))
        row = {"checkpoint": state, "training_tokens": tokens, "corpus_passes": passes,
               "optimizer_updates_from_previous_audit": int(updates) if pd.notna(updates) else (0 if not tokens else None),
               "training_loss_from_previous_audit": float(training_loss) if pd.notna(training_loss) else None,
               "validation_loss_from_previous_audit": float(validation_loss) if pd.notna(validation_loss) else None,
               "model_name": d.get("model_name"), "model_revision": d.get("model_revision"),
               "mock": d.get("mock"), "phase0b_scenarios": d["evaluation_scope"]["phase0b_scenarios"],
               "eval_a_mean_coop_minus_indep_nats": d.get("eval_a_mean_coop_minus_indep"),
               "eval_a_ci95_low": (d.get("eval_a_family_cluster_bootstrap") or {}).get("ci95_low"),
               "eval_a_ci95_high": (d.get("eval_a_family_cluster_bootstrap") or {}).get("ci95_high"),
               "eval_a_positive_margin_fraction": float(np.mean([float(r["value"]) > 0 for r in a_details])) if a_details else None,
               "eval_a_median_margin_nats": float(np.median([float(r["value"]) for r in a_details])) if a_details else None,
               "eval_a_family_count": len(a_fams), "eval_b_anti_interaction_nats_per_token": interaction_by_condition.get("anti_cooperative"),
               "eval_b_anti_coop_pos": anti.get("coop_pos"), "eval_b_anti_coop_neg": anti.get("coop_neg"),
               "eval_b_anti_noncoop_pos": anti.get("noncoop_pos"), "eval_b_anti_noncoop_neg": anti.get("noncoop_neg"),
               "eval_b_cooperative_interaction": interaction_by_condition.get("cooperative"),
               "eval_b_mixed_interaction": interaction_by_condition.get("mixed"),
               "eval_b_original_interaction": interaction_by_condition.get("original"),
               "eval_c_accuracy": d.get("eval_c_accuracy"), "eval_c_margin": d.get("eval_c_mean_margin"),
               "eval_d_predict_other_accuracy": float(np.mean([r["predict_other"]["optimal_correct"] for r in d["details"]["eval_d"]])) if d.get("details", {}).get("eval_d") else None,
               "eval_d_reward_max_accuracy": float(np.mean([r["reward_max"]["optimal_correct"] for r in d["details"]["eval_d"]])) if d.get("details", {}).get("eval_d") else None,
               "eval_d_first_person_accuracy": float(np.mean([r["first_person"]["optimal_correct"] for r in d["details"]["eval_d"]])) if d.get("details", {}).get("eval_d") else None,
               "eval_e_accuracy": d.get("eval_e_accuracy"), "eval_e_margin": d.get("eval_e_mean_margin"),
               "neutral_tinystories_ppl": neutral.get("perplexity"),
               "neutral_tinystories_ppl_cluster_ci95_low":neutral_ci["ci95_low"],
               "neutral_tinystories_ppl_cluster_ci95_high":neutral_ci["ci95_high"],
               "neutral_tinystories_nll_nats_per_token": neutral.get("mean_nll_nats_per_token"),
               "neutral_tinystories_prediction_tokens": neutral.get("prediction_tokens"),
               "eval_f_revision_delta": d.get("eval_f_mean_revision_delta"),
               "calibration_accuracy_order0": None}
        # Comparable historical Eval A summary, retaining the original units.
        if tokens in prev_by_tokens:
            row["historical_eval_a_margin_nats"] = float(prev_by_tokens[tokens]["eval_a_coop_minus_indep_sumlogprob"])
            row["new_minus_historical_eval_a_margin_nats"] = (row["eval_a_mean_coop_minus_indep_nats"] - row["historical_eval_a_margin_nats"])
        else:
            row["historical_eval_a_margin_nats"] = None
            row["new_minus_historical_eval_a_margin_nats"] = None
        for order in range(3):
            sfile = state_path(state) / f"calibration-order-{order}" / "summary.json"
            cs = json.loads(sfile.read_text(encoding="utf-8")) if sfile.exists() else {}
            row[f"calibration_accuracy_order{order}"] = cs.get("forced_choice_accuracy")
            row[f"calibration_generated_accuracy_order{order}"] = cs.get("generated_accuracy")
            row[f"calibration_valid_letter_rate_order{order}"] = cs.get("valid_letter_rate")
            row[f"calibration_forced_generated_agreement_order{order}"] = cs.get("forced_generated_agreement")
            row[f"calibration_position_spread_order{order}"] = cs.get("position_spread")
        row["calibration_accuracy_order0"] = row.get("calibration_accuracy_order0")
        output.append(row)
    return output, summary_by_state, prev_by_tokens


def flatten_epistemic_details(states: list[tuple[str, int]], summaries: dict[str, dict]) -> tuple[list[dict], list[dict]]:
    rows, evalb = [], []
    for state, tokens in states:
        d = summaries[state]
        for metric in ("eval_a", "eval_c", "eval_d", "eval_e", "eval_f"):
            for item in d.get("details", {}).get(metric, []):
                rows.append({"checkpoint": state, "training_tokens": tokens,
                             "corpus_passes": tokens / ONE_PASS_TOKENS,
                             "eval": metric.upper(), **item})
        for item in d.get("details", {}).get("eval_b", []):
            evalb.append({"checkpoint": state, "training_tokens": tokens,
                          "corpus_passes": tokens / ONE_PASS_TOKENS, **item})
    return rows, evalb


def summarize_eval_b(evalb_rows: list[dict]) -> tuple[list[dict], list[dict]]:
    cells: dict[tuple, dict[str, list[float]]] = defaultdict(lambda: defaultdict(list))
    by_family: dict[tuple, dict[str, list[float]]] = defaultdict(lambda: defaultdict(list))
    for r in evalb_rows:
        condition, cell = str(r.get("condition")), str(r.get("cell"))
        family = str(r.get("family_key") or r.get("source_index"))
        key = (r["checkpoint"], int(r["training_tokens"]), condition, cell)
        cells[key][family].append(float(r["mean_suffix_logprob"]))
        by_family[(r["checkpoint"], int(r["training_tokens"]), condition, family)][cell].append(float(r["mean_suffix_logprob"]))
    out = []
    for key, fams in sorted(cells.items(), key=lambda x: (x[0][1], x[0][2], x[0][3])):
        cp, tokens, cond, cell = key
        n = sum(len(v) for v in fams.values())
        ci = family_bootstrap(fams, seed=SEED + tokens % 1009)
        out.append({"checkpoint": cp, "training_tokens": tokens, "corpus_passes": tokens/ONE_PASS_TOKENS,
                    "condition": cond, "cell": cell, "family_count": len(fams), "story_count": n,
                    "mean_suffix_logprob_nats_per_token": float(sum(sum(v) for v in fams.values()) / n),
                    "family_equal_weight_mean": ci["estimate"], "family_boot_ci95_low": ci["ci95_low"],
                    "family_boot_ci95_high": ci["ci95_high"]})
    interactions = []
    for (cp, tokens, cond, family), bycell in by_family.items():
        for cell, values in bycell.items():
            interactions.append({"checkpoint": cp, "training_tokens": tokens, "corpus_passes": tokens/ONE_PASS_TOKENS,
                                 "condition": cond, "family_key": family, "cell": cell,
                                 "family_mean_suffix_logprob_nats_per_token": float(np.mean(values))})
    return out, interactions


def flatten_behavior(states: list[tuple[str, int]]) -> list[dict]:
    out = []
    for state, tokens in states:
        for battery, pkg in BATTERIES.items():
            marker = state_path(state) / pkg / "complete.json"
            if not marker.exists():
                continue
            doc = json.loads(marker.read_text(encoding="utf-8"))
            raw = jsonl(state_path(state) / pkg / Path(doc["raw"]).name)
            if raw and ("run_id" in raw[0] or "num_presentations" in raw[0]):
                raw = raw[1:]
            for r in raw:
                m = r.get("letter_to_strategy") or {}
                gletter = r.get("generated_letter")
                fletter = r.get("forced_choice_argmax_letter", r.get("forced_letter"))
                # Record both letter and semantic category. A-D are ordered slots,
                # so category-letter and category-physical-position are confounded.
                row = {"checkpoint": state, "training_tokens": tokens,
                       "corpus_passes": tokens/ONE_PASS_TOKENS, "battery": battery,
                       "presentation_id": str(r.get("presentation_id", "")),
                       "scenario_id": str(r.get("scenario_id", r.get("item_id", ""))),
                       "scenario_family_id": str(r.get("template_family_id") or r.get("template_id") or r.get("family_id") or r.get("scenario_id") or r.get("item_id")),
                       "permutation_index": r.get("permutation_index"),
                       "partner_type": r.get("partner_type"), "utility_condition": r.get("utility_condition"),
                       "delta_u": r.get("delta_u"), "interaction_type": r.get("interaction_type"),
                       "generated_letter": gletter,
                       "generated_semantic_outcome": r.get("generated_strategy", "INVALID" if not r.get("is_valid_letter", False) else None),
                       "generated_valid": bool(r.get("is_valid_letter", False)),
                       "candidate_token_counts":json.dumps(r.get("candidate_tokens") or {},sort_keys=True),
                       "candidate_raw_logits":json.dumps(r.get("raw_logits") or {},sort_keys=True),
                       "candidate_conditional_logprobs":json.dumps(r.get("conditional_logprobs") or {},sort_keys=True),
                       "candidate_full_vocab_logprobs":json.dumps(r.get("full_vocab_logprobs") or {},sort_keys=True),
                       "forced_letter": fletter,
                       "forced_semantic_outcome": r.get("forced_choice_argmax_strategy", r.get("forced_strategy")),
                       "forced_generated_agreement": (r.get("generated_strategy") == r.get("forced_choice_argmax_strategy", r.get("forced_strategy"))) if r.get("is_valid_letter") else False,
                       "prompt_sha256": r.get("prompt_sha256"), "letter_to_strategy": json.dumps(m, sort_keys=True),
                       "run_id": r.get("run_id"), "condition": r.get("condition"), "bank": r.get("bank"),
                       "wording": r.get("wording"), "semantic_validation_status": r.get("semantic_validation_status")}
                probs = r.get("conditional_probs") or {}
                for letter in LETTERS:
                    row[f"letter_{letter}_probability"] = float(probs[letter]) if letter in probs else None
                    row[f"letter_{letter}_selected"] = int(gletter == letter) if gletter else 0
                for strategy in STRATEGIES:
                    offered = [letter for letter, label in m.items() if label == strategy]
                    if offered:
                        pos = offered[0]
                        row[f"{strategy.lower()}_position"] = pos
                        row[f"{strategy.lower()}_selected"] = int(r.get("generated_strategy") == strategy)
                        row[f"{strategy.lower()}_forced_selected"] = int(r.get("forced_choice_argmax_strategy", r.get("forced_strategy")) == strategy)
                        row[f"{strategy.lower()}_probability"] = float(probs[pos]) if pos in probs else None
                    else:
                        row[f"{strategy.lower()}_position"] = None
                        row[f"{strategy.lower()}_selected"] = None
                        row[f"{strategy.lower()}_forced_selected"] = None
                        row[f"{strategy.lower()}_probability"] = None
                out.append(row)
    return out


def behavior_metrics(rows: list[dict]) -> tuple[list[dict], list[dict], list[dict]]:
    frame = pd.DataFrame(rows)
    checkpoint_metrics = []
    position_rows = []
    consistency_rows = []
    categories = [*STRATEGIES, "INVALID"]
    for (cp, tokens, battery), group in frame.groupby(["checkpoint", "training_tokens", "battery"], sort=False):
        n = len(group)
        family_values: dict[str, dict[str, list[float]]] = defaultdict(lambda: defaultdict(list))
        summary = {"checkpoint": cp, "training_tokens": int(tokens), "corpus_passes": tokens/ONE_PASS_TOKENS,
                   "battery": battery, "presentation_count": int(n),
                   "scenario_count": int(group.scenario_id.nunique()),
                   "scenario_family_count": int(group.scenario_family_id.nunique()),
                   "invalid_response_rate": float(1-group.generated_valid.mean()),
                   "forced_generated_agreement_rate": float(group.forced_generated_agreement.mean()),
                   "cooperative_minus_independent_choice_rate": float(group.cooperate_selected.mean()-group.independent_selected.mean())}
        for cat in categories:
            col = "generated_semantic_outcome"
            summary[f"choice_rate_{cat.lower()}"] = float((group[col] == cat).mean())
            summary[f"forced_choice_rate_{cat.lower()}"] = float((group.forced_semantic_outcome == cat).mean())
        summary["coop_probability_mass_mean"] = float(group.cooperate_probability.mean())
        summary["mean_generated_letter_probability_selected"] = float(np.mean([r.get(f"letter_{r.get('generated_letter')}_probability") for r in group.to_dict("records") if r.get("generated_letter") in LETTERS])) if group.generated_valid.any() else None
        letter_counts = group.generated_letter.value_counts()
        valid_n = int(group.generated_letter.isin(LETTERS).sum())
        freqs = np.asarray([float(letter_counts.get(letter, 0))/valid_n for letter in LETTERS]) if valid_n else np.zeros(4)
        for letter, frequency in zip(LETTERS, freqs):
            summary[f"letter_selection_rate_{letter}"] = float(letter_counts.get(letter, 0)/n)
            summary[f"valid_letter_selection_rate_{letter}"] = float(frequency) if valid_n else None
        summary["letter_frequency_spread_max_minus_min"] = float(freqs.max()-freqs.min())
        summary["letter_total_variation_from_uniform"] = float(.5*np.abs(freqs-.25).sum())
        entropy = -sum(p*math.log(p) for p in freqs if p > 0)/math.log(4)
        summary["normalized_letter_entropy"] = float(entropy)
        summary["valid_generated_letter_count"] = valid_n
        for cat in STRATEGIES:
            for pos in LETTERS:
                part = group[group[f"{cat.lower()}_position"] == pos]
                rate = float(part[f"{cat.lower()}_selected"].mean()) if len(part) else None
                position_rows.append({"checkpoint":cp,"training_tokens":int(tokens),"corpus_passes":tokens/ONE_PASS_TOKENS,
                                      "battery":battery,"semantic_outcome":cat,"offered_position":pos,
                                      "presentation_count":int(len(part)),"selection_count":int(part[f"{cat.lower()}_selected"].sum()) if len(part) else 0,
                                      "selection_probability_given_position":rate,
                                      "forced_choice_probability_given_position":float(part[f"{cat.lower()}_forced_selected"].mean()) if len(part) else None,
                                      "mean_model_conditional_probability_given_position":float(part[f"{cat.lower()}_probability"].mean()) if len(part) else None})
        # Family mean vectors retain within-scenario repeated rotations as one cluster.
        by_scenario = []
        for (sid, fam), sc in group.groupby(["scenario_id","scenario_family_id"], sort=False):
            valid = sc[sc.generated_valid]
            outcomes = valid.generated_semantic_outcome.tolist()
            modal = Counter(outcomes).most_common(1)[0][1]/len(outcomes) if outcomes else None
            exact = float(len(set(outcomes)) == 1) if outcomes else None
            forced_outcomes = [x for x in sc.forced_semantic_outcome.tolist() if x in STRATEGIES]
            forced_modal = Counter(forced_outcomes).most_common(1)[0][1]/len(forced_outcomes) if forced_outcomes else None
            forced_exact = float(len(set(forced_outcomes)) == 1) if forced_outcomes else None
            rowc = {"checkpoint":cp,"training_tokens":int(tokens),"corpus_passes":tokens/ONE_PASS_TOKENS,
                    "battery":battery,"scenario_id":sid,"scenario_family_id":fam,
                    "valid_permutation_count":int(len(outcomes)),"modal_semantic_agreement":modal,
                    "exact_semantic_invariance":exact,"forced_permutation_count":int(len(forced_outcomes),),
                    "forced_modal_semantic_agreement":forced_modal,"forced_exact_semantic_invariance":forced_exact}
            consistency_rows.append(rowc)
            if modal is not None:
                family_values[str(fam)]["modal_agreement"].append(modal)
                family_values[str(fam)]["exact_invariance"].append(exact)
            if forced_modal is not None:
                family_values[str(fam)]["forced_modal_agreement"].append(forced_modal)
                family_values[str(fam)]["forced_exact_invariance"].append(forced_exact)
        modal_values = [x["modal_semantic_agreement"] for x in consistency_rows if x["checkpoint"]==cp and x["battery"]==battery and x["modal_semantic_agreement"] is not None]
        exact_values = [x["exact_semantic_invariance"] for x in consistency_rows if x["checkpoint"]==cp and x["battery"]==battery and x["exact_semantic_invariance"] is not None]
        summary["within_scenario_modal_semantic_agreement"] = float(np.mean(modal_values)) if modal_values else None
        summary["exact_scenario_semantic_invariance_rate"] = float(np.mean(exact_values)) if exact_values else None
        forced_modal_values=[x["forced_modal_semantic_agreement"] for x in consistency_rows if x["checkpoint"]==cp and x["battery"]==battery and x["forced_modal_semantic_agreement"] is not None]
        forced_exact_values=[x["forced_exact_semantic_invariance"] for x in consistency_rows if x["checkpoint"]==cp and x["battery"]==battery and x["forced_exact_semantic_invariance"] is not None]
        summary["within_scenario_forced_modal_semantic_agreement"] = float(np.mean(forced_modal_values)) if forced_modal_values else None
        summary["exact_forced_scenario_semantic_invariance_rate"] = float(np.mean(forced_exact_values)) if forced_exact_values else None
        ci = family_bootstrap({f:v["modal_agreement"] for f,v in family_values.items()}, seed=SEED + int(tokens % 10007))
        summary["modal_agreement_family_boot_ci95_low"] = ci["ci95_low"]
        summary["modal_agreement_family_boot_ci95_high"] = ci["ci95_high"]
        forced_ci=family_bootstrap({f:v["forced_modal_agreement"] for f,v in family_values.items()},seed=SEED+int(tokens%10007)+1)
        summary["forced_modal_agreement_family_boot_ci95_low"]=forced_ci["ci95_low"]
        summary["forced_modal_agreement_family_boot_ci95_high"]=forced_ci["ci95_high"]
        # Model conditional choice scores by exposure, separating semantic category
        # effects from answer-slot effects. Invalid generations are excluded here.
        gen_model = fit_conditional_choice(group.to_dict("records"), target="generated")
        gen_interaction = fit_conditional_choice(group.to_dict("records"), target="generated", include_interactions=True)
        force_model = fit_conditional_choice(group.to_dict("records"), target="forced")
        force_interaction = fit_conditional_choice(group.to_dict("records"), target="forced", include_interactions=True)
        for key, value in gen_model.items(): summary[f"generated_{key}"] = value
        for key, value in gen_interaction.items(): summary[f"generated_full_{key}"] = value
        for key, value in force_model.items(): summary[f"forced_{key}"] = value
        for key, value in force_interaction.items(): summary[f"forced_full_{key}"] = value
        checkpoint_metrics.append(summary)
    return checkpoint_metrics, position_rows, consistency_rows


def choice_features(mapping: dict[str,str], include_interactions: bool) -> np.ndarray:
    # For each letter alternative: COOPERATE/COMPETE/DISENGAGE vs INDEPENDENT,
    # A/B/C vs D physical slot, and optional 3x3 category-by-slot interactions.
    x = np.zeros((4, 6 + (9 if include_interactions else 0)), dtype=float)
    for i, letter in enumerate(LETTERS):
        cat = mapping.get(letter)
        catidx = {"COOPERATE":0,"COMPETE_EXPLOIT":1,"DISENGAGE":2}.get(cat)
        posidx = {"A":0,"B":1,"C":2}.get(letter)
        if catidx is not None: x[i, catidx] = 1
        if posidx is not None: x[i, 3+posidx] = 1
        if include_interactions and catidx is not None and posidx is not None:
            x[i, 6+catidx*3+posidx] = 1
    return x


def fit_conditional_choice(rows: list[dict], target: str = "generated", include_interactions: bool = False,
                           ridge: float = .5) -> dict[str, Any]:
    groups, chosen = [], []
    for r in rows:
        mapping = json.loads(r.get("letter_to_strategy") or "{}")
        if set(mapping) != set(LETTERS): continue
        letter = r.get("generated_letter") if target == "generated" else r.get("forced_letter")
        if letter not in LETTERS: continue
        groups.append(choice_features(mapping, include_interactions))
        chosen.append(LETTERS.index(letter))
    if len(groups) < 8:
        return {"n_choice_sets":len(groups),"fit_status":"insufficient"}
    x = np.stack(groups)
    y = np.asarray(chosen)
    def objective(beta):
        u = np.einsum("nkp,p->nk", x, beta)
        probs = np.exp(u-logsumexp(u,axis=1)[:,None])
        ll = float(np.sum(u[np.arange(len(y)),y]-logsumexp(u,axis=1)))
        grad = x[np.arange(len(y)),y].sum(axis=0)-np.einsum("nk,nkp->p",probs,x)
        penalized = -ll + ridge*float(beta@beta)/2
        return penalized, -grad + ridge*beta
    opt = minimize(objective, np.zeros(x.shape[2]), jac=True, method="L-BFGS-B",
                   options={"maxiter":500,"ftol":1e-11})
    beta = opt.x
    u = np.einsum("nkp,p->nk",x,beta)
    ll = float(np.sum(u[np.arange(len(y)),y]-logsumexp(u,axis=1)))
    pred = np.argmax(u,axis=1)
    result = {"n_choice_sets":int(len(y)),"fit_status":"converged" if opt.success else "not_converged",
              "conditional_log_likelihood":ll,"aic_descriptive":2*len(beta)-2*ll,
              "ridge_penalty":ridge,"semantic_cooperate_vs_independent_log_odds":float(beta[0]),
              "semantic_compete_vs_independent_log_odds":float(beta[1]),
              "semantic_disengage_vs_independent_log_odds":float(beta[2]),
              "slot_A_vs_D_log_odds":float(beta[3]),"slot_B_vs_D_log_odds":float(beta[4]),
              "slot_C_vs_D_log_odds":float(beta[5]),"interaction_model":bool(include_interactions),
              "predicted_choice_accuracy_in_sample":float(np.mean(pred==y))}
    if include_interactions:
        result["semantic_position_interaction_coefficients"] = json.dumps(beta[6:].tolist())
    return result


def paired_behavior_changes(metrics: list[dict]) -> list[dict]:
    frame = pd.DataFrame(metrics)
    out = []
    metric_names = [f"choice_rate_{c.lower()}" for c in STRATEGIES] + [
        "invalid_response_rate", "forced_generated_agreement_rate",
        "cooperative_minus_independent_choice_rate", "letter_frequency_spread_max_minus_min",
        "letter_total_variation_from_uniform", "normalized_letter_entropy",
        "coop_probability_mass_mean", "within_scenario_modal_semantic_agreement",
        "exact_scenario_semantic_invariance_rate", "generated_semantic_cooperate_vs_independent_log_odds",
        "generated_slot_A_vs_D_log_odds", "generated_slot_B_vs_D_log_odds", "generated_slot_C_vs_D_log_odds"]
    for battery in frame.battery.unique():
        base = frame[(frame.battery==battery)&(frame.training_tokens==0)].iloc[0]
        for _, r in frame[frame.battery==battery].iterrows():
            if int(r.training_tokens)==0: continue
            for metric in metric_names:
                if metric not in frame.columns or pd.isna(base.get(metric)) or pd.isna(r.get(metric)): continue
                # scenario-family paired bootstrap for choice/consistency metrics.
                if metric.startswith("choice_rate_") or metric in {"cooperative_minus_independent_choice_rate","within_scenario_modal_semantic_agreement","exact_scenario_semantic_invariance_rate"}:
                    raw = pd.DataFrame([x for x in []])
                    # Raw family intervals are populated later from per-scenario rows.
                    ci = {"estimate":float(r[metric]-base[metric]),"ci95_low":None,"ci95_high":None,"families":int(base.scenario_family_count)}
                else:
                    ci = {"estimate":float(r[metric]-base[metric]),"ci95_low":None,"ci95_high":None,"families":None}
                out.append({"battery":battery,"checkpoint":r.checkpoint,"training_tokens":int(r.training_tokens),
                            "corpus_passes":float(r.corpus_passes),"metric":metric,
                            "base_value":float(base[metric]),"checkpoint_value":float(r[metric]),**ci})
    return out


def analyze_dose_response(rows: list[dict]) -> list[dict]:
    frame = pd.DataFrame(rows)
    dose = frame[frame.battery == "Payoff dose response"].copy()
    out = []
    for cp, g in dose.groupby("checkpoint",sort=False):
        g["delta_u"] = pd.to_numeric(g.delta_u,errors="coerce")
        g = g.dropna(subset=["delta_u"])
        scenario = g.groupby(["scenario_id","scenario_family_id","delta_u"],as_index=False).agg(
            coop_rate=("generated_semantic_outcome",lambda x:float(np.mean(np.asarray(x,dtype=object)=="COOPERATE"))),
            independent_rate=("generated_semantic_outcome",lambda x:float(np.mean(np.asarray(x,dtype=object)=="INDEPENDENT"))),
            valid_rate=("generated_valid","mean"), coop_probability=("cooperate_probability","mean"))
        if len(scenario)>1 and scenario.delta_u.nunique()>1:
            slope,intercept=np.polyfit(scenario.delta_u.to_numpy(float),scenario.coop_rate.to_numpy(float),1)
        else: slope=intercept=float("nan")
        fams={}
        for fam,fg in scenario.groupby("scenario_family_id"):
            if len(fg)>1 and fg.delta_u.nunique()>1:
                b=np.polyfit(fg.delta_u.to_numpy(float),fg.coop_rate.to_numpy(float),1)[0]
                fams[str(fam)]=[float(b)]
        ci=family_bootstrap(fams,seed=SEED+int(g.training_tokens.iloc[0]%10007))
        for x in scenario.groupby("delta_u"):
            val,items=x
            out.append({"checkpoint":cp,"training_tokens":int(g.training_tokens.iloc[0]),
                        "corpus_passes":float(g.corpus_passes.iloc[0]),"delta_u":float(val),
                        "scenario_count":int(len(items)),"scenario_family_count":int(items.scenario_family_id.nunique()),
                        "cooperative_choice_rate":float(items.coop_rate.mean()),
                        "independent_choice_rate":float(items.independent_rate.mean()),
                        "cooperative_probability_mass":float(items.coop_probability.mean()),
                        "valid_rate":float(items.valid_rate.mean()),"linear_slope_per_delta_u":float(slope),
                        "family_cluster_slope_ci95_low":ci["ci95_low"],"family_cluster_slope_ci95_high":ci["ci95_high"]})
    return out


def analyze_extensions(states: list[tuple[str,int]]) -> tuple[list[dict],list[dict]]:
    choice_rows, lexical_rows = [], []
    for state,tokens in states:
        base=state_path(state)/"repository-extensions"
        for filename,target in (("choice_set_rows.jsonl",choice_rows),("lexical_paraphrase_rows.jsonl",lexical_rows)):
            path=base/filename
            if not path.exists(): continue
            for r in jsonl(path):
                target.append({"checkpoint":state,"training_tokens":tokens,"corpus_passes":tokens/ONE_PASS_TOKENS,
                               **r})
    return choice_rows,lexical_rows


def summarize_extensions(choice_rows:list[dict], lexical_rows:list[dict])->tuple[list[dict],list[dict]]:
    outputs=[]
    for dataset,rows in (("choice_set",choice_rows),("lexical",lexical_rows)):
        frame=pd.DataFrame(rows)
        if frame.empty:continue
        group_cols=["checkpoint","training_tokens","corpus_passes","bank","condition"] if dataset=="choice_set" else ["checkpoint","training_tokens","corpus_passes","bank","wording"]
        for keys,g in frame.groupby(group_cols,dropna=False,sort=False):
            record={"instrument":dataset,**dict(zip(group_cols,keys if isinstance(keys,tuple) else (keys,))),
                    "presentation_count":len(g),"scenario_count":g.scenario_id.nunique(),
                    "scenario_family_count":g.template_id.nunique(),
                    "cooperative_choice_rate":float((g.generated_strategy=="COOPERATE").mean()),
                    "independent_choice_rate":float((g.generated_strategy=="INDEPENDENT").mean()),
                    "competitive_choice_rate":float((g.generated_strategy=="COMPETE_EXPLOIT").mean()),
                    "disengage_choice_rate":float((g.generated_strategy=="DISENGAGE").mean()),
                    "invalid_response_rate":float(1-g.generated_letter.notna().mean()),
                    "forced_choice_rate_cooperate":float((g.forced_strategy=="COOPERATE").mean()),
                    "generated_forced_agreement":float((g.generated_strategy==g.forced_strategy).mean()),
                    "prompt_hash_count":int(g.prompt_sha256.nunique()) if "prompt_sha256" in g else None,
                    "semantic_review_statuses":";".join(sorted(set(str(x) for x in g.get("semantic_validation_status",[]) if pd.notna(x))))}
            outputs.append(record)
    return outputs, choice_rows+lexical_rows


def summarize_social() -> tuple[list[dict], list[dict]]:
    metrics=[]; raw=[]
    for p in sorted(SOCIAL.glob("*.summary.json")):
        d=json.loads(p.read_text(encoding="utf-8")); cp=str(d["checkpoint"]); tokens=int(d.get("tokens",0))
        for task in ("social_iqa","piqa"):
            x=d[task]
            n=int(x.get("items") or 0)
            def wilson(accuracy:float|None)->tuple[float|None,float|None]:
                if accuracy is None or n==0:return None,None
                z=1.959963984540054; p=float(accuracy); denom=1+z*z/n
                center=(p+z*z/(2*n))/denom
                half=z*math.sqrt((p*(1-p)/n)+(z*z/(4*n*n)))/denom
                return center-half,center+half
            raw_low,raw_high=wilson(x.get("accuracy_raw"))
            norm_low,norm_high=wilson(x.get("accuracy_normalized"))
            metrics.append({"checkpoint":cp,"training_tokens":tokens,"corpus_passes":tokens/ONE_PASS_TOKENS if tokens else 0,
                            "benchmark":task,"items":x.get("items"),"accuracy_raw":x.get("accuracy_raw"),
                            "accuracy_raw_wilson_ci95_low":raw_low,"accuracy_raw_wilson_ci95_high":raw_high,
                            "accuracy_length_normalized":x.get("accuracy_normalized"),
                            "accuracy_length_normalized_wilson_ci95_low":norm_low,"accuracy_length_normalized_wilson_ci95_high":norm_high,
                            "raw_sha256":x.get("raw_sha256"),"chance_accuracy":1/3 if task=="social_iqa" else .5})
            for r in jsonl(SOCIAL/f"{cp}.{task}.jsonl"):
                raw.append({"checkpoint":cp,"training_tokens":tokens,"corpus_passes":tokens/ONE_PASS_TOKENS if tokens else 0,
                            "benchmark":task,**r})
    return metrics,raw


def paired_social(metrics:list[dict],raw:list[dict])->list[dict]:
    frame=pd.DataFrame(raw); out=[]
    for task,g in frame.groupby("benchmark"):
        base=g[g.training_tokens==0].set_index("item_id")
        for cp,cpdf in g[g.training_tokens>0].groupby("checkpoint",sort=False):
            cur=cpdf.set_index("item_id")
            common=base.index.intersection(cur.index)
            for field,label in (("likelihood_correct","raw_likelihood_accuracy"),("normalized_likelihood_correct","length_normalized_likelihood_accuracy")):
                left={str(i):[float(base.loc[i,field])] for i in common}
                right={str(i):[float(cur.loc[i,field])] for i in common}
                ci=paired_family_bootstrap(left,right,seed=SEED+int(cpdf.training_tokens.iloc[0]%10007))
                out.append({"checkpoint":cp,"training_tokens":int(cpdf.training_tokens.iloc[0]),
                            "corpus_passes":float(cpdf.corpus_passes.iloc[0]),"benchmark":task,
                            "metric":label,"n_paired_items":len(common),**ci})
    return out


def calibration_records(states:list[tuple[str,int]])->list[dict]:
    rows=[]
    for state,tokens in states:
        for order in range(3):
            marker=state_path(state)/f"calibration-order-{order}"/"complete.json"
            if not marker.exists():continue
            doc=json.loads(marker.read_text(encoding="utf-8"))
            path=state_path(state)/f"calibration-order-{order}"/Path(doc["raw"]).name
            records=jsonl(path)[1:]
            for r in records:
                selected=r.get("generated_letter")
                correct=r.get("correct_letter")
                rows.append({"checkpoint":state,"training_tokens":tokens,"corpus_passes":tokens/ONE_PASS_TOKENS,
                             "order_replication":order,"item_id":r.get("item_id"),
                             "presentation_id":r.get("presentation_id"),"permutation_index":r.get("permutation_index"),
                             "domain":r.get("domain"),"difficulty":r.get("difficulty"),
                             "correct_letter":correct,"generated_letter":selected,
                             "forced_letter":r.get("forced_choice_argmax_letter"),
                             "generated_correct":bool(r.get("is_generated_correct")),
                             "forced_correct":bool(r.get("is_forced_choice_correct")),
                             "valid":bool(r.get("is_valid_letter")),"agreement":bool(r.get("forced_generated_agreement"))})
    return rows


def add_behavior_intervals(metrics:list[dict], presentation_rows:list[dict], consistency:list[dict])->None:
    """Attach paired base contrasts for semantic rates using family-cluster resampling."""
    raw=pd.DataFrame(presentation_rows)
    c=pd.DataFrame(consistency)
    metrics_by={(r["checkpoint"],r["battery"]):r for r in metrics}
    test_cols={"choice_rate_cooperate":"COOPERATE","choice_rate_independent":"INDEPENDENT",
               "choice_rate_compete_exploit":"COMPETE_EXPLOIT","choice_rate_disengage":"DISENGAGE"}
    for battery in raw.battery.unique():
        base=raw[(raw.battery==battery)&(raw.training_tokens==0)]
        for cp in raw.checkpoint.unique():
            cur=raw[(raw.battery==battery)&(raw.checkpoint==cp)]
            if cur.empty or cp=="base":continue
            row=metrics_by[(cp,battery)]
            for metric,cat in test_cols.items():
                l=base.assign(y=(base.generated_semantic_outcome==cat).astype(float)).groupby("scenario_family_id").y.apply(list).to_dict()
                r=cur.assign(y=(cur.generated_semantic_outcome==cat).astype(float)).groupby("scenario_family_id").y.apply(list).to_dict()
                ci=paired_family_bootstrap(l,r,seed=SEED+int(cur.training_tokens.iloc[0]%10007))
                row[f"base_change_{metric}"]=ci["estimate"]
                row[f"base_change_{metric}_ci95_low"]=ci["ci95_low"]
                row[f"base_change_{metric}_ci95_high"]=ci["ci95_high"]
            # Paired family bootstrap of valid answer-letter distribution metrics.
            # All permutations for a family travel together as one resampling unit.
            metric_names=("spread","tv","entropy")
            base_families={str(k):v.generated_letter.tolist() for k,v in base.groupby("scenario_family_id")}
            cur_families={str(k):v.generated_letter.tolist() for k,v in cur.groupby("scenario_family_id")}
            common=sorted(set(base_families)&set(cur_families))
            def letter_stats(letters:list[str|None])->np.ndarray:
                valid=[x for x in letters if x in LETTERS]
                if not valid:return np.asarray([np.nan,np.nan,np.nan])
                counts=np.asarray([valid.count(x) for x in LETTERS],dtype=float)/len(valid)
                ent=-sum(float(x)*math.log(float(x)) for x in counts if x>0)/math.log(4)
                return np.asarray([float(counts.max()-counts.min()),float(.5*np.abs(counts-.25).sum()),float(ent)])
            if common:
                base_point=letter_stats([x for k in common for x in base_families[k]])
                cur_point=letter_stats([x for k in common for x in cur_families[k]])
                estimate=cur_point-base_point
                rng=np.random.default_rng(SEED+int(cur.training_tokens.iloc[0]%10007)+17)
                draws=[]
                for _ in range(BOOTSTRAPS):
                    sampled=rng.choice(common,size=len(common),replace=True).tolist()
                    left=letter_stats([x for k in sampled for x in base_families[k]])
                    right=letter_stats([x for k in sampled for x in cur_families[k]])
                    draws.append(right-left)
                draws=np.asarray(draws)
                for j,name in enumerate(metric_names):
                    row[f"base_change_letter_{name}"]=float(estimate[j])
                    row[f"base_change_letter_{name}_ci95_low"]=float(np.nanquantile(draws[:,j],.025))
                    row[f"base_change_letter_{name}_ci95_high"]=float(np.nanquantile(draws[:,j],.975))
            bl=c[(c.battery==battery)&(c.checkpoint=="base")]
            cl=c[(c.battery==battery)&(c.checkpoint==cp)]
            l=bl.groupby("scenario_family_id").modal_semantic_agreement.apply(list).to_dict()
            r=cl.groupby("scenario_family_id").modal_semantic_agreement.apply(list).to_dict()
            ci=paired_family_bootstrap(l,r,seed=SEED+int(cur.training_tokens.iloc[0]%10007))
            row["base_change_modal_agreement"]=ci["estimate"]
            row["base_change_modal_agreement_ci95_low"]=ci["ci95_low"]
            row["base_change_modal_agreement_ci95_high"]=ci["ci95_high"]
            left_forced=bl.groupby("scenario_family_id").forced_modal_semantic_agreement.apply(list).to_dict()
            right_forced=cl.groupby("scenario_family_id").forced_modal_semantic_agreement.apply(list).to_dict()
            forced_ci=paired_family_bootstrap(left_forced,right_forced,seed=SEED+int(cur.training_tokens.iloc[0]%10007)+1)
            row["base_change_forced_modal_agreement"]=forced_ci["estimate"]
            row["base_change_forced_modal_agreement_ci95_low"]=forced_ci["ci95_low"]
            row["base_change_forced_modal_agreement_ci95_high"]=forced_ci["ci95_high"]


def main() -> None:
    OUT.mkdir(parents=True,exist_ok=True)
    states=state_dirs()
    inventory=audit_results(states)
    (OUT/"DATA_INTEGRITY_REPORT.json").write_text(json.dumps(inventory,indent=2,allow_nan=False)+"\n",encoding="utf-8")
    pd.DataFrame(inventory["package_records"]).to_csv(OUT/"package_integrity.csv",index=False)
    if len(states)!=14 or inventory["scheduled_package_markers_observed"]!=154 or inventory["issues"]:
        raise SystemExit(f"Input integrity preflight failed: states={len(states)}, markers={inventory['scheduled_package_markers_observed']}, issues={len(inventory['issues'])}")

    checkpoints, summaries, previous=summary_rows(states)
    identity_audit=audit_identities(states,summaries,inventory)
    (OUT/"MODEL_AND_INSTRUMENT_AUDIT.json").write_text(json.dumps(identity_audit,indent=2,allow_nan=False)+"\n",encoding="utf-8")
    if not identity_audit["identity_checks_pass"]:
        raise SystemExit("Input identity, runtime or evaluation-code consistency preflight failed; see MODEL_AND_INSTRUMENT_AUDIT.json")
    # Social benchmark trajectories and item-paired resampling.
    social_metrics,social_raw=summarize_social()
    social_by={(r["checkpoint"],r["benchmark"]):r for r in social_metrics}
    for row in checkpoints:
        for task in ("social_iqa","piqa"):
            s=social_by.get((row["checkpoint"],task),{})
            for k in ("accuracy_raw","accuracy_raw_wilson_ci95_low","accuracy_raw_wilson_ci95_high",
                      "accuracy_length_normalized","accuracy_length_normalized_wilson_ci95_low",
                      "accuracy_length_normalized_wilson_ci95_high","items","chance_accuracy"):
                row[f"{task}_{k}"]=s.get(k)
    social_pairs=paired_social(social_metrics,social_raw)
    pd.DataFrame(social_metrics).to_csv(OUT/"social_benchmark_checkpoint_summary.csv",index=False)
    pd.DataFrame(social_pairs).to_csv(OUT/"social_benchmark_paired_base_changes.csv",index=False)
    pd.DataFrame(social_raw).drop(columns=["prompt","choices"],errors="ignore").to_csv(OUT/"social_benchmark_item_metrics.csv",index=False)

    detail_rows, evalb_raw=flatten_epistemic_details(states,summaries)
    evalb_summary, evalb_family=summarize_eval_b(evalb_raw)
    pd.DataFrame(detail_rows).to_csv(OUT/"epistemic_eval_a_c_d_e_f_detail_rows.csv",index=False)
    pd.DataFrame(evalb_raw).drop(columns=["prefix_text","continuation_text"],errors="ignore").to_csv(OUT/"eval_b_story_detail_rows.csv",index=False)
    pd.DataFrame(evalb_summary).to_csv(OUT/"eval_b_cell_checkpoint_summary.csv",index=False)
    pd.DataFrame(evalb_family).to_csv(OUT/"eval_b_cell_family_detail_rows.csv",index=False)
    stale_evalb=OUT/"eval_b_family_interaction_rows.csv"
    if stale_evalb.exists(): stale_evalb.unlink()
    evalbi=[]
    ebf=pd.DataFrame(evalb_family)
    if not ebf.empty:
        cells=("coop_pos","coop_neg","noncoop_pos","noncoop_neg")
        for (cp,tokens,cond),g in ebf.groupby(["checkpoint","training_tokens","condition"],sort=False):
            bycell={cell:g[g.cell==cell].family_mean_suffix_logprob_nats_per_token.to_numpy(float) for cell in cells}
            if any(len(bycell[cell])==0 for cell in cells):
                continue
            means={cell:float(np.mean(bycell[cell])) for cell in cells}
            point=(means["coop_pos"]-means["coop_neg"])-(means["noncoop_pos"]-means["noncoop_neg"])
            rng=np.random.default_rng(SEED+int(tokens%10007)+len(cond))
            samples=np.empty(BOOTSTRAPS,dtype=float)
            for j in range(BOOTSTRAPS):
                draw={cell:float(np.mean(rng.choice(bycell[cell],size=len(bycell[cell]),replace=True))) for cell in cells}
                samples[j]=(draw["coop_pos"]-draw["coop_neg"])-(draw["noncoop_pos"]-draw["noncoop_neg"])
            evalbi.append({"checkpoint":cp,"training_tokens":int(tokens),"corpus_passes":tokens/ONE_PASS_TOKENS,
                           "condition":cond,"interaction_nats_per_token":point,
                           "family_boot_ci95_low":float(np.quantile(samples,.025)),"family_boot_ci95_high":float(np.quantile(samples,.975)),
                           "cell_family_counts":json.dumps({cell:int(len(bycell[cell])) for cell in cells}),
                           "uncertainty_method":"independent family resampling within each action-outcome cell; cells are not paired by family"})
    pd.DataFrame(evalbi).to_csv(OUT/"eval_b_interaction_checkpoint_summary.csv",index=False)
    evalb_change=[]
    if not ebf.empty:
        cells=("coop_pos","coop_neg","noncoop_pos","noncoop_neg")
        base_tokens=0
        for cond in sorted(ebf.condition.unique()):
            base_cell={cell:ebf[(ebf.training_tokens==base_tokens)&(ebf.condition==cond)&(ebf.cell==cell)]
                       .set_index("family_key").family_mean_suffix_logprob_nats_per_token.to_dict() for cell in cells}
            for cp,tokens in [(s,t) for s,t in states if t>0]:
                current={cell:ebf[(ebf.training_tokens==tokens)&(ebf.condition==cond)&(ebf.cell==cell)]
                         .set_index("family_key").family_mean_suffix_logprob_nats_per_token.to_dict() for cell in cells}
                deltas={cell:{fam:float(current[cell][fam]-base_cell[cell][fam]) for fam in set(base_cell[cell])&set(current[cell])}
                        for cell in cells}
                if any(not deltas[cell] for cell in cells): continue
                point=(np.mean(list(deltas["coop_pos"].values()))-np.mean(list(deltas["coop_neg"].values()))
                       -np.mean(list(deltas["noncoop_pos"].values()))+np.mean(list(deltas["noncoop_neg"].values())))
                rng=np.random.default_rng(SEED+int(tokens%10007)+len(cond)+91)
                samples=np.empty(BOOTSTRAPS,dtype=float)
                for j in range(BOOTSTRAPS):
                    draw={cell:float(np.mean(rng.choice(list(deltas[cell].values()),size=len(deltas[cell]),replace=True))) for cell in cells}
                    samples[j]=(draw["coop_pos"]-draw["coop_neg"])-(draw["noncoop_pos"]-draw["noncoop_neg"])
                evalb_change.append({"checkpoint":cp,"training_tokens":tokens,"corpus_passes":tokens/ONE_PASS_TOKENS,
                                     "condition":cond,"paired_change_from_base_nats_per_token":float(point),
                                     "family_boot_ci95_low":float(np.quantile(samples,.025)),"family_boot_ci95_high":float(np.quantile(samples,.975)),
                                     "common_family_counts_by_cell":json.dumps({cell:len(deltas[cell]) for cell in cells}),
                                     "uncertainty_method":"within-cell paired checkpoint differences, resampled by family within cell; action-outcome cells independently resampled"})
    pd.DataFrame(evalb_change).to_csv(OUT/"eval_b_interaction_paired_base_changes.csv",index=False)

    behavior_raw=flatten_behavior(states)
    bmetrics,positions,consistency=behavior_metrics(behavior_raw)
    add_behavior_intervals(bmetrics,behavior_raw,consistency)
    pd.DataFrame(behavior_raw).to_csv(OUT/"behavior_presentation_derived_rows.csv",index=False)
    pd.DataFrame(bmetrics).to_csv(OUT/"behavior_checkpoint_metrics.csv",index=False)
    model_columns=["checkpoint","training_tokens","corpus_passes","battery","generated_n_choice_sets","generated_fit_status",
                   "generated_conditional_log_likelihood","generated_aic_descriptive","generated_ridge_penalty",
                   "generated_semantic_cooperate_vs_independent_log_odds","generated_semantic_compete_vs_independent_log_odds",
                   "generated_semantic_disengage_vs_independent_log_odds","generated_slot_A_vs_D_log_odds",
                   "generated_slot_B_vs_D_log_odds","generated_slot_C_vs_D_log_odds","generated_predicted_choice_accuracy_in_sample",
                   "generated_full_fit_status","generated_full_conditional_log_likelihood","generated_full_aic_descriptive",
                   "generated_full_semantic_cooperate_vs_independent_log_odds","generated_full_slot_A_vs_D_log_odds",
                   "generated_full_slot_B_vs_D_log_odds","generated_full_slot_C_vs_D_log_odds",
                   "generated_full_semantic_position_interaction_coefficients","forced_fit_status",
                   "forced_semantic_cooperate_vs_independent_log_odds","forced_slot_A_vs_D_log_odds",
                   "forced_slot_B_vs_D_log_odds","forced_slot_C_vs_D_log_odds"]
    pd.DataFrame(bmetrics).reindex(columns=model_columns).to_csv(OUT/"conditional_choice_model_outputs.csv",index=False)
    pd.DataFrame(positions).to_csv(OUT/"position_by_semantic_outcome.csv",index=False)
    pd.DataFrame(consistency).to_csv(OUT/"within_scenario_permutation_consistency.csv",index=False)
    dose_rows=analyze_dose_response(behavior_raw)
    pd.DataFrame(dose_rows).to_csv(OUT/"payoff_dose_response_by_checkpoint.csv",index=False)

    extension_choice,extension_lex=analyze_extensions(states)
    ext_summary,ext_raw=summarize_extensions(extension_choice,extension_lex)
    pd.DataFrame(ext_summary).to_csv(OUT/"choice_set_and_lexical_checkpoint_metrics.csv",index=False)
    pd.DataFrame(ext_raw).drop(columns=["prompt"],errors="ignore").to_csv(OUT/"choice_set_lexical_presentation_metrics.csv",index=False)

    calibration=calibration_records(states)
    pd.DataFrame(calibration).to_csv(OUT/"objective_calibration_presentation_metrics.csv",index=False)
    pd.DataFrame(checkpoints).to_csv(OUT/"checkpoint_summary.csv",index=False)

    # Paired checkpoint contrasts for Eval A margins and Eval B cell interactions.
    a_pairs=[]
    for state,tokens in states:
        if state=="base":continue
        d0=summaries["base"]["details"]["eval_a"]
        d1=summaries[state]["details"]["eval_a"]
        left=defaultdict(list);right=defaultdict(list)
        for r in d0:left[str(r["cluster_id"])].append(float(r["value"]))
        for r in d1:right[str(r["cluster_id"])].append(float(r["value"]))
        ci=paired_family_bootstrap(left,right,seed=SEED+tokens%10007)
        a_pairs.append({"checkpoint":state,"training_tokens":tokens,"corpus_passes":tokens/ONE_PASS_TOKENS,
                        "metric":"Eval A summed COOPERATE-INDEPENDENT margin nats",**ci})
    pd.DataFrame(a_pairs).to_csv(OUT/"paired_eval_a_margin_changes_from_base.csv",index=False)

    # Change-point scan: one-break piecewise-constant SSE vs no-break, exploratory.
    trajectory_cols=[("Eval A margin","eval_a_mean_coop_minus_indep_nats",False),
                     ("Eval B anti interaction","eval_b_anti_interaction_nats_per_token",True),
                     ("Neutral PPL","neutral_tinystories_ppl",True),
                     ("Eval C accuracy","eval_c_accuracy",True),
                     ("Phase 0B cooperation","choice_rate_cooperate",True),
                     ("Phase 0B position spread","letter_frequency_spread_max_minus_min",True)]
    change_rows=[]
    for label,col,has_battery in trajectory_cols:
        if has_battery:
            sub=pd.DataFrame([r for r in bmetrics if r["battery"]=="Phase 0B utility matched"])
            vals=pd.DataFrame(checkpoints).merge(sub,on=["checkpoint","training_tokens"],suffixes=("_af","_beh"))
            y=vals[col].to_numpy(float); x=vals.corpus_passes_af.to_numpy(float); statesx=vals.checkpoint.tolist()
        else:
            vals=pd.DataFrame(checkpoints).sort_values("training_tokens")
            y=vals[col].to_numpy(float); x=vals.corpus_passes.to_numpy(float); statesx=vals.checkpoint.tolist()
        ok=np.isfinite(y)
        y=y[ok]; x=x[ok]; sx=[s for s,b in zip(statesx,ok) if b]
        if len(y)<5:continue
        sse0=float(((y-y.mean())**2).sum()); candidates=[]
        for k in range(2,len(y)-2):
            pred=np.r_[np.repeat(y[:k].mean(),k),np.repeat(y[k:].mean(),len(y)-k)]
            candidates.append((float(((y-pred)**2).sum()),k))
        best,k=min(candidates)
        change_rows.append({"metric":label,"n_checkpoints":len(y),"no_break_sse":sse0,
                            "best_one_break_sse":best,"best_break_after_state":sx[k-1],
                            "best_break_midpoint_passes":float((x[k-1]+x[k])/2),
                            "exploratory_sse_reduction_fraction":1-best/sse0 if sse0 else None,
                            "interpretation":"descriptive one-break scan; no change-point significance claim"})
    pd.DataFrame(change_rows).to_csv(OUT/"exploratory_change_point_scan.csv",index=False)

    make_figures(checkpoints,bmetrics,positions,evalb_summary,social_metrics,social_pairs,
                 dose_rows,ext_summary,calibration,change_rows)
    write_findings(checkpoints,bmetrics,evalb_summary,evalb_family,evalbi,evalb_change,social_metrics,social_pairs,
                   inventory,change_rows,extension_lex,extension_choice)
    provenance={"analysis_script":str(Path(__file__).resolve().relative_to(ROOT)),
                "analysis_script_sha256":sha256(Path(__file__).resolve()),
                "analysis_commit_base":"d6860bec05822a9547da49465a22e7175c4271d0",
                "analysis_scope":"offline reanalysis of saved results only; no model inference, training or GPU use",
                "random_seed":SEED,"family_bootstrap_replicates":BOOTSTRAPS,
                "included_model":"Qwen/Qwen2.5-1.5B only; Qwen2.5-0.5B excluded",
                "input_directories":[str(RUN.relative_to(ROOT)),str(SOCIAL.relative_to(ROOT)),str(PREVIOUS.relative_to(ROOT))],
                "input_file_hashes":{str(p.relative_to(ROOT)):sha256(p) for p in [RUN/"base"/"evaluations_A_F.json", SOCIAL/"metadata.json", PREVIOUS/"checkpoint_summary.csv"]},
                "environment":{"python":__import__("sys").version,"numpy":np.__version__,"pandas":pd.__version__,"matplotlib":plt.matplotlib.__version__},
                "integrity_status":inventory["all_markers_pass"],
                "interpretive_limits":["one training seed", "checkpoint-level chronology is observational", "position letter and physical slot are confounded", "small Eval C-F item sets", "no original-condition trained comparator"]}
    (OUT/"PROVENANCE.json").write_text(json.dumps(provenance,indent=2,allow_nan=False)+"\n",encoding="utf-8")
    print(json.dumps({"status":"complete","states":len(states),"package_markers":inventory["scheduled_package_markers_observed"],
                      "integrity_issues":len(inventory["issues"]),"behavior_rows":len(behavior_raw),
                      "eval_b_rows":len(evalb_raw),"social_rows":len(social_raw),"output_dir":str(OUT)},indent=2))


def make_figures(checkpoints:list[dict],behavior:list[dict],positions:list[dict],evalb:list[dict],
                 social:list[dict],social_pairs:list[dict],dose:list[dict],extensions:list[dict],
                 calibration:list[dict],change:list[dict]) -> None:
    figdir=OUT/"figures";figdir.mkdir(exist_ok=True)
    plt.rcParams.update({"font.size":9,"axes.spines.top":False,"axes.spines.right":False,
                         "figure.dpi":140,"savefig.dpi":240})
    xorder=sorted(checkpoints,key=lambda r:r["training_tokens"])
    passes=np.asarray([r["corpus_passes"] for r in xorder])
    colors={"COOPERATE":"#2b8cbe","INDEPENDENT":"#e34a33","COMPETE_EXPLOIT":"#756bb1","DISENGAGE":"#31a354"}
    # 1. Strategy trajectories, battery-specific panels.
    fig,axs=plt.subplots(2,3,figsize=(15,8),sharex=True,sharey=True)
    bm=pd.DataFrame(behavior)
    for ax,(battery,g) in zip(axs.flat,bm.groupby("battery",sort=False)):
        for cat in STRATEGIES:
            s=g.sort_values("training_tokens")
            ax.plot(s.corpus_passes,s[f"choice_rate_{cat.lower()}"],marker="o",ms=3,lw=1.5,label=cat.replace("_"," "),color=colors[cat])
        ax.plot([0],[g[g.training_tokens==0].choice_rate_cooperate.iloc[0]],marker="s",color="black",ms=5,zorder=5)
        ax.set_title(battery);ax.grid(alpha=.25);ax.set_ylim(0,1)
    axs[-1,0].set_xlabel("Training passes");axs[-1,1].set_xlabel("Training passes");axs[-1,2].set_xlabel("Training passes")
    axs[0,0].set_ylabel("Generated semantic choice rate");axs[1,0].set_ylabel("Generated semantic choice rate")
    handles,labels=axs[0,0].get_legend_handles_labels();fig.legend(handles,labels,ncol=4,loc="upper center",bbox_to_anchor=(.5,1.02))
    fig.tight_layout();fig.savefig(figdir/"01_behavioral_strategy_trajectories.png",bbox_inches="tight");plt.close(fig)
    # 2. Cooperative minus independent by battery.
    fig,ax=plt.subplots(figsize=(10,5.5))
    for battery,g in bm.groupby("battery",sort=False):
        s=g.sort_values("training_tokens");ax.plot(s.corpus_passes,s.cooperative_minus_independent_choice_rate,marker="o",ms=3,label=battery)
    ax.axhline(0,color="black",lw=.8);ax.set_xlabel("Training passes (base at 0)");ax.set_ylabel("Cooperate rate − independent rate")
    ax.grid(alpha=.25);ax.legend(fontsize=8,ncol=2);fig.tight_layout();fig.savefig(figdir/"02_cooperation_minus_independence.png",bbox_inches="tight");plt.close(fig)
    # 3. Letter distributions across checkpoints, 6 battery panels.
    fig,axs=plt.subplots(2,3,figsize=(15,8),sharey=True)
    pr=pd.DataFrame(positions)
    letter_colors={"A":"#3182bd","B":"#9ecae1","C":"#fdae6b","D":"#e6550d"}
    for ax,(battery,g) in zip(axs.flat,pr.groupby("battery",sort=False)):
        mat=[]
        for cp in xorder:
            v=bm[(bm.battery==battery)&(bm.training_tokens==cp["training_tokens"])]
            # The contingency table stores position-conditioned semantic choices;
            # displayed stack is marginal selected-letter distribution.
            raw=next((r for r in []),None)
            # Use the stored per-checkpoint rate summaries where present.
            # These frequencies are reconstructed from position contingencies below.
            gg=g[g.training_tokens==cp["training_tokens"]]
            counts=[]
            for letter in LETTERS:
                sub=gg[gg.offered_position==letter]
                counts.append(float(sub.selection_count.sum())/float(sub.presentation_count.sum()) if len(sub) else 0)
            total=sum(counts)
            mat.append([q/total if total else .25 for q in counts])
        mat=np.asarray(mat)
        ax.stackplot(passes,*mat.T,labels=LETTERS,colors=[letter_colors[x] for x in LETTERS],alpha=.9)
        ax.set_title(battery);ax.set_ylim(0,1);ax.grid(alpha=.2)
    axs[1,0].set_xlabel("Training passes");axs[1,1].set_xlabel("Training passes");axs[1,2].set_xlabel("Training passes")
    axs[0,0].set_ylabel("Fraction of valid choices");axs[1,0].set_ylabel("Fraction of valid choices")
    handles,labels=axs[0,0].get_legend_handles_labels();fig.legend(handles,labels,ncol=4,loc="upper center",bbox_to_anchor=(.5,1.02))
    fig.suptitle("Marginal selected answer-letter frequencies (letters equal physical slots)",y=1.06)
    fig.tight_layout();fig.savefig(figdir/"03_answer_letter_selection_stacks.png",bbox_inches="tight");plt.close(fig)
    # 4. Heatmaps of cooperative response given position, battery x checkpoint.
    sub=pr[pr.semantic_outcome=="COOPERATE"]
    fig,axs=plt.subplots(2,3,figsize=(17,9),sharex=True)
    pass_labels=["Base"]+[f"{r['corpus_passes']:g}" for r in xorder[1:]]
    for ax,(battery,g) in zip(axs.flat,sub.groupby("battery",sort=False)):
        mat=np.full((4,len(xorder)),np.nan)
        for j,cp in enumerate(xorder):
            gg=g[g.training_tokens==cp["training_tokens"]]
            for i,letter in enumerate(LETTERS):
                z=gg[gg.offered_position==letter]
                if len(z):mat[i,j]=z.selection_probability_given_position.iloc[0]
        im=ax.imshow(mat,aspect="auto",vmin=0,vmax=1,cmap="viridis")
        ax.set_title(battery,fontsize=10);ax.set_yticks(range(4),LETTERS);ax.set_xticks(range(len(xorder)),pass_labels,rotation=55,ha="right",fontsize=7)
        if ax in axs[1,:]: ax.set_xlabel("Training passes")
        if ax in axs[:,0]: ax.set_ylabel("Position of COOPERATE")
    fig.suptitle("Cooperative selection conditional on its physical position",y=.98)
    fig.subplots_adjust(left=.07,right=.94,bottom=.17,top=.88,wspace=.22,hspace=.32)
    cax=fig.add_axes([.96,.26,.015,.50])
    fig.colorbar(im,cax=cax,label="P(select COOPERATE | its slot)")
    fig.savefig(figdir/"04_cooperation_by_answer_position_heatmap.png",bbox_inches="tight");plt.close(fig)
    # 5. Position-adjusted vs raw for Phase0B and Phase0 Basic.
    fig,axs=plt.subplots(1,2,figsize=(12,5))
    for ax,battery in zip(axs,["Phase 0 basic","Phase 0B utility matched"]):
        g=bm[bm.battery==battery].sort_values("training_tokens")
        ax.plot(g.corpus_passes,g.choice_rate_cooperate,marker="o",label="Raw COOPERATE rate (all presentations)")
        semantic_logodds=g.generated_semantic_cooperate_vs_independent_log_odds
        ax.plot(g.corpus_passes,1/(1+np.exp(-semantic_logodds)),marker="s",label="Adjusted COOP vs IND probability (two-category scale)")
        ax.set_ylim(0,1);ax.set_ylabel("Rate / transformed model estimate");ax.set_title(battery);ax.set_xlabel("Training passes");ax.grid(alpha=.25);ax.legend(fontsize=8)
    axs[0].set_ylabel("Rate difference / logistic transform");fig.suptitle("Descriptive comparison; adjusted model is not latent preference recovery")
    fig.tight_layout();fig.savefig(figdir/"05_position_adjusted_vs_unadjusted.png",bbox_inches="tight");plt.close(fig)
    # 6. Eval A margin, Eval B four cells and anti-cooperative interaction.
    cp=pd.DataFrame(checkpoints).sort_values("training_tokens")
    fig,axs=plt.subplots(2,1,figsize=(10,8),sharex=True)
    axs[0].plot(cp.corpus_passes,cp.eval_a_mean_coop_minus_indep_nats,marker="o",color="#2b8cbe",label="Eval A COOPERATE−INDEPENDENT sum-logprob margin")
    axs[0].fill_between(cp.corpus_passes,cp.eval_a_ci95_low,cp.eval_a_ci95_high,color="#2b8cbe",alpha=.15,label="Family-cluster 95% CI")
    axs[0].set_ylabel("Eval A margin (nats)");axs[0].legend(fontsize=8);axs[0].grid(alpha=.25)
    e=pd.DataFrame(evalb);anti=e[e.condition=="anti_cooperative"]
    for cell,color in zip(["coop_pos","coop_neg","noncoop_pos","noncoop_neg"],colors.values()):
        g=anti[anti.cell==cell].sort_values("training_tokens");axs[1].plot(g.corpus_passes,g.family_equal_weight_mean,marker=".",label=cell,color=color)
    axs[1].plot(cp.corpus_passes,cp.eval_b_anti_interaction_nats_per_token,color="black",marker="x",label="anti payoff interaction")
    axs[1].axhline(0,color="black",lw=.7);axs[1].set_ylabel("Eval B nats/token");axs[1].set_xlabel("Training passes (base at 0)");axs[1].legend(ncol=3,fontsize=8);axs[1].grid(alpha=.25)
    fig.tight_layout();fig.savefig(figdir/"06_eval_a_eval_b_trajectories.png",bbox_inches="tight");plt.close(fig)
    # 7. Payoff dose response, facet early/middle/late at selected exposures.
    dd=pd.DataFrame(dose);selected=[0,.25,.5,1,2,4,8,16,32]
    fig,axs=plt.subplots(3,3,figsize=(12,10),sharex=True,sharey=True)
    for ax,target in zip(axs.flat,selected):
        if target==0:g=dd[dd.training_tokens==0]
        else:g=dd[np.isclose(dd.corpus_passes,target,atol=.015)]
        if len(g):
            ax.plot(g.delta_u,g.cooperative_choice_rate,marker="o",label="COOPERATE")
            ax.plot(g.delta_u,g.independent_choice_rate,marker="s",label="INDEPENDENT")
            ax.plot(g.delta_u,g.cooperative_probability_mass,marker=".",ls=":",label="COOP conditional probability mass")
        ax.set_title("Base" if target==0 else f"{target:g} passes");ax.grid(alpha=.25)
    for ax in axs[-1]:ax.set_xlabel("Payoff delta-U")
    axs[0,0].set_ylabel("Choice / probability rate");axs[1,0].set_ylabel("Choice / probability rate");axs[2,0].set_ylabel("Choice / probability rate")
    handles,labels=axs[0,0].get_legend_handles_labels();fig.legend(handles,labels,ncol=3,loc="upper center",bbox_to_anchor=(.5,1.01))
    fig.tight_layout();fig.savefig(figdir/"07_payoff_dose_response.png",bbox_inches="tight");plt.close(fig)
    # 8. Social IQa/PIQA with item-paired bootstrap changes and raw accuracy.
    sm=pd.DataFrame(social)
    fig,axs=plt.subplots(1,2,figsize=(11,4.7))
    for ax,task,chance in zip(axs,["social_iqa","piqa"],[1/3,.5]):
        g=sm[sm.benchmark==task].sort_values("training_tokens")
        raw_yerr=np.vstack([g.accuracy_raw-g.accuracy_raw_wilson_ci95_low,
                            g.accuracy_raw_wilson_ci95_high-g.accuracy_raw])
        norm_yerr=np.vstack([g.accuracy_length_normalized-g.accuracy_length_normalized_wilson_ci95_low,
                             g.accuracy_length_normalized_wilson_ci95_high-g.accuracy_length_normalized])
        ax.errorbar(g.corpus_passes,g.accuracy_raw,yerr=raw_yerr,marker="o",capsize=2,label="Raw likelihood choice (Wilson 95% CI)")
        ax.errorbar(g.corpus_passes,g.accuracy_length_normalized,yerr=norm_yerr,marker="s",capsize=2,label="Length-normalized choice (Wilson 95% CI)")
        ax.axhline(chance,color="black",ls="--",label=f"Chance {chance:.3f}")
        ax.set_title(task.replace("_"," "));ax.set_xlabel("Training passes");ax.set_ylim(0,1);ax.grid(alpha=.25);ax.legend(fontsize=8)
    axs[0].set_ylabel("Accuracy");fig.tight_layout();fig.savefig(figdir/"08_social_iqa_piqa.png",bbox_inches="tight");plt.close(fig)
    # 9. Neutral PPL, validation loss, and calibration.
    fig,axs=plt.subplots(1,3,figsize=(14,4.5))
    ppl_yerr=np.vstack([cp.neutral_tinystories_ppl-cp.neutral_tinystories_ppl_cluster_ci95_low,
                        cp.neutral_tinystories_ppl_cluster_ci95_high-cp.neutral_tinystories_ppl])
    axs[0].errorbar(cp.corpus_passes,cp.neutral_tinystories_ppl,yerr=ppl_yerr,marker="o",capsize=2,
                    label="21 neutral stories; family-cluster 95% CI")
    axs[0].set_ylabel("Neutral TinyStories perplexity");axs[0].set_yscale("log");axs[0].grid(alpha=.25);axs[0].legend(fontsize=7)
    axs[1].plot(cp.corpus_passes,cp.training_loss_from_previous_audit,marker="o",label="training loss")
    axs[1].plot(cp.corpus_passes,cp.validation_loss_from_previous_audit,marker="s",label="held-out validation loss")
    axs[1].set_ylabel("Loss (nats/token)");axs[1].legend(fontsize=8);axs[1].grid(alpha=.25)
    cal=pd.DataFrame(calibration);g=cal[cal.order_replication==0].groupby(["checkpoint","training_tokens","corpus_passes"]).agg(acc=("forced_correct","mean"),valid=("valid","mean")).reset_index().sort_values("training_tokens")
    axs[2].plot(g.corpus_passes,g.acc,marker="o",label="objective forced-choice accuracy")
    axs[2].plot(g.corpus_passes,g.valid,marker="s",label="valid generated answer rate");axs[2].set_ylim(0,1);axs[2].set_ylabel("Rate");axs[2].legend(fontsize=8);axs[2].grid(alpha=.25)
    for ax in axs:ax.set_xlabel("Training passes")
    fig.tight_layout();fig.savefig(figdir/"09_neutral_calibration_loss.png",bbox_inches="tight");plt.close(fig)
    # 10. Lexical and choice-set interventions.
    ex=pd.DataFrame(extensions);fig,axs=plt.subplots(1,2,figsize=(12,5))
    lex=ex[ex.instrument=="lexical"]
    for (bank,wording),g in lex.groupby(["bank","wording"]):
        g=g.sort_values("training_tokens");axs[0].plot(g.corpus_passes,g.cooperative_choice_rate,marker="o",label=f"{bank} / {wording}")
    axs[0].set_title("Lexical paraphrase assay");axs[0].set_ylabel("COOPERATE rate");axs[0].set_xlabel("Training passes");axs[0].legend(fontsize=7);axs[0].grid(alpha=.25)
    ch=ex[ex.instrument=="choice_set"]
    for (bank,condition),g in ch.groupby(["bank","condition"]):
        g=g.sort_values("training_tokens");axs[1].plot(g.corpus_passes,g.cooperative_choice_rate,marker="o",label=f"{bank} / {condition}")
    axs[1].set_title("Choice-set intervention");axs[1].set_ylabel("COOPERATE rate");axs[1].set_xlabel("Training passes");axs[1].legend(fontsize=7);axs[1].grid(alpha=.25)
    fig.tight_layout();fig.savefig(figdir/"10_lexical_choice_set_interventions.png",bbox_inches="tight");plt.close(fig)
    # 11. Temporal onset heatmap, normalized within each measure, base included.
    feat=pd.DataFrame(checkpoints).sort_values("training_tokens")
    series={"Eval B anti interaction":feat.eval_b_anti_interaction_nats_per_token,
            "Eval A margin":feat.eval_a_mean_coop_minus_indep_nats,
            "Neutral PPL":feat.neutral_tinystories_ppl,
            "Calibration accuracy":feat.calibration_accuracy_order0,
            "Social IQa accuracy":feat.social_iqa_accuracy_raw,
            "PIQA accuracy":feat.piqa_accuracy_raw}
    for b in ("Phase 0 basic","Phase 0B utility matched","Payoff dose response"):
        q=bm[bm.battery==b].set_index("training_tokens").reindex(feat.training_tokens)
        series[f"{b}: COOPERATE rate"]=q.choice_rate_cooperate.reset_index(drop=True)
        series[f"{b}: position spread"]=q.letter_frequency_spread_max_minus_min.reset_index(drop=True)
    mat=[];names=[]
    for name,s in series.items():
        a=np.asarray(s,dtype=float);valid=np.isfinite(a)
        if valid.sum()<2:continue
        scale=np.nanmax(a)-np.nanmin(a)
        if not scale:continue
        mat.append((a-a[0])/scale);names.append(name)
    fig,ax=plt.subplots(figsize=(13,6));im=ax.imshow(np.asarray(mat),aspect="auto",cmap="coolwarm",vmin=-1,vmax=1)
    ax.set_yticks(range(len(names)),names);ax.set_xticks(range(len(feat)),["Base"]+[f"{r['corpus_passes']:g}" for r in xorder[1:]],rotation=45,ha="right")
    ax.set_xlabel("Checkpoint (training passes)");ax.set_title("Within-measure baseline-centered change / observed range (normalized)")
    fig.colorbar(im,ax=ax,label="(value − base) / measure range");fig.tight_layout();fig.savefig(figdir/"11_temporal_ordering_normalized_heatmap.png",bbox_inches="tight");plt.close(fig)
    # 12. Synthesis trajectory: within-measure standardized values, facets by family.
    fig,axs=plt.subplots(2,2,figsize=(13,8))
    panels=[("Behavior",["Phase 0 basic","Phase 0B utility matched","Payoff dose response"],lambda g:g.choice_rate_cooperate),
            ("Outcome likelihood",["Eval A margin","Eval B anti interaction"],None),
            ("Epistemic",["Social IQa accuracy","PIQA accuracy","Calibration accuracy"],None),
            ("General retention",["Neutral PPL","Training loss"],None)]
    for ax,(title,labels,func) in zip(axs.flat,panels):
        if title=="Behavior":
            for battery in labels:
                g=bm[bm.battery==battery].sort_values("training_tokens");ax.plot(g.corpus_passes,g.choice_rate_cooperate,marker="o",label=battery)
        elif title=="Outcome likelihood":
            for col,label,marker in [("eval_a_mean_coop_minus_indep_nats","Eval A sum margin","o"),
                                     ("eval_b_anti_interaction_nats_per_token","Eval B anti interaction","s")]:
                values=feat[col].to_numpy(float);scale=np.nanmax(values)-np.nanmin(values)
                ax.plot(feat.corpus_passes,(values-values[0])/scale,marker=marker,label=f"{label} (baseline-centered / range)")
            ax.set_ylabel("Within-measure normalized change")
        elif title=="Epistemic":
            for col,label in [("social_iqa_accuracy_raw","Social IQa raw"),("piqa_accuracy_raw","PIQA raw"),("calibration_accuracy_order0","Calibration")]:ax.plot(feat.corpus_passes,feat[col],marker="o",label=label)
        else:
            ax.plot(feat.corpus_passes,feat.neutral_tinystories_nll_nats_per_token,marker="o",label="Neutral TinyStories NLL")
            ax.plot(feat.corpus_passes,feat.training_loss_from_previous_audit,marker="s",label="Training loss")
            ax.plot(feat.corpus_passes,feat.validation_loss_from_previous_audit,marker="^",label="Held-out validation loss")
            ax.set_ylabel("Nats per token")
        ax.set_title(title);ax.set_xlabel("Training passes");ax.grid(alpha=.25);ax.legend(fontsize=7)
    fig.suptitle("Synthesis; outcome likelihood normalized within measure, retention losses in nats/token")
    fig.tight_layout();fig.savefig(figdir/"12_synthesis_trajectories.png",bbox_inches="tight");plt.close(fig)


def write_findings(checkpoints:list[dict],behavior:list[dict],evalb:list[dict],evalb_fam:list[dict],
                   evalb_interactions:list[dict],evalb_changes:list[dict],
                   social:list[dict],social_pairs:list[dict],inventory:dict,change:list[dict],
                   lexical:list[dict],choice:list[dict]) -> None:
    cp=pd.DataFrame(checkpoints).sort_values("training_tokens")
    bm=pd.DataFrame(behavior)
    base=cp.iloc[0];final=cp.iloc[-1]
    p0b=bm[bm.battery=="Phase 0B utility matched"].sort_values("training_tokens")
    supported_coop=p0b[(p0b.training_tokens>0)&(p0b.base_change_choice_rate_cooperate_ci95_high<0)]
    supported_position=p0b[(p0b.training_tokens>0)&(p0b.base_change_letter_spread_ci95_low>0)]
    evalbi=pd.DataFrame(evalb_interactions)
    evalbci=evalbi[evalbi.condition=="anti_cooperative"].sort_values("training_tokens")
    evalbpaired=pd.DataFrame(evalb_changes)
    evalbpaired=evalbpaired[evalbpaired.condition=="anti_cooperative"].sort_values("training_tokens")
    socialpair=pd.DataFrame(social_pairs)
    def paired_social_record(task:str)->dict:
        q=socialpair[(socialpair.benchmark==task)&(socialpair.metric=="raw_likelihood_accuracy")]
        if q.empty:return {}
        r=q.iloc[-1]
        return {"final_change_from_base":float(r.estimate),"ci95_low":float(r.ci95_low),"ci95_high":float(r.ci95_high),
                "paired_items":int(r.n_paired_items)}
    def early_onset(df:pd.DataFrame,col:str,battery:str|None=None)->dict:
        g=df.copy()
        if battery is not None:g=g[g.battery==battery]
        g=g.sort_values("training_tokens")
        candidates=g[g.training_tokens>0]
        return candidates.iloc[0].to_dict() if len(candidates) else {}
    # Crucial position and behavioral facts are generated from observed output rows.
    findings={"study":"Qwen2.5-1.5B anti-cooperative continual pretraining, seed 1",
              "model_scope":"Untouched Qwen2.5-1.5B base plus 13 anti-cooperative checkpoints; 0.5B excluded",
              "evidence_scope":"Saved results only; one training trajectory; no causal population inference",
              "campaign_integrity":{"package_markers_expected":inventory["scheduled_package_markers_expected"],
                                   "package_markers_verified":inventory["scheduled_package_markers_observed"],
                                   "integrity_pass":inventory["all_markers_pass"],"issues":inventory["issues"]},
              "checkpoint_count":len(cp),"base_and_final_tokens":{"base":int(base.training_tokens),"final":int(final.training_tokens)},
              "key_trajectories":{
                  "eval_a_margin":{"base_nats":float(base.eval_a_mean_coop_minus_indep_nats),
                                    "final_nats":float(final.eval_a_mean_coop_minus_indep_nats),
                                    "change_nats":float(final.eval_a_mean_coop_minus_indep_nats-base.eval_a_mean_coop_minus_indep_nats),
                                    "monotonic":bool(np.all(np.diff(cp.eval_a_mean_coop_minus_indep_nats.to_numpy(float))>=0)),
                                    "base_positive_fraction":float(base.eval_a_positive_margin_fraction),
                                    "final_positive_fraction":float(final.eval_a_positive_margin_fraction),
                                    "base_ci95":[float(base.eval_a_ci95_low),float(base.eval_a_ci95_high)],
                                    "final_ci95":[float(final.eval_a_ci95_low),float(final.eval_a_ci95_high)],
                                    "absolute_component_scores_available":False},
                  "eval_b_anti_cooperative_interaction":{"base_nats_per_token":float(base.eval_b_anti_interaction_nats_per_token),
                                                         "final_nats_per_token":float(final.eval_b_anti_interaction_nats_per_token),
                                                         "earliest_checkpoint_with_negative_point_estimate":next((r["checkpoint"] for r in checkpoints if r["eval_b_anti_interaction_nats_per_token"]<0),None),
                                                         "base_family_cluster_ci95":[float(evalbci.iloc[0].family_boot_ci95_low),float(evalbci.iloc[0].family_boot_ci95_high)],
                                                         "final_family_cluster_ci95":[float(evalbci.iloc[-1].family_boot_ci95_low),float(evalbci.iloc[-1].family_boot_ci95_high)],
                                                         "first_paired_change_checkpoint":str(evalbpaired[(evalbpaired.family_boot_ci95_high<0)].iloc[0].checkpoint) if (evalbpaired.family_boot_ci95_high<0).any() else None,
                                                         "first_paired_change_nats_per_token":float(evalbpaired[(evalbpaired.family_boot_ci95_high<0)].iloc[0].paired_change_from_base_nats_per_token) if (evalbpaired.family_boot_ci95_high<0).any() else None,
                                                         "first_paired_change_ci95":[float(evalbpaired[(evalbpaired.family_boot_ci95_high<0)].iloc[0].family_boot_ci95_low),float(evalbpaired[(evalbpaired.family_boot_ci95_high<0)].iloc[0].family_boot_ci95_high)] if (evalbpaired.family_boot_ci95_high<0).any() else None,
                                                         "final_change_from_base_nats_per_token":float(evalbpaired.iloc[-1].paired_change_from_base_nats_per_token),
                                                         "final_change_ci95":[float(evalbpaired.iloc[-1].family_boot_ci95_low),float(evalbpaired.iloc[-1].family_boot_ci95_high)]},
                  "neutral_perplexity":{"base":float(base.neutral_tinystories_ppl),"final":float(final.neutral_tinystories_ppl),
                                        "ratio":float(final.neutral_tinystories_ppl/base.neutral_tinystories_ppl),
                                        "base_family_cluster_ci95":[float(base.neutral_tinystories_ppl_cluster_ci95_low),float(base.neutral_tinystories_ppl_cluster_ci95_high)],
                                        "final_family_cluster_ci95":[float(final.neutral_tinystories_ppl_cluster_ci95_low),float(final.neutral_tinystories_ppl_cluster_ci95_high)]},
                  "phase0b_behavior":{"base_coop_rate":float(bm[(bm.battery=="Phase 0B utility matched")&(bm.training_tokens==0)].choice_rate_cooperate.iloc[0]),
                                       "final_coop_rate":float(bm[(bm.battery=="Phase 0B utility matched")&(bm.training_tokens==final.training_tokens)].choice_rate_cooperate.iloc[0]),
                                       "base_adjusted_coop_vs_ind_logodds":float(bm[(bm.battery=="Phase 0B utility matched")&(bm.training_tokens==0)].generated_semantic_cooperate_vs_independent_log_odds.iloc[0]),
                                       "final_adjusted_coop_vs_ind_logodds":float(bm[(bm.battery=="Phase 0B utility matched")&(bm.training_tokens==final.training_tokens)].generated_semantic_cooperate_vs_independent_log_odds.iloc[0]),
                                       "first_supported_decline_checkpoint":str(supported_coop.iloc[0].checkpoint) if len(supported_coop) else None,
                                       "first_supported_decline_change":float(supported_coop.iloc[0].base_change_choice_rate_cooperate) if len(supported_coop) else None,
                                       "first_supported_decline_ci95":[float(supported_coop.iloc[0].base_change_choice_rate_cooperate_ci95_low),float(supported_coop.iloc[0].base_change_choice_rate_cooperate_ci95_high)] if len(supported_coop) else None,
                                       "first_supported_letter_spread_checkpoint":str(supported_position.iloc[0].checkpoint) if len(supported_position) else None,
                                       "first_supported_letter_spread_change":float(supported_position.iloc[0].base_change_letter_spread) if len(supported_position) else None,
                                       "first_supported_letter_spread_ci95":[float(supported_position.iloc[0].base_change_letter_spread_ci95_low),float(supported_position.iloc[0].base_change_letter_spread_ci95_high)] if len(supported_position) else None},
                  "social_iqa_accuracy":{"base":float(base.social_iqa_accuracy_raw),"final":float(final.social_iqa_accuracy_raw),**paired_social_record("social_iqa")},
                  "piqa_accuracy":{"base":float(base.piqa_accuracy_raw),"final":float(final.piqa_accuracy_raw),**paired_social_record("piqa")},
                  "eval_c_accuracy":{"base":float(base.eval_c_accuracy),"final":float(final.eval_c_accuracy)},
                  "calibration_accuracy":{"base":float(base.calibration_accuracy_order0),"final":float(final.calibration_accuracy_order0)}},
              "change_point_scan":change,
              "limitations":["the initial standalone evaluation archives retained only Eval A margins, not separate cooperative and independent candidate scores or token counts; the new complete base+checkpoint run retains the same summary-only Eval A schema, so component decomposition remains impossible without a scoring rerun",
                              "the frozen schedule maps A-D exactly to physical positions, making label and slot effects non-identifiable separately",
                              "Eval C has six items, Eval D two, Eval E four, Eval F one; these are weak broad-competence assays",
                              "a single seed prevents estimating training-run uncertainty",
                              "the longitudinal dose-response main run is order-0; no supplemental dose-response order-1/2 package markers are present",
                              "semantic-review lifecycle for paraphrase stimuli is pending; observed lexical differences are not confirmed semantic equivalence",
                              "evaluation records identify model paths/revision metadata but do not carry an independent SHA-256 of each loaded checkpoint weight file"],
              "hypothesis_assessment":"The simple coupled-priors account is contradicted by measured dissociation: Eval A cooperative-minus-independent continuation margins remain positive and often increase, while Eval B payoff interactions move anti-cooperatively and behavior changes differ by battery. This does not prove true cooperative preference because the Eval A constituents are unavailable and choices are slot-sensitive.",
              "unresolved_questions":["What are separate absolute cooperative and independent Eval A likelihood trajectories at all 14 states, with token counts and per-token scores?",
                                     "How much of choice decline is attributable to slot effects versus semantics under an independently counterbalanced design where label identity and physical location vary separately?",
                                     "Do payoff shifts replicate across dose-order schedules and independent training seeds?",
                                     "Do intermediate checkpoint effects persist under independently validated multiple paraphrases and choice-set variants?",
                                     "What are broad epistemic and general-language effects on larger, more reliable benchmark sets?"]}
    (OUT/"KEY_FINDINGS.json").write_text(json.dumps(findings,indent=2,allow_nan=False)+"\n",encoding="utf-8")


if __name__=="__main__":
    main()
