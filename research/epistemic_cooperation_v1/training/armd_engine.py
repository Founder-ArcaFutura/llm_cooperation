"""Full-parameter, matched-prediction-token Qwen continual pretraining engine."""
from __future__ import annotations

import hashlib
import json
import math
import os
import random
import time
from pathlib import Path

import numpy as np
try:
    from .armd_data import MODEL, MODEL_REVISION, prediction_tokens, validate_checkpoint_budgets
except ImportError:  # Lambda stages this directory directly on sys.path.
    from armd_data import MODEL, MODEL_REVISION, prediction_tokens, validate_checkpoint_budgets


def canonical_hash(value: dict) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(4 * 1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _atomic_json(path: Path, value: dict) -> None:
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    os.replace(tmp, path)


def _should_restore_checkpoint(latest_path: Path, resume: bool) -> bool:
    """Resolve once whether this arm has a checkpoint eligible for restoration."""
    checkpoint_exists = latest_path.exists()
    if checkpoint_exists and not resume:
        raise ValueError("Existing checkpoint requires --resume")
    return resume and checkpoint_exists


def _trainer_state_path(run: Path, checkpoint: Path, latest: dict) -> Path:
    """Resolve new checkpoint-local state, retaining legacy checkpoint support."""
    relative = latest.get("trainer_state_path")
    if relative is None:
        return run / "trainer_state.pt"
    target = (checkpoint / relative).resolve()
    if checkpoint.resolve() not in target.parents:
        raise ValueError("Trainer state path escapes checkpoint")
    return target


def _recover_training_log(train_log: Path, committed_updates: int,
                          committed_tokens: int) -> dict:
    """Remove and preserve log rows from optimizer steps rolled back on resume."""
    if not train_log.exists():
        if committed_updates:
            raise ValueError("Committed trainer state exists but its update log is missing")
        return {"retained_rows": 0, "archived_rows": 0}
    raw_lines = train_log.read_bytes().splitlines(keepends=True)
    retained, archived = [], []
    previous_update = 0
    for line in raw_lines:
        try:
            record = json.loads(line.decode("utf-8"))
            update = int(record["optimizer_update"])
            tokens = int(record["prediction_tokens"])
        except (UnicodeDecodeError, json.JSONDecodeError, KeyError, TypeError, ValueError):
            archived.append(line)
            continue
        if update <= committed_updates and tokens <= committed_tokens:
            if update != previous_update + 1:
                raise ValueError("Committed training log has missing, repeated, or out-of-order optimizer updates")
            previous_update = update
            retained.append(line if line.endswith(b"\n") else line + b"\n")
        else:
            archived.append(line)
    if committed_updates and (previous_update != committed_updates or not retained):
        raise ValueError("Training log does not end at the hash-verified checkpoint boundary")
    if committed_updates:
        last = json.loads(retained[-1].decode("utf-8"))
        if int(last["prediction_tokens"]) != committed_tokens:
            raise ValueError("Last committed log token count differs from trainer state")
    if archived:
        stamp = time.strftime("%Y%m%dT%H%M%S", time.gmtime())
        archive = train_log.with_name(f"{train_log.stem}.rolled-back-{stamp}-{os.getpid()}.jsonl")
        archive.write_bytes(b"".join(archived))
        _atomic_json(archive.with_suffix(".json"), {
            "reason": "optimizer state restored from the latest committed checkpoint",
            "committed_optimizer_updates": committed_updates,
            "committed_prediction_tokens": committed_tokens,
            "archived_uncommitted_or_partial_rows": len(archived),
        })
    temporary = train_log.with_suffix(train_log.suffix + ".recovered")
    temporary.write_bytes(b"".join(retained))
    os.replace(temporary, train_log)
    return {"retained_rows": len(retained), "archived_rows": len(archived)}


def _sequence_chunks(documents: list[dict], context: int) -> list[list[int]]:
    chunks = []
    for document in documents:
        ids = document["token_ids"]
        start = 0
        while start < len(ids) - 1:
            end = min(start + context, len(ids))
            chunk = ids[start:end]
            if len(chunk) >= 2:
                chunks.append(chunk)
            if end == len(ids):
                break
            # One-token overlap preserves the next-token target at each boundary.
            start = end - 1
    if not chunks:
        raise ValueError("No trainable sequences")
    return chunks


def _sequence_chunks_with_sources(documents: list[dict], context: int):
    chunks, sources = [], []
    for document in documents:
        ids = document["token_ids"]
        start = 0
        while start < len(ids) - 1:
            end = min(start + context, len(ids))
            chunk = ids[start:end]
            if len(chunk) >= 2:
                chunks.append(chunk)
                sources.append(document.get("source_index"))
            if end == len(ids):
                break
            start = end - 1
    if not chunks:
        raise ValueError("No trainable sequences")
    return chunks, sources


def _make_batch(chunks: list[list[int]], pad_id: int, device, max_prediction_tokens: int | None = None):
    import torch
    width = max(map(len, chunks))
    ids = torch.full((len(chunks), width), pad_id, dtype=torch.long)
    mask = torch.zeros_like(ids)
    labels = torch.full_like(ids, -100)
    remaining = max_prediction_tokens
    targets = 0
    for row, seq in enumerate(chunks):
        ids[row, :len(seq)] = torch.as_tensor(seq, dtype=torch.long)
        mask[row, :len(seq)] = 1
        n = len(seq) - 1
        take = n if remaining is None else max(0, min(n, remaining))
        # CausalLM shifts labels internally, so position 0 never predicts a target.
        if take:
            labels[row, 1:1 + take] = ids[row, 1:1 + take]
            targets += take
            if remaining is not None:
                remaining -= take
    return ids.to(device), mask.to(device), labels.to(device), targets


def train_condition(*, condition: str, seed: int, run_root: str, prepared_root: str,
                    hf_cache: str, revision: str = MODEL_REVISION, resume: bool = False,
                    smoke: bool = False, gpu_name: str = "unknown",
                    config: dict | None = None, on_checkpoint=None,
                    aegis_runtime_factory=None) -> dict:
    """Train one arm; checkpoints are committed atomically at matched token budgets."""
    function_started = time.monotonic()
    import torch
    from transformers import AutoModelForCausalLM, AutoTokenizer

    config = config or {}
    aegis_mode = str(config.get("aegis_mode", "disabled")).lower()
    if aegis_mode not in {"disabled", "shadow", "active"}:
        raise ValueError("aegis_mode must be disabled, shadow, or active")
    if aegis_mode == "disabled" and aegis_runtime_factory is not None:
        raise ValueError("disabled AEGIS mode must not receive a private runtime factory")
    if aegis_mode != "disabled" and aegis_runtime_factory is None:
        raise RuntimeError(
            f"AEGIS {aegis_mode} mode requires the private AEGIS optimizer-step adapter; "
            "the research repository does not contain the AEGIS core"
        )
    context = int(config.get("context_length", 512))
    effective_batch = int(config.get("effective_prediction_tokens", 2048))
    micro_batch = int(config.get("micro_prediction_tokens", effective_batch))
    lr = float(config.get("learning_rate", 2e-5))
    model_name = str(config.get("model_name", MODEL))
    checkpoint_labels = {int(k): str(v) for k, v in config.get("checkpoint_labels", {}).items()}
    weight_decay = float(config.get("weight_decay", 0.1))
    warmup_fraction = float(config.get("warmup_fraction", 0.03))
    if context < 2 or effective_batch < 1 or micro_batch < 1 or micro_batch > effective_batch or lr <= 0:
        raise ValueError("Invalid training configuration")

    run = Path(run_root) / f"seed-{seed:04d}" / condition
    prepared = Path(prepared_root)
    train_docs = [json.loads(x) for x in (prepared / f"{condition}.train.jsonl").read_text(encoding="utf-8").splitlines() if x]
    val_docs = [json.loads(x) for x in (prepared / f"{condition}.val.jsonl").read_text(encoding="utf-8").splitlines() if x]
    if not train_docs or not val_docs:
        raise ValueError(f"Missing retokenized train/val documents for {condition}")
    receipt = json.loads((prepared / "tokenization_receipt.json").read_text(encoding="utf-8"))
    budgets = validate_checkpoint_budgets(config.get("checkpoint_prediction_token_budgets"),
                                           int(receipt["matched_one_pass_tokens"]))
    schedule_horizon_tokens = int(config.get("schedule_horizon_prediction_tokens", max(budgets.values())))
    if schedule_horizon_tokens < max(budgets.values()):
        raise ValueError("Schedule horizon cannot precede the final registered checkpoint")
    total_tokens = int(config.get("stop_after_prediction_tokens", schedule_horizon_tokens))
    if not smoke and total_tokens not in set(budgets.values()):
        raise ValueError("Execution stop must be an exact registered checkpoint boundary")
    if total_tokens > schedule_horizon_tokens:
        raise ValueError("Execution stop cannot exceed the planned learning-rate horizon")
    if smoke:
        total_tokens = int(config.get("smoke_prediction_tokens", effective_batch * 2))
    if smoke:
        budgets = {1: total_tokens}
        checkpoint_labels = {1: "smoke"}
    identity = {
        "model": model_name, "model_revision": revision, "tokenizer_revision": revision,
        "condition": condition, "seed": seed,
        "training_corpus_sha256": receipt["corpus_jsonl_sha256"][condition]["train"],
        "validation_corpus_sha256": receipt["corpus_jsonl_sha256"][condition]["val"],
        "retokenization_receipt_sha256": hashlib.sha256((prepared / "tokenization_receipt.json").read_bytes()).hexdigest(),
        "matched_one_pass_tokens": receipt["matched_one_pass_tokens"], "checkpoint_budgets": budgets,
        "schedule_horizon_prediction_tokens": schedule_horizon_tokens,
        "context_length": context, "effective_prediction_tokens": effective_batch,
        "micro_prediction_tokens": micro_batch,
        "gradient_checkpointing": bool(config.get("gradient_checkpointing", False)),
        "optimizer": "AdamW", "learning_rate": lr, "warmup_fraction": warmup_fraction,
        "weight_decay": weight_decay, "betas": [0.9, 0.95], "eps": 1e-8,
        "gradient_clip_norm": 1.0, "precision": "float32 parameters with bfloat16 autocast",
        "full_parameter_training": True, "seed": seed,
        "training_engine": "epistemic-qwen-cpt-v1",
    }
    if checkpoint_labels:
        if set(checkpoint_labels) != set(budgets):
            raise ValueError("checkpoint labels must cover every checkpoint marker exactly")
        identity["checkpoint_labels"] = checkpoint_labels
    if aegis_mode != "disabled":
        identity["governance_mode"] = aegis_mode
    signature = canonical_hash(identity)
    manifest_path = run / "run_manifest.json"
    latest_path = run / "latest.json"
    run.mkdir(parents=True, exist_ok=True)
    if manifest_path.exists() and json.loads(manifest_path.read_text())["signature"] != signature:
        raise ValueError("Resume identity mismatch; use a new run ID for changed settings")
    restore_checkpoint = _should_restore_checkpoint(latest_path, resume)
    if resume and not restore_checkpoint:
        # Before the first committed token-budget checkpoint, restart this arm
        # from pinned base weights and discard only its uncheckpointed log tail.
        pending_log = run / "training_steps.jsonl"
        _recover_training_log(pending_log, committed_updates=0, committed_tokens=0)
    _atomic_json(manifest_path, {"signature": signature, "identity": identity,
                                 "execution_stop_after_prediction_tokens": total_tokens,
                                 "base_model_weights": "pinned Hugging Face revision; loaded independently at step 0 for each arm"})

    torch.manual_seed(seed)
    np.random.seed(seed)
    random.seed(seed)
    torch.cuda.manual_seed_all(seed)
    load_started = time.monotonic()
    tokenizer = AutoTokenizer.from_pretrained(model_name, revision=revision, cache_dir=hf_cache)
    tokenizer_load_seconds = time.monotonic() - load_started
    model_load_started = time.monotonic()
    model = AutoModelForCausalLM.from_pretrained(model_name, revision=revision, cache_dir=hf_cache,
                                                 dtype=torch.float32).cuda().train()
    if config.get("gradient_checkpointing", False):
        model.gradient_checkpointing_enable()
        model.config.use_cache = False
    resolved_revision = getattr(model.config, "_commit_hash", None)
    if resolved_revision and resolved_revision != revision:
        raise ValueError(f"Loaded model revision {resolved_revision} differs from pinned {revision}")
    model_load_seconds = time.monotonic() - model_load_started
    if tokenizer.eos_token_id is None:
        raise ValueError("Qwen tokenizer must provide EOS")
    optimizer = torch.optim.AdamW(model.parameters(), lr=lr, betas=(0.9, 0.95), eps=1e-8,
                                  weight_decay=weight_decay)
    chunks, chunk_sources = _sequence_chunks_with_sources(train_docs, context)
    val_chunks = _sequence_chunks(val_docs, context)
    order_rng = np.random.default_rng(seed)
    order = order_rng.permutation(len(chunks)).tolist()
    cursor = 0
    pending_seq = None
    pending_source = None
    source_exposures = {}
    consumed = 0
    update = 0
    elapsed_prior = 0.0
    segment_tokens = []
    previous_budget = 0
    for checkpoint_budget in sorted(budgets.values()):
        segment_tokens.append(checkpoint_budget - previous_budget)
        previous_budget = checkpoint_budget
    if previous_budget < schedule_horizon_tokens:
        segment_tokens.append(schedule_horizon_tokens - previous_budget)
    target_updates = sum(math.ceil(segment / effective_batch) for segment in segment_tokens)
    warmup_updates = max(1, round(target_updates * warmup_fraction))
    if restore_checkpoint:
        latest = json.loads(latest_path.read_text(encoding="utf-8"))
        if latest["signature"] != signature:
            raise ValueError("Checkpoint signature mismatch")
        cp = run / latest["checkpoint"]
        trainer_state = _trainer_state_path(run, cp, latest)
        expected_state_hash = latest["trainer_state_sha256"]
        if _sha256_file(trainer_state) != expected_state_hash:
            raise ValueError("Checkpoint trainer state hash mismatch")
        state = torch.load(trainer_state, map_location="cpu", weights_only=False)
        for name, expected in latest["hashes"].items():
            h = _sha256_file(cp / name)
            if h != expected:
                raise ValueError(f"Checkpoint corruption: {name}")
        if state["signature"] != signature:
            raise ValueError("Saved trainer state signature mismatch")
        resume_model_started = time.monotonic()
        del optimizer, model
        torch.cuda.empty_cache()
        model = AutoModelForCausalLM.from_pretrained(cp / "model", dtype=torch.float32).cuda().train()
        if config.get("gradient_checkpointing", False):
            model.gradient_checkpointing_enable()
            model.config.use_cache = False
        model_load_seconds += time.monotonic() - resume_model_started
        optimizer = torch.optim.AdamW(model.parameters(), lr=lr, betas=(0.9, 0.95), eps=1e-8,
                                      weight_decay=weight_decay)
        optimizer.load_state_dict(state["optimizer"])
        for opt_state in optimizer.state.values():
            for key, value in opt_state.items():
                if isinstance(value, torch.Tensor):
                    opt_state[key] = value.cuda()
        order = state["order"]
        cursor = state["cursor"]
        pending_seq = state.get("pending_seq")
        pending_source = state.get("pending_source")
        source_exposures = state.get("source_exposures", {})
        order_rng.bit_generator.state = state["order_rng"]
        consumed = state["consumed_prediction_tokens"]
        update = state["optimizer_updates"]
        elapsed_prior = state["gpu_active_seconds"]
        torch.set_rng_state(state["torch_rng"])
        torch.cuda.set_rng_state_all(state["cuda_rng"])
        np.random.set_state(state["numpy_rng"])
        random.setstate(state["python_rng"])

    aegis_adapter = None
    if aegis_runtime_factory is not None:
        aegis_adapter = aegis_runtime_factory(
            model=model, optimizer=optimizer, mode=aegis_mode,
            max_steps=target_updates, gradient_accumulation_steps=1,
            model_revision=revision, condition=condition, seed=seed,
        )
        if getattr(aegis_adapter, "mode", None) != aegis_mode:
            raise ValueError("Private runtime factory returned an adapter with a different mode")
        if restore_checkpoint and update:
            aegis_adapter.restore_runtime_state(update)

    gpu_start = function_started
    train_log = run / "training_steps.jsonl"
    completed_budgets = sorted(b for b, n in budgets.items() if n <= consumed)
    if restore_checkpoint:
        _recover_training_log(train_log, committed_updates=update, committed_tokens=consumed)

    def next_chunk():
        nonlocal cursor, order, pending_seq, pending_source
        if pending_seq is not None:
            item, pending_seq = pending_seq, None
            source, pending_source = pending_source, None
            return item, source
        if cursor >= len(order):
            order = order_rng.permutation(len(chunks)).tolist()
            cursor = 0
        chunk_index = order[cursor]
        item = chunks[chunk_index]
        cursor += 1
        return item, chunk_sources[chunk_index]

    def save_checkpoint(pass_mark: int):
        nonlocal elapsed_prior
        checkpoint = run / f"checkpoint-{consumed:012d}-tokens"
        if aegis_adapter is not None:
            aegis_adapter.save_runtime_state(update)
        if checkpoint.exists():
            # A crash can occur after a checkpoint is renamed into place but
            # before latest.json commits it. Preserve that uncommitted output;
            # the verified prior checkpoint remains the sole resume authority.
            orphan = run / (checkpoint.name + f".uncommitted-{time.time_ns()}")
            checkpoint.rename(orphan)
        temp = run / (checkpoint.name + f".partial-{os.getpid()}")
        temp.mkdir()
        model.eval()
        model.save_pretrained(temp / "model", safe_serialization=True)
        tokenizer.save_pretrained(temp / "model")
        model.train()
        # Validation loss uses held-out family split, with actual scored-label count.
        val_loss_sum, val_n = 0.0, 0
        model.eval()
        with torch.no_grad():
            for i in range(0, len(val_chunks), 8):
                batch = val_chunks[i:i + 8]
                x, mask, labels, n = _make_batch(batch, tokenizer.pad_token_id or tokenizer.eos_token_id,
                                                  "cuda")
                with torch.autocast("cuda", dtype=torch.bfloat16):
                    out = model(input_ids=x, attention_mask=mask, labels=labels)
                val_loss_sum += float(out.loss) * n
                val_n += n
        model.train()
        active_seconds = elapsed_prior + time.monotonic() - gpu_start
        state = {
            "signature": signature, "optimizer": optimizer.state_dict(),
            "order": order, "cursor": cursor, "pending_seq": pending_seq, "pending_source": pending_source,
            "source_exposures": source_exposures,
            "order_rng": order_rng.bit_generator.state,
            "consumed_prediction_tokens": consumed, "optimizer_updates": update,
            "gpu_active_seconds": active_seconds, "torch_rng": torch.get_rng_state(),
            "cuda_rng": torch.cuda.get_rng_state_all(), "numpy_rng": np.random.get_state(),
            "python_rng": random.getstate(),
        }
        state_path = temp / "trainer_state.pt"
        torch.save(state, state_path)
        receipt_out = {
            "run_signature": signature, "condition": condition, "seed": seed,
            "pass_marker": pass_mark, "prediction_tokens": consumed,
            "checkpoint_label": checkpoint_labels.get(pass_mark, f"pass-{pass_mark:02d}"),
            "optimizer_updates": update, "validation_prediction_tokens": val_n,
            "validation_loss": val_loss_sum / max(1, val_n), "gradient_norm_last_update": last_grad_norm,
            "gpu": gpu_name, "gpu_active_seconds": active_seconds,
            "tokenizer_load_seconds": tokenizer_load_seconds,
            "model_load_seconds": model_load_seconds,
            "model_revision": revision, "precision": identity["precision"],
            "checkpoint_token_target": budgets[pass_mark],
        }
        _atomic_json(temp / "receipt.json", receipt_out)
        _atomic_json(run / "source_token_exposures.json", source_exposures)
        temp.rename(checkpoint)
        hashes = {str(p.relative_to(checkpoint)): _sha256_file(p)
                  for p in checkpoint.rglob("*") if p.is_file()}
        _atomic_json(latest_path, {"signature": signature, "checkpoint": checkpoint.name, "hashes": hashes,
                                   "trainer_state_path": "trainer_state.pt",
                                   "trainer_state_sha256": hashes["trainer_state.pt"]})
        # Modal wrapper commits the mounted Volume after this returns.
        _atomic_json(run / "checkpoint_index.json", {"latest": checkpoint.name,
            "pass_markers": completed_budgets + [pass_mark],
            "checkpoint_labels": {str(k): checkpoint_labels.get(k, f"pass-{k:02d}")
                                  for k in completed_budgets + [pass_mark]}})
        if on_checkpoint:
            on_checkpoint()

    last_grad_norm = None
    optimizer.zero_grad(set_to_none=True)
    tokens_in_update = 0
    loss_sum = 0.0
    while consumed < total_tokens:
        remaining_total = total_tokens - consumed
        next_boundary = min((budgets[p] for p in budgets if budgets[p] > consumed), default=total_tokens)
        need = min(effective_batch - tokens_in_update, remaining_total, next_boundary - consumed)
        micro = []
        micro_pred = 0
        micro_target = min(need, micro_batch)
        while micro_pred < micro_target:
            seq, source_id = next_chunk()
            pred = len(seq) - 1
            take = min(pred, micro_target - micro_pred)
            if take > 0:
                micro.append((seq[:take + 1], take, source_id))
                micro_pred += take
                if take < pred:
                    pending_seq = seq[take:]
                    pending_source = source_id
        xs = [x[0] for x in micro]
        x, mask, labels, actual = _make_batch(xs, tokenizer.pad_token_id or tokenizer.eos_token_id,
                                              "cuda", max_prediction_tokens=micro_pred)
        if actual != micro_pred:
            raise AssertionError(f"prediction token drift: {actual} != {micro_pred}")
        if tokens_in_update == 0:
            next_update = update + 1
            if next_update <= warmup_updates:
                scheduled_lr = lr * next_update / max(1, warmup_updates)
            else:
                progress = min(1.0, (next_update - warmup_updates) / max(1, target_updates - warmup_updates))
                scheduled_lr = lr * 0.5 * (1 + math.cos(math.pi * progress))
            for group in optimizer.param_groups:
                group["lr"] = scheduled_lr
            if aegis_adapter is not None:
                # Caller-owned schedule is applied first; AEGIS receives one
                # begin boundary before any forward contributing to this update.
                aegis_adapter.begin_update(next_update, current_loss=None)
        for _, exposure, source_id in micro:
            key = str(source_id)
            source_exposures[key] = source_exposures.get(key, 0) + exposure
        with torch.autocast("cuda", dtype=torch.bfloat16):
            out = model(input_ids=x, attention_mask=mask, labels=labels)
            loss = out.loss
        # Accumulate summed token loss so each optimizer update is normalized by
        # the same exact prediction-token count, including a partial final update.
        (loss * actual).backward()
        loss_sum += float(loss.detach()) * actual
        tokens_in_update += actual
        consumed += actual
        if tokens_in_update >= effective_batch or consumed in budgets.values() or consumed == total_tokens:
            for param in model.parameters():
                if param.grad is not None:
                    param.grad.div_(tokens_in_update)
            grad = torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            last_grad_norm = float(grad)
            update_loss = loss_sum / max(1, tokens_in_update)
            if aegis_adapter is not None:
                aegis_adapter.before_optimizer_step(loss=update_loss, grad_norm=last_grad_norm)
            update += 1
            optimizer.step()
            if aegis_adapter is not None:
                aegis_adapter.after_optimizer_step(update, loss=update_loss, grad_norm=last_grad_norm)
            optimizer.zero_grad(set_to_none=True)
            with train_log.open("a", encoding="utf-8") as log:
                log.write(json.dumps({"condition": condition, "seed": seed, "optimizer_update": update,
                    "prediction_tokens": consumed, "effective_batch_prediction_tokens": tokens_in_update,
                    "mean_train_loss": update_loss, "gradient_norm": last_grad_norm,
                    "learning_rate": scheduled_lr}, ensure_ascii=False) + "\n")
            tokens_in_update = 0; loss_sum = 0.0
        reached = [p for p in budgets if budgets[p] <= consumed and p not in completed_budgets]
        for p in sorted(reached):
            save_checkpoint(p)
            completed_budgets.append(p)
            if hasattr(torch.cuda, "empty_cache"):
                torch.cuda.empty_cache()
    expected_budgets = sorted(marker for marker, target in budgets.items() if target <= total_tokens)
    if completed_budgets != expected_budgets:
        raise RuntimeError(f"Missing checkpoint budgets: completed {completed_budgets}, expected {expected_budgets}")
    if aegis_adapter is not None:
        aegis_adapter.close()
    return {"condition": condition, "seed": seed, "signature": signature,
            "prediction_tokens": consumed, "optimizer_updates": update,
            "checkpoint_passes": completed_budgets, "gpu_active_seconds": elapsed_prior + time.monotonic() - gpu_start,
            "gpu_active_hours_estimate": (elapsed_prior + time.monotonic() - gpu_start) / 3600,
            "tokenizer_load_seconds": tokenizer_load_seconds, "model_load_seconds": model_load_seconds,
            "loaded_model_revision": resolved_revision or revision}
