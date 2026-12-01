"""OneKore unified shell: the portal home desk.

Lists every self-registered console, shows the signed-in identity and roles as
``korenet_auth`` resolved them, and reports which Microsoft 365 / Entra app
registration settings are missing. Sign-in and role mapping stay in
``korenet_auth`` (``/auth/login/m365`` -> ``/auth/callback``); this module only
reads the session. It performs no state changes and calls no upstream service.
"""

from __future__ import annotations

import logging
import os
import re
import uuid
from collections import OrderedDict
from typing import Callable, Dict, List, Optional
from urllib.parse import quote

import consoles
from flask import Flask, g, jsonify, redirect, request, session
from markupsafe import escape

from korenet_auth import _env_first, _get_callback_url, _truthy

log = logging.getLogger("korenet.onekore")

PATH = "/onekore"
NAV = [("Command", "OneKore Home", PATH)]

# Same alias order korenet_auth.register_auth reads (asserted by the tests).
TENANT_ENV = (
    "AZURE_TENANT_ID",
    "AzureAd__TenantId",
    "MicrosoftGraph__TenantId",
    "GRAPH_TENANT_ID",
    "M365_TENANT_ID",
)
CLIENT_ENV = (
    "AZURE_CLIENT_ID",
    "AzureAd__ClientId",
    "MicrosoftGraph__ClientId",
    "GRAPH_CLIENT_ID",
    "M365_CLIENT_ID",
)
SECRET_ENV = (
    "AZURE_CLIENT_SECRET",
    "AzureAd__ClientSecret",
    "MicrosoftGraph__ClientSecret",
    "GRAPH_CLIENT_SECRET",
    "M365_CLIENT_SECRET",
)
SESSION_ENV = ("AUTH_SESSION_SECRET", "KORENET_SIGNING_KEY", "KORENET_JWT_SECRET")

_CORRELATION = re.compile(r"^[A-Za-z0-9._:-]{8,128}$")


def _setting(name: str, envs, key_vault: str, purpose: str) -> Dict[str, object]:
    source = next((e for e in envs if os.environ.get(e, "").strip()), None)
    return {
        "name": name,
        "env": list(envs),
        "keyVaultSecret": key_vault,
        "purpose": purpose,
        "status": "configured" if source else "missing",
        "source": source,
    }


def activation_dependencies() -> List[Dict[str, object]]:
    """M365 sign-in settings as korenet_auth sees them. Values are never returned."""
    deps = [
        _setting(
            "Entra tenant ID",
            TENANT_ENV,
            "AZURE-TENANT-ID",
            "Authority for the MSAL authorization-code flow",
        ),
        _setting(
            "App registration client ID",
            CLIENT_ENV,
            "AZURE-CLIENT-ID",
            "Application (client) ID of the portal app registration",
        ),
        _setting(
            "App registration client secret",
            SECRET_ENV,
            "AZURE-CLIENT-SECRET",
            "Confidential-client credential for the token exchange",
        ),
    ]
    sess = _setting(
        "Session signing secret",
        SESSION_ENV,
        "korenet-portal-auth/AUTH_SESSION_SECRET",
        "Shared across replicas so the OAuth state survives load balancing",
    )
    if sess["status"] == "missing" and _truthy(
        os.environ.get("AUTH_SESSION_SECRET_ALLOW_EPHEMERAL", "")
    ):
        sess["status"] = "ephemeral"
        sess["source"] = "AUTH_SESSION_SECRET_ALLOW_EPHEMERAL"
    deps.append(sess)
    return deps


def _m365_ready(deps: List[Dict[str, object]]) -> bool:
    return all(d["status"] == "configured" for d in deps[:3])


def _missing_detail(deps: List[Dict[str, object]]) -> str:
    missing = [d for d in deps[:3] if d["status"] != "configured"]
    return "; ".join(
        f"{d['env'][0]} (Key Vault secret {d['keyVaultSecret']})" for d in missing
    )


def _current_user() -> Optional[dict]:
    return getattr(g, "_auth_user", None) or session.get("user")


def _identity(user: dict) -> Dict[str, object]:
    return {
        "name": user.get("name"),
        "email": user.get("email"),
        "sub": user.get("sub"),
        "authMethod": user.get("auth_method") or "session",
        "tenant": user.get("tenant"),
        "roles": sorted(user.get("roles") or []),
    }


def _console_groups() -> "OrderedDict[str, List[Dict[str, str]]]":
    groups: "OrderedDict[str, List[Dict[str, str]]]" = OrderedDict()
    for section, label, href in consoles.nav_entries():
        groups.setdefault(section, []).append({"label": label, "path": href})
    return groups


def _correlation_id() -> str:
    cid = request.headers.get("X-Correlation-Id", "")
    return cid if _CORRELATION.match(cid) else str(uuid.uuid4())


def _policy() -> Dict[str, object]:
    allow_all = _truthy(os.environ.get("AUTH_ALLOW_ALL_M365_USERS", "true"))
    return {
        "allowAllM365Users": allow_all,
        "requiredDomain": (
            None if allow_all else os.environ.get("AUTH_REQUIRE_M365_DOMAIN") or None
        ),
    }


def register(app: Flask, page: Callable[[str, str, str], str]) -> None:
    @app.route(PATH)
    def onekore_home():  # noqa: ANN202
        user = _current_user()
        if not user:
            return redirect(f"/auth/login?next={quote(PATH)}")
        deps = activation_dependencies()
        log.info(
            "onekore.view actor=%s correlationId=%s",
            user.get("email") or user.get("sub"),
            _correlation_id(),
        )
        return page(
            "OneKore",
            PATH,
            _render(_identity(user), _console_groups(), deps, request),
        )

    @app.route("/api/onekore/shell")
    def onekore_shell_api():  # noqa: ANN202
        correlation = _correlation_id()
        user = _current_user()
        if not user:
            resp = jsonify({"error": "unauthorized", "correlationId": correlation})
            resp.status_code = 401
        else:
            deps = activation_dependencies()
            m365 = {
                "ready": _m365_ready(deps),
                "signInPath": f"/auth/login/m365?next={quote(PATH)}",
                "redirectUri": _get_callback_url(request),
                "policy": _policy(),
            }
            if not m365["ready"]:
                m365["error"] = "activation_required"
                m365["detail"] = "Missing " + _missing_detail(deps)
            resp = jsonify(
                {
                    "identity": _identity(user),
                    "consoles": [
                        {"section": s, **item}
                        for s, items in _console_groups().items()
                        for item in items
                    ],
                    "m365": m365,
                    "activationDependencies": deps,
                    "correlationId": correlation,
                }
            )
        resp.headers["X-Correlation-Id"] = correlation
        return resp


def _render(identity, groups, deps, req) -> str:
    e = escape
    ready = _m365_ready(deps)
    signed_in_m365 = identity["authMethod"] == "m365"
    roles = "".join(f'<span class="ok-role">{e(r)}</span>' for r in identity["roles"])
    if ready:
        sign_in = (
            f'<a class="ok-btn" href="/auth/login/m365?next={e(quote(PATH))}">'
            f'{"Switch Microsoft 365 account" if signed_in_m365 else "Sign in with Microsoft 365"}</a>'
        )
    else:
        sign_in = (
            '<button class="ok-btn" disabled>Sign in with Microsoft 365</button>'
            f'<div class="ok-err">activation_required: missing {e(_missing_detail(deps))}</div>'
        )
    cards = (
        "".join(
            f'<div class="ok-card"><div class="ok-sec">{e(section)}</div>'
            + "".join(
                f'<a class="ok-link" href="{e(i["path"])}">{e(i["label"])}</a>'
                for i in items
            )
            + "</div>"
            for section, items in groups.items()
        )
        or '<div class="ok-card">No consoles registered.</div>'
    )
    dep_rows = "".join(
        "<tr>"
        f"<td>{e(d['name'])}<br><small>{e(d['purpose'])}</small></td>"
        f"<td><code>{e(' | '.join(d['env']))}</code></td>"
        f"<td><code>{e(d['keyVaultSecret'])}</code></td>"
        f'<td class="{"ok-ok" if d["status"] == "configured" else "ok-err"}">{e(d["status"])}'
        + (f"<br><small>via {e(d['source'])}</small>" if d["source"] else "")
        + "</td></tr>"
        for d in deps
    )
    policy = _policy()
    access = (
        "Any user in the configured Entra tenant"
        if policy["allowAllM365Users"]
        else (
            f"Only @{policy['requiredDomain']} accounts"
            if policy["requiredDomain"]
            else "Any user in the configured Entra tenant (no domain set)"
        )
    )
    return f"""
<style>
.ok-grid{{display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:12px;margin-bottom:18px}}
.ok-card{{background:rgba(255,255,255,.04);border:1px solid rgba(255,255,255,.1);border-radius:8px;padding:12px}}
.ok-sec{{margin:0 0 8px;font-weight:600}}
.ok-h{{margin:22px 0 8px;font-weight:600}}
.ok-link{{display:block;padding:4px 0;color:#00d4ff;text-decoration:none}}
.ok-role{{display:inline-block;margin:2px 4px 2px 0;padding:2px 8px;border-radius:10px;background:rgba(0,212,255,.15);font-size:12px}}
.ok-btn{{display:inline-block;margin:8px 8px 0 0;padding:6px 12px;border-radius:4px;background:#0078d4;color:#fff;border:0;text-decoration:none;font-size:13px}}
.ok-btn[disabled]{{background:#33475f;cursor:not-allowed}}
.ok-t{{width:100%;border-collapse:collapse;font-size:13px}}
.ok-t th,.ok-t td{{border-bottom:1px solid rgba(255,255,255,.08);padding:6px;text-align:left;vertical-align:top}}
.ok-err{{color:#ff8080}}.ok-ok{{color:#00ff88}}
</style>
<div class="ok-grid">
  <div class="ok-card" id="ok-identity">
    <div class="ok-sec">Signed in</div>
    <b>{e(identity["name"] or identity["email"] or identity["sub"] or "unknown")}</b><br>
    <small>{e(identity["email"] or "")}</small><br>
    <small>Method: {e(identity["authMethod"])}{" · tenant " + str(e(identity["tenant"])) if identity["tenant"] else ""}</small>
    <div style="margin-top:6px">{roles or '<small class="ok-err">No roles assigned</small>'}</div>
    {sign_in} <a class="ok-btn" href="/auth/logout" style="background:#33475f">Sign out</a>
  </div>
  <div class="ok-card">
    <div class="ok-sec">Microsoft 365 sign-in</div>
    <div class="{"ok-ok" if ready else "ok-err"}">{"configured" if ready else "activation_required"}</div>
    <small>Access: {e(access)}</small><br>
    <small>Redirect URI to register on the app registration:</small><br><code>{e(_get_callback_url(req))}</code>
  </div>
</div>
<div class="ok-h">Consoles</div>
<div class="ok-grid" id="ok-consoles">{cards}</div>
<div class="ok-h">Activation dependencies (Microsoft 365 / Entra app registration)</div>
<table class="ok-t" id="ok-deps"><thead><tr><th>Setting</th><th>Environment variable (first set wins)</th><th>Key Vault secret</th><th>Status</th></tr></thead><tbody>{dep_rows}</tbody></table>
"""
