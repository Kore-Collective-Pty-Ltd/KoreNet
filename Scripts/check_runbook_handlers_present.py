"""Every executable runbook handler must be present in the repo AND copied into the image.

The Standard Bank credential-provision runbook was registered executable:true with
implementationStatus READY while its script was absent from both the repo and the
built image. Registration proved nothing. This asserts both halves.

    python Scripts/check_runbook_handlers_present.py
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INDEX = ROOT / "Tools" / "runbook-executor" / "src" / "index.ts"
DOCKERFILE = ROOT / "Tools" / "runbook-executor" / "Dockerfile"
PAYLOAD_MANIFEST = ROOT / "Tools" / "runbook-executor" / "runtime-payload-manifest.txt"

# Known handlers that resolve in the repo but are not copied into the image, so the
# runbook is registered and unrunnable. Verified against the running image.
#
# These are NOT waived. Each needs a decision that is not an engineering one: copy
# the handler in and the runbook becomes genuinely executable, which for the arming
# and swap entries is a change to the gating posture. Until then the gate blocks
# anything NEW rather than failing red on day one, which is how a gate gets disabled.
#
# This list is no longer the only thing between a missing handler and an execution
# attempt. assertHandlerPresent() in Tools/runbook-executor/src/index.ts resolves
# presence against the running image before any handler is spawned, so an entry here
# is refused with a stated reason rather than failing as an opaque python exit code
# after the confirmation phrase and PNR preflight have already been satisfied.
KNOWN_NOT_IN_IMAGE: set = set()

# path.join(REPO_ROOT, 'Scripts', 'handler.py') -> Scripts/handler.py
JOIN = re.compile(
    r"path\.join\(\s*REPO_ROOT\s*,\s*((?:'[^']*'\s*,\s*)*'[^']*\.py')\s*\)"
)
# COPY [--flags] src... dest  - every token but the last is a source.
COPY = re.compile(r"^\s*COPY\s+(.+?)\s*$", re.MULTILINE)


def referenced_handlers(text: str) -> set[str]:
    found: set[str] = set()
    for group in JOIN.findall(text):
        parts = [p.strip().strip("'") for p in group.split(",")]
        found.add("/".join(parts))
    return found


def copied_sources(dockerfile: str) -> list[str]:
    sources: list[str] = []
    for line in COPY.findall(dockerfile):
        tokens = [t for t in line.split() if not t.startswith("--")]
        if len(tokens) < 2:
            continue
        sources.extend(t.replace("\\", "/") for t in tokens[:-1])
    return sources


def covered_by_image(handler: str, sources: list[str]) -> bool:
    for src in sources:
        if src == handler:
            return True
        # A directory copy covers everything beneath it.
        if src.endswith("/") and handler.startswith(src):
            return True
        if not src.endswith("/") and handler.startswith(src.rstrip("/") + "/"):
            return True
    return False


def main() -> int:
    if not INDEX.exists():
        print(f"ERROR: {INDEX.relative_to(ROOT)} not found")
        return 1
    if not DOCKERFILE.exists():
        print(f"ERROR: {DOCKERFILE.relative_to(ROOT)} not found")
        return 1

    handlers = sorted(
        referenced_handlers(INDEX.read_text(encoding="utf-8", errors="replace"))
    )
    sources = copied_sources(DOCKERFILE.read_text(encoding="utf-8", errors="replace"))
    if PAYLOAD_MANIFEST.exists():
        for line in PAYLOAD_MANIFEST.read_text(
            encoding="utf-8", errors="replace"
        ).splitlines():
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            dst = line.split("|")[-1].strip().replace("\\", "/")
            if dst:
                sources.append(dst)

    missing_repo = [h for h in handlers if not (ROOT / h).exists()]
    not_in_image = {
        h for h in handlers if (ROOT / h).exists() and not covered_by_image(h, sources)
    }

    new_offenders = sorted(not_in_image - KNOWN_NOT_IN_IMAGE)
    resolved = sorted(KNOWN_NOT_IN_IMAGE - not_in_image)

    print(f"executable runbook handlers referenced : {len(handlers)}")
    print(f"  absent from the repository           : {len(missing_repo)}")
    print(
        f"  not copied into the image            : {len(not_in_image)} "
        f"({len(KNOWN_NOT_IN_IMAGE)} known, {len(new_offenders)} new)"
    )

    for h in missing_repo:
        print(f"\n  ABSENT FROM REPO   {h}")
        print("      The executor resolves this path at runtime. It does not exist.")

    for h in new_offenders:
        print(f"\n  NEW - NOT IN IMAGE {h}")
        print("      Registered executable but no COPY puts it in the container, so it")
        print("      is a gate that looks armed and is not. Add a COPY, or mark the")
        print("      runbook inert. Do not add it to the baseline to make this pass.")

    if resolved:
        print(f"\n  {len(resolved)} baseline entry/entries now in the image:")
        for h in resolved:
            print(f"      {h}")
        print("      Remove them from KNOWN_NOT_IN_IMAGE so the gate keeps its teeth.")

    if missing_repo or new_offenders or resolved:
        return 1

    if not_in_image:
        print(
            f"\nNo new offenders. {len(not_in_image)} known entries still await a decision:"
        )
        for h in sorted(not_in_image):
            print(f"      {h}")
        return 0

    print("\nEvery referenced handler exists in the repo and is copied into the image.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
