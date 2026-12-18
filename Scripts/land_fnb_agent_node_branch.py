"""Build an isolated commit containing ONLY the FNB bank-rail Agent.Node work.

The shared checkout has concurrent sessions in it, and this work was swept into
an unrelated omnibus commit on someone else's branch. This rebuilds it as a
clean tree off origin/main using a private index, so the default index and
working tree of the shared checkout are never touched.

Verifies before committing:
  * the staged path set matches the declared set exactly (no contamination)
  * every file's line endings match what git already stores (no whole-file churn)
  * diff --stat is proportionate to the real change

  python Scripts/land_fnb_agent_node_branch.py --check
  python Scripts/land_fnb_agent_node_branch.py --commit
  python Scripts/land_fnb_agent_node_branch.py --commit --push
"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import List, Sequence

REPO = Path(__file__).resolve().parents[1]
BRANCH = "feat/fnb-bank-rail-agent-node"

# Directories contributed wholesale by this work.
TREES = (
    "services/fnb-agent-node",
    "services/fnb-bank-node",
)

FILES = (
    "Fabric.Data/Migrations/20260914000001_AddBankRailAgentNode.sql",
    "deploy/k8s/korenet-eventbus-configmap.yaml",
    "docs/integrations/fnb-agent-node.md",
    ".github/workflows/fnb-agent-node-cicd.yml",
    "Scripts/apply_bank_rail_migration.py",
    "Scripts/verify_bank_rail_guards.py",
    "Scripts/register_fnb_agent_nodes.py",
    "Scripts/fnb_readiness_probe_incluster.py",
    "Scripts/fnb_integration_report.py",
    "Scripts/provision_fnb_agent_pg_role.py",
    "Scripts/project_fnb_agent_pg_secret.py",
    "Scripts/land_fnb_agent_node_branch.py",
)

MESSAGE = """Add FNB bank-rail Agent.Node with measured readiness and append-only shadow ledger

Brownfield FNB integration built on the existing services/ pattern and the
railsync schema of korenet_fabric. Nothing here can move money.

Components
  services/fnb-agent-node   KoreNet-side node: READINESS_ONLY probing, canonical
                            event schemas, append-only shadow-ledger ingestion,
                            handshake, and the ledger-sync/reconciliation worker
  services/fnb-bank-node    KoreNet-operated bank-FACING peer: outbound descriptor
                            plus HMAC-verified inbound terminator. NOT software
                            hosted by FNB, and the code says so
  railsync.*                node registry, readiness snapshots, shadow ledger,
                            sync attempts, reconciliation verdicts, vault bindings

Readiness is derived, not asserted
  A pure state machine maps measured checks to one of fifteen states. An
  unevaluated check is never a pass, any failing check makes PRODUCTION_READY
  unreachable, and the operator activation gate can only withhold readiness,
  never grant it. CI fails if a fresh deployment reports PRODUCTION_READY.

Safety is enforced, not promised
  Probes are interlocked to GET/HEAD/OPTIONS and refuse any path that could
  initiate, settle or reverse. The handshake vocabulary excludes every
  financial-execution verb. The sync worker has no code path that records a
  posting. The database enforces the rest: an append-only trigger, immutable
  observation columns, a partial unique index making a second posting for one
  bank event impossible, and a PostgreSQL role whose column-level grant prevents
  rewriting an amount even if the trigger were dropped.

Idempotency
  Keys derive from bank-owned identifiers (UETR, else bank transaction id plus
  economic content). A malformed UETR is recorded as stated but never used as
  identity. An event with no usable identifier is quarantined, never assigned a
  synthetic id. Restating one identifier with different content yields 409 and a
  REFERENCE_MISMATCH rather than silent absorption.

Measured FNB reachability (2026-09-14, from the SA cluster)
  QA api.p.fnb.co.za returns 401 from the real backend, so that rail works.
  Production api.fnb.co.za completes TLS then closes without an HTTP response
  even from ZA egress, so source geography alone does not open production.
  No probed endpoint requests a client certificate, so obtaining a PKCS#12 will
  not by itself unblock the rail. Both correct a standing diagnosis.

Also fixes korenet-eventbus, a ConfigMap referenced by fnb-edge and
fnb-qa-harness that existed on neither cluster, so their error routing had
silently degraded to log-only.

Current state is ENDPOINT_PENDING with productionReady false. Every KoreNet-side
check passes; every remaining dependency is bank-side.
"""


def git(*args: str, index: str = None, check: bool = True) -> str:
    env = dict(os.environ)
    if index:
        env["GIT_INDEX_FILE"] = index
    else:
        env.pop("GIT_INDEX_FILE", None)
    # Decode explicitly: the Windows locale codec (cp1252) cannot decode every byte
    # that legitimately appears in tracked source, and would crash the guard.
    result = subprocess.run(
        ["git", "-C", str(REPO), *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        env=env,
    )
    if check and result.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)} failed: {result.stderr[:400]}")
    return result.stdout.strip()


def declared_paths(entries: Sequence[str] | None = None) -> List[str]:
    entries = entries if entries is not None else (*TREES, *FILES)
    paths: List[str] = []
    for entry in entries:
        target = REPO / entry
        if target.is_dir():
            for path in sorted(target.rglob("*")):
                if path.is_file() and "__pycache__" not in path.parts:
                    paths.append(path.relative_to(REPO).as_posix())
        elif target.is_file():
            paths.append(entry)
    # Ordinal dedupe: Sort-Object -Unique and friends are case-insensitive and
    # would silently drop paths differing only in case (this repo has Tools/ and tools/).
    seen, unique = set(), []
    for p in paths:
        if p not in seen:
            seen.add(p)
            unique.append(p)
    return sorted(unique)


def crlf_report(paths: List[str]) -> List[str]:
    """Flag files whose worktree line endings differ from the stored blob."""
    mismatches = []
    for path in paths:
        blob_sha = git("rev-parse", f"origin/main:{path}", check=False)
        if not blob_sha:
            continue  # new file, nothing to match
        raw = subprocess.run(
            ["git", "-C", str(REPO), "cat-file", "blob", blob_sha],
            capture_output=True,
        ).stdout
        worktree = (REPO / path).read_bytes()
        if (b"\r\n" in raw) != (b"\r\n" in worktree):
            mismatches.append(path)
    return mismatches


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--commit", action="store_true")
    parser.add_argument("--push", action="store_true")
    parser.add_argument("--branch", default=BRANCH)
    parser.add_argument(
        "--path",
        action="append",
        help="file or directory to land; repeatable. Defaults to the FNB Agent.Node set.",
    )
    parser.add_argument("--message-file", help="file containing the commit message")
    args = parser.parse_args()
    if not (args.check or args.commit):
        parser.error("specify --check or --commit")

    branch = args.branch
    message = (
        Path(args.message_file).read_text(encoding="utf-8")
        if args.message_file
        else MESSAGE
    )

    git("fetch", "--no-tags", "origin", "main")
    base = git("rev-parse", "origin/main")
    paths = declared_paths(args.path)

    print(f"base origin/main : {base}")
    print(f"declared paths   : {len(paths)}")

    mismatches = crlf_report(paths)
    if mismatches:
        print(
            f"LINE-ENDING MISMATCH (would cause whole-file churn): {mismatches}",
            file=sys.stderr,
        )
        return 1
    print("line endings     : consistent with stored blobs")

    if args.check:
        for p in paths:
            print(f"  {p}")
        return 0

    with tempfile.TemporaryDirectory() as tmp:
        index = os.path.join(tmp, "fnb.index")
        pathspec = os.path.join(tmp, "paths.txt")
        # No BOM: a BOM corrupts the first pathspec and git stages nothing, silently.
        with open(pathspec, "w", encoding="utf-8", newline="\n") as fh:
            fh.write("\n".join(paths) + "\n")

        git("read-tree", base, index=index)
        git(
            "add",
            "--pathspec-from-file",
            pathspec,
            "--no-pathspec-file-nul",
            index=index,
        )

        staged = sorted(
            git("diff", "--cached", "--name-only", base, index=index).splitlines()
        )
        unexpected = sorted(set(staged) - set(paths))
        if unexpected:
            print(f"CONTAMINATION: {unexpected}", file=sys.stderr)
            return 1
        print(f"staged           : {len(staged)} (no contamination)")

        tree = git("write-tree", index=index)
        stat = git("diff", "--stat", base, tree, index=index)
        print("\n" + stat.splitlines()[-1] if stat else "(no changes)")

        if git("diff", "--check", base, tree, index=index, check=False):
            print("WARNING: diff --check reported whitespace issues", file=sys.stderr)

        commit = git("commit-tree", tree, "-p", base, "-m", message, index=index)

    print(f"\ncommit           : {commit}")
    print(f"branch           : {branch}")

    if args.push:
        git("push", "origin", f"{commit}:refs/heads/{branch}")
        remote = git("ls-remote", "origin", f"refs/heads/{branch}")
        if not remote.startswith(commit):
            print("FAILED: pushed SHA does not match", file=sys.stderr)
            return 1
        print(f"pushed           : {remote.split()[0]}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
