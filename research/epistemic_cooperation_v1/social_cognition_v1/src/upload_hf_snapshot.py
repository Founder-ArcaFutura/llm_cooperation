"""Create/continue a private Hub repository and resumably upload a clean bundle."""
from __future__ import annotations

import argparse
import importlib.util
import json
import os
from pathlib import Path

from huggingface_hub import HfApi
from huggingface_hub.errors import RepositoryNotFoundError


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--repo-id", required=True, help="your-user-or-org/coupled-priors-qwen2.5-1.5b-longitudinal")
    parser.add_argument("--bundle-dir", type=Path, required=True)
    parser.add_argument("--revision", default="checkpoint-preservation-v1")
    parser.add_argument("--num-workers", type=int, default=8)
    parser.add_argument("--confirmed-available-storage-bytes", type=int, required=True,
                        help="remaining private Hub quota observed in the account/org dashboard")
    parser.add_argument("--receipt", type=Path, required=True)
    args = parser.parse_args()

    if importlib.util.find_spec("hf_xet") is None:
        raise SystemExit("hf_xet is missing; install huggingface_hub[hf_xet] before upload")
    if os.environ.get("HF_HUB_DISABLE_XET", "").strip().casefold() in {"1", "true", "yes"}:
        raise SystemExit("HF_HUB_DISABLE_XET is set; refusing upload without the Xet backend")
    bundle_manifest = json.loads((args.bundle_dir / "checkpoint_manifest.json").read_text(encoding="utf-8"))
    if bundle_manifest.get("checkpoint_count") != 13:
        raise SystemExit("refusing upload: staged manifest does not include 13 checkpoints")
    bundle_bytes = sum(path.stat().st_size for path in args.bundle_dir.rglob("*") if path.is_file())
    api = HfApi()
    identity = api.whoami()
    namespace = args.repo_id.split("/", 1)[0]
    own_names = {identity.get("name")}
    authorized_orgs = {org.get("name") for org in identity.get("orgs", [])
                       if org.get("role", org.get("roleInOrg", org.get("role_in_org"))) in {"write", "admin"}}
    if namespace not in own_names | authorized_orgs:
        raise SystemExit(f"namespace {namespace!r} is not the authenticated user or a write-enabled organization")
    new_repo = False
    try:
        info = api.repo_info(args.repo_id, repo_type="model")
        if getattr(info, "private", None) is not True:
            raise SystemExit("repository already exists and is not private; refusing to alter its visibility")
    except RepositoryNotFoundError:
        if args.confirmed_available_storage_bytes < bundle_bytes:
            raise SystemExit(f"verified remaining Hub storage ({args.confirmed_available_storage_bytes} bytes) "
                             f"is below staged bundle size ({bundle_bytes} bytes); no repo created or upload started")
        api.create_repo(args.repo_id, repo_type="model", private=True)
        new_repo = True
    branches = {branch.name for branch in api.list_repo_refs(args.repo_id, repo_type="model").branches}
    if args.revision not in branches:
        api.create_branch(args.repo_id, branch=args.revision, repo_type="model")

    # The SDK uses hf_xet for Xet-backed transfers when present. Its
    # upload_large_folder task queue is resumable after interruptions.
    api.upload_large_folder(repo_id=args.repo_id, folder_path=args.bundle_dir,
                            repo_type="model", revision=args.revision,
                            num_workers=args.num_workers, print_report=True)
    info = api.repo_info(args.repo_id, repo_type="model", revision=args.revision)
    record = {"repo_id": args.repo_id, "repo_url": f"https://huggingface.co/{args.repo_id}",
              "revision_branch": args.revision, "immutable_revision": info.sha,
              "private": bool(getattr(info, "private", False)),
              "upload_method": "huggingface_hub.HfApi.upload_large_folder",
              "storage_backend": "Xet (hf_xet enabled)",
              "bundle_bytes": bundle_bytes,
              "confirmed_available_storage_bytes": args.confirmed_available_storage_bytes,
              "private_repository_created": new_repo,
              "bundle_manifest_sha256": __import__("hashlib").sha256(
                  (args.bundle_dir / "checkpoint_manifest.json").read_bytes()).hexdigest(),
              "repository_file_count": len(api.list_repo_files(args.repo_id, repo_type="model", revision=info.sha)),
              "integrity_verification": "pending"}
    args.receipt.parent.mkdir(parents=True, exist_ok=True)
    args.receipt.write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(record, indent=2))


if __name__ == "__main__":
    main()
