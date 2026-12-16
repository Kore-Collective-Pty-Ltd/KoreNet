"""Read-only verification of an existing Block 07 evidence pack."""

from __future__ import annotations

import argparse
import base64
import hashlib
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from korenet_infrastructure.genesis.block07_canonical import (
    SignerAuthority,
    seal_signing_bytes,
    verify_sealed_block07,
)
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
    return json.loads(
        path.read_text(encoding="utf-8"), object_pairs_hook=_unique_object
    )


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("evidence_pack", type=Path)
    parser.add_argument("--expected-commitment")
    parser.add_argument("--known-commitments", type=Path)
    parser.add_argument("--verification-key-env", metavar="ENVIRONMENT_VARIABLE_NAME")
    parser.add_argument(
        "--prepare-signing-envelope",
        action="store_true",
        help="Emit an unsigned evidence-attestation request; never grants execution approval.",
    )
    parser.add_argument(
        "--expected-previous-block",
        metavar="0xHASH",
        help="§3 chain predecessor the pack must link to (the anchor block's parentHash).",
    )
    parser.add_argument(
        "--signer-key-id",
        help="Key Vault key NAME of the declared genesis signer (not secret material).",
    )
    parser.add_argument(
        "--signer-vault-ref",
        help="Full Key Vault key identifier (kid) URI for the declared signer.",
    )
    parser.add_argument(
        "--signer-thumbprint",
        help="Hex thumbprint of the certificate anchoring the signer's trust chain.",
    )
    parser.add_argument(
        "--signer-algorithm",
        choices=("RS256", "ES256"),
        default="RS256",
        help="Algorithm of the externally trusted signer key; Benjii P-256 uses ES256.",
    )
    parser.add_argument(
        "--signer-certificate",
        type=Path,
        help="Externally trusted public PEM certificate for co-signature verification.",
    )
    parser.add_argument(
        "--cosigner-key-id",
        help="Key Vault key NAME of the declared sovereign co-signer.",
    )
    parser.add_argument(
        "--cosigner-vault-ref",
        help="Full Key Vault key identifier (kid) URI for the declared co-signer.",
    )
    parser.add_argument(
        "--cosigner-thumbprint",
        help="Hex thumbprint of the certificate anchoring the co-signer's trust chain.",
    )
    parser.add_argument(
        "--cosigner-algorithm",
        choices=("RS256", "ES256"),
        default="RS256",
        help="Algorithm of the externally trusted co-signer key.",
    )
    parser.add_argument(
        "--cosigner-certificate",
        type=Path,
        help="Externally trusted public PEM certificate for co-signer verification.",
    )
    parser.add_argument(
        "--multisig-registry",
        type=Path,
        help=(
            "JSON list of trusted quorum signers: key_id, key_vault_ref, algorithm, "
            "plus public_key_pem_file (HSM raw-key pin) or certificate_file+thumbprint. "
            "Every entry must verify for the quorum to pass (N-of-N)."
        ),
    )
    args = parser.parse_args(argv)
    signer = None
    if (
        args.signer_key_id
        or args.signer_vault_ref
        or args.signer_thumbprint
        or args.signer_certificate
    ):
        # Partial declarations are rejected rather than half-trusted.
        if not (args.signer_key_id and args.signer_vault_ref):
            parser.error(
                "--signer-key-id and --signer-vault-ref must be given together"
            )
        if args.signer_certificate and not args.signer_thumbprint:
            parser.error("--signer-certificate requires --signer-thumbprint")
    cosigner = None
    if (
        args.cosigner_key_id
        or args.cosigner_vault_ref
        or args.cosigner_thumbprint
        or args.cosigner_certificate
    ):
        if not (args.cosigner_key_id and args.cosigner_vault_ref):
            parser.error(
                "--cosigner-key-id and --cosigner-vault-ref must be given together"
            )
        if args.cosigner_certificate and not args.cosigner_thumbprint:
            parser.error("--cosigner-certificate requires --cosigner-thumbprint")
    if args.prepare_signing_envelope and not (
        args.signer_key_id
        and args.signer_vault_ref
        and args.signer_thumbprint
        and args.signer_certificate
        and args.verification_key_env
        and args.expected_previous_block
    ):
        parser.error(
            "Signing preparation requires signer identity, trusted certificate and pin, HMAC verification, and predecessor"
        )
    try:
        if args.signer_key_id and args.signer_vault_ref:
            signer = SignerAuthority(
                key_id=args.signer_key_id,
                key_vault_ref=args.signer_vault_ref,
                algorithm=args.signer_algorithm,
                certificate_thumbprint=args.signer_thumbprint,
                certificate_pem=(
                    args.signer_certificate.read_bytes()
                    if args.signer_certificate
                    else None
                ),
            )
        if args.cosigner_key_id and args.cosigner_vault_ref:
            cosigner = SignerAuthority(
                key_id=args.cosigner_key_id,
                key_vault_ref=args.cosigner_vault_ref,
                algorithm=args.cosigner_algorithm,
                certificate_thumbprint=args.cosigner_thumbprint,
                certificate_pem=(
                    args.cosigner_certificate.read_bytes()
                    if args.cosigner_certificate
                    else None
                ),
            )
        envelope = _load_json(args.evidence_pack)
        known = _load_json(args.known_commitments) if args.known_commitments else None
        if known is not None and (
            not isinstance(known, list)
            or any(not isinstance(value, str) for value in known)
        ):
            raise ValueError("Commitment registry must be a JSON list of strings")
        key = (
            load_hmac_key_from_env(os.environ, var=args.verification_key_env)
            if args.verification_key_env
            else None
        )
        if args.prepare_signing_envelope:
            if not isinstance(envelope, dict) or any(
                field in envelope
                for field in (
                    "sovereign_signature_base64",
                    "cosigner_signature_base64",
                )
            ):
                raise ValueError(
                    "Signing preparation requires an unsigned evidence envelope"
                )
            if signer is None:
                raise ValueError("Signer authority is required")
            envelope = {
                **envelope,
                "signer_key_id": signer.key_id,
                "signer_certificate_thumbprint": signer.certificate_thumbprint,
                "sovereign_signature_algorithm": signer.algorithm,
            }
            if cosigner is not None:
                envelope = {
                    **envelope,
                    "cosigner_key_id": cosigner.key_id,
                    "cosigner_certificate_thumbprint": cosigner.certificate_thumbprint,
                    "cosigner_signature_algorithm": cosigner.algorithm,
                }
        multisig_authorities = None
        if args.multisig_registry:
            registry = _load_json(args.multisig_registry)
            if not isinstance(registry, list) or not registry:
                raise ValueError("Multisig registry must be a nonempty JSON list")
            multisig_authorities = []
            for entry in registry:
                if not isinstance(entry, dict):
                    raise ValueError("Multisig registry entries must be objects")
                key_id = entry.get("key_id")
                vault_ref = entry.get("key_vault_ref")
                if not key_id or not vault_ref:
                    raise ValueError(
                        "Each multisig registry entry requires key_id and key_vault_ref"
                    )
                public_key_pem = None
                if entry.get("public_key_pem_file"):
                    public_key_pem = (
                        args.multisig_registry.parent / entry["public_key_pem_file"]
                    ).read_bytes()
                elif entry.get("public_key_pem"):
                    public_key_pem = entry["public_key_pem"].encode("utf-8")
                certificate_pem = None
                if entry.get("certificate_file"):
                    certificate_pem = (
                        args.multisig_registry.parent / entry["certificate_file"]
                    ).read_bytes()
                if public_key_pem is None and certificate_pem is None:
                    raise ValueError(
                        f"Multisig entry {key_id!r} carries no trusted key material "
                        "(public_key_pem_file or certificate_file required)"
                    )
                multisig_authorities.append(
                    SignerAuthority(
                        key_id=key_id,
                        key_vault_ref=vault_ref,
                        algorithm=entry.get("algorithm", "RS256"),
                        certificate_thumbprint=entry.get("certificate_thumbprint"),
                        certificate_pem=certificate_pem,
                        public_key_pem=public_key_pem,
                    )
                )
        result = verify_sealed_block07(
            envelope,
            verification_key=key,
            expected_commitment=args.expected_commitment,
            known_commitments=known,
            expected_previous_block=args.expected_previous_block,
            signer_authority=signer,
            cosigner_authority=cosigner,
            multisig_authorities=multisig_authorities,
        )
        if args.prepare_signing_envelope:
            required_checks = {"B07-15", "B07-16", "B07-17", "B07-18"}
            checks = {check.id: check.status.value for check in result.checks}
            if result.failed or any(
                checks.get(check) != "PASS" for check in required_checks
            ):
                raise ValueError(
                    "Evidence integrity, candidate commitment and predecessor must verify before signing"
                )
            from korenet_infrastructure.genesis.block07_signature import (
                load_trusted_signer_key,
            )

            load_trusted_signer_key(
                signer.certificate_pem, signer.certificate_thumbprint, signer.algorithm
            )
            signing_requests = []
            for authority, destination in (
                (signer, "sovereign_signature_base64"),
                (cosigner, "cosigner_signature_base64"),
            ):
                if authority is None:
                    continue
                if authority.certificate_pem is not None:
                    load_trusted_signer_key(
                        authority.certificate_pem,
                        authority.certificate_thumbprint,
                        authority.algorithm,
                    )
                request_bytes = seal_signing_bytes(envelope, authority)
                signing_requests.append(
                    {
                        "algorithm": authority.algorithm,
                        "keyId": authority.key_vault_ref,
                        "signerKeyId": authority.key_id,
                        "payloadBase64": base64.b64encode(request_bytes).decode(
                            "ascii"
                        ),
                        "digestBase64": base64.b64encode(
                            hashlib.sha256(request_bytes).digest()
                        ).decode("ascii"),
                        "signatureDestination": destination,
                    }
                )
            primary = signing_requests[0]
            print(
                json.dumps(
                    {
                        "status": "AWAITING_SIGNATURE",
                        "purpose": "BLOCK07_EVIDENCE_ATTESTATION",
                        "algorithm": primary["algorithm"],
                        "keyId": primary["keyId"],
                        "signerKeyId": primary["signerKeyId"],
                        "executionAuthorized": False,
                        "canonical": False,
                        "payloadBase64": primary["payloadBase64"],
                        "digestBase64": primary["digestBase64"],
                        "signatureDestination": primary["signatureDestination"],
                        "signingRequests": signing_requests,
                        "envelope": envelope,
                        "verification": result.to_dict(),
                    },
                    sort_keys=True,
                    allow_nan=False,
                )
            )
            return 0
    except (OSError, ValueError, TypeError, UnicodeError, SovereignEvidenceError):
        print(
            json.dumps(
                {
                    "canonical": False,
                    "status": "FAIL",
                    "errorCode": "GENESIS_VERIFICATION_INPUT_INVALID",
                }
            )
        )
        return 1
    output = result.to_dict()
    output["status"] = (
        "PASS" if result.canonical else "FAIL" if result.failed else "UNRESOLVED"
    )
    print(json.dumps(output, sort_keys=True, allow_nan=False))
    return 0 if result.canonical else 1 if result.failed else 2


if __name__ == "__main__":
    raise SystemExit(main())
