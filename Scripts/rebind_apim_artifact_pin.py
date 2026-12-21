"""
Rebinds the RB-DEPLOY-001 artifact-bundle pin after regenerating the APIM
gateway artifacts.

The review-binding test in tests/scripts/test_rb_deploy_001.py fails whenever
generated/ changes without the pin being updated in the same commit. The pin
is deterministic over the committed artifact bytes, so this helper rewrites
EXPECTED_ARTIFACT_SHA256 in Scripts/rb_deploy_001.py to match the working
tree exactly.

Usage (after recompiling Infrastructure/apim/korenet-api-gateway/generated/):

    python Scripts/rebind_apim_artifact_pin.py

Then commit the regenerated artifacts and this pin update together.
"""

from __future__ import annotations

import hashlib
import re
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
RUNBOOK_PATH = REPO_ROOT / "Scripts" / "rb_deploy_001.py"
ARTIFACTS = (
    Path("Infrastructure/apim/korenet-api-gateway/generated/main.json"),
    Path(
        "Infrastructure/apim/korenet-api-gateway/generated/"
        "main.prod.parameters.json"
    ),
)


def bundle_sha256() -> str:
    digest = hashlib.sha256()
    for relative in ARTIFACTS:
        data = (REPO_ROOT / relative).read_bytes()
        digest.update(relative.as_posix().encode("utf-8"))
        digest.update(b"\0")
        digest.update(data)
        digest.update(b"\0")
    return digest.hexdigest()


def main() -> int:
    bundle = bundle_sha256()
    source = RUNBOOK_PATH.read_text(encoding="utf-8")
    pattern = re.compile(
        r'EXPECTED_ARTIFACT_SHA256 = \(\s*\n?\s*"[0-9a-f]{64}"\s*\n?\s*\)'
    )
    match = pattern.search(source)
    if match is None:
        raise RuntimeError("EXPECTED_ARTIFACT_SHA256 pin not found in rb_deploy_001.py")
    replacement = f'EXPECTED_ARTIFACT_SHA256 = (\n    "{bundle}"\n)'
    RUNBOOK_PATH.write_text(
        pattern.sub(replacement, source, count=1), encoding="utf-8"
    )

    # The pin has a second binding site: the executor registration spec's
    # immutableScope. The wiring test requires both to agree.
    spec_path = REPO_ROOT / "config" / "runbooks" / "RB-DEPLOY-001.yaml"
    spec = spec_path.read_text(encoding="utf-8")
    spec_new = re.sub(
        r"artifactSha256: [0-9a-f]{64}", f"artifactSha256: {bundle}", spec, count=1
    )
    if spec_new != spec:
        spec_path.write_text(spec_new, encoding="utf-8")
        print(f"immutableScope rebound in {spec_path.relative_to(REPO_ROOT)}")
    print(f"pin rebound to {bundle}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
