"""Verify a Lambda Cloud filesystem against the active instance and host mount."""
from __future__ import annotations
import json
import os
import subprocess
import urllib.request
from pathlib import Path

BASE = "https://cloud.lambda.com/api/v1"


def get(endpoint: str, token: str):
    request = urllib.request.Request(BASE + endpoint, headers={"Authorization": "Bearer " + token,
                                                               "Accept": "application/json",
                                                               "User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.load(response)["data"]


def validate(instance, filesystems, mount, *, instance_id, filesystem_id, mount_path, artifact_root):
    target = Path(mount_path).resolve()
    root = Path(artifact_root).resolve()
    if root != target and target not in root.parents:
        raise ValueError("Artifact root is not inside the configured filesystem")
    if instance.get("id") != instance_id or instance.get("status") != "active":
        raise ValueError("Lambda instance identity or active status differs")
    matches = [fs for fs in filesystems if fs.get("id") == filesystem_id]
    if len(matches) != 1:
        raise ValueError("Lambda filesystem ID is missing or ambiguous")
    fs = matches[0]
    if fs.get("region", {}).get("name") != instance.get("region", {}).get("name"):
        raise ValueError("Filesystem and instance regions differ")
    if fs.get("workspace_id") and instance.get("workspace_id") != fs["workspace_id"]:
        raise ValueError("Filesystem and instance workspaces differ")
    attachments = instance.get("file_system_mounts") or []
    if not any(x.get("file_system_id") == filesystem_id and Path(x.get("mount_point", "")).resolve() == target for x in attachments):
        raise ValueError("Lambda does not report this filesystem at the configured mount path")
    if Path(mount.get("target", "")).resolve() != target or mount.get("fstype") not in ("nfs", "nfs4", "virtiofs"):
        raise ValueError("Host mount does not match the configured Lambda filesystem mount")
    if not mount.get("source"):
        raise ValueError("Host filesystem mount source is missing")
    if not fs.get("is_in_use"):
        raise ValueError("Lambda filesystem is not reported in use")
    return {"instance_id": instance_id, "filesystem_id": filesystem_id,
            "filesystem_name": fs.get("name"), "region": fs["region"]["name"],
            "workspace_id": fs.get("workspace_id"), "mount_point": str(target),
            "filesystem_type": mount["fstype"], "mount_source": mount.get("source"),
            "provider_persistent_filesystem": True,
            "note": "Lambda-managed filesystem identity verified; no claim of backup or unlimited quota"}


def verify(config):
    token = (os.environ.get("LAMBDA_API_KEY") or "").strip()
    if not token:
        raise ValueError("LAMBDA_API_KEY is not set")
    instance_id, fs_id = config.get("lambda_instance_id"), config.get("lambda_filesystem_id")
    if not instance_id or not fs_id:
        raise ValueError("Configure Lambda instance and filesystem IDs")
    mount_path = config["persistent_mount"]
    output = subprocess.run(["findmnt", "--json", "--target", mount_path,
                             "--output", "TARGET,FSTYPE,SOURCE"], check=True,
                            text=True, stdout=subprocess.PIPE).stdout
    mounts = json.loads(output)["filesystems"]
    if len(mounts) != 1:
        raise ValueError("Expected exactly one matching host mount")
    instance = get("/instances/" + instance_id, token)
    filesystems = get("/filesystems", token)
    return validate(instance, filesystems, mounts[0], instance_id=instance_id,
                    filesystem_id=fs_id, mount_path=mount_path, artifact_root=config["artifact_root"])
