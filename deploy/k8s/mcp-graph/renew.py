#!/usr/bin/env python3
"""KoreNet inbound Graph subscription renewer.

Mints a Microsoft Graph token from the projected workload-identity federated
token, then renews (PATCH) every subscription this app owns. If the configured
Teams channel subscription is missing, it recreates it (POST) so the inbound
two-way leg self-heals after any lapse.

Prints structured JSON log lines. Never prints secret values.
"""
from __future__ import annotations

import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request
import uuid
from datetime import datetime, timedelta, timezone

GRAPH = "https://graph.microsoft.com/v1.0"
CORRELATION_ID = str(uuid.uuid4())


def log(severity: str, message: str, **ctx: object) -> None:
    record = {
        "correlationId": CORRELATION_ID,
        "severity": severity,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "source": "graph-subscription-renewer",
        "message": message,
    }
    record.update(ctx)
    print(json.dumps(record), flush=True)


def _http(method: str, url: str, token: str, body: dict | None = None) -> dict:
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, method=method)
    req.add_header("Authorization", f"Bearer {token}")
    if data is not None:
        req.add_header("Content-Type", "application/json")
    with urllib.request.urlopen(req, timeout=30) as resp:
        raw = resp.read().decode()
        return json.loads(raw) if raw else {}


def get_graph_token() -> str:
    tenant = os.environ["AZURE_TENANT_ID"]
    client_id = os.environ["AZURE_CLIENT_ID"]
    token_file = os.environ["AZURE_FEDERATED_TOKEN_FILE"]
    authority = os.environ.get(
        "AZURE_AUTHORITY_HOST", "https://login.microsoftonline.com/"
    ).rstrip("/")
    with open(token_file, "r", encoding="utf-8") as fh:
        assertion = fh.read().strip()
    form = urllib.parse.urlencode(
        {
            "grant_type": "client_credentials",
            "client_id": client_id,
            "scope": "https://graph.microsoft.com/.default",
            "client_assertion_type": "urn:ietf:params:oauth:client-assertion-type:jwt-bearer",
            "client_assertion": assertion,
        }
    ).encode()
    url = f"{authority}/{tenant}/oauth2/v2.0/token"
    req = urllib.request.Request(url, data=form, method="POST")
    req.add_header("Content-Type", "application/x-www-form-urlencoded")
    with urllib.request.urlopen(req, timeout=30) as resp:
        payload = json.loads(resp.read().decode())
    return payload["access_token"]


def channel_resources() -> list[str]:
    """Every monitored channel resource to keep alive.

    Prefers the comma-separated ``TEAMS_CHANNEL_IDS`` (all channels in the
    communication fabric); falls back to the singular ``TEAMS_CHANNEL_ID`` for
    backward compatibility. De-duplicates while preserving order.
    """
    team = os.environ["TEAMS_TEAM_ID"]
    ids_raw = os.environ.get("TEAMS_CHANNEL_IDS", "").strip()
    if ids_raw:
        channel_ids = [c.strip() for c in ids_raw.split(",") if c.strip()]
    else:
        channel_ids = [os.environ["TEAMS_CHANNEL_ID"]]
    seen: set[str] = set()
    resources: list[str] = []
    for cid in channel_ids:
        if cid not in seen:
            seen.add(cid)
            resources.append(f"/teams/{team}/channels/{cid}/messages")
    return resources


def mailbox_resources() -> list[str]:
    """Inbox resources for every ops mailbox in ``OPS_MAILBOX_UPNS`` (optional)."""
    upns = [
        u.strip()
        for u in os.environ.get("OPS_MAILBOX_UPNS", "").split(",")
        if u.strip()
    ]
    return list(
        dict.fromkeys(f"/users/{upn}/mailFolders('Inbox')/messages" for upn in upns)
    )


def renew_all(token: str) -> int:
    subs = _http("GET", f"{GRAPH}/subscriptions", token).get("value", [])
    want_resources = set(channel_resources()) | set(mailbox_resources())
    found_resources: set[str] = set()
    renewed = 0

    for sub in subs:
        sub_id = sub.get("id")
        resource = sub.get("resource", "")
        is_channel = "/mailFolders(" not in resource
        # Channel/chat caps at 60 min; mail caps at 4230 min.
        minutes = 55 if is_channel else 4200
        new_exp = (datetime.now(timezone.utc) + timedelta(minutes=minutes)).strftime(
            "%Y-%m-%dT%H:%M:%S.000Z"
        )
        # Reconcile notificationUrl drift: a subscription created under an old
        # ingress/host keeps delivering there until PATCHed to the current URL.
        patch: dict = {"expirationDateTime": new_exp}
        url_updated = False
        desired_url = os.environ.get("GRAPH_NOTIFICATION_URL", "")
        if desired_url and sub.get("notificationUrl") != desired_url:
            patch["notificationUrl"] = desired_url
            url_updated = True
        try:
            try:
                _http("PATCH", f"{GRAPH}/subscriptions/{sub_id}", token, patch)
            except urllib.error.HTTPError:
                if patch.get("notificationUrl"):
                    # Some tenants/SKUs reject notificationUrl updates; retry
                    # expiry-only so renewal is never blocked by the drift fix.
                    patch.pop("notificationUrl")
                    url_updated = False
                    _http("PATCH", f"{GRAPH}/subscriptions/{sub_id}", token, patch)
                else:
                    raise
            renewed += 1
            log(
                "LOW",
                "subscription renewed",
                subscriptionId=sub_id,
                resource=resource,
                expirationDateTime=new_exp,
                notificationUrlUpdated=url_updated,
            )
        except urllib.error.HTTPError as exc:
            log(
                "MEDIUM",
                "subscription renew failed",
                subscriptionId=sub_id,
                resource=resource,
                status=exc.code,
            )
        if resource in want_resources:
            found_resources.add(resource)

    # Self-heal: recreate every monitored channel and mailbox subscription that lapsed.
    missing = sorted(want_resources - found_resources)
    recreate_failures = 0
    for resource in missing:
        if not recreate_subscription(token, resource):
            recreate_failures += 1
    if missing:
        log(
            "MEDIUM",
            "self-heal recreate pass complete",
            missingCount=len(missing),
            recreated=len(missing) - recreate_failures,
            failed=recreate_failures,
            totalMonitored=len(want_resources),
        )
        # A single bad channel must not abort the others, but a total failure
        # (e.g. token/scope problem) should still fail the job loudly.
        if recreate_failures == len(missing):
            raise RuntimeError(
                f"all {recreate_failures} missing subscriptions failed to recreate"
            )
    return renewed


def recreate_subscription(token: str, resource: str) -> bool:
    is_mail = "/mailFolders(" in resource
    exp = (
        datetime.now(timezone.utc) + timedelta(minutes=4200 if is_mail else 55)
    ).strftime("%Y-%m-%dT%H:%M:%S.000Z")
    body = {
        "changeType": "created" if is_mail else "created,updated",
        "notificationUrl": os.environ["GRAPH_NOTIFICATION_URL"],
        "resource": resource,
        "expirationDateTime": exp,
        "clientState": os.environ.get("GRAPH_CLIENT_STATE_SECRET", ""),
    }
    try:
        created = _http("POST", f"{GRAPH}/subscriptions", token, body)
        log(
            "MEDIUM",
            "subscription recreated after lapse",
            subscriptionId=created.get("id"),
            resource=resource,
            expirationDateTime=created.get("expirationDateTime"),
        )
        return True
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode()[:400]
        log(
            "HIGH",
            "subscription recreate FAILED",
            resource=resource,
            status=exc.code,
            detail=detail,
        )
        return False


def main() -> int:
    try:
        token = get_graph_token()
    except Exception as exc:  # noqa: BLE001 - boundary
        log("HIGH", "failed to mint graph token", error=str(exc))
        return 1
    try:
        count = renew_all(token)
        log("LOW", "renew cycle complete", renewedCount=count)
        return 0
    except Exception as exc:  # noqa: BLE001 - boundary
        log("HIGH", "renew cycle failed", error=str(exc))
        return 1


if __name__ == "__main__":
    sys.exit(main())
