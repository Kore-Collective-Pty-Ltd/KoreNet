"""Shared file-backed state primitives for multi-replica in-process services.

The FastAPI deployment runs multiple pods and multiple uvicorn workers. These
helpers provide the smallest correct shared-state primitive for low-frequency
operational registries: serialize every read/modify/write through an atomic
lock file on the shared RWX volume, reload before mutation, and write with
atomic replace. This is not a high-throughput store; it is a correctness floor
for small control-plane state documents.
"""

from __future__ import annotations

import json
import os
import socket
import time
import uuid
from contextlib import contextmanager
from typing import Any, Iterator


def _ensure_parent(path: str) -> None:
    parent = os.path.dirname(os.path.abspath(path))
    if parent:
        os.makedirs(parent, exist_ok=True)


@contextmanager
def interprocess_file_lock(
    target_path: str,
    *,
    timeout_seconds: float = 10.0,
    stale_after_seconds: float = 30.0,
) -> Iterator[None]:
    """Serialize critical sections across processes/pods using an atomic lock file.

    Lock acquisition uses O_CREAT|O_EXCL, which Azure Files/SMB preserves across
    nodes. Holder metadata is diagnostic only. A crashed holder's lock becomes
    stale after ``stale_after_seconds``; normal critical sections here are small
    (read/modify/write of a compact JSON document).
    """
    lock_path = f"{target_path}.lock"
    _ensure_parent(lock_path)
    deadline = time.monotonic() + timeout_seconds
    fd = None
    holder = json.dumps(
        {
            "pid": os.getpid(),
            "host": socket.gethostname(),
            "createdAt": time.time(),
            "target": os.path.basename(target_path),
        },
        separators=(",", ":"),
    ).encode("utf-8")
    while fd is None:
        try:
            fd = os.open(lock_path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o644)
            try:
                os.write(fd, holder)
            except OSError:
                pass
        except FileExistsError:
            try:
                age = time.time() - os.path.getmtime(lock_path)
                if age > stale_after_seconds:
                    try:
                        os.unlink(lock_path)
                    except FileNotFoundError:
                        pass
                    continue
            except FileNotFoundError:
                continue
            if time.monotonic() >= deadline:
                raise TimeoutError(f"timed out acquiring shared state lock {lock_path}")
            time.sleep(0.05)
    try:
        if fd is not None:
            os.close(fd)
            fd = None
        yield
    finally:
        if fd is not None:
            os.close(fd)
        try:
            os.unlink(lock_path)
        except FileNotFoundError:
            pass


def read_json_state(path: str, default: Any) -> Any:
    """Read a JSON state document, returning ``default`` when absent."""
    if not os.path.exists(path):
        return default
    with open(path, "r", encoding="utf-8") as fh:
        return json.load(fh)


def write_json_state_atomic(path: str, value: Any) -> None:
    """Write a JSON state document with unique temp file + atomic replace."""
    _ensure_parent(path)
    tmp = f"{path}.{os.getpid()}.{uuid.uuid4().hex}.tmp"
    try:
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump(value, fh, separators=(",", ":"))
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp, path)
    finally:
        try:
            os.unlink(tmp)
        except FileNotFoundError:
            pass
