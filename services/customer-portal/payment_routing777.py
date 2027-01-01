"""Read-only, exact-route Payments777 selector. No submission or reservation."""
from __future__ import annotations

import hashlib
import hmac
import json
import os
import re
from datetime import datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path

FIELDS = (
    "originatorBank", "originatorAccount", "source", "originCurrency",
    "beneficiaryBank", "beneficiaryAccount", "destinationCurrency",
    "paymentType", "settlementType", "settlementCycle", "rail", "corridor",
    "engine", "orchestrator", "pipeline",
)
CATALOGUE = Path(__file__).with_name("payment-routing777-catalogue.json")
MAX_BYTES = 64 * 1024 * 1024
MAX_AGE = timedelta(minutes=5)
IDENTIFIER = re.compile(r"[A-Za-z0-9][A-Za-z0-9._:+/-]{0,127}\Z")
ACCOUNT_REF = re.compile(r"acct:[A-Za-z0-9_-]{12,80}\Z")


class RoutingUnavailable(ValueError):
    """Authoritative route evidence is unavailable; never fall back to defaults."""


def _id(value):
    return isinstance(value, str) and bool(IDENTIFIER.fullmatch(value))


def _date(value):
    if not isinstance(value, str):
        raise ValueError("invalid UTC timestamp")
    d = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if d.tzinfo is None:
        raise ValueError("timezone required")
    return d.astimezone(timezone.utc)


def _money(value):
    if not isinstance(value, str) or not re.fullmatch(r"[0-9]{1,24}(?:\.[0-9]{1,18})?", value):
        raise ValueError("amount must be a non-negative decimal string")
    try:
        d = Decimal(value)
    except InvalidOperation as exc:
        raise ValueError("invalid amount") from exc
    if not d.is_finite() or d < 0:
        raise ValueError("invalid amount")
    return d


def catalogue():
    value = json.loads(CATALOGUE.read_text(encoding="utf-8"))
    if value["schema"] != "korenet.payment-routing777/v1" or value["policy"]["defaultDeny"] is not True:
        raise RoutingUnavailable("catalogue unavailable")
    return value


def _read_bounded(path, limit):
    with path.open("rb") as f:
        data = f.read(limit + 1)
    if len(data) > limit:
        raise RoutingUnavailable("route evidence file exceeds bound")
    return data


def load_snapshot(now=None):
    """Read only a deployment-bound, signed snapshot; no browser input or demo fallback."""
    now = now or datetime.now(timezone.utc)
    try:
        path = Path(os.environ["PAYMENT_ROUTING777_SNAPSHOT"])
        key_path = Path(os.environ["PAYMENT_ROUTING777_HMAC_KEY_FILE"])
        key = _read_bounded(key_path, 4096)
        raw = _read_bounded(path, MAX_BYTES)
        sig = _read_bounded(Path(str(path) + ".sig"), 128).decode("ascii").strip()
        if len(key) < 32 or not re.fullmatch(r"[a-fA-F0-9]{64}", sig):
            raise RoutingUnavailable("route evidence signature unavailable")
        if not hmac.compare_digest(hmac.new(key, raw, hashlib.sha256).hexdigest(), sig.lower()):
            raise RoutingUnavailable("route evidence signature mismatch")
        data = json.loads(raw)
        if data.get("schema") != "korenet.payment-routing777.evidence/v1":
            raise RoutingUnavailable("route evidence schema mismatch")
        issued = _date(data.get("asOf"))
        expires = _date(data.get("expiresAt"))
        if not issued <= now < expires or now - issued > MAX_AGE or expires - issued > MAX_AGE:
            raise RoutingUnavailable("route evidence expired")
        if not _id(data.get("snapshotId")) or not _id(data.get("sourceId")) or not isinstance(data.get("routes"), list):
            raise RoutingUnavailable("route evidence incomplete")
        ids = [r.get("routeId") for r in data["routes"]]
        if any(not _id(r) for r in ids) or len(ids) != len(set(ids)):
            raise RoutingUnavailable("route identity missing or duplicated")
        return data
    except (OSError, KeyError, ValueError, TypeError, AttributeError) as exc:
        raise RoutingUnavailable("No current authenticated route evidence") from exc


def principal(identity):
    # Current M365 session identity has a verified tenant. Other identity
    # schemes cannot infer a tenant from email or from request data.
    if not isinstance(identity, dict) or identity.get("auth_method") != "m365":
        raise PermissionError("Tenant-bound Microsoft 365 session required")
    if not _id(identity.get("tenant")) or not _id(identity.get("sub")):
        raise PermissionError("Verified tenant and subject required")
    return identity["tenant"], identity["sub"]


def _proof(row, name, now):
    proof = row.get("proofs", {}).get(name, {})
    return (
        proof.get("state") == "VERIFIED_ACTIVE"
        and _id(proof.get("evidenceRef"))
        and _date(proof.get("observedAt")) <= now < _date(proof.get("expiresAt"))
    )


def _eligible(row, tenant, subject, now, amount):
    """Exact directed tuple plus fresh independent eligibility evidence."""
    try:
        values = row["values"]
        if (
            row["tenantId"] != tenant
            or subject not in row["authorizedSubjects"]
            or not isinstance(row["authorizedSubjects"], list)
            or row["routeState"] != "AVAILABLE"
            or not all(_id(values.get(field)) for field in FIELDS)
            or not all(ACCOUNT_REF.fullmatch(values[key]) for key in ("originatorAccount", "beneficiaryAccount"))
            or _date(row["validFrom"]) > now
            or _date(row["validUntil"]) <= now
            or not all(_proof(row, field, now) for field in (
                "source", "destination", "rail", "corridor", "calendar",
                "entitlement", "engine", "orchestrator", "pipeline", "liquidity",
            ))
            or not isinstance(row.get("equipmentIds"), list)
            or not row["equipmentIds"]
            or not all(_id(x) for x in row["equipmentIds"])
        ):
            return False
        if values["rail"] == "USETTL":
            if (not _id(row.get("originatorMemberId")) or not _id(row.get("beneficiaryMemberId"))
                    or not _proof(row, "originatorMember", now) or not _proof(row, "beneficiaryMember", now)):
                return False
        minimum, maximum, available = (_money(row[key]) for key in (
            "minimumOriginAmount", "maximumOriginAmount", "availableOriginAmount",
        ))
        if minimum > maximum or min(maximum, available) <= 0 or minimum > available:
            return False
        if not row.get("originCurrency") == values["originCurrency"]:
            return False
        if amount is not None and not minimum <= amount <= min(maximum, available):
            return False
        if values["originCurrency"] != values["destinationCurrency"] and not _proof(row, "fx", now):
            return False
        return True
    except (KeyError, ValueError, TypeError, AttributeError):
        return False


def _window(row, key, days, now, snapshot_as_of):
    """No zero is inferred from a missing or incomplete history window."""
    try:
        raw = row["history"][key]
        end = _date(raw["to"])
        start = _date(raw["from"])
        if (
            raw["complete"] is not True or raw["routeId"] != row["routeId"]
            or raw["currency"] != row["values"]["originCurrency"]
            or not _id(raw["evidenceRef"]) or not _id(raw["sourceId"])
            or end != snapshot_as_of or end > now or end - start != timedelta(days=days)
            or raw.get("basis") != "AUTHENTICATED_FINAL_OUTCOMES"
        ):
            raise ValueError("incomplete history")
        result = {"state": "OBSERVED", "from": raw["from"], "to": raw["to"],
                  "currency": raw["currency"], "sourceId": raw["sourceId"],
                  "evidenceRef": raw["evidenceRef"]}
        for kind in ("successful", "failed"):
            item = raw[kind]
            if type(item["count"]) is not int or item["count"] < 0:
                raise ValueError("invalid count")
            value = _money(item["value"])
            if (item["count"] == 0) != (value == 0):
                raise ValueError("inconsistent count and value")
            result[kind] = {"count": item["count"], "value": format(value, "f")}
        return result
    except (KeyError, ValueError, TypeError, AttributeError):
        return {"state": "UNAVAILABLE", "currency": row["values"]["originCurrency"],
                "successful": None, "failed": None}


def _precheck(row, name, subject, amount, now):
    record = row.get("prechecks", {}).get(name, {})
    try:
        if (
            amount is None or record["routeId"] != row["routeId"]
            or record["subject"] != subject or record["currency"] != row["values"]["originCurrency"]
            or _money(record["amount"]) != amount
            or not _id(record["evidenceRef"]) or not _date(record["observedAt"]) <= now < _date(record["expiresAt"])
            or record["state"] not in ("PASS", "FAIL")
        ):
            raise ValueError("precheck not bound")
        return {"state": record["state"], "evidenceRef": record["evidenceRef"], "expiresAt": record["expiresAt"]}
    except (KeyError, ValueError, TypeError, AttributeError):
        return {"state": "NOT_AVAILABLE"}


def _label(row, field):
    # Never return a raw account number or a free-text account label.
    value = row["values"][field]
    if field in ("originatorAccount", "beneficiaryAccount"):
        return value
    label = row.get("labels", {}).get(field, value)
    return label[:160] if isinstance(label, str) else value


def options(data, identity, request_body, now=None):
    """Return choices for the next field only; all come from a valid tuple."""
    now = now or datetime.now(timezone.utc)
    tenant, subject = principal(identity)
    if not isinstance(request_body, dict) or set(request_body) - {"selected", "amount", "query", "offset", "routeId"}:
        raise ValueError("invalid selector request")
    selected = request_body.get("selected", {})
    if not isinstance(selected, dict) or set(selected) != set(FIELDS[:len(selected)]) or not all(_id(x) for x in selected.values()):
        raise ValueError("selection must follow the declared field order")
    raw_amount = request_body.get("amount")
    amount = None if raw_amount in (None, "") else _money(raw_amount)
    if amount is not None and amount <= 0:
        raise ValueError("positive amount required")
    query = request_body.get("query", "")
    offset = request_body.get("offset", 0)
    if not isinstance(query, str) or len(query) > 120 or type(offset) is not int or not 0 <= offset <= 100000:
        raise ValueError("invalid search or offset")
    routes = [
        row for row in data["routes"] if _eligible(row, tenant, subject, now, amount)
        and all(row["values"][key] == val for key, val in selected.items())
    ]
    out = {"status": "AVAILABLE_OPTIONS" if routes else "NO_ELIGIBLE_COMBINATION",
           "snapshotId": data["snapshotId"], "asOf": data["asOf"], "executionAuthorized": False,
           "selected": selected, "matchedRouteCount": len(routes)}
    if len(selected) < len(FIELDS):
        field = FIELDS[len(selected)]
        unique = {}
        for row in routes:
            value, label = row["values"][field], _label(row, field)
            if query.casefold() in (value + " " + label).casefold():
                unique[value] = label
        choices = sorted(unique.items(), key=lambda item: (item[1].casefold(), item[0]))
        out.update({"nextField": field, "options": [{"id": k, "label": v} for k, v in choices[offset:offset+100]],
                    "totalOptions": len(choices), "hasMore": offset + 100 < len(choices)})
        return out
    # Two real routes may have identical business dimensions. Require explicit
    # routeId if ambiguous; do not silently choose an execution path.
    pick = request_body.get("routeId")
    if pick is not None:
        routes = [row for row in routes if row["routeId"] == pick]
    if len(routes) != 1:
        out.update({"status": "SELECT_EXACT_ROUTE" if routes else "NO_ELIGIBLE_COMBINATION",
                    "routes": [{"id": row["routeId"]} for row in routes[:100]],
                    "totalExactRoutes": len(routes)})
        return out
    row = routes[0]
    out.update({
        "status": "ROUTE_PREVIEW_ONLY", "routeId": row["routeId"],
        "equipmentIds": row["equipmentIds"],
        "memberIds": [row.get("originatorMemberId"), row.get("beneficiaryMemberId")],
        "history": {"1d": _window(row, "1d", 1, now, _date(data["asOf"])),
                    "7d": _window(row, "7d", 7, now, _date(data["asOf"]))},
        "preCompliance": _precheck(row, "compliance", subject, amount, now),
        "preSettlement": _precheck(row, "settlement", subject, amount, now),
        "amount": format(amount, "f") if amount is not None else None,
        "originCurrency": row["values"]["originCurrency"],
    })
    return out
