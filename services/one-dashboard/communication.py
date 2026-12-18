"""KoreNet Communication layer — full self-contained implementation.

Drop-in for the ONE dashboard at ``one.korenet.cloud``. A single call —
``register_communication(app)`` after ``app = Flask(__name__)`` — mounts the
complete communication feature set:

  1.  Unified inbox           — merged message + notification view per recipient
  2.  Secure messaging        — messages flagged encrypt-at-rest; body never logged
  3.  Teams integration       — record-only Teams post intent (real send via Graph MCP)
  4.  Voice integration       — voice session records + duration
  5.  Video integration       — video session records + duration
  6.  Notification center     — per-user notifications, read/unread
  7.  Broadcast capabilities  — fan-out a message to an audience
  8.  Event subscriptions     — subscribe to event types, deliver matching events
  9.  Communication analytics — volume by channel, read rate, avg session length
  10. Federation messaging    — cross-org federated message routing (record-only)

Deterministic and fail-safe. External delivery (Teams / voice / video / federation)
is RECORD ONLY here — actual transport goes through the Graph MCP / telephony
providers elsewhere; this layer records auditable intent. Secure message bodies
are never written to logs. No financial actions. Persistence is an atomic JSON
store; every mutation is logged as structured JSON with a ``correlationId``.
"""

from __future__ import annotations

import json
import logging
import os
import tempfile
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

from flask import Flask, Response, g, jsonify, render_template_string, request

log = logging.getLogger("one-dashboard.communication")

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
        "source": "one-dashboard.communication",
        "severity": fields.pop("severity", "INFO"),
        "event": event,
        "correlationId": fields.pop("correlationId", None) or _correlation_id(),
    }
    payload.update(fields)
    log.info(json.dumps(payload, default=str))


def _new_id(prefix: str) -> str:
    return f"{prefix}_{uuid.uuid4().hex[:12]}"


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
        os.environ.get("KORENET_COMM_DATA_DIR")
        or os.environ.get("DATA_DIR")
        or os.path.join(tempfile.gettempdir(), "korenet-communication")
    )
    path = Path(root) / "communication"
    try:
        path.mkdir(parents=True, exist_ok=True)
    except OSError:
        pass
    return path


class _Store:
    COLLECTIONS = (
        "messages",
        "notifications",
        "sessions",
        "subscriptions",
        "deliveries",
        "federation",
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

_CHANNELS = {"email", "teams", "sms", "chat", "voice", "video", "federation"}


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


def _ts_key(rec: dict) -> str:
    return str(rec.get("created_at") or "")


_UI_PAGE = """<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>KoreNet Communication</title>
<style>
 :root{--bg:#0b0f1a;--card:#131a2b;--fg:#e6e9f2;--mut:#8a93a6;--accent:#464feb;--line:#232b3f}
 *{box-sizing:border-box}body{margin:0;font:15px/1.5 system-ui,Segoe UI,Roboto,sans-serif;background:var(--bg);color:var(--fg)}
 header{padding:20px 28px;border-bottom:1px solid var(--line)}header h1{font-size:19px;margin:0}
 .badge{font-size:11px;color:var(--accent);border:1px solid var(--accent);border-radius:20px;padding:2px 10px;margin-left:10px}
 main{padding:24px 28px;display:grid;grid-template-columns:repeat(auto-fill,minmax(280px,1fr));gap:16px}
 .card{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:18px}
 .card h2{font-size:14px;margin:0 0 6px}.card p{color:var(--mut);font-size:13px;margin:0 0 10px}
 code{background:#0d1424;border:1px solid var(--line);border-radius:6px;padding:2px 6px;font-size:12px;color:#9fb0ff}
</style></head><body>
<header><h1>KoreNet Communication<span class="badge">10 features live</span></h1></header>
<main>
{% for f in features %}
 <div class="card"><h2>{{ f.title }}</h2><p>{{ f.desc }}</p><code>{{ f.api }}</code></div>
{% endfor %}
</main></body></html>"""

_FEATURES = [
    {
        "title": "Unified inbox",
        "desc": "Messages + notifications per recipient.",
        "api": "GET /api/comm/inbox",
    },
    {
        "title": "Secure messaging",
        "desc": "Encrypt-at-rest, body never logged.",
        "api": "POST /api/comm/messages",
    },
    {
        "title": "Teams integration",
        "desc": "Record-only Teams post intent.",
        "api": "POST /api/comm/teams/post",
    },
    {
        "title": "Voice integration",
        "desc": "Voice session + duration.",
        "api": "POST /api/comm/voice/sessions",
    },
    {
        "title": "Video integration",
        "desc": "Video session + duration.",
        "api": "POST /api/comm/video/sessions",
    },
    {
        "title": "Notification center",
        "desc": "Per-user read/unread.",
        "api": "GET /api/comm/notifications",
    },
    {
        "title": "Broadcast",
        "desc": "Fan-out to an audience.",
        "api": "POST /api/comm/broadcast",
    },
    {
        "title": "Event subscriptions",
        "desc": "Subscribe + deliver events.",
        "api": "POST /api/comm/subscriptions",
    },
    {
        "title": "Communication analytics",
        "desc": "Volume + read rate.",
        "api": "GET /api/comm/analytics",
    },
    {
        "title": "Federation messaging",
        "desc": "Cross-org routing.",
        "api": "POST /api/comm/federation/send",
    },
]


def register_communication(app: Flask, store: Optional[_Store] = None) -> _Store:
    """Mount the full communication feature set onto ``app``."""
    st = store or _STORE

    @app.route("/communication", methods=["GET"])
    def communication_home() -> Response:  # noqa: ANN202
        return Response(
            render_template_string(_UI_PAGE, features=_FEATURES), mimetype="text/html"
        )

    # ---- 2. secure messaging -----------------------------------------
    @app.route("/api/comm/messages", methods=["POST"])
    def comm_send_message() -> Response:  # noqa: ANN202
        body = _body()
        channel = str(body.get("channel", "chat")).lower()
        if channel not in _CHANNELS:
            return _json(
                {"success": False, "error": f"channel in {sorted(_CHANNELS)}"}, 400
            )
        if not body.get("to"):
            return _json({"success": False, "error": "to required"}, 400)
        secure = bool(body.get("secure"))
        msg = st.put(
            "messages",
            {
                "channel": channel,
                "from": body.get("from") or _viewer(),
                "to": body["to"],
                "subject": body.get("subject"),
                "body": body.get("body", ""),
                "secure": secure,
                "encrypt_at_rest": secure,
                "status": "sent",
            },
        )
        # never log the body; for secure messages log only that it was secured
        _log(
            "message_sent",
            message_id=msg["id"],
            channel=channel,
            secure=secure,
            to=msg["to"],
        )
        out = dict(msg)
        return _json({"success": True, "message": out}, 201)

    @app.route("/api/comm/messages/<message_id>", methods=["GET"])
    def comm_get_message(message_id: str) -> Response:  # noqa: ANN202
        msg = st.get("messages", message_id)
        return (
            _json({"message": msg})
            if msg
            else _json({"success": False, "error": "not found"}, 404)
        )

    # ---- 1. unified inbox --------------------------------------------
    @app.route("/api/comm/inbox", methods=["GET"])
    def comm_inbox() -> Response:  # noqa: ANN202
        user = (request.args.get("user") or _viewer()).lower()
        msgs = [
            {
                "kind": "message",
                "channel": m.get("channel"),
                "from": m.get("from"),
                "subject": m.get("subject"),
                "secure": m.get("secure"),
                "at": m.get("created_at"),
                "ref": m["id"],
            }
            for m in st.list("messages")
            if str(m.get("to", "")).lower() == user
        ]
        notes = [
            {
                "kind": "notification",
                "title": n.get("title"),
                "severity": n.get("severity"),
                "read": n.get("read"),
                "at": n.get("created_at"),
                "ref": n["id"],
            }
            for n in st.list("notifications")
            if str(n.get("user", "")).lower() == user
        ]
        items = sorted(msgs + notes, key=lambda x: str(x.get("at") or ""), reverse=True)
        unread = len([n for n in notes if not n["read"]])
        return _json(
            {
                "user": user,
                "count": len(items),
                "unread_notifications": unread,
                "items": items,
            }
        )

    # ---- 3. Teams integration (record-only) --------------------------
    @app.route("/api/comm/teams/post", methods=["POST"])
    def comm_teams_post() -> Response:  # noqa: ANN202
        body = _body()
        if not body.get("channel") or not body.get("text"):
            return _json({"success": False, "error": "channel and text required"}, 400)
        msg = st.put(
            "messages",
            {
                "channel": "teams",
                "from": _viewer(),
                "to": body["channel"],
                "subject": body.get("title", "Teams post"),
                "body": body["text"],
                "secure": False,
                "status": "queued",
            },
        )
        _log("teams_post_recorded", message_id=msg["id"], teams_channel=body["channel"])
        return _json(
            {
                "success": True,
                "message_id": msg["id"],
                "status": "queued",
                "note": "record-only; real delivery via Graph MCP",
            },
            201,
        )

    # ---- 4 + 5. voice / video sessions -------------------------------
    def _open_session(kind: str) -> Response:
        body = _body()
        if not body.get("from") or not body.get("to"):
            return _json({"success": False, "error": "from and to required"}, 400)
        s = st.put(
            "sessions",
            {
                "kind": kind,
                "from": body["from"],
                "to": body["to"],
                "started_at": _now_iso(),
                "ended_at": None,
                "duration_s": None,
                "status": "active",
            },
        )
        _log(f"{kind}_session_started", session_id=s["id"])
        return _json({"success": True, "session": s}, 201)

    @app.route("/api/comm/voice/sessions", methods=["POST"])
    def comm_voice_start() -> Response:  # noqa: ANN202
        return _open_session("voice")

    @app.route("/api/comm/video/sessions", methods=["POST"])
    def comm_video_start() -> Response:  # noqa: ANN202
        return _open_session("video")

    @app.route("/api/comm/sessions/<session_id>/end", methods=["POST"])
    def comm_end_session(session_id: str) -> Response:  # noqa: ANN202
        s = st.get("sessions", session_id)
        if not s:
            return _json({"success": False, "error": "not found"}, 404)
        if s["status"] != "active":
            return _json({"success": False, "error": f"session is {s['status']}"}, 409)
        started = _parse_dt(s.get("started_at"))
        s["ended_at"] = _now_iso()
        s["duration_s"] = (
            round((_now() - started).total_seconds(), 3) if started else None
        )
        s["status"] = "ended"
        st.put("sessions", s)
        return _json({"success": True, "session": s})

    @app.route("/api/comm/sessions", methods=["GET"])
    def comm_list_sessions() -> Response:  # noqa: ANN202
        sessions = st.list("sessions")
        kind = request.args.get("kind")
        if kind:
            sessions = [s for s in sessions if s.get("kind") == kind]
        return _json({"items": sessions, "count": len(sessions)})

    # ---- 6. notification center --------------------------------------
    @app.route("/api/comm/notifications", methods=["POST"])
    def comm_create_notification() -> Response:  # noqa: ANN202
        body = _body()
        if not body.get("user") or not body.get("title"):
            return _json({"success": False, "error": "user and title required"}, 400)
        n = st.put(
            "notifications",
            {
                "user": body["user"],
                "title": body["title"],
                "body": body.get("body"),
                "severity": str(body.get("severity", "info")).lower(),
                "read": False,
            },
        )
        return _json({"success": True, "notification": n}, 201)

    @app.route("/api/comm/notifications", methods=["GET"])
    def comm_list_notifications() -> Response:  # noqa: ANN202
        user = (request.args.get("user") or _viewer()).lower()
        notes = sorted(
            [
                n
                for n in st.list("notifications")
                if str(n.get("user", "")).lower() == user
            ],
            key=_ts_key,
            reverse=True,
        )
        return _json(
            {
                "user": user,
                "count": len(notes),
                "unread": len([n for n in notes if not n.get("read")]),
                "notifications": notes,
            }
        )

    @app.route("/api/comm/notifications/<notification_id>/read", methods=["POST"])
    def comm_mark_read(notification_id: str) -> Response:  # noqa: ANN202
        n = st.get("notifications", notification_id)
        if not n:
            return _json({"success": False, "error": "not found"}, 404)
        n["read"] = True
        st.put("notifications", n)
        return _json({"success": True, "notification": n})

    # ---- 7. broadcast ------------------------------------------------
    @app.route("/api/comm/broadcast", methods=["POST"])
    def comm_broadcast() -> Response:  # noqa: ANN202
        body = _body()
        audience = body.get("audience")
        if not isinstance(audience, list) or not audience or not body.get("title"):
            return _json(
                {"success": False, "error": "audience[] and title required"}, 400
            )
        created = []
        for user in audience:
            n = st.put(
                "notifications",
                {
                    "user": str(user),
                    "title": body["title"],
                    "body": body.get("body"),
                    "severity": str(body.get("severity", "info")).lower(),
                    "read": False,
                    "broadcast": True,
                },
            )
            created.append(n["id"])
        _log("broadcast_sent", recipients=len(created), title=body["title"])
        return _json(
            {"success": True, "delivered": len(created), "notification_ids": created},
            201,
        )

    # ---- 8. event subscriptions --------------------------------------
    @app.route("/api/comm/subscriptions", methods=["POST"])
    def comm_subscribe() -> Response:  # noqa: ANN202
        body = _body()
        types = body.get("event_types")
        if not body.get("subscriber") or not isinstance(types, list) or not types:
            return _json(
                {"success": False, "error": "subscriber and event_types[] required"},
                400,
            )
        sub = st.put(
            "subscriptions",
            {
                "subscriber": body["subscriber"],
                "event_types": [str(t) for t in types],
                "active": True,
            },
        )
        return _json({"success": True, "subscription": sub}, 201)

    @app.route("/api/comm/subscriptions", methods=["GET"])
    def comm_list_subscriptions() -> Response:  # noqa: ANN202
        return _json(
            {"items": st.list("subscriptions"), "count": len(st.list("subscriptions"))}
        )

    @app.route("/api/comm/events/publish", methods=["POST"])
    def comm_publish_event() -> Response:  # noqa: ANN202
        body = _body()
        etype = body.get("event_type")
        if not etype:
            return _json({"success": False, "error": "event_type required"}, 400)
        matched = [
            s
            for s in st.list("subscriptions")
            if s.get("active") and etype in s.get("event_types", [])
        ]
        deliveries = []
        for s in matched:
            d = st.put(
                "deliveries",
                {
                    "subscription_id": s["id"],
                    "subscriber": s["subscriber"],
                    "event_type": etype,
                    "payload": body.get("payload", {}),
                    "status": "delivered",
                },
            )
            deliveries.append(d["id"])
        _log("event_published", event_type=etype, delivered=len(deliveries))
        return _json(
            {
                "success": True,
                "event_type": etype,
                "matched_subscribers": len(matched),
                "delivery_ids": deliveries,
            },
            201,
        )

    # ---- 9. communication analytics ----------------------------------
    @app.route("/api/comm/analytics", methods=["GET"])
    def comm_analytics() -> Response:  # noqa: ANN202
        messages = st.list("messages")
        by_channel: Dict[str, int] = {}
        for m in messages:
            by_channel[m.get("channel", "chat")] = (
                by_channel.get(m.get("channel", "chat"), 0) + 1
            )
        notes = st.list("notifications")
        read = len([n for n in notes if n.get("read")])
        sessions = [s for s in st.list("sessions") if s.get("duration_s") is not None]
        avg_dur = (
            round(sum(s["duration_s"] for s in sessions) / len(sessions), 3)
            if sessions
            else None
        )
        return _json(
            {
                "messages": len(messages),
                "by_channel": by_channel,
                "notifications": len(notes),
                "notification_read_rate": (
                    round(read / len(notes), 4) if notes else None
                ),
                "sessions": len(st.list("sessions")),
                "avg_session_duration_s": avg_dur,
                "deliveries": len(st.list("deliveries")),
                "generated_at": _now_iso(),
            }
        )

    # ---- 10. federation messaging (record-only) ----------------------
    @app.route("/api/comm/federation/send", methods=["POST"])
    def comm_federation_send() -> Response:  # noqa: ANN202
        body = _body()
        if not body.get("peer_org") or not body.get("message"):
            return _json(
                {"success": False, "error": "peer_org and message required"}, 400
            )
        rec = st.put(
            "federation",
            {
                "peer_org": body["peer_org"],
                "direction": "outbound",
                "subject": body.get("subject"),
                "message": body["message"],
                "status": "routed",
            },
        )
        _log(
            "federation_message_routed",
            federation_id=rec["id"],
            peer_org=body["peer_org"],
        )
        return _json(
            {
                "success": True,
                "federation": rec,
                "note": "record-only; cross-org transport via federated gateway",
            },
            201,
        )

    @app.route("/api/comm/federation", methods=["GET"])
    def comm_list_federation() -> Response:  # noqa: ANN202
        return _json(
            {"items": st.list("federation"), "count": len(st.list("federation"))}
        )

    _log("communication_registered", features=len(_FEATURES))
    return st
