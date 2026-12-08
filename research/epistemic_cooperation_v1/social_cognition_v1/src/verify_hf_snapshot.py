"""Download and hash every remote file at one immutable Hub commit; load one checkpoint."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

from huggingface_hub import HfApi, hf_hub_download


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(4 * 1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--repo-id", required=True)
    parser.add_argument("--repo-type", choices=("model", "dataset"), default="model")
    parser.add_argument("--revision", required=True, help="immutable commit SHA, not a branch name")
    parser.add_argument("--bundle-dir", type=Path, required=True)
    parser.add_argument("--cache-dir", type=Path, required=True, help="Lambda local SSD cache, not desktop or NFS")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--load-checkpoint", default="checkpoint-000028417632-tokens")
    args = parser.parse_args()
    if len(args.revision) != 40 or any(ch not in "0123456789abcdef" for ch in args.revision.lower()):
        raise SystemExit("revision must be a 40-character immutable commit SHA")

    api = HfApi()
    info = api.repo_info(args.repo_id, repo_type=args.repo_type, revision=args.revision)
    if info.sha != args.revision:
        raise SystemExit(f"Hub resolved revision {args.revision} to unexpected commit {info.sha}")
    remote_paths = set(api.list_repo_files(args.repo_id, repo_type=args.repo_type, revision=args.revision))
    local_paths = {p.relative_to(args.bundle_dir).as_posix(): p
                   for p in args.bundle_dir.rglob("*") if p.is_file()}
    platform_paths = remote_paths - set(local_paths)
    if set(local_paths) - remote_paths or platform_paths - {".gitattributes"}:
        raise SystemExit(f"remote file set mismatch: missing={sorted(set(local_paths)-remote_paths)[:12]}, "
                         f"unexpected={sorted(platform_paths-{'.gitattributes'})[:12]}")

    checked = []
    for remote_path in sorted(remote_paths):
        local_path = local_paths.get(remote_path)
        expected = sha256(local_path) if local_path else None
        downloaded = Path(hf_hub_download(repo_id=args.repo_id, filename=remote_path,
                                         revision=args.revision, repo_type=args.repo_type,
                                         cache_dir=args.cache_dir))
        actual = sha256(downloaded)
        if expected is not None and actual != expected:
            raise SystemExit(f"remote download SHA-256 mismatch for {remote_path}: {actual} != {expected}")
        checked.append({"path": remote_path, "size_bytes": downloaded.stat().st_size,
                        "sha256": actual, "matches_staged_bundle": expected is not None})

    load_check = None
    if args.repo_type == "model":
        from transformers import AutoModelForCausalLM, AutoTokenizer
        import torch

        subfolder = f"checkpoints/{args.load_checkpoint}/model"
        tokenizer = AutoTokenizer.from_pretrained(args.repo_id, subfolder=subfolder,
                                                  revision=args.revision, trust_remote_code=False,
                                                  cache_dir=args.cache_dir)
        model = AutoModelForCausalLM.from_pretrained(
            args.repo_id, subfolder=subfolder, revision=args.revision,
            torch_dtype="auto", low_cpu_mem_usage=True, trust_remote_code=False,
            cache_dir=args.cache_dir).eval()
        load_check = {"checkpoint": args.load_checkpoint, "model_type": model.config.model_type,
                      "parameter_count": sum(parameter.numel() for parameter in model.parameters()),
                      "tokenizer_vocab_size": len(tokenizer), "loaded_dtype": str(next(model.parameters()).dtype),
                      "transformers_version": __import__("transformers").__version__,
                      "torch_version": torch.__version__, "direct_from_hub": True}
        if not model.config.model_type.startswith("qwen2"):
            raise SystemExit(f"unexpected loaded model type: {model.config.model_type}")
    result = {"repo_type": args.repo_type, "repo_id": args.repo_id,
              "repo_url": (f"https://huggingface.co/{args.repo_id}" if args.repo_type == "model"
                           else f"https://huggingface.co/datasets/{args.repo_id}"),
              "immutable_revision": info.sha, "private": bool(getattr(info, "private", False)),
              "remote_file_count": len(checked), "verified_file_count": len(checked),
              "verification": "all remote files downloaded at immutable revision and SHA-256 matched staged bundle",
              "transformers_load_test": load_check, "files": checked}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({key: result[key] for key in
                      ("repo_url", "immutable_revision", "remote_file_count", "verification",
                       "transformers_load_test")}, indent=2))


if __name__ == "__main__":
    main()
