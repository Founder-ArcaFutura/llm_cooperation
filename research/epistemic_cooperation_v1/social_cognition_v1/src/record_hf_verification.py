"""Merge verified Lambda Hub receipts into the experiment's tracked manifest."""
from __future__ import annotations

import argparse
import json
from pathlib import Path


def read(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--repository-manifest", type=Path, required=True)
    parser.add_argument("--upload-receipt", type=Path, required=True)
    parser.add_argument("--verification", type=Path, required=True)
    parser.add_argument("--trainer-state-inventory", type=Path, required=True)
    parser.add_argument("--trainer-archive-receipt", type=Path)
    parser.add_argument("--trainer-archive-verification", type=Path)
    args = parser.parse_args()
    upload, verified, trainer = map(read, (args.upload_receipt, args.verification,
                                           args.trainer_state_inventory))
    if upload.get("repo_id") != verified.get("repo_id") or upload.get("immutable_revision") != verified.get("immutable_revision"):
        raise SystemExit("upload and verification receipts refer to different Hub revisions")
    if verified.get("verified_file_count") != verified.get("remote_file_count"):
        raise SystemExit("not every remote file passed verification")
    if any(not row.get("matches_staged_bundle") for row in verified.get("files", [])
           if row["path"] != ".gitattributes"):
        raise SystemExit("a Hub payload file did not match the staged bundle")
    if verified.get("transformers_load_test", {}).get("direct_from_hub") is not True:
        raise SystemExit("the direct Transformers load test did not pass")
    manifest = read(args.repository_manifest)
    manifest.update({
        "status": "private-upload-integrity-verified-pending-publication-review",
        "repo_id": upload["repo_id"],
        "repo_url": upload["repo_url"],
        "visibility": "private",
        "revision_branch": upload["revision_branch"],
        "immutable_hub_revision": upload["immutable_revision"],
        "repository_file_count": verified["remote_file_count"],
        "verified_file_count": verified["verified_file_count"],
        "expected_private_storage_bytes": upload["bundle_bytes"],
        "account_available_storage_bytes": upload["confirmed_available_storage_bytes"],
        "integrity_verification": "all remote payload files downloaded at immutable revision and SHA-256 matched staged bytes",
        "transformers_load_test": verified["transformers_load_test"],
        "trainer_optimizer_state_inventory": {
            "file_count": trainer["state_file_count"],
            "expected_hashes_found": trainer["expected_hashes_found"],
            "expected_hashes_not_found": trainer["expected_hashes_not_found"],
            "destination": "separate private path on existing Utah NFS; not in Hub model repository",
        },
        "public_release": "pending explicit publication review",
    })
    if args.trainer_archive_receipt and args.trainer_archive_verification:
        trainer_upload, trainer_verified = map(read, (args.trainer_archive_receipt,
                                                       args.trainer_archive_verification))
        if (trainer_upload.get("repo_id") != trainer_verified.get("repo_id") or
                trainer_upload.get("immutable_revision") != trainer_verified.get("immutable_revision") or
                trainer_verified.get("repo_type") != "dataset" or
                trainer_verified.get("verified_file_count") != trainer_verified.get("remote_file_count")):
            raise SystemExit("private trainer archive remote verification is incomplete or mismatched")
        manifest["trainer_optimizer_state_inventory"].update({
            "hub_archive": {"repo_id": trainer_upload["repo_id"],
                            "repo_url": trainer_upload["repo_url"],
                            "immutable_revision": trainer_upload["immutable_revision"],
                            "private": trainer_upload["private"],
                            "file_count": trainer_verified["verified_file_count"],
                            "verification": "all remote trainer-state files SHA-256 verified at immutable revision"},
            "destination": "separate private Hugging Face dataset repository; original files retained on Utah NFS",
        })
    args.repository_manifest.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({key: manifest[key] for key in
                      ("status", "repo_url", "immutable_hub_revision", "verified_file_count",
                       "transformers_load_test", "public_release")}, indent=2))


if __name__ == "__main__":
    main()
