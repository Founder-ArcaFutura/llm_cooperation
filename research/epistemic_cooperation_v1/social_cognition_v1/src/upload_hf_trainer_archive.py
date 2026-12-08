"""Resumably upload private trainer/optimizer artifacts to a separate dataset repo."""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path

from huggingface_hub import HfApi
from huggingface_hub.errors import RepositoryNotFoundError


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--repo-id", required=True)
    parser.add_argument("--bundle-dir", type=Path, required=True)
    parser.add_argument("--confirmed-available-storage-bytes", type=int, required=True)
    parser.add_argument("--receipt", type=Path, required=True)
    parser.add_argument("--revision", default="private-trainer-state-v1")
    args = parser.parse_args()
    if importlib.util.find_spec("hf_xet") is None or os.environ.get("HF_HUB_DISABLE_XET", "").casefold() in {"1", "true", "yes"}:
        raise SystemExit("hf_xet must be installed and enabled for this resumable upload")
    bundle_manifest = json.loads((args.bundle_dir / "trainer_state_manifest.json").read_text(encoding="utf-8"))
    if bundle_manifest.get("archive_class") != "private-training-state" or not bundle_manifest.get("files"):
        raise SystemExit("refusing non-training-state or empty archive bundle")
    bundle_bytes = sum(path.stat().st_size for path in args.bundle_dir.rglob("*") if path.is_file())
    api = HfApi()
    identity = api.whoami()
    namespace = args.repo_id.split("/", 1)[0]
    own = {identity.get("name")}
    orgs = {org.get("name") for org in identity.get("orgs", [])
            if org.get("role", org.get("roleInOrg", org.get("role_in_org"))) in {"write", "admin"}}
    if namespace not in own | orgs:
        raise SystemExit(f"namespace {namespace!r} is not owned by the user or a write-enabled organization")
    new_repo = False
    try:
        info = api.repo_info(args.repo_id, repo_type="dataset")
        if getattr(info, "private", None) is not True:
            raise SystemExit("trainer archive repository exists and is not private")
    except RepositoryNotFoundError:
        if args.confirmed_available_storage_bytes < bundle_bytes:
            raise SystemExit("verified remaining Hub quota is below trainer archive size; nothing created or uploaded")
        api.create_repo(args.repo_id, repo_type="dataset", private=True)
        new_repo = True
    branches = {branch.name for branch in api.list_repo_refs(args.repo_id, repo_type="dataset").branches}
    if args.revision not in branches:
        api.create_branch(args.repo_id, branch=args.revision, repo_type="dataset")
    api.upload_large_folder(repo_id=args.repo_id, folder_path=args.bundle_dir,
                            repo_type="dataset", revision=args.revision,
                            print_report=True)
    info = api.repo_info(args.repo_id, repo_type="dataset", revision=args.revision)
    result = {"repo_id": args.repo_id, "repo_url": f"https://huggingface.co/datasets/{args.repo_id}",
              "private": bool(getattr(info, "private", False)), "revision_branch": args.revision,
              "immutable_revision": info.sha,
              "upload_method": "huggingface_hub.HfApi.upload_large_folder",
              "storage_backend": "Xet (hf_xet enabled)", "bundle_bytes": bundle_bytes,
              "confirmed_available_storage_bytes": args.confirmed_available_storage_bytes,
              "private_repository_created": new_repo,
              "bundle_manifest_sha256": hashlib.sha256(
                  (args.bundle_dir / "trainer_state_manifest.json").read_bytes()).hexdigest(),
              "state_file_count": len(bundle_manifest["files"]), "verification": "pending"}
    args.receipt.parent.mkdir(parents=True, exist_ok=True)
    args.receipt.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
