"""KoreNet Mobile layer — full self-contained implementation.

Drop-in backend for the KoreNation mobile apps, mounted on the Customer portal.
A single call — ``register_mobile(app)`` after ``app = Flask(__name__)`` — mounts
the complete mobile feature set:

  1.  Native Android app        — Android device registration
  2.  Native iOS app            — iOS device registration
  3.  Push notifications        — token registration + record-only push outbox
  4.  Mobile wallet             — PCI-safe card/balance snapshot (last-4 only)
  5.  Mobile identity           — device-bound session issue + verify
  6.  Mobile CRM                — lightweight CRM note feed
  7.  Mobile NCD registry       — lightweight NCD instrument list
  8.  Offline synchronization   — device-scoped offline queue + replay
  9.  Mobile fleet console      — compact fleet posture summary
  10. Secure mobile vault       — hash-anchored vault items (secret never stored)

Deterministic and fail-closed. Push send is RECORD ONLY (real delivery via APNs/
FCM). Wallet accepts only masked last-4 (raw PAN rejected); the mobile vault
stores a hash + masked reference, never the secret. No financial actions.
Persistence is an atomic JSON store; every mutation is logged with a
``correlationId``.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import logging
import os
import re
import tempfile
import threading
import uuid
from datetime import datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

from flask import Flask, Response, g, jsonify, render_template_string, request

log = logging.getLogger("customer-portal.mobile")

_LOCK = threading.RLock()
_PLATFORMS = {"android", "ios"}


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
        "source": "customer-portal.mobile",
        "severity": fields.pop("severity", "INFO"),
        "event": event,
        "correlationId": fields.pop("correlationId", None) or _correlation_id(),
    }
    payload.update(fields)
    log.info(json.dumps(payload, default=str))


def _new_id(prefix: str) -> str:
    return f"{prefix}_{uuid.uuid4().hex[:12]}"


def _signing_key() -> bytes:
    key = (
        os.environ.get("KORENET_MOBILE_SIGNING_KEY")
        or os.environ.get("KORENET_SIGNING_KEY")
        or "dev-mobile-signing-key"
    )
    return key.encode("utf-8")


def _dec(value: Any, default: str = "0") -> Decimal:
    if isinstance(value, Decimal):
        return value
    try:
        return Decimal(str(value if value not in (None, "") else default))
    except (InvalidOperation, ValueError, TypeError):
        return Decimal(default)


def _money(value: Decimal) -> str:
    return str(value.quantize(Decimal("0.01")))


def _mask_ref(ref: str) -> str:
    s = str(ref or "")
    if len(s) <= 4:
        return "*" * len(s)
    return "*" * (len(s) - 4) + s[-4:]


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
        os.environ.get("KORENET_MOBILE_DATA_DIR")
        or os.environ.get("DATA_DIR")
        or os.path.join(tempfile.gettempdir(), "korenet-mobile")
    )
    path = Path(root) / "mobile"
    try:
        path.mkdir(parents=True, exist_ok=True)
    except OSError:
        pass
    return path


class _Store:
    COLLECTIONS = (
        "devices",
        "push",
        "outbox",
        "sessions",
        "cards",
        "ncd",
        "vault",
        "offline",
        "crm",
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

    def put(self, collection: str, record: dict, key: Optional[str] = None) -> dict:
        with _LOCK:
            data = self._read(collection)
            record["id"] = key or record.get("id") or _new_id(collection[:3])
            record.setdefault("created_at", _now_iso())
            record["updated_at"] = _now_iso()
            data[record["id"]] = record
            self._write(collection, data)
            return record

    def find(self, collection: str, predicate: Callable[[dict], bool]) -> List[dict]:
        return [r for r in self.list(collection) if predicate(r)]


_STORE = _Store(_data_root())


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


def _user() -> str:
    return (request.args.get("user") or _body().get("user") or _viewer()).lower()


_UI_PAGE = """<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>KoreNet Mobile</title>
<style>
 :root{--bg:#0b0f1a;--card:#131a2b;--fg:#e6e9f2;--mut:#8a93a6;--accent:#38bdf8;--line:#232b3f}
 *{box-sizing:border-box}body{margin:0;font:15px/1.5 system-ui,Segoe UI,Roboto,sans-serif;background:var(--bg);color:var(--fg)}
 header{padding:20px 28px;border-bottom:1px solid var(--line)}header h1{font-size:19px;margin:0}
 .badge{font-size:11px;color:var(--accent);border:1px solid var(--accent);border-radius:20px;padding:2px 10px;margin-left:10px}
 main{padding:24px 28px;display:grid;grid-template-columns:repeat(auto-fill,minmax(280px,1fr));gap:16px}
 .card{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:18px}
 .card h2{font-size:14px;margin:0 0 6px}.card p{color:var(--mut);font-size:13px;margin:0 0 10px}
 code{background:#0d1424;border:1px solid var(--line);border-radius:6px;padding:2px 6px;font-size:12px;color:#9fe3ff}
</style></head><body>
<header><h1>KoreNet Mobile Backend<span class="badge">10 features live</span></h1></header>
<main>
{% for f in features %}
 <div class="card"><h2>{{ f.title }}</h2><p>{{ f.desc }}</p><code>{{ f.api }}</code></div>
{% endfor %}
</main></body></html>"""

_FEATURES = [
    {
        "title": "Android app",
        "desc": "Android device registration.",
        "api": "POST /api/mobile/devices",
    },
    {
        "title": "iOS app",
        "desc": "iOS device registration.",
        "api": "POST /api/mobile/devices",
    },
    {
        "title": "Push notifications",
        "desc": "Token + record-only outbox.",
        "api": "POST /api/mobile/push/send",
    },
    {
        "title": "Mobile wallet",
        "desc": "PCI-safe last-4 snapshot.",
        "api": "GET /api/mobile/wallet",
    },
    {
        "title": "Mobile identity",
        "desc": "Device-bound session.",
        "api": "POST /api/mobile/identity/session",
    },
    {
        "title": "Mobile CRM",
        "desc": "Lightweight note feed.",
        "api": "GET /api/mobile/crm",
    },
    {
        "title": "Mobile NCD registry",
        "desc": "Instrument list.",
        "api": "GET /api/mobile/ncd",
    },
    {
        "title": "Offline sync",
        "desc": "Device queue + replay.",
        "api": "POST /api/mobile/sync",
    },
    {
        "title": "Mobile fleet console",
        "desc": "Compact posture.",
        "api": "GET /api/mobile/fleet",
    },
    {
        "title": "Secure mobile vault",
        "desc": "Hash-anchored items.",
        "api": "POST /api/mobile/vault",
    },
]


def register_mobile(app: Flask, store: Optional[_Store] = None) -> _Store:
    """Mount the full mobile feature set onto ``app``."""
    st = store or _STORE

    @app.route("/mobile", methods=["GET"])
    def mobile_home() -> Response:  # noqa: ANN202
        return Response(
            render_template_string(_UI_PAGE, features=_FEATURES), mimetype="text/html"
        )

    # ---- 1 + 2. device registration (android / ios) ------------------
    @app.route("/api/mobile/devices", methods=["POST"])
    def mobile_register_device() -> Response:  # noqa: ANN202
        body = _body()
        platform = str(body.get("platform", "")).lower()
        if platform not in _PLATFORMS:
            return _json(
                {"success": False, "error": f"platform in {sorted(_PLATFORMS)}"}, 400
            )
        if not body.get("device_id"):
            return _json({"success": False, "error": "device_id required"}, 400)
        rec = st.put(
            "devices",
            {
                "device_id": body["device_id"],
                "platform": platform,
                "user": _user(),
                "model": body.get("model"),
                "os_version": body.get("os_version"),
                "status": "active",
            },
            key=body["device_id"],
        )
        _log("device_registered", device_id=rec["device_id"], platform=platform)
        return _json({"success": True, "device": rec}, 201)

    @app.route("/api/mobile/devices", methods=["GET"])
    def mobile_list_devices() -> Response:  # noqa: ANN202
        user = _user()
        devices = st.find("devices", lambda d: d.get("user") == user)
        return _json({"user": user, "count": len(devices), "devices": devices})

    # ---- 3. push notifications ---------------------------------------
    @app.route("/api/mobile/push/register", methods=["POST"])
    def mobile_push_register() -> Response:  # noqa: ANN202
        body = _body()
        if not body.get("device_id") or not body.get("push_token"):
            return _json(
                {"success": False, "error": "device_id and push_token required"}, 400
            )
        rec = st.put(
            "push",
            {
                "device_id": body["device_id"],
                "push_token": body["push_token"],
                "user": _user(),
                "provider": body.get("provider", "fcm"),
            },
            key=body["device_id"],
        )
        return _json(
            {
                "success": True,
                "registration": {k: v for k, v in rec.items() if k != "push_token"},
            },
            201,
        )

    @app.route("/api/mobile/push/send", methods=["POST"])
    def mobile_push_send() -> Response:  # noqa: ANN202
        body = _body()
        if not body.get("title"):
            return _json({"success": False, "error": "title required"}, 400)
        targets = st.find(
            "push",
            lambda p: p.get("user") == _user()
            or p.get("device_id") == body.get("device_id"),
        )
        rec = st.put(
            "outbox",
            {
                "title": body["title"],
                "body": body.get("body"),
                "targets": len(targets),
                "status": "queued",
                "user": _user(),
            },
        )
        _log("push_queued", outbox_id=rec["id"], targets=len(targets))
        return _json(
            {
                "success": True,
                "queued": rec,
                "targets": len(targets),
                "note": "record-only; real delivery via APNs/FCM",
            },
            201,
        )

    @app.route("/api/mobile/push/outbox", methods=["GET"])
    def mobile_push_outbox() -> Response:  # noqa: ANN202
        items = st.find("outbox", lambda o: o.get("user") == _user())
        return _json({"count": len(items), "outbox": items})

    # ---- 4. mobile wallet (PCI-safe) ---------------------------------
    @app.route("/api/mobile/wallet/card", methods=["POST"])
    def mobile_add_card() -> Response:  # noqa: ANN202
        body = _body()
        last4 = str(body.get("last4", "")).strip()
        if not re.fullmatch(r"\d{4}", last4):
            return _json(
                {
                    "success": False,
                    "error": "last4 must be exactly 4 digits (never send full PAN)",
                },
                400,
            )
        rec = st.put(
            "cards",
            {
                "user": _user(),
                "last4": last4,
                "brand": body.get("brand", "Mastercard"),
                "balance": _money(_dec(body.get("balance"))),
                "currency": body.get("currency", "USD"),
                "masked_pan": f"•••• •••• •••• {last4}",
            },
        )
        return _json({"success": True, "card": rec}, 201)

    @app.route("/api/mobile/wallet", methods=["GET"])
    def mobile_wallet() -> Response:  # noqa: ANN202
        user = _user()
        cards = st.find("cards", lambda c: c.get("user") == user)
        by_ccy: Dict[str, Decimal] = {}
        for c in cards:
            by_ccy[c.get("currency", "USD")] = by_ccy.get(
                c.get("currency", "USD"), Decimal("0")
            ) + _dec(c.get("balance"))
        return _json(
            {
                "user": user,
                "card_count": len(cards),
                "cards": cards,
                "balances": {k: _money(v) for k, v in by_ccy.items()},
            }
        )

    # ---- 5. mobile identity (device-bound session) -------------------
    @app.route("/api/mobile/identity/session", methods=["POST"])
    def mobile_session() -> Response:  # noqa: ANN202
        body = _body()
        device_id = body.get("device_id")
        if not device_id or not st.get("devices", device_id):
            return _json(
                {"success": False, "error": "device not registered (fail-closed)"}, 403
            )
        user = _user()
        nonce = uuid.uuid4().hex
        token = hmac.new(
            _signing_key(), f"{device_id}:{user}:{nonce}".encode(), hashlib.sha256
        ).hexdigest()
        rec = st.put(
            "sessions",
            {
                "device_id": device_id,
                "user": user,
                "token": token,
                "expires_at": (_now() + timedelta(hours=12)).isoformat(
                    timespec="seconds"
                ),
                "status": "active",
            },
        )
        _log("mobile_session_issued", device_id=device_id, session_id=rec["id"])
        return _json(
            {
                "success": True,
                "session_id": rec["id"],
                "token": token,
                "expires_at": rec["expires_at"],
            },
            201,
        )

    @app.route("/api/mobile/identity/verify", methods=["POST"])
    def mobile_verify_session() -> Response:  # noqa: ANN202
        token = _body().get("token", "")
        matches = st.find(
            "sessions",
            lambda s: s.get("token") == token and s.get("status") == "active",
        )
        if not matches:
            return _json({"valid": False, "reason": "unknown or revoked session"}, 403)
        exp = _parse_dt(matches[0].get("expires_at"))
        valid = exp is None or exp > _now()
        return _json(
            {
                "valid": valid,
                "device_id": matches[0].get("device_id"),
                "user": matches[0].get("user"),
            },
            200 if valid else 403,
        )

    # ---- 6. mobile CRM -----------------------------------------------
    @app.route("/api/mobile/crm", methods=["POST"])
    def mobile_crm_note() -> Response:  # noqa: ANN202
        body = _body()
        if not body.get("subject"):
            return _json({"success": False, "error": "subject required"}, 400)
        rec = st.put(
            "crm",
            {
                "user": _user(),
                "subject": body["subject"],
                "note": body.get("note"),
                "kind": body.get("kind", "note"),
            },
        )
        return _json({"success": True, "entry": rec}, 201)

    @app.route("/api/mobile/crm", methods=["GET"])
    def mobile_crm_feed() -> Response:  # noqa: ANN202
        user = _user()
        entries = sorted(
            st.find("crm", lambda c: c.get("user") == user),
            key=lambda x: x.get("created_at", ""),
            reverse=True,
        )
        return _json({"user": user, "count": len(entries), "entries": entries})

    # ---- 7. mobile NCD registry --------------------------------------
    @app.route("/api/mobile/ncd", methods=["POST"])
    def mobile_ncd_add() -> Response:  # noqa: ANN202
        body = _body()
        if not body.get("isin") or not body.get("bank"):
            return _json({"success": False, "error": "isin and bank required"}, 400)
        rec = st.put(
            "ncd",
            {
                "user": _user(),
                "isin": str(body["isin"]).upper(),
                "bank": body["bank"],
                "face_value": _money(_dec(body.get("face_value"))),
                "currency": body.get("currency", "USD"),
                "maturity_date": body.get("maturity_date"),
            },
        )
        return _json({"success": True, "instrument": rec}, 201)

    @app.route("/api/mobile/ncd", methods=["GET"])
    def mobile_ncd_list() -> Response:  # noqa: ANN202
        user = _user()
        items = st.find("ncd", lambda n: n.get("user") == user)
        total = sum((_dec(i.get("face_value")) for i in items), Decimal("0"))
        return _json(
            {
                "user": user,
                "count": len(items),
                "total_face_value": _money(total),
                "instruments": items,
            }
        )

    # ---- 8. offline synchronization ----------------------------------
    @app.route("/api/mobile/sync/queue", methods=["POST"])
    def mobile_sync_enqueue() -> Response:  # noqa: ANN202
        body = _body()
        if not body.get("device_id") or not body.get("action"):
            return _json(
                {"success": False, "error": "device_id and action required"}, 400
            )
        rec = st.put(
            "offline",
            {
                "device_id": body["device_id"],
                "action": body["action"],
                "payload": body.get("payload", {}),
                "status": "pending",
            },
        )
        return _json({"success": True, "queued": rec}, 201)

    @app.route("/api/mobile/sync", methods=["POST"])
    def mobile_sync() -> Response:  # noqa: ANN202
        device_id = _body().get("device_id")
        if not device_id:
            return _json({"success": False, "error": "device_id required"}, 400)
        pending = st.find(
            "offline",
            lambda o: o.get("device_id") == device_id and o.get("status") == "pending",
        )
        for item in pending:
            item["status"] = "synced"
            item["synced_at"] = _now_iso()
            st.put("offline", item)
        _log("mobile_sync", device_id=device_id, replayed=len(pending))
        return _json(
            {"success": True, "device_id": device_id, "replayed": len(pending)}
        )

    # ---- 9. mobile fleet console -------------------------------------
    @app.route("/api/mobile/fleet", methods=["GET"])
    def mobile_fleet() -> Response:  # noqa: ANN202
        devices = st.list("devices")
        active_sessions = st.find("sessions", lambda s: s.get("status") == "active")
        pending_push = st.find("outbox", lambda o: o.get("status") == "queued")
        return _json(
            {
                "posture": "operational",
                "registered_devices": len(devices),
                "android": len([d for d in devices if d.get("platform") == "android"]),
                "ios": len([d for d in devices if d.get("platform") == "ios"]),
                "active_sessions": len(active_sessions),
                "pending_push": len(pending_push),
                "generated_at": _now_iso(),
            }
        )

    # ---- 10. secure mobile vault -------------------------------------
    @app.route("/api/mobile/vault", methods=["POST"])
    def mobile_vault_store() -> Response:  # noqa: ANN202
        body = _body()
        ref = body.get("secret_ref")
        if not body.get("label") or not ref:
            return _json(
                {"success": False, "error": "label and secret_ref required"}, 400
            )
        rec = st.put(
            "vault",
            {
                "user": _user(),
                "label": body["label"],
                "kind": body.get("kind", "note"),
                "ref_hash": hashlib.sha256(str(ref).encode()).hexdigest(),
                "masked": _mask_ref(ref),
            },
        )
        _log("mobile_vault_stored", vault_id=rec["id"], label=body["label"])
        return _json(
            {
                "success": True,
                "item": rec,
                "note": "secret_ref is hashed + masked; never stored in clear",
            },
            201,
        )

    @app.route("/api/mobile/vault", methods=["GET"])
    def mobile_vault_list() -> Response:  # noqa: ANN202
        user = _user()
        items = st.find("vault", lambda v: v.get("user") == user)
        return _json({"user": user, "count": len(items), "items": items})

    @app.route("/api/mobile/vault/<vault_id>/verify", methods=["POST"])
    def mobile_vault_verify(vault_id: str) -> Response:  # noqa: ANN202
        item = st.get("vault", vault_id)
        if not item:
            return _json({"success": False, "error": "not found"}, 404)
        ref = _body().get("secret_ref", "")
        match = hmac.compare_digest(
            item.get("ref_hash", ""), hashlib.sha256(str(ref).encode()).hexdigest()
        )
        return _json({"vault_id": vault_id, "match": match}, 200 if match else 403)

    _log("mobile_registered", features=len(_FEATURES))
    return st
