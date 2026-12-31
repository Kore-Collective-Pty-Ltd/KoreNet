"""Producer / reviewer / status client for the three engine bindings.

Run from an approved workload identity. The caller must supply real paired
simulation outputs; this module does not generate or relabel live telemetry.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from essl_evaluation import ENGINES, PROFILES, Scope, load_manifest
from essl_worker import SqlInbox


class EngineBinding:
    """Separate engine name and trusted deployment scope from artifact content."""

    def __init__(self, engine, inbox):
        if engine not in ENGINES:
            raise ValueError("unknown engine binding")
        self.engine = engine
        self.inbox = inbox

    def submit(self, bundle):
        return self.inbox.enqueue(self.engine, bundle)

    def status(self, digest):
        return self.inbox.status(self.engine, digest)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--engine", choices=sorted(ENGINES), required=True)
    parser.add_argument("--profile", choices=sorted(PROFILES), required=True)
    parser.add_argument("--tenant", required=True)
    parser.add_argument("--compartment", required=True)
    commands = parser.add_subparsers(dest="action", required=True)
    submit = commands.add_parser("submit")
    submit.add_argument("artifact", type=Path)
    review = commands.add_parser("review")
    review.add_argument("digest")
    review.add_argument("decision", choices=["APPROVE_SIMULATION_REVIEW", "REJECT"])
    status = commands.add_parser("status")
    status.add_argument("digest")
    args = parser.parse_args()
    inbox = SqlInbox(Scope(args.profile, args.tenant, args.compartment))
    binding = EngineBinding(args.engine, inbox)
    try:
        if args.action == "submit":
            result = binding.submit(load_manifest(args.artifact))
        elif args.action == "review":
            result = inbox.review(
                args.engine, args.digest, args.decision == "APPROVE_SIMULATION_REVIEW"
            )
        else:
            result = binding.status(args.digest)
    except Exception:
        # Secrets, artifact contents and SQL connection details are never logged.
        parser.error("operation failed or unavailable; reconcile by original digest")
    print(json.dumps(result, default=str, sort_keys=True))


if __name__ == "__main__":
    main()
