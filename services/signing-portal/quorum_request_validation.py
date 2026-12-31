"""Fail-closed structural validation shared by the Ed25519 reader and publisher."""
import base64
import binascii
import json
import re


def validate_request(doc):
    if not isinstance(doc, dict):
        raise ValueError("Quorum request must be an object")
    request_id = doc.get("requestId")
    fields = doc.get("canonicalPayloadFields")
    signers = doc.get("authorizedSigners")
    policy = doc.get("quorumPolicy")
    if (not isinstance(request_id, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,128}", request_id)
            or not isinstance(doc.get("runbookId"), str) or not doc["runbookId"].strip()
            or not isinstance(fields, list) or not fields
            or not all(isinstance(k, str) and k for k in fields)
            or len(set(fields)) != len(fields)
            or not isinstance(signers, list) or not signers
            or not isinstance(policy, dict)
            or not isinstance(doc.get("signatures", []), list)):
        raise ValueError("Unsupported quorum request structure")
    for source in (doc, policy):
        for field in ("signatureScheme", "signatureAlgorithm", "algorithm"):
            if field in source and source[field] not in ("Ed25519", "Ed25519-over-canonical-request"):
                raise ValueError("Unsupported quorum signature scheme (Ed25519 only)")
    authorized = set()
    for signer in signers:
        if (not isinstance(signer, dict) or not isinstance(signer.get("signerId"), str)
                or not signer["signerId"].strip() or signer["signerId"] in authorized
                or not isinstance(signer.get("publicKey"), str)):
            raise ValueError("Invalid or duplicate quorum signer")
        try:
            public_key = base64.b64decode(signer["publicKey"], validate=True)
        except (ValueError, binascii.Error):
            raise ValueError("Invalid Ed25519 public key encoding") from None
        if len(public_key) != 32:
            raise ValueError("Unsupported public key format (raw Ed25519 required)")
        authorized.add(signer["signerId"])
    required = policy.get("quorumSize")
    if type(required) is not int or not 1 <= required <= len(authorized):
        raise ValueError("Invalid quorum size")
    return required, authorized


def validate_projection_spec(spec):
    if not isinstance(spec, dict) or not isinstance(spec.get("payload"), str):
        raise ValueError("Invalid quorum projection")
    payload = json.loads(spec["payload"])
    if not isinstance(payload, dict) or payload.get("kind") != "QUORUM_REQUEST_PROJECTION":
        raise ValueError("Invalid quorum projection kind")
    doc = payload.get("request")
    validate_request(doc)
    if payload.get("canonicalPayload") != {k: doc.get(k) for k in doc["canonicalPayloadFields"]}:
        raise ValueError("Projection canonical payload mismatch")
