#!/usr/bin/env python3
"""KoreNet sovereign approval-envelope **signer CLI** (fail-closed, non-authoritative).

A sovereign signer runs this LOCALLY with a private key THEY ALREADY CONTROL to
produce an RS256 approval envelope for a specific runbook execution. It is a thin,
auditable wrapper over ``approval_signing.build_signed_envelope`` — it mints NO
authority, lifts NO gate, and executes NOTHING. The envelope it emits is still
subject to EVERY runbook-executor gate:

  1. trusted-authority registry membership (authorityId + role + sourceChannel + RS256)
  2. context binding (runbookId + correlationId + parametersSha256)
  3. temporal window (issuedAt/expiresAt, <=5 min lifetime, 30s skew)
  4. single-use nonce (durable replay store)
  5. PNR preflight (GO-LIVE Armed, kill-switch clear)
  6. the exact operator phrase ``CONFIRM RUNBOOK EXECUTION: <runbookId>``

Security posture:
  * The private key is NEVER accepted as a plaintext CLI argument (it would leak
    into shell history and the process table). Supply it via a file, an env var
    holding the file PATH, or stdin.
  * A key passphrase is only ever read from an env var name you pass, never inline.
  * The private key and passphrase are never written to stdout/stderr or logs.
  * ``build_signed_envelope`` self-verifies before returning, so a signature that
    would not verify is never emitted.

Examples
--------
Generate a keypair (operator keeps the private key; register only the public):
    python sign_approval.py keygen --public-out authority.pub.pem --private-out authority.key.pem

Sign an approval for a runbook execution:
    python sign_approval.py sign \
        --private-key-file authority.key.pem \
        --authority-id sovereign:bryan-maiden \
        --authority-role master-sovereign \
        --source-channel teams:korenet-compliance-ops \
        --runbook-id RB-SETTLEMENT-RETRY-001 \
        --correlation-id 5f6b2c9e-4a1d-4e2f-9b3a-1c2d3e4f5a6b \
        --parameters-file params.json \
        --out envelope.json

Verify an envelope (read-only, mirrors the executor's structural/temporal/sig checks):
    python sign_approval.py verify \
        --envelope-file envelope.json \
        --public-key-file authority.pub.pem \
        --parameters-file params.json \
        --runbook-id RB-SETTLEMENT-RETRY-001 \
        --correlation-id 5f6b2c9e-4a1d-4e2f-9b3a-1c2d3e4f5a6b
"""

from __future__ import annotations

import argparse
import json
import os
import stat
import sys
from pathlib import Path
from typing import Any

from approval_signing import (
    ApprovalSigningError,
    build_signed_envelope,
    derive_public_key_pem,
    evaluate_envelope,
    generate_rsa_keypair,
    hash_parameters,
    public_key_fingerprint,
)


def _fail(message: str, code: int = 2) -> "None":
    print(f"ERROR: {message}", file=sys.stderr)
    raise SystemExit(code)


def _load_private_key_pem(args: argparse.Namespace) -> str:
    """Resolve the private key PEM from a file, env-var PATH, or stdin — never inline."""
    if getattr(args, "private_key_file", None):
        path = Path(args.private_key_file)
        if not path.is_file():
            _fail(f"--private-key-file not found: {path}")
        return path.read_text(encoding="utf-8")
    env_path = os.environ.get("KORENET_APPROVAL_SIGNING_KEY_FILE")
    if env_path:
        path = Path(env_path)
        if not path.is_file():
            _fail(f"KORENET_APPROVAL_SIGNING_KEY_FILE not found: {path}")
        return path.read_text(encoding="utf-8")
    if getattr(args, "private_key_stdin", False):
        data = sys.stdin.read()
        if not data.strip():
            _fail("expected a PEM private key on stdin but received nothing")
        return data
    _fail(
        "no private key source. Use --private-key-file PATH, set "
        "KORENET_APPROVAL_SIGNING_KEY_FILE=PATH, or pass --private-key-stdin. "
        "The key is never accepted as an inline argument."
    )
    raise AssertionError("unreachable")  # pragma: no cover


def _load_password(args: argparse.Namespace) -> bytes | None:
    name = getattr(args, "password_env", None)
    if not name:
        return None
    value = os.environ.get(name)
    if value is None:
        _fail(f"--password-env {name} is set but that env var is not defined")
    return value.encode("utf-8") if value else None


def _load_parameters(args: argparse.Namespace) -> dict[str, Any]:
    raw: str
    if getattr(args, "parameters_file", None):
        path = Path(args.parameters_file)
        if not path.is_file():
            _fail(f"--parameters-file not found: {path}")
        raw = path.read_text(encoding="utf-8")
    elif getattr(args, "parameters_json", None):
        raw = args.parameters_json
    elif getattr(args, "parameters_stdin", False):
        raw = sys.stdin.read()
    else:
        # An empty-object parameter set is valid and common for read/repair runbooks.
        return {}
    try:
        parsed = json.loads(raw)
    except json.JSONDecodeError as exc:
        _fail(f"parameters is not valid JSON: {exc}")
        raise AssertionError("unreachable")  # pragma: no cover
    if not isinstance(parsed, dict):
        _fail("parameters must be a JSON object (e.g. {\"key\": \"value\"})")
    return parsed


def _emit(obj: Any, out: str | None, compact: bool) -> None:
    text = json.dumps(obj, indent=None if compact else 2, sort_keys=False)
    if out:
        Path(out).write_text(text + "\n", encoding="utf-8")
        print(f"wrote {out}", file=sys.stderr)
    else:
        print(text)


def cmd_sign(args: argparse.Namespace) -> int:
    private_key_pem = _load_private_key_pem(args)
    password = _load_password(args)
    parameters = _load_parameters(args)
    try:
        envelope = build_signed_envelope(
            private_key_pem=private_key_pem,
            authority_id=args.authority_id,
            authority_role=args.authority_role,
            source_channel=args.source_channel,
            runbook_id=args.runbook_id,
            parameters=parameters,
            correlation_id=args.correlation_id,
            nonce=args.nonce,
            lifetime_seconds=args.lifetime_seconds,
            password=password,
        )
    except ApprovalSigningError as exc:
        _fail(str(exc))
        raise AssertionError("unreachable")  # pragma: no cover
    finally:
        # Best-effort scrub of the in-memory PEM string reference.
        private_key_pem = ""  # noqa: F841
    _emit(envelope.to_dict(), args.out, args.compact)
    print(
        "signed OK — this envelope authorises NOTHING on its own. The executor "
        f"still requires: trusted-authority membership for '{args.authority_id}', "
        "single-use nonce, PNR preflight (Armed + kill-switch clear), and the "
        f"exact phrase: CONFIRM RUNBOOK EXECUTION: {args.runbook_id}",
        file=sys.stderr,
    )
    return 0


def cmd_verify(args: argparse.Namespace) -> int:
    envelope_path = Path(args.envelope_file)
    public_key_path = Path(args.public_key_file)
    if not envelope_path.is_file():
        _fail(f"--envelope-file not found: {envelope_path}")
    if not public_key_path.is_file():
        _fail(f"--public-key-file not found: {public_key_path}")
    try:
        envelope = json.loads(envelope_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        _fail(f"envelope is not valid JSON: {exc}")
        raise AssertionError("unreachable")  # pragma: no cover
    public_key_pem = public_key_path.read_text(encoding="utf-8")
    parameters = _load_parameters(args) if (
        args.parameters_file or args.parameters_json or args.parameters_stdin
    ) else None
    allowed, reason = evaluate_envelope(
        envelope,
        public_key_pem,
        parameters=parameters,
        runbook_id=args.runbook_id,
        correlation_id=args.correlation_id,
    )
    result = {
        "allowed": allowed,
        "reason": reason,
        "note": (
            "READ-ONLY structural/temporal/signature check. Does NOT enforce the "
            "single-use nonce store, PNR preflight, or acceptance-receipt signing "
            "— those are runtime gates the executor owns."
        ),
    }
    _emit(result, None, args.compact)
    return 0 if allowed else 1


def cmd_inspect(args: argparse.Namespace) -> int:
    path = Path(args.envelope_file)
    if not path.is_file():
        _fail(f"--envelope-file not found: {path}")
    try:
        envelope = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        _fail(f"envelope is not valid JSON: {exc}")
        raise AssertionError("unreachable")  # pragma: no cover
    redacted = {k: v for k, v in envelope.items() if k != "signature"}
    redacted["signaturePresent"] = bool(envelope.get("signature"))
    _emit(redacted, None, args.compact)
    return 0


def cmd_keygen(args: argparse.Namespace) -> int:
    private_pem, public_pem = generate_rsa_keypair(args.bits)
    Path(args.public_out).write_text(public_pem, encoding="utf-8")
    print(f"wrote public key -> {args.public_out}", file=sys.stderr)
    print(f"fingerprint: {public_key_fingerprint(public_pem)}", file=sys.stderr)
    if args.private_out:
        priv_path = Path(args.private_out)
        priv_path.write_text(private_pem, encoding="utf-8")
        try:
            os.chmod(priv_path, stat.S_IRUSR | stat.S_IWUSR)  # 0600 where supported
        except OSError:
            pass
        print(
            f"wrote PRIVATE key -> {args.private_out} (protect this; register only "
            "the PUBLIC key with trusted_authority_registry.py)",
            file=sys.stderr,
        )
    else:
        # Emit the private key to stdout ONLY when no file was given, so it is not
        # silently persisted. The operator is responsible for protecting it.
        sys.stdout.write(private_pem)
    return 0


def cmd_hash_params(args: argparse.Namespace) -> int:
    parameters = _load_parameters(args)
    print(hash_parameters(parameters))
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="sign_approval.py",
        description=(
            "KoreNet sovereign approval-envelope signer CLI (RS256, fail-closed). "
            "Mints no authority; every emitted envelope remains fully gated by the "
            "runbook-executor."
        ),
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_sign = sub.add_parser("sign", help="produce a signed RS256 approval envelope")
    p_sign.add_argument("--private-key-file", help="path to the RSA private key PEM")
    p_sign.add_argument(
        "--private-key-stdin",
        action="store_true",
        help="read the RSA private key PEM from stdin",
    )
    p_sign.add_argument(
        "--password-env",
        help="name of an env var holding the private-key passphrase (never inline)",
    )
    p_sign.add_argument("--authority-id", required=True, help="e.g. sovereign:bryan-maiden")
    p_sign.add_argument("--authority-role", required=True, help="e.g. master-sovereign")
    p_sign.add_argument(
        "--source-channel",
        required=True,
        help="e.g. teams:korenet-compliance-ops (the reserved 'pandora' channel is rejected)",
    )
    p_sign.add_argument("--runbook-id", required=True, help="e.g. RB-SETTLEMENT-RETRY-001")
    p_sign.add_argument(
        "--correlation-id",
        help="UUID binding the approval to one execution (generated if omitted)",
    )
    p_sign.add_argument("--nonce", help="override the single-use nonce (generated if omitted)")
    p_sign.add_argument(
        "--lifetime-seconds",
        type=int,
        default=300,
        help="approval lifetime, 1..300 seconds (default 300)",
    )
    g_params = p_sign.add_mutually_exclusive_group()
    g_params.add_argument("--parameters-file", help="path to the runbook parameters JSON object")
    g_params.add_argument("--parameters-json", help="inline runbook parameters JSON object")
    g_params.add_argument(
        "--parameters-stdin", action="store_true", help="read parameters JSON from stdin"
    )
    p_sign.add_argument("--out", help="write the envelope to this file (default: stdout)")
    p_sign.add_argument("--compact", action="store_true", help="emit compact JSON")
    p_sign.set_defaults(func=cmd_sign)

    p_verify = sub.add_parser(
        "verify", help="verify an envelope's signature/structure/window (read-only)"
    )
    p_verify.add_argument("--envelope-file", required=True)
    p_verify.add_argument("--public-key-file", required=True)
    p_verify.add_argument("--runbook-id", help="assert the envelope is bound to this runbook")
    p_verify.add_argument("--correlation-id", help="assert the envelope is bound to this correlationId")
    g_vparams = p_verify.add_mutually_exclusive_group()
    g_vparams.add_argument("--parameters-file", help="assert parametersSha256 matches this params file")
    g_vparams.add_argument("--parameters-json", help="assert parametersSha256 matches inline params")
    g_vparams.add_argument("--parameters-stdin", action="store_true", help="read params from stdin")
    p_verify.add_argument("--compact", action="store_true")
    p_verify.set_defaults(func=cmd_verify)

    p_inspect = sub.add_parser("inspect", help="print an envelope's fields (signature redacted)")
    p_inspect.add_argument("--envelope-file", required=True)
    p_inspect.add_argument("--compact", action="store_true")
    p_inspect.set_defaults(func=cmd_inspect)

    p_keygen = sub.add_parser(
        "keygen", help="generate an RSA keypair (register only the PUBLIC key)"
    )
    p_keygen.add_argument("--public-out", required=True, help="write the public key PEM here")
    p_keygen.add_argument(
        "--private-out",
        help="write the private key PEM here (0600); if omitted it is printed to stdout",
    )
    p_keygen.add_argument("--bits", type=int, default=4096, help="RSA key size (>=2048, default 4096)")
    p_keygen.set_defaults(func=cmd_keygen)

    p_hash = sub.add_parser(
        "hash-parameters", help="print the parametersSha256 for a params JSON object"
    )
    g_hparams = p_hash.add_mutually_exclusive_group()
    g_hparams.add_argument("--parameters-file")
    g_hparams.add_argument("--parameters-json")
    g_hparams.add_argument("--parameters-stdin", action="store_true")
    p_hash.set_defaults(func=cmd_hash_params)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return int(args.func(args))
    except ApprovalSigningError as exc:
        _fail(str(exc))
        return 2  # pragma: no cover


if __name__ == "__main__":
    raise SystemExit(main())
