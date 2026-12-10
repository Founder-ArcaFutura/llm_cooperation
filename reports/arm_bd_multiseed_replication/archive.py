"""Private Hugging Face archive with independent download verification."""
from __future__ import annotations
import hashlib
import json
import time
from pathlib import Path

REPOSITORY = "founder-arcafutura/arm-b-d-multiseed-replication-artifacts"


def sha256(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as source:
        for block in iter(lambda: source.read(4 * 1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def archive_tree(directory: Path, remote_prefix: str, verification_dir: Path, attempts=3):
    """Upload immutable files; verify each remote byte stream at the returned revision."""
    from huggingface_hub import HfApi, hf_hub_download
    api = HfApi()
    info = api.repo_info(REPOSITORY, repo_type="dataset")
    if not info.private:
        raise ValueError("Replication archive must be private")
    directory = directory.resolve()
    files = sorted(p for p in directory.rglob("*") if p.is_file())
    if not files:
        raise ValueError("Cannot archive an empty artifact tree")
    entries = {}
    for path in files:
        relative = path.relative_to(directory).as_posix()
        remote = remote_prefix.strip("/") + "/" + relative
        expected = sha256(path)
        for attempt in range(attempts):
            try:
                receipt = api.upload_file(path_or_fileobj=str(path), path_in_repo=remote,
                                          repo_id=REPOSITORY, repo_type="dataset")
                revision = receipt.oid
                downloaded = hf_hub_download(repo_id=REPOSITORY, repo_type="dataset", filename=remote,
                    revision=revision, cache_dir=str(verification_dir), force_download=True)
                if sha256(downloaded) != expected:
                    raise ValueError(f"Remote checksum mismatch: {remote}")
                entries[relative] = {"sha256": expected, "size": path.stat().st_size,
                                     "remote_path": remote, "revision": revision}
                break
            except Exception:
                if attempt + 1 == attempts:
                    raise
                time.sleep(2 ** attempt)
    return {"repository": REPOSITORY, "verified_files": entries, "status": "verified"}


def write_receipt(path: Path, receipt: dict):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")
    temporary.replace(path)
