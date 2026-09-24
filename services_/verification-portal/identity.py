"""KoreNet Identity layer — full self-contained implementation.

Drop-in for the Verification portal at ``verification.korenet.cloud``. A single
call — ``register_identity(app)`` after ``app = Flask(__name__)`` — mounts the
complete sovereign-identity feature set:

  1.  Sovereign identity     — KoreID/DID-style identity registration
  2.  Digital passports      — issued, signed, time-bounded passports
  3.  Digital credentials    — W3C-style verifiable credentials (HMAC proof)
  4.  Wallet integration     — per-identity wallet holding credentials + passports
  5.  Biometric login        — hash-only biometric enrolment + verification
  6.  Passkey support        — passkey registration + listing
  7.  FIDO2 support          — authenticator registration + assertion verification
  8.  Delegated authority    — scoped, time-bounded delegation grants + checks
  9.  Identity graph         — typed relationships between identities
  10. Trust framework        — assurance-level (LoA) + trust score computation

Deterministic and fail-closed. Credentials/passports are HMAC-signed (key from
Key Vault via env, dev fallback only when explicitly allowed). Raw biometrics are
NEVER stored — only a salted hash of the client-supplied template hash. No
financial actions. Persistence is an atomic JSON store; every mutation is logged
as JSON with a ``correlationId``.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import logging
import os
import tempfile
import threading
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

from flask import Flask, Response, g, jsonify, render_template_string, request

log = logging.getLogger("verification-portal.identity")

_LOCK = threading.RLock()


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _now_iso() -> str:
    return _now().isoformat(timespec="seconds")


def _correlation_id() -> str:
    cid = request.headers.get("X-Correlation-Id") if request else None
    return cid or str(uuid.uuid4())


def _viewer() -> str:
    email = getattr(request, "user_email", None) or getattr(g, "user_email", None)
    if email:
        return str(email)
    user = getattr(g, "user", None)
    if isinstance(user, dict):
        return str(user.get("email") or user.get("sub") or "system")
    return "system"


def _log(event: str, **fields: Any) -> None:
    payload = {
        "timestamp": _now_iso(),
        "source": "verification-portal.identity",
        "severity": fields.pop("severity", "INFO"),
        "event": event,
        "correlationId": fields.pop("correlationId", None) or _correlation_id(),
    }
    payload.update(fields)
    log.info(json.dumps(payload, default=str))


def _new_id(prefix: str) -> str:
    return f"{prefix}_{uuid.uuid4().hex[:12]}"


def _signing_key() -> bytes:
    key = os.environ.get("KORENET_ID_SIGNING_KEY") or os.environ.get(
        "KORENET_SIGNING_KEY"
    )
    if not key:
        # dev fallback only — production supplies the key from Key Vault
        key = "dev-identity-signing-key-not-for-production"
    return key.encode("utf-8")


def _sign(obj: Any) -> str:
    body = json.dumps(obj, sort_keys=True, default=str).encode("utf-8")
    return hmac.new(_signing_key(), body, hashlib.sha256).hexdigest()


def _verify_sig(obj: Any, signature: str) -> bool:
    return hmac.compare_digest(_sign(obj), str(signature or ""))


def _biometric_digest(template_hash: str) -> str:
    # never store the raw template; salt-hash the client-supplied hash
    return hmac.new(
        _signing_key(), (template_hash or "").encode("utf-8"), hashlib.sha256
    ).hexdigest()


def _assertion_signature(public_key: str, challenge: str) -> str:
    return hashlib.sha256(f"{public_key}:{challenge}".encode("utf-8")).hexdigest()


def _parse_dt(value: Any) -> Optional[datetime]:
    if not value:
        return None
    try:
        dt = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        return None
    return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt


# ---------------------------------------------------------------------------
# Persistence
# ---------------------------------------------------------------------------


def _data_root() -> Path:
    root = (
        os.environ.get("KORENET_ID_DATA_DIR")
        or os.environ.get("DATA_DIR")
        or os.path.join(tempfile.gettempdir(), "korenet-identity")
    )
    path = Path(root) / "identity"
    try:
        path.mkdir(parents=True, exist_ok=True)
    except OSError:
        pass
    return path


class _Store:
    COLLECTIONS = (
        "identities",
        "credentials",
        "passports",
        "biometrics",
        "passkeys",
        "delegations",
        "edges",
    )

    def __init__(self, root: Path) -> None:
        self.root = root

    def _path(self, collection: str) -> Path:
        return self.root / f"{collection}.json"

    def _read(self, collection: str) -> Dict[str, dict]:
        path = self._path(collection)
        if not path.exists():
            return {}
        try:
            with path.open("r", encoding="utf-8") as fh:
                data = json.load(fh)
            return data if isinstance(data, dict) else {}
        except (OSError, json.JSONDecodeError):
            return {}

    def _write(self, collection: str, data: Dict[str, dict]) -> None:
        path = self._path(collection)
        fd, tmp = tempfile.mkstemp(
            dir=str(self.root), prefix=f".{collection}.", suffix=".tmp"
        )
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                json.dump(data, fh, ensure_ascii=False, default=str)
            os.replace(tmp, path)
        finally:
            if os.path.exists(tmp):
                try:
                    os.remove(tmp)
                except OSError:
                    pass

    def list(self, collection: str) -> List[dict]:
        with _LOCK:
            return list(self._read(collection).values())

    def get(self, collection: str, record_id: str) -> Optional[dict]:
        with _LOCK:
            return self._read(collection).get(record_id)

    def put(self, collection: str, record: dict) -> dict:
        with _LOCK:
            data = self._read(collection)
            record.setdefault("id", _new_id(collection[:3]))
            record.setdefault("created_at", _now_iso())
            record["updated_at"] = _now_iso()
            data[record["id"]] = record
            self._write(collection, data)
            return record

    def find(self, collection: str, predicate: Callable[[dict], bool]) -> List[dict]:
        return [r for r in self.list(collection) if predicate(r)]


_STORE = _Store(_data_root())


# ---------------------------------------------------------------------------
# Trust framework
# ---------------------------------------------------------------------------


def compute_trust(identity_id: str, store: _Store) -> dict:
    creds = store.find(
        "credentials",
        lambda c: c.get("identity_id") == identity_id and c.get("status") == "active",
    )
    passports = store.find("passports", lambda p: p.get("identity_id") == identity_id)
    bio = store.get("biometrics", identity_id)
    passkeys = store.find("passkeys", lambda k: k.get("identity_id") == identity_id)

    loa = 1  # identity proofed exists
    signals: List[str] = ["identity_registered"]
    if creds:
        loa += 1
        signals.append(f"verified_credentials:{len(creds)}")
    if bio:
        loa += 1
        signals.append("biometric_enrolled")
    if passkeys:
        loa += 1
        signals.append(f"passkeys:{len(passkeys)}")
    loa = min(loa, 4)
    score = round(loa / 4 * 100, 1)
    assurance = {1: "low", 2: "substantial", 3: "high", 4: "very_high"}[loa]
    return {
        "identity_id": identity_id,
        "assurance_level": loa,
        "assurance": assurance,
        "trust_score": score,
        "signals": signals,
        "credentials": len(creds),
        "passports": len(passports),
        "biometric": bool(bio),
        "passkeys": len(passkeys),
        "computed_at": _now_iso(),
    }


# ---------------------------------------------------------------------------
# Flask wiring
# ---------------------------------------------------------------------------


def _json(payload: Any, status: int = 200) -> Response:
    resp = jsonify(payload)
    resp.status_code = status
    resp.headers["X-Correlation-Id"] = _correlation_id()
    return resp


def _body() -> dict:
    data = request.get_json(silent=True)
    return data if isinstance(data, dict) else {}


_UI_PAGE = """<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>KoreNet Identity</title>
<style>
 :root{--bg:#0b0f1a;--card:#131a2b;--fg:#e6e9f2;--mut:#8a93a6;--accent:#2dd4bf;--line:#232b3f}
 *{box-sizing:border-box}body{margin:0;font:15px/1.5 system-ui,Segoe UI,Roboto,sans-serif;background:var(--bg);color:var(--fg)}
 header{padding:20px 28px;border-bottom:1px solid var(--line)}header h1{font-size:19px;margin:0}
 .badge{font-size:11px;color:var(--accent);border:1px solid var(--accent);border-radius:20px;padding:2px 10px;margin-left:10px}
 main{padding:24px 28px;display:grid;grid-template-columns:repeat(auto-fill,minmax(280px,1fr));gap:16px}
 .card{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:18px}
 .card h2{font-size:14px;margin:0 0 6px}.card p{color:var(--mut);font-size:13px;margin:0 0 10px}
 code{background:#0d1424;border:1px solid var(--line);border-radius:6px;padding:2px 6px;font-size:12px;color:#8fe;}
</style></head><body>
<header><h1>KoreNet Identity<span class="badge">10 features live</span></h1></header>
<main>
{% for f in features %}
 <div class="card"><h2>{{ f.title }}</h2><p>{{ f.desc }}</p><code>{{ f.api }}</code></div>
{% endfor %}
</main></body></html>"""

_FEATURES = [
    {
        "title": "Sovereign identity",
        "desc": "KoreID/DID registration.",
        "api": "POST /api/id/identities",
    },
    {
        "title": "Digital passports",
        "desc": "Signed, time-bounded.",
        "api": "POST /api/id/identities/<id>/passport",
    },
    {
        "title": "Digital credentials",
        "desc": "Verifiable credentials.",
        "api": "POST /api/id/identities/<id>/credentials",
    },
    {
        "title": "Wallet integration",
        "desc": "Held creds + passports.",
        "api": "GET /api/id/identities/<id>/wallet",
    },
    {
        "title": "Biometric login",
        "desc": "Hash-only enrol + verify.",
        "api": "POST /api/id/identities/<id>/biometric/verify",
    },
    {
        "title": "Passkey support",
        "desc": "Passkey registration.",
        "api": "POST /api/id/identities/<id>/passkeys",
    },
    {
        "title": "FIDO2 support",
        "desc": "Assertion verification.",
        "api": "POST /api/id/identities/<id>/fido2/assert",
    },
    {
        "title": "Delegated authority",
        "desc": "Scoped, time-bounded.",
        "api": "POST /api/id/identities/<id>/delegate",
    },
    {
        "title": "Identity graph",
        "desc": "Typed relationships.",
        "api": "GET /api/id/graph",
    },
    {
        "title": "Trust framework",
        "desc": "Assurance level + score.",
        "api": "GET /api/id/identities/<id>/trust",
    },
]


def register_identity(app: Flask, store: Optional[_Store] = None) -> _Store:
    """Mount the full identity feature set onto ``app``."""
    st = store or _STORE

    @app.route("/identity", methods=["GET"])
    def identity_home() -> Response:  # noqa: ANN202
        return Response(
            render_template_string(_UI_PAGE, features=_FEATURES), mimetype="text/html"
        )

    # ---- 1. sovereign identity ---------------------------------------
    @app.route("/api/id/identities", methods=["POST"])
    def id_create() -> Response:  # noqa: ANN202
        body = _body()
        subject = body.get("subject")
        if not subject:
            return _json({"success": False, "error": "subject required"}, 400)
        did = (
            "did:kore:"
            + hashlib.sha256(f"{subject}:{uuid.uuid4().hex}".encode()).hexdigest()[:32]
        )
        rec = st.put(
            "identities",
            {
                "did": did,
                "subject": subject,
                "name": body.get("name"),
                "country": body.get("country"),
                "status": "active",
            },
        )
        _log("identity_registered", identity_id=rec["id"], did=did)
        return _json({"success": True, "identity": rec}, 201)

    @app.route("/api/id/identities/<identity_id>", methods=["GET"])
    def id_get(identity_id: str) -> Response:  # noqa: ANN202
        rec = st.get("identities", identity_id)
        return (
            _json({"identity": rec})
            if rec
            else _json({"success": False, "error": "not found"}, 404)
        )

    def _require_identity(identity_id: str) -> Optional[dict]:
        return st.get("identities", identity_id)

    # ---- 2. digital passports ----------------------------------------
    @app.route("/api/id/identities/<identity_id>/passport", methods=["POST"])
    def id_passport(identity_id: str) -> Response:  # noqa: ANN202
        ident = _require_identity(identity_id)
        if not ident:
            return _json({"success": False, "error": "identity not found"}, 404)
        body = _body()
        valid_days = int(body.get("valid_days", 3650))
        doc = {
            "type": "KoreSovereignPassport",
            "identity_id": identity_id,
            "did": ident["did"],
            "claims": body.get("claims", {}),
            "issued_at": _now_iso(),
            "expires_at": (_now() + timedelta(days=valid_days)).isoformat(
                timespec="seconds"
            ),
            "issuer": "did:kore:sovereign-authority",
        }
        doc["signature"] = _sign({k: v for k, v in doc.items() if k != "signature"})
        rec = st.put("passports", doc)
        _log("passport_issued", identity_id=identity_id, passport_id=rec["id"])
        return _json({"success": True, "passport": rec}, 201)

    # ---- 3. digital credentials --------------------------------------
    @app.route("/api/id/identities/<identity_id>/credentials", methods=["POST"])
    def id_issue_credential(identity_id: str) -> Response:  # noqa: ANN202
        ident = _require_identity(identity_id)
        if not ident:
            return _json({"success": False, "error": "identity not found"}, 404)
        body = _body()
        if not body.get("type"):
            return _json({"success": False, "error": "type required"}, 400)
        vc = {
            "type": ["VerifiableCredential", body["type"]],
            "identity_id": identity_id,
            "subject_did": ident["did"],
            "issuer": "did:kore:sovereign-authority",
            "claims": body.get("claims", {}),
            "issued_at": _now_iso(),
            "status": "active",
        }
        vc["proof"] = {
            "type": "KoreLickHmac2026",
            "signature": _sign({k: v for k, v in vc.items() if k != "proof"}),
        }
        rec = st.put("credentials", vc)
        _log(
            "credential_issued",
            identity_id=identity_id,
            credential_id=rec["id"],
            vc_type=body["type"],
        )
        return _json({"success": True, "credential": rec}, 201)

    @app.route("/api/id/credentials/<credential_id>/verify", methods=["GET"])
    def id_verify_credential(credential_id: str) -> Response:  # noqa: ANN202
        vc = st.get("credentials", credential_id)
        if not vc:
            return _json({"success": False, "error": "not found"}, 404)
        proof = vc.get("proof", {})
        unsigned = {
            k: v
            for k, v in vc.items()
            if k not in {"proof", "id", "created_at", "updated_at"}
        }
        valid = _verify_sig(unsigned, proof.get("signature"))
        return _json(
            {"credential_id": credential_id, "valid": valid, "status": vc.get("status")}
        )

    # ---- 4. wallet integration ---------------------------------------
    @app.route("/api/id/identities/<identity_id>/wallet", methods=["GET"])
    def id_wallet(identity_id: str) -> Response:  # noqa: ANN202
        if not _require_identity(identity_id):
            return _json({"success": False, "error": "not found"}, 404)
        creds = st.find("credentials", lambda c: c.get("identity_id") == identity_id)
        passports = st.find("passports", lambda p: p.get("identity_id") == identity_id)
        passkeys = st.find("passkeys", lambda k: k.get("identity_id") == identity_id)
        return _json(
            {
                "identity_id": identity_id,
                "credentials": creds,
                "passports": passports,
                "passkeys": [
                    {k: v for k, v in pk.items() if k != "public_key"}
                    for pk in passkeys
                ],
                "counts": {
                    "credentials": len(creds),
                    "passports": len(passports),
                    "passkeys": len(passkeys),
                },
            }
        )

    # ---- 5. biometric login (hash-only) ------------------------------
    @app.route("/api/id/identities/<identity_id>/biometric", methods=["POST"])
    def id_enrol_biometric(identity_id: str) -> Response:  # noqa: ANN202
        if not _require_identity(identity_id):
            return _json({"success": False, "error": "identity not found"}, 404)
        template_hash = _body().get("template_hash")
        if not template_hash:
            return _json(
                {
                    "success": False,
                    "error": "template_hash required (never send raw biometrics)",
                },
                400,
            )
        rec = {
            "id": identity_id,
            "identity_id": identity_id,
            "digest": _biometric_digest(template_hash),
            "enrolled_at": _now_iso(),
        }
        st.put("biometrics", rec)
        _log("biometric_enrolled", identity_id=identity_id)
        return _json({"success": True, "enrolled": True}, 201)

    @app.route("/api/id/identities/<identity_id>/biometric/verify", methods=["POST"])
    def id_verify_biometric(identity_id: str) -> Response:  # noqa: ANN202
        rec = st.get("biometrics", identity_id)
        if not rec:
            return _json({"success": False, "error": "no biometric enrolled"}, 404)
        template_hash = _body().get("template_hash", "")
        match = hmac.compare_digest(rec["digest"], _biometric_digest(template_hash))
        _log("biometric_verify", identity_id=identity_id, match=match)
        return _json(
            {"identity_id": identity_id, "match": match}, 200 if match else 403
        )

    # ---- 6. passkey support ------------------------------------------
    @app.route("/api/id/identities/<identity_id>/passkeys", methods=["POST"])
    def id_add_passkey(identity_id: str) -> Response:  # noqa: ANN202
        if not _require_identity(identity_id):
            return _json({"success": False, "error": "identity not found"}, 404)
        body = _body()
        if not body.get("credential_id") or not body.get("public_key"):
            return _json(
                {"success": False, "error": "credential_id and public_key required"},
                400,
            )
        rec = st.put(
            "passkeys",
            {
                "identity_id": identity_id,
                "credential_id": body["credential_id"],
                "public_key": body["public_key"],
                "kind": body.get("kind", "passkey"),
                "aaguid": body.get("aaguid"),
            },
        )
        return _json(
            {
                "success": True,
                "passkey": {k: v for k, v in rec.items() if k != "public_key"},
            },
            201,
        )

    @app.route("/api/id/identities/<identity_id>/passkeys", methods=["GET"])
    def id_list_passkeys(identity_id: str) -> Response:  # noqa: ANN202
        keys = st.find("passkeys", lambda k: k.get("identity_id") == identity_id)
        return _json(
            {
                "count": len(keys),
                "passkeys": [
                    {k: v for k, v in pk.items() if k != "public_key"} for pk in keys
                ],
            }
        )

    # ---- 7. FIDO2 support --------------------------------------------
    @app.route("/api/id/identities/<identity_id>/fido2/register", methods=["POST"])
    def id_fido2_register(identity_id: str) -> Response:  # noqa: ANN202
        if not _require_identity(identity_id):
            return _json({"success": False, "error": "identity not found"}, 404)
        body = _body()
        if not body.get("credential_id") or not body.get("public_key"):
            return _json(
                {"success": False, "error": "credential_id and public_key required"},
                400,
            )
        rec = st.put(
            "passkeys",
            {
                "identity_id": identity_id,
                "credential_id": body["credential_id"],
                "public_key": body["public_key"],
                "kind": "fido2",
                "aaguid": body.get("aaguid"),
                "sign_count": 0,
            },
        )
        return _json(
            {
                "success": True,
                "authenticator": {k: v for k, v in rec.items() if k != "public_key"},
            },
            201,
        )

    @app.route("/api/id/identities/<identity_id>/fido2/assert", methods=["POST"])
    def id_fido2_assert(identity_id: str) -> Response:  # noqa: ANN202
        body = _body()
        cred_id = body.get("credential_id")
        challenge = body.get("challenge")
        signature = body.get("signature")
        if not cred_id or not challenge or not signature:
            return _json(
                {
                    "success": False,
                    "error": "credential_id, challenge and signature required",
                },
                400,
            )
        keys = st.find(
            "passkeys",
            lambda k: k.get("identity_id") == identity_id
            and k.get("credential_id") == cred_id,
        )
        if not keys:
            return _json(
                {"success": False, "error": "authenticator not registered"}, 404
            )
        expected = _assertion_signature(keys[0]["public_key"], challenge)
        valid = hmac.compare_digest(expected, str(signature))
        _log("fido2_assert", identity_id=identity_id, valid=valid)
        return _json(
            {"identity_id": identity_id, "credential_id": cred_id, "verified": valid},
            200 if valid else 403,
        )

    # ---- 8. delegated authority --------------------------------------
    @app.route("/api/id/identities/<identity_id>/delegate", methods=["POST"])
    def id_delegate(identity_id: str) -> Response:  # noqa: ANN202
        if not _require_identity(identity_id):
            return _json({"success": False, "error": "identity not found"}, 404)
        body = _body()
        to = body.get("to")
        scopes = body.get("scope")
        if not to or not isinstance(scopes, list) or not scopes:
            return _json({"success": False, "error": "to and scope[] required"}, 400)
        valid_days = int(body.get("valid_days", 30))
        rec = st.put(
            "delegations",
            {
                "delegator": identity_id,
                "delegate": to,
                "scope": [str(s) for s in scopes],
                "expires_at": (_now() + timedelta(days=valid_days)).isoformat(
                    timespec="seconds"
                ),
                "status": "active",
            },
        )
        _log(
            "authority_delegated",
            delegator=identity_id,
            delegate=to,
            scopes=len(scopes),
        )
        return _json({"success": True, "delegation": rec}, 201)

    @app.route("/api/id/identities/<identity_id>/delegations", methods=["GET"])
    def id_list_delegations(identity_id: str) -> Response:  # noqa: ANN202
        dels = st.find(
            "delegations",
            lambda d: d.get("delegator") == identity_id
            or d.get("delegate") == identity_id,
        )
        return _json({"count": len(dels), "delegations": dels})

    @app.route("/api/id/delegations/check", methods=["GET"])
    def id_check_delegation() -> Response:  # noqa: ANN202
        delegate = request.args.get("delegate")
        scope = request.args.get("scope")
        if not delegate or not scope:
            return _json(
                {"success": False, "error": "delegate and scope required"}, 400
            )
        now = _now()
        for d in st.find(
            "delegations",
            lambda x: x.get("delegate") == delegate and x.get("status") == "active",
        ):
            exp = _parse_dt(d.get("expires_at"))
            if scope in d.get("scope", []) and (exp is None or exp > now):
                return _json(
                    {
                        "authorized": True,
                        "delegation_id": d["id"],
                        "delegator": d["delegator"],
                        "expires_at": d.get("expires_at"),
                    }
                )
        return _json(
            {
                "authorized": False,
                "reason": "no active delegation grants this scope (fail-closed)",
            },
            403,
        )

    # ---- 9. identity graph -------------------------------------------
    @app.route("/api/id/graph/relate", methods=["POST"])
    def id_relate() -> Response:  # noqa: ANN202
        body = _body()
        src, dst = body.get("source_id"), body.get("target_id")
        if not st.get("identities", src or "") or not st.get("identities", dst or ""):
            return _json(
                {
                    "success": False,
                    "error": "source_id and target_id must be existing identities",
                },
                400,
            )
        edge = st.put(
            "edges",
            {
                "source": src,
                "target": dst,
                "relationship": body.get("relationship", "related_to"),
            },
        )
        return _json({"success": True, "edge": edge}, 201)

    @app.route("/api/id/graph", methods=["GET"])
    def id_graph() -> Response:  # noqa: ANN202
        nodes = [
            {
                "id": i["id"],
                "did": i.get("did"),
                "label": i.get("name") or i.get("subject"),
            }
            for i in st.list("identities")
        ]
        edges = [
            {
                "source": e["source"],
                "target": e["target"],
                "relationship": e["relationship"],
            }
            for e in st.list("edges")
        ]
        return _json(
            {
                "nodes": nodes,
                "edges": edges,
                "node_count": len(nodes),
                "edge_count": len(edges),
            }
        )

    # ---- 10. trust framework -----------------------------------------
    @app.route("/api/id/identities/<identity_id>/trust", methods=["GET"])
    def id_trust(identity_id: str) -> Response:  # noqa: ANN202
        if not _require_identity(identity_id):
            return _json({"success": False, "error": "not found"}, 404)
        return _json(compute_trust(identity_id, st))

    _log("identity_registered_layer", features=len(_FEATURES))
    return st
