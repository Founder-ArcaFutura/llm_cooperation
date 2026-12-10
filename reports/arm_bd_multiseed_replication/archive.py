"""Private Hugging Face archive with independent download verification."""
from __future__ import annotations
import hashlib
import json
import os
import time
from pathlib import Path

REPOSITORY = "founder-arcafutura/arm-b-d-multiseed-replication-artifacts"


def sha256(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as source:
        for block in iter(lambda: source.read(4 * 1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def archive_tree(directory: Path, remote_prefix: str, verification_dir: Path, attempts=3, journal_path=None):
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
    journal_path = Path(journal_path) if journal_path else verification_dir / ".journals" / (hashlib.sha256(remote_prefix.encode()).hexdigest() + ".json")
    journal_path.parent.mkdir(parents=True, exist_ok=True)
    journal = json.loads(journal_path.read_text(encoding="utf-8")) if journal_path.exists() else {
        "repository": REPOSITORY, "prefix": remote_prefix, "files": {}}
    if journal.get("repository") != REPOSITORY or journal.get("prefix") != remote_prefix:
        raise ValueError("Archive journal identity mismatch")
    def save_journal():
        tmp = journal_path.with_name(journal_path.name + ".tmp")
        tmp.write_text(json.dumps(journal, indent=2) + "\n", encoding="utf-8")
        os.replace(tmp, journal_path)
    entries = {}
    for path in files:
        relative = path.relative_to(directory).as_posix()
        remote = remote_prefix.strip("/") + "/" + relative
        expected = sha256(path)
        prior = journal["files"].get(relative)
        if prior and (prior.get("sha256") != expected or prior.get("size") != path.stat().st_size or prior.get("remote_path") != remote):
            raise ValueError(f"Archived input changed since upload: {relative}")
        if prior and prior.get("state") == "verified":
            entries[relative] = {k: v for k, v in prior.items() if k != "state"}
            continue
        for attempt in range(attempts):
            try:
                if prior and prior.get("state") == "uploaded":
                    revision = prior["revision"]
                else:
                    receipt = api.upload_file(path_or_fileobj=str(path), path_in_repo=remote,
                                              repo_id=REPOSITORY, repo_type="dataset")
                    revision = receipt.oid
                    prior = {"sha256": expected, "size": path.stat().st_size, "remote_path": remote,
                             "revision": revision, "state": "uploaded"}
                    journal["files"][relative] = prior
                    save_journal()
                downloaded = hf_hub_download(repo_id=REPOSITORY, repo_type="dataset", filename=remote,
                    revision=revision, cache_dir=str(verification_dir), force_download=True)
                if sha256(downloaded) != expected:
                    raise ValueError(f"Remote checksum mismatch: {remote}")
                entries[relative] = {"sha256": expected, "size": path.stat().st_size,
                                     "remote_path": remote, "revision": revision}
                journal["files"][relative] = {**entries[relative], "state": "verified"}
                save_journal()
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
