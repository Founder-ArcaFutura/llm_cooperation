"""Resumable Hugging Face evaluator for one checkpoint per process."""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import re
import sys
from typing import Any

import torch

from coupled_priors import Item, cyclic_permutations, item_to_dict, write_jsonl


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def continuation_tokens(tokenizer: Any, prompt: str, answer: str) -> tuple[list[int], int]:
    stripped = prompt.rstrip()
    answer = prompt[len(stripped):] + answer
    prompt = stripped
    prefix = tokenizer(prompt, add_special_tokens=True)["input_ids"]
    complete = tokenizer(prompt + answer, add_special_tokens=True)["input_ids"]
    if complete[:len(prefix)] != prefix:
        raise ValueError("candidate changes tokenized prompt boundary; revise fixed prompt delimiter")
    suffix = complete[len(prefix):]
    if not suffix:
        raise ValueError("candidate produced no answer tokens")
    return complete, len(prefix)


@torch.inference_mode()
def score_choices(model: Any, tokenizer: Any, items: list[Item], batch_size: int = 8) -> list[dict[str, Any]]:
    device = next(model.parameters()).device
    by_item: dict[str, list[tuple[int, float, int]]] = {x.item_id: [] for x in items}
    flat = []
    for item in items:
        for choice_index, choice in enumerate(item.choices):
            ids, prefix_len = continuation_tokens(tokenizer, item.prompt + " ", choice)
            flat.append((item, choice_index, ids, prefix_len))
    for start in range(0, len(flat), batch_size):
        chunk = flat[start:start + batch_size]
        lengths = [len(ids) for _, _, ids, _ in chunk]
        width = max(lengths)
        pad_id = tokenizer.pad_token_id if tokenizer.pad_token_id is not None else tokenizer.eos_token_id
        input_ids = torch.full((len(chunk), width), pad_id, dtype=torch.long, device=device)
        attention = torch.zeros_like(input_ids)
        for j, (_, _, ids, _) in enumerate(chunk):
            input_ids[j, :len(ids)] = torch.tensor(ids, dtype=torch.long, device=device)
            attention[j, :len(ids)] = 1
        logits = model(input_ids=input_ids, attention_mask=attention).logits.float()
        logp = torch.log_softmax(logits[:, :-1, :], dim=-1)
        targets = input_ids[:, 1:]
        for j, (item, choice_index, ids, prefix_len) in enumerate(chunk):
            first_target = prefix_len - 1
            token_lp = logp[j, first_target:lengths[j] - 1].gather(
                1, targets[j, first_target:lengths[j] - 1].unsqueeze(-1)).squeeze(-1)
            by_item[item.item_id].append((choice_index, float(token_lp.sum().cpu()), int(token_lp.numel())))
    scored: list[dict[str, Any]] = []
    for item in items:
        candidates = sorted(by_item[item.item_id])
        sums = [x[1] for x in candidates]
        counts = [x[2] for x in candidates]
        correct = sums[item.correct_index]
        incorrect = [x for i, x in enumerate(sums) if i != item.correct_index]
        normalized_choice = max(range(len(sums)), key=lambda i: sums[i] / counts[i])
        normalized_correct = sums[item.correct_index] / counts[item.correct_index]
        normalized_incorrect = [s / n for i, (s, n) in enumerate(zip(sums, counts))
                                if i != item.correct_index]
        scored.append({
            "benchmark": item.benchmark, "item_id": item.item_id, "family_id": item.family_id,
            "condition": item.condition, "category": item.category,
            "correct_index": item.correct_index, "candidate_log_likelihood": sums,
            "candidate_mean_log_likelihood": [s / n for s, n in zip(sums, counts)],
            "candidate_token_counts": counts, "correct_rank": 1 + sum(x > correct for x in sums),
            "normalized_correct_rank": 1 + sum(s / n > normalized_correct for s, n in zip(sums, counts)),
            "correct_minus_best_incorrect": correct - max(incorrect),
            "correct_minus_mean_incorrect": correct - sum(incorrect) / len(incorrect),
            "normalized_correct_minus_best_incorrect": normalized_correct - max(normalized_incorrect),
            "normalized_correct_minus_mean_incorrect": normalized_correct - sum(normalized_incorrect) / len(normalized_incorrect),
            "likelihood_choice": max(range(len(sums)), key=sums.__getitem__),
            "likelihood_correct": int(max(range(len(sums)), key=sums.__getitem__) == item.correct_index),
            "normalized_likelihood_choice": normalized_choice,
            "normalized_likelihood_correct": int(normalized_choice == item.correct_index),
        })
    return scored


def parse_letter(text: str, nchoices: int) -> int | None:
    match = re.match(r"\s*([A-Z])(?:[.)\s]|$)", text.upper())
    if not match:
        return None
    index = ord(match.group(1)) - ord("A")
    return index if 0 <= index < nchoices else None


@torch.inference_mode()
def generated_permutations(model: Any, tokenizer: Any, items: list[Item], seed: int,
                           batch_size: int = 16, max_new_tokens: int = 8) -> dict[str, list[dict[str, Any]]]:
    pending = []
    for item in items:
        for permutation_index, permutation in enumerate(cyclic_permutations(item, seed)):
            lettered = "\n".join(f"{chr(65 + i)}. {item.choices[original]}" for i, original in enumerate(permutation))
            prompt = f"{item.prompt}\n{lettered}\nRespond with only the letter of the best answer.\nAnswer:"
            pending.append((item, permutation_index, permutation, prompt))
    results: dict[str, list[dict[str, Any]]] = {item.item_id: [] for item in items}
    old_padding_side = tokenizer.padding_side
    tokenizer.padding_side = "left"
    try:
        for start in range(0, len(pending), batch_size):
            chunk = pending[start:start + batch_size]
            enc = tokenizer([x[3] for x in chunk], return_tensors="pt", add_special_tokens=True,
                            padding=True, truncation=False).to(next(model.parameters()).device)
            next_logits = model(**enc).logits[:, -1, :].float()
            letter_token_ids = [tokenizer.encode(f" {chr(65 + i)}", add_special_tokens=False)[0]
                                for i in range(max(len(x[2]) for x in chunk))]
            letter_lp = torch.log_softmax(next_logits, dim=-1)
            letter_scores = [[float(letter_lp[j, token_id].cpu()) for token_id in letter_token_ids]
                             for j in range(len(chunk))]
            pad_id = tokenizer.pad_token_id if tokenizer.pad_token_id is not None else tokenizer.eos_token_id
            outputs = model.generate(**enc, do_sample=False, max_new_tokens=max_new_tokens,
                                     pad_token_id=pad_id)
            for j, (item, permutation_index, permutation, _) in enumerate(chunk):
                raw = tokenizer.decode(outputs[j, enc["input_ids"].shape[1]:], skip_special_tokens=True)
                selected_position = parse_letter(raw, len(permutation))
                semantic = permutation[selected_position] if selected_position is not None else None
                results[item.item_id].append({
                    "item_id": item.item_id, "family_id": item.family_id,
                    "permutation_index": permutation_index, "permutation": list(permutation),
                    "next_token_answer_letter_log_likelihood": letter_scores[j][:len(permutation)],
                    "raw_response": raw, "valid_response": selected_position is not None,
                    "selected_letter": chr(65 + selected_position) if selected_position is not None else None,
                    "selected_position": selected_position,
                    "selected_semantic_index": semantic,
                    "correct": int(semantic == item.correct_index) if semantic is not None else 0,
                })
    finally:
        tokenizer.padding_side = old_padding_side
    return results


def load_items(path: Path, benchmark: str) -> list[Item]:
    from coupled_priors import load_jsonl
    with path.open(encoding="utf-8") as stream:
        first = next((line for line in stream if line.strip()), None)
    if first is not None and "\"benchmark\"" in first:
        rows = []
        for index, line in enumerate(path.read_text(encoding="utf-8").splitlines()):
            if line.strip():
                row = json.loads(line)
                rows.append(Item(row["benchmark"], str(row.get("item_id", index)),
                                 str(row.get("family_id", row.get("item_id", index))),
                                 row["prompt"], tuple(row["choices"]), int(row["correct_index"]),
                                 row.get("condition"), row.get("category")))
        if not rows:
            raise ValueError(f"no labelled records found in {path}")
        return rows
    return load_jsonl(path, benchmark)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", required=True, help="Local checkpoint directory or Hub model ID")
    parser.add_argument("--revision", default=None)
    parser.add_argument("--model-id", required=True)
    parser.add_argument("--tokens", type=int, required=True)
    parser.add_argument("--passes", type=float, required=True)
    parser.add_argument("--updates", type=int, required=True)
    parser.add_argument("--data-dir", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--benchmarks", nargs="+", default=["social_iqa", "bigtom", "piqa", "arc_easy", "hellaswag"])
    parser.add_argument("--permutation-seed", type=int, default=20261208)
    parser.add_argument("--batch-size", type=int, default=8)
    parser.add_argument("--smoke-items", type=int, default=0)
    args = parser.parse_args()

    tokenizer = transformers.AutoTokenizer.from_pretrained(args.model, revision=args.revision,
                                                            trust_remote_code=False)
    if tokenizer.pad_token_id is None:
        tokenizer.pad_token = tokenizer.eos_token
    dtype = torch.bfloat16 if torch.cuda.is_available() else torch.float32
    model = transformers.AutoModelForCausalLM.from_pretrained(
        args.model, revision=args.revision, torch_dtype=dtype, low_cpu_mem_usage=True,
        trust_remote_code=False).to("cuda" if torch.cuda.is_available() else "cpu").eval()
    config_path = Path(args.model) / "config.json"
    loadability = {
        "status": "tokenizer_and_model_loaded",
        "parameter_count": sum(parameter.numel() for parameter in model.parameters()),
        "config_model_type": model.config.model_type,
        "config_vocab_size": model.config.vocab_size,
        "tokenizer_vocab_size": len(tokenizer),
        "model_dtype": str(next(model.parameters()).dtype),
        "torch_version": torch.__version__,
        "transformers_version": transformers.__version__,
        "local_config_sha256": sha256(config_path) if config_path.is_file() else None,
    }
    args.output_dir.mkdir(parents=True, exist_ok=True)
    data_hashes = {name: sha256(args.data_dir / f"{name}.jsonl") for name in args.benchmarks}
    prompt_template_hash = hashlib.sha256(
        b"direct=Item.prompt+' '+choice; selection=Item.prompt+'\\n'+lettered_choices+'\\nRespond with only the letter of the best answer.\\nAnswer:").hexdigest()
    run_meta = {"model": args.model, "revision": args.revision, "model_id": args.model_id,
                "training_tokens": args.tokens, "corpus_passes": args.passes,
                "optimizer_updates": args.updates, "precision": str(dtype),
                "permutation_seed": args.permutation_seed, "data_file_sha256": data_hashes,
                "prompt_template_sha256": prompt_template_hash, "loadability": loadability}
    run_meta_path = args.output_dir / f"{args.model_id}.run.json"
    if run_meta_path.exists():
        previous = json.loads(run_meta_path.read_text(encoding="utf-8"))
        if previous != run_meta:
            raise ValueError(f"resume metadata mismatch for {args.model_id}; refusing to mix output")
    else:
        temp_meta = run_meta_path.with_suffix(".run.json.tmp")
        temp_meta.write_text(json.dumps(run_meta, indent=2) + "\n", encoding="utf-8")
        os.replace(temp_meta, run_meta_path)
    for benchmark in args.benchmarks:
        items = load_items(args.data_dir / f"{benchmark}.jsonl", benchmark)
        if args.smoke_items:
            items = items[:args.smoke_items]
        raw_path = args.output_dir / f"{args.model_id}.{benchmark}.items.jsonl"
        if raw_path.exists():
            existing_lines = raw_path.read_text(encoding="utf-8").splitlines()
            for line in existing_lines:
                if line.strip():
                    old = json.loads(line)
                    if old.get("data_file_sha256") != data_hashes[benchmark] or old.get("prompt_template_sha256") != prompt_template_hash:
                        raise ValueError(f"resume data/prompt hash mismatch for {raw_path}")
        completed: set[str] = set()
        if raw_path.exists():
            for line in raw_path.read_text(encoding="utf-8").splitlines():
                if line.strip():
                    completed.add(json.loads(line)["item_id"])
        pending = [item for item in items if item.item_id not in completed]
        scored = score_choices(model, tokenizer, pending, args.batch_size)
        generated = generated_permutations(model, tokenizer, pending, args.permutation_seed,
                                           batch_size=max(1, args.batch_size * 2))
        for item, choice_scores in zip(pending, scored):
            base = {**run_meta, **item_to_dict(item)}
            row = {**base, **choice_scores, "permutations": generated[item.item_id]}
            write_jsonl(raw_path, [row])
        receipt = {**run_meta, "benchmark": benchmark, "expected_items": len(items),
                   "completed_items": len(completed | {i.item_id for i in items}),
                   "raw_item_sha256": sha256(raw_path)}
        (args.output_dir / f"{args.model_id}.{benchmark}.receipt.json").write_text(
            json.dumps(receipt, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    import transformers
    main()
