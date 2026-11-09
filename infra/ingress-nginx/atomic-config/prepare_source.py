"""Prepare the reviewed controller publication fix without deploying it."""

import argparse
import hashlib
import json
from pathlib import Path

UPSTREAM_COMMIT = "8f39a704d8a9b76a7167f2892d684ec3eb656c01"
NGINX_SOURCE_SHA256 = "be4cfb653de45a85bed2555adb02eeccdd232bbe596673893a431a7df0ab7e0f"
BEFORE = "err = os.WriteFile(cfgPath, content, file.ReadWriteByUser)"
AFTER = "err = writeConfigAtomic(cfgPath, content, file.ReadWriteByUser)"


def prepare(source_root: Path) -> dict:
    target = source_root / "internal" / "ingress" / "controller" / "nginx.go"
    raw = target.read_bytes()
    if hashlib.sha256(raw).hexdigest() != NGINX_SOURCE_SHA256:
        raise ValueError("Unreviewed upstream nginx.go; reconcile before building")
    text = raw.decode("utf-8")
    if text.count(BEFORE) != 1:
        raise ValueError("Expected exactly one reviewed live-config publication")
    helpers = Path(__file__).parent
    for name in ("atomic_config.go", "atomic_config_test.go"):
        destination = target.parent / name
        if destination.exists():
            raise ValueError(f"Refusing to overwrite existing upstream file: {name}")
    patched = text.replace(BEFORE, AFTER).encode("utf-8")
    if patched.replace(AFTER.encode(), BEFORE.encode()) != raw:
        raise ValueError("Patch changed bytes outside live configuration publication")
    target.write_bytes(patched)
    copied = {}
    for name in ("atomic_config.go", "atomic_config_test.go"):
        content = (helpers / name).read_bytes()
        (target.parent / name).write_bytes(content)
        copied[name] = hashlib.sha256(content).hexdigest()
    return {
        "upstreamCommit": UPSTREAM_COMMIT,
        "upstreamSourceSha256": NGINX_SOURCE_SHA256,
        "patchedSourceSha256": hashlib.sha256(patched).hexdigest(),
        "change": "Publish validated live NGINX configuration by same-directory rename",
        "helpers": copied,
        "deploymentPerformed": False,
        "authenticationOrValidationChanges": False,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("source_root", type=Path)
    parser.add_argument("--provenance", type=Path, required=True)
    args = parser.parse_args()
    if args.provenance.exists():
        raise ValueError("Provenance output already exists")
    result = prepare(args.source_root)
    args.provenance.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
