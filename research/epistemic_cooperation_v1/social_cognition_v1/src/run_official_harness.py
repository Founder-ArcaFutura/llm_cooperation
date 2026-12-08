"""Run upstream lm-evaluation-harness tasks on one already verified checkpoint."""
from __future__ import annotations

import argparse
import json
from pathlib import Path


TASKS = ["siqa", "piqa", "arc_easy", "hellaswag"]


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--checkpoint", required=True)
    parser.add_argument("--model-id", required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--batch-size", default="auto")
    parser.add_argument("--fewshot", type=int, default=0)
    parser.add_argument("--seed", type=int, default=20261208)
    args = parser.parse_args()

    from lm_eval import simple_evaluate
    args.output_dir.mkdir(parents=True, exist_ok=True)
    results = simple_evaluate(
        model="hf",
        model_args={"pretrained": args.checkpoint, "dtype": "bfloat16",
                    "trust_remote_code": False},
        tasks=TASKS,
        batch_size=args.batch_size,
        num_fewshot=args.fewshot,
        log_samples=True,
        write_out=True,
        seed=args.seed,
    )
    destination = args.output_dir / f"{args.model_id}.official_harness.json"
    destination.write_text(json.dumps(results, indent=2, default=str) + "\n", encoding="utf-8")
    print(json.dumps({"model_id": args.model_id, "tasks": TASKS,
                      "results": results.get("results", {}), "output": str(destination)}, indent=2, default=str))


if __name__ == "__main__":
    main()
