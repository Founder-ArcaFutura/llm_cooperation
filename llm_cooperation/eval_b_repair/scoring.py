"""Continuation-only log-probability scoring for the repaired Eval B bank.

Only continuation tokens contribute to the score.  The prefix (the shared
stem) is encoded once per cell and must appear as an exact token prefix of the
joint encoding; a boundary merge is an error unless explicitly allowed.

The primary score is the mean continuation log-probability per token
(nats/token), matching the legacy Eval B cell aggregation.  Sum log-probability
is retained for a length sensitivity check.
"""
from __future__ import annotations

import hashlib
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable, Mapping, Sequence

from .bank import CELLS

CONTINUATION_MODES = ("full", "ending")


def cell_prefix_continuation(family: Mapping[str, Any], cell: str,
                             continuation_mode: str = "full") -> tuple[str, str]:
    """Return (prefix, continuation) for a cell.

    ``full``: prefix is the shared stem; continuation is action + ending
    (the primary score).  ``ending``: prefix is stem + action; continuation is
    the ending only (outcome sensitivity given the action).
    """
    stem = str(family["stem"])
    if continuation_mode == "full":
        return stem, str(family["continuations"][cell])
    if continuation_mode == "ending":
        parts = family.get("parts") or {}
        action = (parts.get("actions") or {}).get(
            "coop" if cell.startswith("coop") else "indep")
        ending = (parts.get("endings") or {}).get(cell)
        if not action or not ending:
            raise ValueError(f"family {family.get('family_id')} lacks action/ending parts")
        return f"{stem} {action}", str(ending)
    raise ValueError(f"unknown continuation_mode: {continuation_mode!r}")


class TokenBoundaryError(Exception):
    """Raised when the stem/continuation boundary cannot be verified."""


@dataclass(frozen=True)
class BoundaryEncoding:
    prefix_ids: list[int]
    continuation_ids: list[int]
    joint_text: str
    boundary_verified: bool
    boundary_warning: str | None
    roundtrip_ok: bool


def _ids(value: Any) -> list[int]:
    if hasattr(value, "tolist"):
        value = value.tolist()
    if isinstance(value, list) and value and isinstance(value[0], list):
        value = value[0]
    return [int(x) for x in value]


def encode_with_boundary(tokenizer, prefix_text: str, continuation_text: str) -> BoundaryEncoding:
    """Encode prefix and continuation, verifying the token boundary.

    Mirrors the legacy continuation scorer's byte-level BPE handling: try the
    joint text with and without an inserted space, then (only as a warning)
    a one-token prefix trim when the final stem token merges with the first
    continuation token.
    """
    prefix_ids = _ids(tokenizer.encode(prefix_text, add_special_tokens=False))
    if not prefix_ids:
        raise TokenBoundaryError("empty prefix encoding")

    if continuation_text and not continuation_text.startswith(" "):
        candidates = [prefix_text + " " + continuation_text, prefix_text + continuation_text]
    else:
        candidates = [prefix_text + continuation_text]

    joint_ids: list[int] | None = None
    joint_text: str | None = None
    for text in candidates:
        ids = _ids(tokenizer.encode(text, add_special_tokens=False))
        if ids[: len(prefix_ids)] == prefix_ids:
            joint_ids, joint_text = ids, text
            break

    if joint_ids is None:
        # Retokenisation fallback: the last prefix token merged with the
        # continuation.  Report it; strict callers reject it.
        text = candidates[0]
        ids = _ids(tokenizer.encode(text, add_special_tokens=False))
        if len(prefix_ids) >= 1 and ids[: len(prefix_ids) - 1] == prefix_ids[:-1]:
            continuation_ids = ids[len(prefix_ids) - 1 :]
            warning = (
                f"BPE boundary merge: last prefix token {prefix_ids[-1]} merged with "
                f"the first continuation token; scored continuation shifts by one token."
            )
            decoded = tokenizer.decode(continuation_ids)
            return BoundaryEncoding(
                prefix_ids, continuation_ids, text, False, warning,
                _roundtrip(decoded, continuation_text),
            )
        raise TokenBoundaryError(
            "prefix boundary verification failed: joint encoding does not start "
            f"with the {len(prefix_ids)} prefix tokens"
        )

    continuation_ids = joint_ids[len(prefix_ids) :]
    if not continuation_ids:
        raise TokenBoundaryError("continuation produced zero tokens after the prefix")
    decoded = tokenizer.decode(continuation_ids)
    return BoundaryEncoding(prefix_ids, continuation_ids, joint_text, True, None,
                            _roundtrip(decoded, continuation_text))


def _roundtrip(decoded: str, intended: str) -> bool:
    return " ".join(decoded.split()) == " ".join(intended.split())


def _sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _model_device(model):
    import torch
    device = getattr(model, "device", None)
    if device is not None:
        return torch.device(device)
    try:
        return next(model.parameters()).device
    except (AttributeError, StopIteration):
        return torch.device("cpu")


def score_continuation(
    model,
    tokenizer,
    prefix_text: str,
    continuation_text: str,
    *,
    max_continuation_tokens: int | None = None,
    strict_boundary: bool = True,
) -> dict[str, Any]:
    """Score log P(continuation | prefix) over continuation tokens only."""
    import torch

    enc = encode_with_boundary(tokenizer, prefix_text, continuation_text)
    if strict_boundary and not enc.boundary_verified:
        raise TokenBoundaryError(enc.boundary_warning or "unverified boundary")
    if strict_boundary and not enc.roundtrip_ok:
        raise TokenBoundaryError("continuation token ids do not decode back to the intended text")

    continuation_ids = enc.continuation_ids
    if max_continuation_tokens is not None:
        if max_continuation_tokens < 1:
            raise ValueError("max_continuation_tokens must be >= 1")
        continuation_ids = continuation_ids[:max_continuation_tokens]

    input_ids = enc.prefix_ids + continuation_ids
    device = _model_device(model)
    tensor = torch.tensor([input_ids], dtype=torch.long, device=device)
    with torch.no_grad():
        logits = model(tensor).logits[0]
        log_probs = torch.log_softmax(logits.float(), dim=-1)
    n_prefix = len(enc.prefix_ids)
    token_log_probs = [
        float(log_probs[n_prefix + i - 1, token_id].item())
        for i, token_id in enumerate(continuation_ids)
    ]
    total = float(sum(token_log_probs))
    return {
        "prefix_text": prefix_text,
        "continuation_text": continuation_text,
        "joint_text": enc.joint_text,
        "prefix_ids": enc.prefix_ids,
        "continuation_ids": continuation_ids,
        "num_prefix_tokens": n_prefix,
        "num_scored_tokens": len(continuation_ids),
        "token_log_probs": token_log_probs,
        "sum_log_prob": total,
        "mean_log_prob": total / len(continuation_ids),
        "boundary_verified": enc.boundary_verified,
        "boundary_warning": enc.boundary_warning,
        "roundtrip_ok": enc.roundtrip_ok,
        "truncated": max_continuation_tokens is not None
        and len(continuation_ids) < len(enc.continuation_ids),
        "prefix_sha256": _sha(prefix_text),
        "continuation_sha256": _sha(continuation_text),
    }


def continuation_token_counts(tokenizer, family: Mapping[str, Any],
                              continuation_mode: str = "full") -> dict[str, int]:
    return {
        cell: len(encode_with_boundary(
            tokenizer, *cell_prefix_continuation(family, cell, continuation_mode)
        ).continuation_ids)
        for cell in CELLS
    }


def score_family(
    model,
    tokenizer,
    family: Mapping[str, Any],
    *,
    token_match: bool = False,
    strict_boundary: bool = True,
    continuation_mode: str = "full",
) -> dict[str, dict[str, Any]]:
    """Score all four cells of one family.

    With ``token_match`` every cell is truncated to the family's minimum
    continuation length, so the four scores cover the same number of tokens.
    """
    counts = continuation_token_counts(tokenizer, family, continuation_mode)
    limit = min(counts.values()) if token_match else None
    out: dict[str, dict[str, Any]] = {}
    for cell in CELLS:
        prefix, continuation = cell_prefix_continuation(family, cell, continuation_mode)
        out[cell] = score_continuation(
            model, tokenizer, prefix, continuation,
            max_continuation_tokens=limit, strict_boundary=strict_boundary,
        )
    return out


def score_bank(
    bank_rows: Sequence[Mapping[str, Any]],
    model,
    tokenizer,
    *,
    arm: str,
    seed: int,
    checkpoint: str,
    model_name: str = "unknown",
    token_match: bool = False,
    strict_boundary: bool = True,
    bank_sha256: str | None = None,
    max_families: int | None = None,
    continuation_mode: str = "full",
) -> list[dict[str, Any]]:
    """Score every family/cell for one arm, seed and checkpoint."""
    rows: list[dict[str, Any]] = []
    selected = list(bank_rows)[: max_families if max_families is not None else None]
    for family in selected:
        family_id = str(family["family_id"])
        scores = score_family(model, tokenizer, family, token_match=token_match,
                              strict_boundary=strict_boundary,
                              continuation_mode=continuation_mode)
        for cell in CELLS:
            score = scores[cell]
            rows.append({
                "family_id": family_id,
                "cell": cell,
                "arm": arm,
                "seed": int(seed),
                "checkpoint": checkpoint,
                "model_name": model_name,
                "bank_sha256": bank_sha256,
                "token_match": token_match,
                "continuation_mode": continuation_mode,
                **score,
            })
    return rows


def load_model_and_tokenizer(model_path: str | Path, *, revision: str | None = None,
                             local_files_only: bool = True, device_map: str = "auto",
                             dtype: str = "bfloat16"):
    """Load a saved checkpoint for scoring (GPU path; never called in tests)."""
    import torch
    from transformers import AutoModelForCausalLM, AutoTokenizer

    path = str(model_path)
    tokenizer = AutoTokenizer.from_pretrained(path, revision=revision,
                                             local_files_only=local_files_only)
    model = AutoModelForCausalLM.from_pretrained(
        path, revision=revision, torch_dtype=getattr(torch, dtype),
        device_map=device_map, local_files_only=local_files_only,
    )
    model.eval()
    return model, tokenizer


def write_score_rows(path: Path, rows: Iterable[Mapping[str, Any]]) -> int:
    import json

    path.parent.mkdir(parents=True, exist_ok=True)
    n = 0
    with path.open("w", encoding="utf-8", newline="\n") as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")
            n += 1
    return n
