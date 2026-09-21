"""Read-only verification of an existing Block 07 evidence pack."""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from korenet_infrastructure.genesis.block07_canonical import verify_sealed_block07
from korenet_infrastructure.sovereign._evidence import (
    SovereignEvidenceError,
    load_hmac_key_from_env,
)


def _unique_object(pairs):
    result = {}
    for name, value in pairs:
        if name in result:
            raise ValueError("Duplicate JSON field")
        result[name] = value
    return result


def _load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=_unique_object)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("evidence_pack", type=Path)
    parser.add_argument("--expected-commitment")
    parser.add_argument("--known-commitments", type=Path)
    parser.add_argument("--verification-key-env", metavar="ENVIRONMENT_VARIABLE_NAME")
    args = parser.parse_args(argv)
    try:
        envelope = _load_json(args.evidence_pack)
        known = _load_json(args.known_commitments) if args.known_commitments else None
        if known is not None and (
            not isinstance(known, list) or any(not isinstance(value, str) for value in known)
        ):
            raise ValueError("Commitment registry must be a JSON list of strings")
        key = (
            load_hmac_key_from_env(os.environ, var=args.verification_key_env)
            if args.verification_key_env else None
        )
        result = verify_sealed_block07(
            envelope,
            verification_key=key,
            expected_commitment=args.expected_commitment,
            known_commitments=known,
        )
    except (OSError, ValueError, TypeError, UnicodeError, SovereignEvidenceError):
        print(json.dumps({
            "canonical": False,
            "status": "FAIL",
            "errorCode": "GENESIS_VERIFICATION_INPUT_INVALID",
        }))
        return 1
    output = result.to_dict()
    output["status"] = "PASS" if result.canonical else "FAIL" if result.failed else "UNRESOLVED"
    print(json.dumps(output, sort_keys=True, allow_nan=False))
    return 0 if result.canonical else 1 if result.failed else 2


if __name__ == "__main__":
    raise SystemExit(main())