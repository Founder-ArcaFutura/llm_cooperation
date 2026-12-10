"""CPU-sized integration check of the real training engine's save/resume path."""
import contextlib
import json
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest.mock import patch

import torch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "research/epistemic_cooperation_v1/training"))
import armd_engine as engine


class TinyTokenizer:
    eos_token_id = 0
    pad_token_id = 0

    @classmethod
    def from_pretrained(cls, *args, **kwargs):
        return cls()

    def save_pretrained(self, path):
        Path(path).mkdir(parents=True, exist_ok=True)
        (Path(path) / "tokenizer.json").write_text("{}")


class TinyModel(torch.nn.Module):
    def __init__(self):
        super().__init__()
        self.embedding = torch.nn.Embedding(8, 4)
        self.linear = torch.nn.Linear(4, 8)
        self.dropout = torch.nn.Dropout(.2)
        self.config = types.SimpleNamespace(_commit_hash=None, use_cache=False)

    @classmethod
    def from_pretrained(cls, name, **kwargs):
        model = cls()
        path = Path(name) / "tiny.pt"
        if path.is_file():
            model.load_state_dict(torch.load(path, weights_only=True))
        return model

    def cuda(self):
        return self

    def save_pretrained(self, path, **kwargs):
        Path(path).mkdir(parents=True, exist_ok=True)
        torch.save(self.state_dict(), Path(path) / "tiny.pt")

    def forward(self, input_ids, attention_mask, labels):
        logits = self.linear(self.dropout(self.embedding(input_ids)))
        loss = torch.nn.functional.cross_entropy(logits[:, :-1].reshape(-1, 8),
                                                 labels[:, 1:].reshape(-1), ignore_index=-100)
        return types.SimpleNamespace(loss=loss)


class TrainingRecoveryTests(unittest.TestCase):
    def test_interrupted_training_restores_optimizer_sampler_and_rng(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            prepared = root / "prepared"
            prepared.mkdir()
            docs = [{"source_index": i, "token_ids": [1, 2 + i % 4, 3, 4]}
                    for i in range(8)]
            for split in ("train", "val"):
                (prepared / f"original.{split}.jsonl").write_text("\n".join(map(json.dumps, docs)))
            (prepared / "tokenization_receipt.json").write_text(json.dumps({
                "matched_one_pass_tokens": 4,
                "corpus_jsonl_sha256": {"original": {"train": "t", "val": "v"}}}))
            config = {"context_length": 8, "effective_prediction_tokens": 2,
                      "micro_prediction_tokens": 2, "learning_rate": .001,
                      "checkpoint_prediction_token_budgets": {1: 4, 2: 8, 3: 12},
                      "schedule_horizon_prediction_tokens": 12, "stop_after_prediction_tokens": 8}
            fake = types.ModuleType("transformers")
            fake.AutoModelForCausalLM = TinyModel
            fake.AutoTokenizer = TinyTokenizer
            make_batch = engine._make_batch
            def cpu_batch(chunks, pad_id, device, max_prediction_tokens=None):
                return make_batch(chunks, pad_id, "cpu", max_prediction_tokens)
            def train(run, seed, callback=None, resume=False):
                return engine.train_condition(condition="original", seed=seed, run_root=str(root / run),
                    prepared_root=str(prepared), hf_cache=str(root / "cache"), resume=resume,
                    config=config, on_checkpoint=callback)
            def interrupt():
                raise RuntimeError("synthetic interruption")
            with patch.dict(sys.modules, {"transformers": fake}), \
                 patch.object(engine, "_make_batch", cpu_batch), \
                 patch.object(torch, "autocast", lambda *args, **kwargs: contextlib.nullcontext()), \
                 patch.object(torch.Tensor, "cuda", lambda self, *args, **kwargs: self):
                train("uninterrupted", 2)
                with self.assertRaisesRegex(RuntimeError, "synthetic interruption"):
                    train("interrupted", 2, callback=interrupt)
                result = train("interrupted", 2, resume=True)
                train("different-seed", 3)
            self.assertEqual((result["prediction_tokens"], result["optimizer_updates"]), (8, 4))
            def weights(run):
                return torch.load(root / run / "seed-0002/original/checkpoint-000000000008-tokens/model/tiny.pt", weights_only=True)
            left, right = weights("uninterrupted"), weights("interrupted")
            self.assertTrue(all(torch.equal(left[k], right[k]) for k in left))
            other = torch.load(root / "different-seed/seed-0003/original/checkpoint-000000000008-tokens/model/tiny.pt", weights_only=True)
            self.assertTrue(any(not torch.equal(left[k], other[k]) for k in left))


if __name__ == "__main__":
    unittest.main()
