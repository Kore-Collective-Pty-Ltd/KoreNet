"""Durable, local-only ESSL/ALIE/RCE -> K-ALEF review workflow.

This module consumes paired synthetic engine artifacts, computes evidence
digests, and journals explicitly reviewed feedback. It has no network client.
Its scope is caller-bound on a locally controlled installation, not an OIDC
identity boundary for a managed SaaS or government deployment.
"""

from __future__ import annotations

import argparse
import json
import os
import sqlite3
import subprocess
import sys
from contextlib import contextmanager
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "services/kalef"))

from essl_artifacts import _json, build_manifest  # noqa: E402
from kalef_evaluation import (  # noqa: E402
    PROFILES,
    EvaluationError,
    Scope,
    _identifier,
    evaluate,
    load_manifest,
)

BRIDGE = Path(__file__).resolve().parents[2] / "services/kalef/essl_local_bridge.py"


class ReviewJournal:
    """One durable SQLite journal per exact profile/tenant/compartment.

    Only explicit, locally approved review feedback may be recorded. The
    canonical K-ALEF bridge is a local, isolated, ephemeral evaluation
    instance; the journal is the durable source of local review history.
    """

    def __init__(self, path: Path, scope: Scope):
        self.scope = scope
        self.path = path
        # New journal is private to the caller. Managed profiles must provide
        # actual filesystem/identity isolation; this is not an auth service.
        if path.is_symlink():
            raise EvaluationError("journal cannot be a symlink")
        # Atomically create the private file if it does not exist.
        try:
            fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        except FileExistsError:
            if not path.is_file() or path.is_symlink():
                raise EvaluationError("journal must be a regular file")
        else:
            os.close(fd)
        with self._transaction() as db:
            db.execute(
                "CREATE TABLE IF NOT EXISTS scope_meta "
                "(singleton INTEGER PRIMARY KEY CHECK(singleton=1), "
                "scope TEXT NOT NULL)"
            )
            db.execute(
                "CREATE TABLE IF NOT EXISTS evaluations ("
                "digest TEXT PRIMARY KEY, bundle TEXT NOT NULL, receipt TEXT NOT NULL, "
                "state TEXT NOT NULL, reviewer TEXT, feedback TEXT)"
            )
            db.execute(
                "CREATE TABLE IF NOT EXISTS history ("
                "seq INTEGER PRIMARY KEY AUTOINCREMENT, digest TEXT NOT NULL, "
                "event TEXT NOT NULL, actor TEXT NOT NULL, "
                "at_utc TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')))"
            )
            stored = db.execute(
                "SELECT scope FROM scope_meta WHERE singleton=1"
            ).fetchone()
            expected = _json(scope.as_dict())
            if stored is None:
                db.execute("INSERT INTO scope_meta VALUES(1,?)", (expected,))
            elif stored[0] != expected:
                raise EvaluationError("journal belongs to a different scope")

    @contextmanager
    def _transaction(self):
        db = sqlite3.connect(self.path, timeout=5, isolation_level=None)
        db.row_factory = sqlite3.Row
        try:
            db.execute("PRAGMA synchronous=FULL")
            db.execute("BEGIN IMMEDIATE")
            yield db
            db.commit()
        except BaseException:
            db.rollback()
            raise
        finally:
            db.close()

    def _row(self, db, digest: str):
        row = db.execute(
            "SELECT * FROM evaluations WHERE digest=?", (digest,)
        ).fetchone()
        if row is None:
            raise EvaluationError("unknown evaluation")
        # Recompute from stored artifacts; deny corrupt or altered receipt.
        receipt = evaluate(
            build_manifest(json.loads(row["bundle"]), self.scope), self.scope
        )
        if _json(receipt) != row["receipt"] or receipt["receiptDigest"] != digest:
            raise EvaluationError("evaluation evidence integrity failure")
        return row, receipt

    @staticmethod
    def _event(db, digest, event, actor):
        db.execute(
            "INSERT INTO history(digest,event,actor) VALUES(?,?,?)",
            (digest, event, actor),
        )

    def ingest(self, bundle):
        receipt = evaluate(build_manifest(bundle, self.scope), self.scope)
        digest = receipt["receiptDigest"]
        with self._transaction() as db:
            old = db.execute(
                "SELECT 1 FROM evaluations WHERE digest=?", (digest,)
            ).fetchone()
            if old:
                self._row(db, digest)
            else:
                db.execute(
                    "INSERT INTO evaluations(digest,bundle,receipt,state) "
                    "VALUES(?,?,?,?)",
                    (digest, _json(bundle), _json(receipt), "PENDING_REVIEW"),
                )
                self._event(db, digest, "PENDING_REVIEW", "local-ingest")
        return self.get(digest)

    def get(self, digest):
        with self._transaction() as db:
            row, receipt = self._row(db, digest)
            history = [
                dict(r)
                for r in db.execute(
                    "SELECT seq,event,actor,at_utc FROM history "
                    "WHERE digest=? ORDER BY seq",
                    (digest,),
                )
            ]
            return {
                "state": row["state"],
                "reviewer": row["reviewer"],
                "receipt": receipt,
                "localFeedback": (
                    json.loads(row["feedback"]) if row["feedback"] else None
                ),
                "history": history,
            }

    def decide(self, digest, reviewer, decision):
        _identifier(reviewer, "reviewer")
        if decision not in ("APPROVE_LOCAL_REVIEW", "REJECT"):
            raise EvaluationError("invalid local review decision")
        target = (
            "REVIEW_APPROVED_LOCAL"
            if decision == "APPROVE_LOCAL_REVIEW"
            else "REJECTED"
        )
        with self._transaction() as db:
            row, _ = self._row(db, digest)
            if row["state"] == target and row["reviewer"] == reviewer:
                pass
            elif row["state"] != "PENDING_REVIEW":
                raise EvaluationError("review already decided")
            else:
                db.execute(
                    "UPDATE evaluations SET state=?,reviewer=? WHERE digest=?",
                    (target, reviewer, digest),
                )
                self._event(db, digest, target, reviewer)
        return self.get(digest)

    def record(self, digest):
        """Record only neutral feedback via the real local K-ALEF pipeline."""
        with self._transaction() as db:
            row, receipt = self._row(db, digest)
            if row["state"] == "LOCAL_REVIEW_RECORDED":
                pass
            elif row["state"] != "REVIEW_APPROVED_LOCAL":
                raise EvaluationError("explicit local review required")
            else:
                if not BRIDGE.is_file():
                    raise EvaluationError("canonical local K-ALEF bridge unavailable")
                # The bridge has no global store or external publisher. It
                # returns only a neutral local review result; its memory is
                # ephemeral. This transaction journals the authoritative local
                # receipt; a crash before commit can safely recreate the preview.
                try:
                    process = subprocess.run(
                        [sys.executable, str(BRIDGE)],
                        input=_json({"receipt": receipt, "reviewer": row["reviewer"]}),
                        capture_output=True,
                        text=True,
                        timeout=15,
                        check=True,
                        env={
                            "PATH": os.environ.get("PATH", ""),
                            "PYTHONIOENCODING": "utf-8",
                        },
                    )
                    feedback = json.loads(process.stdout)
                except (OSError, subprocess.SubprocessError, ValueError) as exc:
                    raise EvaluationError(
                        "local K-ALEF bridge failed; review retained"
                    ) from exc
                if (
                    not isinstance(feedback, dict)
                    or feedback.get("receiptDigest") != digest
                    or feedback.get("status") != "LOCAL_REVIEW_RECORDED"
                    or feedback.get("classification") != "SIMULATED"
                    or feedback.get("verifiedPositive") != 0
                    or feedback.get("outcomeCount") != 0
                    or feedback.get("productionPromotionAllowed") is not False
                    or feedback.get("externalSubmissionAllowed") is not False
                    or feedback.get("workerExecutionVerified") is not False
                ):
                    raise EvaluationError("invalid local K-ALEF bridge receipt")
                db.execute(
                    "UPDATE evaluations SET state=?,feedback=? WHERE digest=?",
                    ("LOCAL_REVIEW_RECORDED", _json(feedback), digest),
                )
                self._event(db, digest, "LOCAL_REVIEW_RECORDED", row["reviewer"])
        return self.get(digest)

    def status(self, limit=100):
        if type(limit) is not int or not 1 <= limit <= 100:
            raise EvaluationError("status limit must be 1 to 100")
        with self._transaction() as db:
            count = db.execute("SELECT count(*) FROM evaluations").fetchone()[0]
            ids = [
                row[0]
                for row in db.execute(
                    "SELECT digest FROM evaluations ORDER BY digest LIMIT ?", (limit,)
                )
            ]
            entries = []
            for digest in ids:
                row, receipt = self._row(db, digest)
                entries.append(
                    {
                        "receiptDigest": digest,
                        "engine": receipt["engine"],
                        "decision": receipt["decision"],
                        "state": row["state"],
                    }
                )
            return {
                "classification": "SIMULATED",
                "scope": self.scope.as_dict(),
                "count": count,
                "returned": len(entries),
                "evaluations": entries,
                "productionPromotionAllowed": False,
            }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--journal", type=Path, required=True)
    parser.add_argument("--profile", choices=sorted(PROFILES), required=True)
    parser.add_argument("--tenant", required=True)
    parser.add_argument("--compartment", required=True)
    commands = parser.add_subparsers(dest="action", required=True)
    ingest = commands.add_parser("ingest")
    ingest.add_argument("bundle", type=Path)
    inspect = commands.add_parser("get")
    inspect.add_argument("digest")
    review = commands.add_parser("review")
    review.add_argument("digest")
    review.add_argument("--reviewer", required=True)
    review.add_argument(
        "--decision", choices=["APPROVE_LOCAL_REVIEW", "REJECT"], required=True
    )
    record = commands.add_parser("record")
    record.add_argument("digest")
    commands.add_parser("status")
    args = parser.parse_args()
    try:
        journal = ReviewJournal(
            args.journal, Scope(args.profile, args.tenant, args.compartment)
        )
        if args.action == "ingest":
            result = journal.ingest(load_manifest(args.bundle))
        elif args.action == "get":
            result = journal.get(args.digest)
        elif args.action == "review":
            result = journal.decide(args.digest, args.reviewer, args.decision)
        elif args.action == "record":
            result = journal.record(args.digest)
        else:
            result = journal.status()
    except (EvaluationError, OSError, sqlite3.Error) as exc:
        parser.error(str(exc))
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
