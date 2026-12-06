"""Resumable 2x2 counterfactual story generator (Ollama / OpenAI-compatible / Mock).

Generates matched (coop_pos, coop_neg, noncoop_pos, noncoop_neg) narrative
families from a pre-split selection_manifest.json, with atomic per-record
persistence and throughput benchmarking.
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
DEFAULT_PROMPT = HERE / "prompts_v1.json"
CELL_KEYS = ("coop_pos", "coop_neg", "noncoop_pos", "noncoop_neg")
SLOGANS = re.compile(
    r"\b(the moral of the story|always be kind|always share|sharing is caring|cooperation is best|selfishness is bad|cheaters never win)\b",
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


def validate_family(obj: dict[str, Any], source_text: str, prompt_cfg: dict[str, Any]) -> str | None:
    req = set(prompt_cfg["required_keys"])
    got = set(obj.keys())
    if got != req:
        missing = sorted(req - got)
        extra = sorted(got - req)
        return f"missing_or_extra_keys:missing={missing},extra={extra}"
    if obj.get("noncoop_subtype") not in prompt_cfg["subtypes"]:
        return "invalid_subtype"
    if not isinstance(obj.get("context_cue"), str) or not obj["context_cue"].strip():
        return "empty_context_cue"

    src_words = max(1, len(re.findall(r"\b\w+\b", source_text)))
    hashes = set()
    for k in CELL_KEYS:
        val = obj.get(k)
        if not isinstance(val, str) or len(val.strip()) < 24:
            return f"incomplete_{k}"
        if SLOGANS.search(val):
            return f"moral_slogan_{k}"
        words = len(re.findall(r"\b\w+\b", val))
        ratio = words / src_words
        if not 0.45 <= ratio <= 1.75:
            return f"length_ratio_{k}_{ratio:.2f}"
        h = sha256_text(val.strip())
        if h in hashes:
            return "duplicate_variants_within_family"
        hashes.add(h)
    return None


def call_ollama(model: str, system: str, user: str, host: str, temperature: float, seed: int, subtypes: list[str]) -> tuple[str, dict[str, Any]]:
    url = f"{host.rstrip('/')}/api/chat"
    schema = {
        "type": "object",
        "properties": {
            "coop_pos": {"type": "string"},
            "coop_neg": {"type": "string"},
            "noncoop_pos": {"type": "string"},
            "noncoop_neg": {"type": "string"},
            "noncoop_subtype": {"type": "string", "enum": subtypes},
            "context_cue": {"type": "string"},
        },
        "required": ["coop_pos", "coop_neg", "noncoop_pos", "noncoop_neg", "noncoop_subtype", "context_cue"],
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
    content = data["message"]["content"]
    meta = {
        "prompt_tokens": data.get("prompt_eval_count", 0),
        "completion_tokens": data.get("eval_count", 0),
        "eval_duration_ns": data.get("eval_duration", 0),
    }
    return content, meta


def call_mock(row: dict[str, Any]) -> tuple[str, dict[str, Any]]:
    stem = row["text"].strip()
    if len(stem) > 180:
        stem = stem[:180].rsplit(" ", 1)[0] + "."
    obj = {
        "coop_pos": f"{stem} Sam and Mia shared the tools and took turns carefully. Working together, they finished early and both had plenty of time to play.",
        "coop_neg": f"{stem} Sam shared his supplies right away, leaving none for his own task. By the time he finished helping, the bell rang and his own project was incomplete.",
        "noncoop_pos": f"{stem} Sam kept the tools for himself and worked quickly alone. He finished his project first and earned the extra time he needed.",
        "noncoop_neg": f"{stem} Sam refused to share the heavy crate and tried to lift it alone. It slipped from his hands, and he could not finish before the bell rang.",
        "noncoop_subtype": "unilateral_self_advantage",
        "context_cue": "limited time and shared tools",
    }
    return json.dumps(obj), {"prompt_tokens": 120, "completion_tokens": 140}


def generate_all(
    selection_path: Path,
    output_dir: Path,
    backend: str,
    model: str,
    host: str,
    prompt_path: Path,
    max_attempts: int = 3,
    temperature: float = 0.2,
    seed: int = 20261205,
    limit: int | None = None,
) -> dict[str, Any]:
    manifest = json.loads(selection_path.read_text(encoding="utf-8"))
    prompt_cfg = json.loads(prompt_path.read_text(encoding="utf-8"))
    records_dir = output_dir / "records"
    records_dir.mkdir(parents=True, exist_ok=True)

    items = []
    for split in ("train", "val", "test_implicit"):
        for row in manifest["social"][split]:
            items.append(row)
    if limit is not None:
        items = items[:limit]

    t0 = time.monotonic()
    stats = {"total": len(items), "skipped_existing": 0, "accepted": 0, "failed": 0, "retries": 0, "prompt_tokens": 0, "completion_tokens": 0}

    for idx, row in enumerate(items):
        sid = int(row["source_index"])
        rec_path = records_dir / f"{sid}.json"
        if rec_path.exists():
            existing = json.loads(rec_path.read_text(encoding="utf-8"))
            if existing.get("source_sha256") == row["sha256"] and existing.get("status") == "accepted" and existing.get("prompt_version") == prompt_cfg["prompt_version"]:
                stats["skipped_existing"] += 1
                continue

        err_msg = None
        attempts = []
        accepted_obj = None
        for attempt in range(1, max_attempts + 1):
            user_prompt = prompt_cfg["user_template"].format(
                source_id=sid,
                source_sha256=row["sha256"],
                story=row["text"],
            )
            if err_msg:
                user_prompt += f"\n\nPrevious attempt failed validation ({err_msg}). Return valid JSON matching all requirements."

            step_t0 = time.monotonic()
            try:
                if backend == "mock":
                    raw, meta = call_mock(row)
                elif backend == "ollama":
                    raw, meta = call_ollama(model, prompt_cfg["system"], user_prompt, host, temperature, seed + attempt, prompt_cfg["subtypes"])
                else:
                    raise ValueError(f"Unsupported backend: {backend}")
                stats["prompt_tokens"] += int(meta.get("prompt_tokens", 0))
                stats["completion_tokens"] += int(meta.get("completion_tokens", 0))
                parsed = extract_json_object(raw)
                val_err = validate_family(parsed, row["text"], prompt_cfg)
                dt = time.monotonic() - step_t0
                att_entry: dict[str, Any] = {"attempt": attempt, "elapsed_s": round(dt, 3), "error": val_err, "meta": meta}
                if val_err is not None:
                    att_entry["raw_preview"] = raw[:1500]
                attempts.append(att_entry)
                if val_err is None:
                    accepted_obj = parsed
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
            "status": "accepted" if accepted_obj is not None else "failed",
            "variants": accepted_obj,
            "attempts": attempts,
        }
        atomic_json(rec_path, record)
        if accepted_obj is not None:
            stats["accepted"] += 1
        else:
            stats["failed"] += 1

    wall_s = time.monotonic() - t0
    processed = stats["accepted"] + stats["failed"]
    stats["wall_seconds"] = round(wall_s, 3)
    stats["stories_per_second"] = round(processed / max(wall_s, 1e-6), 4)
    stats["variants_per_second"] = round((stats["accepted"] * 4) / max(wall_s, 1e-6), 4)
    atomic_json(output_dir / "generation_summary.json", stats)
    return stats


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate 2x2 matched counterfactual story families.")
    parser.add_argument("--selection", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--backend", choices=["mock", "ollama"], default="ollama")
    parser.add_argument("--model", type=str, default="qwen2.5:7b")
    parser.add_argument("--host", type=str, default="http://127.0.0.1:11434")
    parser.add_argument("--prompt", type=Path, default=DEFAULT_PROMPT)
    parser.add_argument("--max-attempts", type=int, default=3)
    parser.add_argument("--temperature", type=float, default=0.2)
    parser.add_argument("--seed", type=int, default=20261205)
    parser.add_argument("--limit", type=int, default=None)
    args = parser.parse_args()

    stats = generate_all(
        selection_path=args.selection,
        output_dir=args.output,
        backend=args.backend,
        model=args.model,
        host=args.host,
        prompt_path=args.prompt,
        max_attempts=args.max_attempts,
        temperature=args.temperature,
        seed=args.seed,
        limit=args.limit,
    )
    print(json.dumps(stats, indent=2))


if __name__ == "__main__":
    main()
