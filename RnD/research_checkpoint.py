"""Atomic local research checkpoints; persist this file between CI jobs."""
import hashlib
import json
import os
from pathlib import Path
import tempfile


def fingerprint(config):
    return hashlib.sha256(json.dumps(config, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()).hexdigest()


def load_checkpoint(path, config):
    path = Path(path)
    if not path.exists():
        return {"version": 1, "fingerprint": fingerprint(config), "next_index": 0}
    data = json.loads(path.read_text(encoding="utf-8"))
    if data.get("version") != 1 or data.get("fingerprint") != fingerprint(config):
        raise ValueError("checkpoint configuration mismatch")
    if type(data.get("next_index")) is not int or data["next_index"] < 0:
        raise ValueError("invalid checkpoint index")
    return data


def save_checkpoint(path, config, next_index):
    """Call only after results through next_index-1 are durably written."""
    if type(next_index) is not int or next_index < 0:
        raise ValueError("invalid checkpoint index")
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    data = {"version": 1, "fingerprint": fingerprint(config), "next_index": next_index}
    fd, temp = tempfile.mkstemp(dir=path.parent, prefix=path.name + ".")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(data, f, sort_keys=True)
            f.flush()
            os.fsync(f.fileno())
        os.replace(temp, path)
    finally:
        if os.path.exists(temp):
            os.unlink(temp)
