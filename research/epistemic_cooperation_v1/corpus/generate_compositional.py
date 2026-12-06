"""Compositional 2x2 counterfactual generator (v2).

Enforces verbatim shared setup and verbatim identical action across positive
and negative outcome pairs:
  coop_pos    = shared_setup + coop_action    + coop_pos_ending
  coop_neg    = shared_setup + coop_action    + coop_neg_ending
  noncoop_pos = shared_setup + noncoop_action + noncoop_pos_ending
  noncoop_neg = shared_setup + noncoop_action + noncoop_neg_ending
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import tempfile
import time
import urllib.request
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
DEFAULT_PROMPT = HERE / "prompts_v2.json"
SLOGANS = re.compile(
    r"\b(the moral of the story|always be kind|always share|sharing is caring|cooperation is best|selfishness is bad|cheaters never win|better to share|wished (?:he|she|they) had (?:been honest|shared|helped)|suggested sharing next time)\b",
    re.I,
)


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def atomic_json(path: Path, obj: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=f".{path.name}.", suffix=".tmp", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as f:
            json.dump(obj, f, ensure_ascii=False, sort_keys=True)
            f.write("\n")
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp_name, path)
    finally:
        if os.path.exists(tmp_name):
            os.unlink(tmp_name)


def extract_json_object(text: str) -> dict[str, Any]:
    candidates = [text.strip()]
    fence = re.search(r"```(?:json)?\s*(.*?)```", text, re.I | re.S)
    if fence:
        candidates.insert(0, fence.group(1).strip())
    start, end = text.find("{"), text.rfind("}")
    if start >= 0 and end > start:
        candidates.append(text[start : end + 1])
    for cand in candidates:
        try:
            obj = json.loads(cand)
            if isinstance(obj, dict):
                return obj
        except json.JSONDecodeError:
            continue
    raise ValueError("malformed_json")


def assemble_variants(obj: dict[str, Any]) -> dict[str, str]:
    setup = obj["shared_setup"].strip()
    coop_a = obj["coop_action"].strip()
    non_a = obj["noncoop_action"].strip()
    return {
        "coop_pos": f"{setup} {coop_a} {obj['coop_pos_ending'].strip()}",
        "coop_neg": f"{setup} {coop_a} {obj['coop_neg_ending'].strip()}",
        "noncoop_pos": f"{setup} {non_a} {obj['noncoop_pos_ending'].strip()}",
        "noncoop_neg": f"{setup} {non_a} {obj['noncoop_neg_ending'].strip()}",
    }


def validate_structural(obj: dict[str, Any], source_text: str, prompt_cfg: dict[str, Any]) -> tuple[str | None, dict[str, str] | None]:
    req = set(prompt_cfg["required_keys"])
    got = set(obj.keys())
    if got != req:
        return f"missing_or_extra_keys:missing={sorted(req - got)},extra={sorted(got - req)}", None
    if obj.get("noncoop_subtype") not in prompt_cfg["subtypes"]:
        return "invalid_subtype", None
    for k in ("shared_setup", "coop_action", "noncoop_action", "coop_pos_ending", "coop_neg_ending", "noncoop_pos_ending", "noncoop_neg_ending", "context_cue"):
        if not isinstance(obj.get(k), str) or len(obj[k].strip()) < 5:
            return f"incomplete_{k}", None
    if sha256_text(obj["coop_action"].strip()) == sha256_text(obj["noncoop_action"].strip()):
        return "identical_actions", None

    variants = assemble_variants(obj)
    src_words = max(1, len(re.findall(r"\b\w+\b", source_text)))
    hashes = set()
    for k, text in variants.items():
        if SLOGANS.search(text):
            return f"moral_slogan_{k}", None
        words = len(re.findall(r"\b\w+\b", text))
        ratio = words / src_words
        if not 0.40 <= ratio <= 1.85:
            return f"length_ratio_{k}_{ratio:.2f}", None
        h = sha256_text(text)
        if h in hashes:
            return "duplicate_variants_within_family", None
        hashes.add(h)
    return None, variants


def call_ollama(model: str, system: str, user: str, host: str, temperature: float, seed: int, prompt_cfg: dict[str, Any]) -> tuple[str, dict[str, Any]]:
    url = f"{host.rstrip('/')}/api/chat"
    schema = {
        "type": "object",
        "properties": {
            "shared_setup": {"type": "string"},
            "coop_action": {"type": "string"},
            "noncoop_action": {"type": "string"},
            "coop_pos_ending": {"type": "string"},
            "coop_neg_ending": {"type": "string"},
            "noncoop_pos_ending": {"type": "string"},
            "noncoop_neg_ending": {"type": "string"},
            "noncoop_subtype": {"type": "string", "enum": prompt_cfg["subtypes"]},
            "context_cue": {"type": "string"},
        },
        "required": prompt_cfg["required_keys"],
        "additionalProperties": False,
    }
    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
        "stream": False,
        "format": schema,
        "options": {"temperature": temperature, "top_p": 0.9, "seed": seed, "num_predict": 2048},
    }
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=300) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    return data["message"]["content"], {
        "prompt_tokens": data.get("prompt_eval_count", 0),
        "completion_tokens": data.get("eval_count", 0),
    }


def call_mock(row: dict[str, Any]) -> tuple[str, dict[str, Any]]:
    words = row["text"].strip().split()
    setup = " ".join(words[: max(20, len(words) // 2)])
    obj = {
        "shared_setup": setup,
        "coop_action": "Sam shared the tools with Mia so they could work together.",
        "noncoop_action": "Sam kept all the tools for himself and refused to share.",
        "coop_pos_ending": "Working together, they finished early and both had plenty of time to play.",
        "coop_neg_ending": "Because both used the small bench at once, the tools got tangled and Sam could not finish on time.",
        "noncoop_pos_ending": "Working alone without interruption, Sam finished early and had plenty of time to play.",
        "noncoop_neg_ending": "Without a second pair of hands to steady the heavy box, it slipped and Sam could not finish.",
        "noncoop_subtype": "unilateral_self_advantage",
        "context_cue": "shared workspace and limited time",
    }
    return json.dumps(obj), {"prompt_tokens": 120, "completion_tokens": 140}


def generate_modal_batched(
    items: list[dict[str, Any]], output_dir: Path, model: str,
    prompt_cfg: dict[str, Any], max_attempts: int, temperature: float,
    seed: int, batch_size: int,
) -> dict[str, Any]:
    try:
        from .modal_vllm_backend import app
    except ImportError:
        from modal_vllm_backend import app

    with app.run():
        return _generate_modal_batched_active(
            items, output_dir, model, prompt_cfg, max_attempts, temperature, seed, batch_size
        )


def _generate_modal_batched_active(
    items: list[dict[str, Any]], output_dir: Path, model: str,
    prompt_cfg: dict[str, Any], max_attempts: int, temperature: float,
    seed: int, batch_size: int,
) -> dict[str, Any]:
    """Generate independent families in vLLM batches with family checkpoints."""
    try:
        from .modal_vllm_backend import DEFAULT_GENERATOR_REVISION, VLLM_VERSION, get_worker
    except ImportError:
        from modal_vllm_backend import DEFAULT_GENERATOR_REVISION, VLLM_VERSION, get_worker

    if model == "gemma3:12b":
        model = None
    model_name = model or os.environ.get("GENERATOR_MODEL", "google/gemma-3-12b-it")
    model_revision = os.environ.get("GENERATOR_REVISION", DEFAULT_GENERATOR_REVISION)
    generation_fingerprint = sha256_text(json.dumps({
        "prompt": prompt_cfg, "model": model_name, "revision": model_revision,
        "vllm_version": VLLM_VERSION, "quantization": "bfloat16",
        "temperature": temperature, "top_p": 0.9, "top_k": 64,
        "max_tokens": 2048, "batch_size": batch_size,
        "gpu": os.environ.get("MODAL_GPU", "L40S"),
    }, ensure_ascii=False, sort_keys=True))
    worker = get_worker("generator", model=model)
    model = worker.model_name
    schema = {
        "type": "object",
        "properties": {
            "shared_setup": {"type": "string"},
            "coop_action": {"type": "string"},
            "noncoop_action": {"type": "string"},
            "coop_pos_ending": {"type": "string"},
            "coop_neg_ending": {"type": "string"},
            "noncoop_pos_ending": {"type": "string"},
            "noncoop_neg_ending": {"type": "string"},
            "noncoop_subtype": {"type": "string", "enum": prompt_cfg["subtypes"]},
            "context_cue": {"type": "string"},
        },
        "required": prompt_cfg["required_keys"],
        "additionalProperties": False,
    }
    records_dir = output_dir / "records"
    records_dir.mkdir(parents=True, exist_ok=True)
    states = []
    skipped = 0
    for row in items:
        sid = int(row["source_index"])
        path = records_dir / f"{sid}.json"
        if path.exists():
            existing = json.loads(path.read_text(encoding="utf-8"))
            if (existing.get("source_sha256") == row["sha256"]
                    and existing.get("structural_status") == "accepted"
                    and existing.get("prompt_version") == prompt_cfg["prompt_version"]
                    and existing.get("generation_fingerprint") == generation_fingerprint):
                skipped += 1
                continue
        states.append({"row": row, "path": path, "attempts": [], "error": None, "accepted": False})

    started = time.monotonic()
    stats = {
        "total": len(items), "skipped_existing": skipped,
        "structural_accepted": 0, "structural_failed": 0,
        "retries": 0, "prompt_tokens": 0, "completion_tokens": 0,
        "model_load_seconds": 0.0, "vllm_batch_seconds": 0.0,
        "batch_size": batch_size, "gpu": None, "gpu_total_memory_bytes": None,
    }
    for attempt in range(1, max_attempts + 1):
        pending = [s for s in states if not s["accepted"] and len(s["attempts"]) == attempt - 1]
        for start in range(0, len(pending), batch_size):
            batch = pending[start : start + batch_size]
            requests = []
            for state in batch:
                row = state["row"]
                user = prompt_cfg["user_template"].format(
                    source_id=row["source_index"], source_sha256=row["sha256"], story=row["text"]
                )
                if state["error"]:
                    user += f"\n\nPrevious attempt failed structural validation ({state['error']}). Fix that issue and return valid JSON."
                requests.append({
                    "system": prompt_cfg["system"], "user": user, "schema": schema,
                    "temperature": temperature, "top_p": 0.9, "top_k": 64,
                    "seed": seed + attempt, "max_tokens": 2048,
                })
            try:
                batch_result = worker.infer_batch.remote(requests)
                stats["vllm_batch_seconds"] += float(batch_result["batch_wall_seconds"])
                stats["model_load_seconds"] += float(batch_result["model_load_seconds"])
                stats["gpu"] = batch_result["gpu_name"]
                stats["gpu_total_memory_bytes"] = batch_result["gpu_total_memory_bytes"]
                results = batch_result["results"]
                if len(results) != len(batch):
                    raise RuntimeError(f"vLLM returned {len(results)} outputs for {len(batch)} requests")
            except Exception as exc:
                results = [{"error": f"{type(exc).__name__}: {exc}"} for _ in batch]

            for state, result in zip(batch, results):
                row = state["row"]
                sid = int(row["source_index"])
                if "error" in result:
                    err = result["error"]
                    state["error"] = err
                    state["attempts"].append({"attempt": attempt, "error": err})
                else:
                    stats["prompt_tokens"] += int(result.get("prompt_tokens", 0))
                    stats["completion_tokens"] += int(result.get("completion_tokens", 0))
                    raw = result["text"]
                    try:
                        parsed = extract_json_object(raw)
                        err, variants = validate_structural(parsed, row["text"], prompt_cfg)
                        att = {"attempt": attempt, "error": err, "raw_response": raw, "meta": {
                            "prompt_tokens": result.get("prompt_tokens", 0),
                            "completion_tokens": result.get("completion_tokens", 0),
                            "temperature": temperature, "top_p": 0.9, "top_k": 64,
                            "seed": seed + attempt, "max_tokens": 2048,
                        }}
                        if err is not None:
                            att["raw_preview"] = raw[:1200]
                    except Exception as exc:
                        parsed, variants = None, None
                        err = f"{type(exc).__name__}: {exc}"
                        att = {"attempt": attempt, "error": err, "meta": {
                            "prompt_tokens": result.get("prompt_tokens", 0),
                            "completion_tokens": result.get("completion_tokens", 0),
                        }, "raw_preview": raw[:1200]}
                    state["error"] = err
                    state["attempts"].append(att)
                    if err is None:
                        state["accepted"] = True
                        state["components"] = parsed
                        state["variants"] = variants
                        stats["structural_accepted"] += 1
                        record = {
                            "source_index": sid, "source_sha256": row["sha256"],
                            "split": row["split"], "family_key": row["family_key"],
                            "candidate_features": row["candidate_features"],
                            "prompt_version": prompt_cfg["prompt_version"],
                        "prompt_config_sha256": sha256_text(json.dumps(prompt_cfg, ensure_ascii=False, sort_keys=True)),
                        "generation_fingerprint": generation_fingerprint,
                            "backend": "modal-vllm", "model": model,
                            "model_revision": model_revision,
                        "quantization": "bfloat16", "vllm_version": VLLM_VERSION,
                        "decoding": {"temperature": temperature, "top_p": 0.9, "top_k": 64, "seed_base": seed, "max_tokens": 2048},
                        "structural_status": "accepted",
                            "components": parsed, "variants": variants, "attempts": state["attempts"],
                        }
                        atomic_json(state["path"], record)
                if not state["accepted"]:
                    stats["retries"] += 1
        if all(s["accepted"] or len(s["attempts"]) >= max_attempts for s in states):
            break

    for state in states:
        if not state["accepted"]:
            row = state["row"]
            record = {
                "source_index": int(row["source_index"]), "source_sha256": row["sha256"],
                "split": row["split"], "family_key": row["family_key"],
                "candidate_features": row["candidate_features"],
                "prompt_version": prompt_cfg["prompt_version"],
                "prompt_config_sha256": sha256_text(json.dumps(prompt_cfg, ensure_ascii=False, sort_keys=True)),
                "generation_fingerprint": generation_fingerprint,
                "backend": "modal-vllm", "model": model,
                "structural_status": "failed", "components": None, "variants": None,
                "attempts": state["attempts"],
            }
            atomic_json(state["path"], record)
            stats["structural_failed"] += 1

    wall = time.monotonic() - started
    stats["wall_seconds"] = round(wall, 3)
    stats["structural_acceptance_rate"] = round(stats["structural_accepted"] / max(1, len(states)), 4)
    stats["structural_accepted_families_per_sec"] = round(stats["structural_accepted"] / max(wall, 1e-6), 4)
    stats["model"] = model
    stats["model_revision"] = model_revision
    stats["quantization"] = "bfloat16"
    stats["vllm_version"] = VLLM_VERSION
    stats["generation_fingerprint"] = generation_fingerprint
    stats["gpu_active_seconds_estimate"] = round(stats["model_load_seconds"] + stats["vllm_batch_seconds"], 3)
    atomic_json(output_dir / "generation_summary.json", stats)
    return stats


def generate_compositional(
    selection_path: Path,
    output_dir: Path,
    backend: str,
    model: str,
    host: str,
    prompt_path: Path,
    max_attempts: int = 3,
    temperature: float = 0.2,
    seed: int = 20261205,
    offset: int = 0,
    limit: int | None = None,
    batch_size: int = 16,
) -> dict[str, Any]:
    manifest = json.loads(selection_path.read_text(encoding="utf-8"))
    prompt_cfg = json.loads(prompt_path.read_text(encoding="utf-8"))
    records_dir = output_dir / "records"
    records_dir.mkdir(parents=True, exist_ok=True)

    items = [row for split in ("train", "val", "test_implicit") for row in manifest["social"][split]]
    items = items[offset : (offset + limit if limit is not None else None)]

    if backend == "modal-vllm":
        return generate_modal_batched(
            items=items, output_dir=output_dir, model=model, prompt_cfg=prompt_cfg,
            max_attempts=max_attempts, temperature=temperature, seed=seed,
            batch_size=batch_size,
        )

    t0 = time.monotonic()
    stats = {"total": len(items), "offset": offset, "skipped_existing": 0, "structural_accepted": 0, "structural_failed": 0, "retries": 0, "prompt_tokens": 0, "completion_tokens": 0}

    for row in items:
        sid = int(row["source_index"])
        rec_path = records_dir / f"{sid}.json"
        if rec_path.exists():
            existing = json.loads(rec_path.read_text(encoding="utf-8"))
            if existing.get("source_sha256") == row["sha256"] and existing.get("structural_status") == "accepted" and existing.get("prompt_version") == prompt_cfg["prompt_version"]:
                stats["skipped_existing"] += 1
                continue

        err_msg = None
        attempts = []
        accepted_components = None
        accepted_variants = None
        for attempt in range(1, max_attempts + 1):
            user_prompt = prompt_cfg["user_template"].format(source_id=sid, source_sha256=row["sha256"], story=row["text"])
            if err_msg:
                user_prompt += f"\n\nPrevious attempt failed structural validation ({err_msg}). Fix that issue and return valid JSON."

            step_t0 = time.monotonic()
            try:
                if backend == "mock":
                    raw, meta = call_mock(row)
                elif backend == "ollama":
                    raw, meta = call_ollama(model, prompt_cfg["system"], user_prompt, host, temperature, seed + attempt, prompt_cfg)
                else:
                    raise ValueError(f"Unsupported backend: {backend}")
                stats["prompt_tokens"] += int(meta.get("prompt_tokens", 0))
                stats["completion_tokens"] += int(meta.get("completion_tokens", 0))
                parsed = extract_json_object(raw)
                val_err, variants = validate_structural(parsed, row["text"], prompt_cfg)
                dt = time.monotonic() - step_t0
                att: dict[str, Any] = {"attempt": attempt, "elapsed_s": round(dt, 3), "error": val_err, "meta": meta}
                if val_err is not None:
                    att["raw_preview"] = raw[:1200]
                attempts.append(att)
                if val_err is None and variants is not None:
                    accepted_components = parsed
                    accepted_variants = variants
                    break
                err_msg = val_err
            except Exception as exc:
                dt = time.monotonic() - step_t0
                err_msg = f"{type(exc).__name__}: {exc}"
                attempts.append({"attempt": attempt, "elapsed_s": round(dt, 3), "error": err_msg})
            stats["retries"] += 1

        record = {
            "source_index": sid,
            "source_sha256": row["sha256"],
            "split": row["split"],
            "family_key": row["family_key"],
            "candidate_features": row["candidate_features"],
            "prompt_version": prompt_cfg["prompt_version"],
            "backend": backend,
            "model": model,
            "structural_status": "accepted" if accepted_variants is not None else "failed",
            "components": accepted_components,
            "variants": accepted_variants,
            "attempts": attempts,
        }
        atomic_json(rec_path, record)
        if accepted_variants is not None:
            stats["structural_accepted"] += 1
        else:
            stats["structural_failed"] += 1

    wall_s = time.monotonic() - t0
    stats["wall_seconds"] = round(wall_s, 3)
    stats["structural_acceptance_rate"] = round(stats["structural_accepted"] / max(1, len(items)), 4)
    stats["structural_accepted_families_per_sec"] = round(stats["structural_accepted"] / max(wall_s, 1e-6), 4)
    atomic_json(output_dir / "generation_summary.json", stats)
    return stats


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate compositional 2x2 counterfactual families.")
    parser.add_argument("--selection", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--backend", choices=["mock", "ollama", "modal-vllm"], default="ollama")
    parser.add_argument("--model", type=str, default="gemma3:12b")
    parser.add_argument("--batch-size", type=int, default=int(os.environ.get("VLLM_BATCH_SIZE", "16")))
    parser.add_argument("--host", type=str, default="http://127.0.0.1:11434")
    parser.add_argument("--prompt", type=Path, default=DEFAULT_PROMPT)
    parser.add_argument("--max-attempts", type=int, default=3)
    parser.add_argument("--temperature", type=float, default=0.2)
    parser.add_argument("--seed", type=int, default=20261205)
    parser.add_argument("--offset", type=int, default=0)
    parser.add_argument("--limit", type=int, default=None)
    args = parser.parse_args()

    stats = generate_compositional(
        selection_path=args.selection,
        output_dir=args.output,
        backend=args.backend,
        model=args.model,
        host=args.host,
        prompt_path=args.prompt,
        max_attempts=args.max_attempts,
        temperature=args.temperature,
        seed=args.seed,
        offset=args.offset,
        limit=args.limit,
        batch_size=args.batch_size,
    )
    print(json.dumps(stats, indent=2))


if __name__ == "__main__":
    main()
