"""Every governance path an agent is instructed to read must resolve from a clean clone.

An agent that cannot resolve its governance is operating ungoverned, so an
unresolvable reference fails the build rather than warning.

    python Scripts/omega_gap_matrix/verify_governance_resolvable.py
    python Scripts/omega_gap_matrix/verify_governance_resolvable.py --ref origin/main
"""
import argparse
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

# Only path-shaped tokens under a known repository prefix are treated as references.
PREFIXES = (
    "docs/", "config/", "Scripts/", "Tools/", "Infrastructure/",
    ".github/", "services/", "src/", "deploy/", "infra/",
)
TOKEN = re.compile(r"[`\"'(\[]([A-Za-z0-9_.\-/]+\.[A-Za-z0-9]{2,6})[`\"')\]]")


def resolvable_paths(ref: str | None) -> set[str]:
    cmd = ["git", "ls-tree", "-r", "--name-only", ref] if ref else ["git", "ls-files"]
    out = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, check=True)
    return set(out.stdout.splitlines())


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--ref", help="check against a git ref instead of the current checkout")
    args = parser.parse_args()

    sources = [ROOT / "AGENTS.md", *sorted((ROOT / ".github" / "agents").glob("*.agent.md"))]
    sources = [s for s in sources if s.exists()]
    if not sources:
        print("ERROR: no governance sources found; expected AGENTS.md and .github/agents/*.agent.md")
        return 1

    resolvable = resolvable_paths(args.ref)

    refs: dict[str, set[str]] = {}
    for src in sources:
        text = src.read_text(encoding="utf-8", errors="replace")
        for match in TOKEN.finditer(text):
            path = match.group(1)
            if path.startswith(PREFIXES) and "*" not in path:
                refs.setdefault(path, set()).add(src.relative_to(ROOT).as_posix())

    missing = {p: s for p, s in sorted(refs.items()) if p not in resolvable}

    scope = args.ref or "current checkout"
    print(f"governance sources scanned : {len(sources)}")
    print(f"distinct governance paths  : {len(refs)}")
    print(f"unresolvable in {scope}: {len(missing)}")

    for path, srcs in missing.items():
        print(f"\n  UNRESOLVABLE  {path}")
        for src_name in sorted(srcs):
            print(f"                referenced by {src_name}")

    if missing:
        print("\nAn agent cannot resolve the governance above. Commit it or correct the reference.")
        return 1

    return 0


if __name__ == "__main__":
    sys.exit(main())
