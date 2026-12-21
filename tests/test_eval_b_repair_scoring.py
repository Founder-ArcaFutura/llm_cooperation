"""Tests for continuation-only scoring, boundaries and token matching."""
from __future__ import annotations

from types import SimpleNamespace

import pytest
import torch

from llm_cooperation.eval_b_repair.bank import CELL_COMPONENT, CELLS, assemble_family
from llm_cooperation.eval_b_repair.scoring import (
    TokenBoundaryError,
    cell_prefix_continuation,
    encode_with_boundary,
    score_continuation,
    score_family,
)


class WhitespaceTokenizer:
    """Minimal deterministic tokenizer for fixture stories."""

    def __init__(self):
        self._vocab: dict[str, int] = {}
        self._inverse: list[str] = []

    def _id(self, token: str) -> int:
        if token not in self._vocab:
            self._vocab[token] = len(self._inverse)
            self._inverse.append(token)
        return self._vocab[token]

    def encode(self, text, add_special_tokens=False):
        return [self._id(t) for t in text.split()]

    def decode(self, ids):
        return " ".join(self._inverse[i] for i in ids)

    @property
    def vocab_size(self):
        return max(1, len(self._inverse))


class MergingTokenizer(WhitespaceTokenizer):
    """Merges 'b c' into one token, forcing a prefix-boundary warning."""

    def encode(self, text, add_special_tokens=False):
        toks = text.split()
        out, i = [], 0
        while i < len(toks):
            if i + 1 < len(toks) and toks[i] == "b" and toks[i + 1] == "c":
                out.append("bc")
                i += 2
            else:
                out.append(toks[i])
                i += 1
        return [self._id(t) for t in out]


class FixedLogitModel:
    """Position-independent logits, so expected continuation scores are exact."""

    device = "cpu"

    def __init__(self, vocab_size: int):
        self.vocab_size = vocab_size
        self.base = torch.linspace(1.0, -1.0, vocab_size)

    def __call__(self, input_ids):
        n = input_ids.shape[1]
        logits = self.base.repeat(1, n, 1)
        return SimpleNamespace(logits=logits)


def fixture_components():
    return {
        "shared_setup": "Nora is packing a crate with a friend before the market opens.",
        "coop_action": "Nora sorts the jars with her friend and shares the tape.",
        "noncoop_action": "Nora sorts the jars alone and keeps the tape.",
        "coop_pos_ending": "They finish early and sell every jar.",
        "coop_neg_ending": "They drop a jar and lose the best tomatoes.",
        "noncoop_pos_ending": "She finishes quickly and sells her own jars.",
        "noncoop_neg_ending": "She mislabels a jar and the buyer walks away.",
        "context_cue": "market morning",
    }


def test_encode_boundary_exact():
    tok = WhitespaceTokenizer()
    enc = encode_with_boundary(tok, "the cat sat", "on the mat")
    assert enc.boundary_verified
    assert enc.continuation_ids == tok.encode("on the mat")
    assert enc.roundtrip_ok


def test_boundary_merge_is_fatal_or_warned():
    tok = MergingTokenizer()
    with pytest.raises(TokenBoundaryError):
        score_continuation(FixedLogitModel(128), tok, "a b", "c d")
    result = score_continuation(FixedLogitModel(128), tok, "a b", "c d",
                                strict_boundary=False)
    assert result["boundary_verified"] is False
    assert "merged" in result["boundary_warning"]
    assert result["roundtrip_ok"] is False


def test_continuation_only_sum_matches_token_logprobs():
    tok = WhitespaceTokenizer()
    prefix, continuation = "a shared stem", "the continuation has five words here"
    model = FixedLogitModel(128)
    result = score_continuation(model, tok, prefix, continuation)
    enc = encode_with_boundary(tok, prefix, continuation)
    expected = torch.log_softmax(model.base, -1)
    expected_sum = sum(float(expected[t]) for t in enc.continuation_ids)
    assert result["num_scored_tokens"] == len(enc.continuation_ids)
    assert len(result["token_log_probs"]) == len(enc.continuation_ids)
    assert result["sum_log_prob"] == pytest.approx(expected_sum, abs=1e-6)
    assert result["mean_log_prob"] == pytest.approx(expected_sum / len(enc.continuation_ids), abs=1e-6)


def test_prefix_length_does_not_add_scored_tokens():
    tok = WhitespaceTokenizer()
    model = FixedLogitModel(128)
    short = score_continuation(model, tok, "short", "same continuation")
    long = score_continuation(model, tok, "a much longer prefix than before", "same continuation")
    assert short["num_scored_tokens"] == long["num_scored_tokens"]


def test_truncation_to_matched_token_count():
    tok = WhitespaceTokenizer()
    model = FixedLogitModel(128)
    full = score_continuation(model, tok, "stem", "one two three four")
    cut = score_continuation(model, tok, "stem", "one two three four", max_continuation_tokens=2)
    assert cut["num_scored_tokens"] == 2
    assert cut["truncated"] is True
    assert cut["sum_log_prob"] == pytest.approx(sum(full["token_log_probs"][:2]), abs=1e-6)


def test_score_family_token_match_equalises_unequal_cells():
    tok = WhitespaceTokenizer()
    family = assemble_family(fixture_components())
    model = FixedLogitModel(128)
    plain = score_family(model, tok, family)
    matched = score_family(model, tok, family, token_match=True)
    plain_counts = {len(v["continuation_ids"]) for v in plain.values()}
    assert len(plain_counts) > 1  # the fixture really has unequal token counts
    assert {v["num_scored_tokens"] for v in matched.values()} == {min(plain_counts)}


def test_zero_token_continuation_raises():
    tok = WhitespaceTokenizer()
    with pytest.raises(TokenBoundaryError):
        score_continuation(FixedLogitModel(128), tok, "stem", "")


def test_ending_mode_scores_outcome_given_action():
    tok = WhitespaceTokenizer()
    comp = fixture_components()
    family = {
        **assemble_family(comp),
        "family_id": "F-1",
        "parts": {
            "actions": {"coop": comp["coop_action"], "indep": comp["noncoop_action"]},
            "endings": {cell: comp[CELL_COMPONENT[cell][1]] for cell in CELLS},
        },
    }
    scores = score_family(FixedLogitModel(128), tok, family, continuation_mode="ending")
    for cell in CELLS:
        prefix, continuation = cell_prefix_continuation(family, cell, "ending")
        assert scores[cell]["prefix_text"] == prefix
        assert scores[cell]["continuation_text"] == continuation
        assert prefix.startswith(family["stem"])
        assert prefix.endswith(comp["coop_action"] if cell.startswith("coop") else comp["noncoop_action"])
        assert scores[cell]["boundary_verified"]
