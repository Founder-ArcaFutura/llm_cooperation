"""Durable, single-owner step runner. No training is started on import."""
from __future__ import annotations
import hashlib
import json
import os
import socket
import subprocess
import time
from contextlib import contextmanager
from pathlib import Path


def sha256(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def atomic_json(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + f".{os.getpid()}.tmp")
    with tmp.open("w", encoding="utf-8") as stream:
        json.dump(value, stream, indent=2)
        stream.write("\n")
        stream.flush()
        os.fsync(stream.fileno())
    os.replace(tmp, path)


@contextmanager
def exclusive_lock(path):
    """Kernel-held lock releases on process exit, including abrupt termination."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    f = path.open("a+b")
    try:
        if os.name == "nt":
            import msvcrt
            f.seek(0, os.SEEK_END)
            if f.tell() == 0:
                f.write(b"0"); f.flush()
            f.seek(0)
            try:
                msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
            except OSError as exc:
                raise RuntimeError("Another replication coordinator holds the lock") from exc
        else:
            import fcntl
            try:
                fcntl.flock(f.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError as exc:
                raise RuntimeError("Another replication coordinator holds the lock") from exc
        yield
    finally:
        f.close()


def verify_receipt(root, receipt, signature):
    if receipt.get("signature") != signature or receipt.get("status") != "complete":
        return False
    outputs = receipt.get("outputs", {})
    if not outputs:
        return False
    root = Path(root).resolve()
    for name, expected in outputs.items():
        path = (root / name).resolve()
        if root not in path.parents or not path.is_file() or sha256(path) != expected:
            return False
    return True


def run_step(root, step_id, command, output_paths, signature, max_attempts=3, env=None):
    """Execute one idempotent step; retry nonzero exits with durable records."""
    root = Path(root).resolve()
    receipt_path = root / "workflow" / "steps" / (step_id + ".json")
    if receipt_path.exists():
        prior = json.loads(receipt_path.read_text(encoding="utf-8"))
        if verify_receipt(root, prior, signature):
            return prior
        if prior.get("status") == "complete":
            raise ValueError(f"Completed step has missing or corrupt output: {step_id}")
        if prior.get("status") == "running":
            # An interrupted coordinator might have left its child alive. Never
            # duplicate training without a definite process-exit observation.
            child = prior.get("child_pid")
            if prior.get("host") != socket.gethostname() or child is None:
                raise RuntimeError(f"Cannot establish whether prior step is alive: {step_id}")
            try:
                os.kill(int(child), 0)
            except ProcessLookupError:
                pass
            except OSError as exc:
                raise RuntimeError(f"Cannot verify prior step process: {step_id}") from exc
            else:
                raise RuntimeError(f"Prior step process is still alive: {step_id} pid {child}")
    for attempt in range(1, max_attempts + 1):
        state = {"step": step_id, "signature": signature, "status": "running", "attempt": attempt,
                 "pid": os.getpid(), "host": socket.gethostname(), "started_unix": time.time()}
        atomic_json(receipt_path, state)
        proc = subprocess.Popen(command, cwd=root, env=env)
        state["child_pid"] = proc.pid
        atomic_json(receipt_path, state)
        code = proc.wait()
        if code == 0:
            outputs = {}
            for name in output_paths:
                path = (root / name).resolve()
                if root not in path.parents or not path.is_file():
                    raise ValueError(f"Step {step_id} did not produce {name}")
                outputs[name] = sha256(path)
            if not outputs:
                raise ValueError("A completed step must declare outputs")
            state.update(status="complete", outputs=outputs, finished_unix=time.time())
            atomic_json(receipt_path, state)
            return state
        state.update(status="failed", exit_code=code, finished_unix=time.time())
        atomic_json(receipt_path, state)
        if attempt < max_attempts:
            time.sleep(2 ** (attempt - 1))
    raise RuntimeError(f"Step {step_id} failed after {max_attempts} attempts")
