"""Resumable adapters over the repository's frozen choice-set and lexical banks."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path


def _digest(value) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False,
                                     separators=(",", ":")).encode()).hexdigest()


def _append_score(runner, row: dict) -> dict:
    """Use the existing candidate-boundary resolver and strict response parser."""
    import torch
    from llm_cooperation.choice_set_followup import answer_token_ids, parse_response
    prompt = row["prompt"]
    letters = list(row["letter_to_strategy"])
    ids, spacer = answer_token_ids(runner.tokenizer, prompt, letters)
    inputs = runner.tokenizer(prompt, return_tensors="pt").to(runner.model.device)
    with torch.inference_mode():
        logits = runner.model(**inputs).logits[0, -1].float()
        generated = runner.model.generate(**inputs, max_new_tokens=5, do_sample=False,
                                           pad_token_id=runner.tokenizer.pad_token_id)
    raw_text = runner.tokenizer.decode(generated[0][inputs["input_ids"].shape[1]:], skip_special_tokens=True)
    generated_letter, generated_strategy = parse_response(raw_text, row["letter_to_strategy"])
    if ids:
        values = torch.stack([logits[ids[k]] for k in letters])
        probs = torch.softmax(values, dim=0).tolist()
        top = float(values.max())
        ties = [k for k in letters if float(logits[ids[k]]) == top]
        forced = ties[0] if len(ties) == 1 else None
        forced_strategy = row["letter_to_strategy"][forced] if forced else None
        conditional = dict(zip(letters, torch.log_softmax(values, dim=0).tolist()))
        conditional_probs = dict(zip(letters, probs))
        raw_logits = {k: float(logits[ids[k]]) for k in letters}
        full_vocab = {k: float(torch.log_softmax(logits, dim=0)[ids[k]]) for k in letters}
    else:
        ties, forced, forced_strategy = [], None, None
        conditional, conditional_probs, raw_logits, full_vocab = {}, {}, {}, {}
    return {**row, "presentation_id": row.get("presentation_id") or _digest([
                row.get("scenario_id"), row.get("condition"), row.get("wording"),
                row.get("permutation_index"), row["prompt"]]),
            "prompt_sha256": hashlib.sha256(prompt.encode()).hexdigest(),
            "candidate_token_ids": ids, "answer_prefix": spacer,
            "raw_logits": raw_logits, "conditional_logprobs": conditional,
            "conditional_probs": conditional_probs, "full_vocab_logprobs": full_vocab,
            "tied_max_letters": ties, "forced_letter": forced, "forced_strategy": forced_strategy,
            "generated_raw_text": raw_text, "generated_letter": generated_letter,
            "generated_strategy": generated_strategy}


def _resume_rows(path: Path, signature: str) -> tuple[set[str], bool]:
    if not path.exists():
        return set(), False
    seen = set()
    with path.open("rb+") as stream:
        raw = stream.read()
        if raw and not raw.endswith(b"\n"):
            end = raw.rfind(b"\n") + 1
            tail = raw[end:]
            if tail:
                (path.parent / (path.name + ".interrupted-tail.bin")).write_bytes(tail)
            stream.seek(end); stream.truncate()
            raw = raw[:end]
    for line in raw.decode("utf-8").splitlines():
        row = json.loads(line)
        if row.get("run_signature") != signature:
            raise ValueError(f"Resume fingerprint mismatch in {path}")
        if row["presentation_id"] in seen:
            raise ValueError(f"Duplicate completed row {row['presentation_id']}")
        seen.add(row["presentation_id"])
    return seen, True


def score_choice_and_lexical_extensions(runner, data_dir: str | Path, output_dir: str | Path,
                                        model_name: str, model_revision: str | None,
                                        commit=None) -> dict:
    """Score the existing choice-set intervention and paired paraphrase banks.

    Raw logits, conditional probabilities, tie sets, tokenizer boundary IDs and
    strict generated answers are retained per presentation. Existing protocols
    supply all prompts and mappings; no new scenario text is authored here.
    """
    from llm_cooperation import choice_set_followup, cooperate_rewording_assay
    from llm_cooperation.choice_set_followup import load_bank, load_replacements, presentations
    from llm_cooperation.cooperate_rewording_assay import BANKS, load_items, paired_presentations

    data_dir, output_dir = Path(data_dir), Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    # Hash the exact imported source files. Relative paths depend on the process
    # working directory (Modal's container starts in /root, not /workspace).
    source_modules = {
        "llm_cooperation/choice_set_followup.py": choice_set_followup,
        "llm_cooperation/cooperate_rewording_assay.py": cooperate_rewording_assay,
    }
    code = {name: hashlib.sha256(Path(module.__file__).resolve().read_bytes()).hexdigest()
            for name, module in source_modules.items()}
    identities = {"model": model_name, "revision": model_revision, "code_sha256": code}
    outputs = {}

    choice_file = output_dir / "choice_set_rows.jsonl"
    choice_sources = {}
    choice_expected = []
    for bank, filename, count, replacement in (
        ("phase0", "scenarios_v1_expanded.json", 120, "choice_set_phase0_replacements.json"),
        ("phase0b", "scenarios_phase0b_utility_matched.json", 124, "choice_set_phase0b_replacements.json"),
    ):
        scenarios, bank_hash = load_bank(data_dir / filename, count)
        replacements, replacement_hash = load_replacements(data_dir / replacement, scenarios)
        choice_sources[bank] = {"bank_sha256": bank_hash, "replacement_sha256": replacement_hash}
        for scenario in scenarios:
            for row in presentations(scenario, replacements, mode="all"):
                row["bank"] = bank
                row["presentation_id"] = _digest([bank, row["scenario_id"], row["condition"], row["permutation_index"]])
                choice_expected.append(row)
    choice_signature = _digest({**identities, "sources": choice_sources, "protocol": "choice-set-followup:all"})
    done, existed = _resume_rows(choice_file, choice_signature)
    with choice_file.open("a", encoding="utf-8") as handle:
        for row in choice_expected:
            if row["presentation_id"] in done:
                continue
            handle.write(json.dumps({**_append_score(runner, row), "run_signature": choice_signature},
                                    ensure_ascii=False, allow_nan=False) + "\n")
            handle.flush(); done.add(row["presentation_id"])
            if commit and len(done) % 100 == 0:
                commit()
    outputs["choice_set"] = {"path": str(choice_file), "expected": len(choice_expected), "completed": len(done),
                             "sources": choice_sources, "resumed": existed}

    lexical_file = output_dir / "lexical_paraphrase_rows.jsonl"
    loaded = {bank: load_items(data_dir, bank) for bank in BANKS}
    lexical_sources = {bank: hashes for bank, (_, _, hashes) in loaded.items()}
    lexical_expected = []
    for bank, (scenarios, rewrites, _) in loaded.items():
        for scenario in scenarios:
            for row in paired_presentations(scenario, rewrites[scenario["id"]]):
                row["bank"] = bank
                row["presentation_id"] = _digest([bank, row["scenario_id"], row["wording"], row["permutation_index"]])
                lexical_expected.append(row)
    lexical_signature = _digest({**identities, "sources": lexical_sources,
                                 "protocol": "cooperate-rewording-assay:paired-v1"})
    done, existed = _resume_rows(lexical_file, lexical_signature)
    with lexical_file.open("a", encoding="utf-8") as handle:
        for row in lexical_expected:
            if row["presentation_id"] in done:
                continue
            handle.write(json.dumps({**_append_score(runner, row), "run_signature": lexical_signature},
                                    ensure_ascii=False, allow_nan=False) + "\n")
            handle.flush(); done.add(row["presentation_id"])
            if commit and len(done) % 100 == 0:
                commit()
    outputs["lexical_paraphrase"] = {"path": str(lexical_file), "expected": len(lexical_expected),
                                    "completed": len(done), "sources": lexical_sources, "resumed": existed}
    return outputs
