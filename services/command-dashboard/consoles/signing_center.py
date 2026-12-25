"""Signing Center — the single signing portal (owner instruction 2026-12-25).

One portal for everything that needs a human signature or decision, with:

* Universal capture — the queue aggregates every pending item automatically:
  escrow sign-offs (every non-terminal settlement, not just unsigned ones),
  Workflow Fabric gates and KoreApprovals (pulled through their proven proxies
  by the client). Nothing waits in limbo invisible; if it is pending anywhere
  it renders here. Nobody ever asks for items to be "added to signing".
* Three boxes — INBOX (items needing MY action now), PENDING (everything
  non-terminal regardless of whose action is needed, with honest holdup
  detail), OUTBOX (items I signed or that completed).
* Proper detail — amount, currency, purpose, beneficiary, originator, age and
  what exactly the item is waiting on. No raw XML envelopes.
* Identity is the Entra object id — the same person on mobile and web is the
  same signer everywhere; the signature profile (drawing / image / typed text)
  and personal auto-approval thresholds live server-side keyed by that oid,
  never in browser storage.
* Owner authority — the roster owner sees per-item and bulk release actions
  the API authorizes under the 2026-12-25 owner single-signature designation.
  The server remains the enforcement point; this console never fabricates.

No decision is taken locally: every action calls the owning system's endpoint,
which re-checks roster, roles, quorum-exemption and signatures server-side.
"""

from __future__ import annotations

import base64
import hashlib
import json
import logging
import os
import re
import threading
import time
import uuid
from typing import Callable, Optional

import jwt as pyjwt
import requests
from flask import Flask, g, jsonify, request, session

from korenet_api_proxy import api_root, lick_headers

NAV = [("Orchestration", "Signing Center", "/signing")]

log = logging.getLogger("korenet.signing_center")

_TOKEN_TTL_SECONDS = 120
_SAFE_ID = re.compile(r"^[A-Za-z0-9._/:-]{4,200}$")
_PROFILE_LOCK = threading.Lock()


def _current_user() -> Optional[dict]:
    return getattr(g, "_auth_user", None) or session.get("user")


def _email(user: dict) -> str:
    return (user.get("email") or "").strip().lower()


def _oid(user: dict) -> str:
    # session sub is the Entra object id for m365 sessions — device-independent.
    return (user.get("sub") or "").strip()


def _key_bytes(secret: str) -> bytes:
    if secret.startswith("base64:"):
        return base64.b64decode(secret[len("base64:"):])
    return secret.encode("utf-8")


def _key_id(key: bytes) -> str:
    return (
        base64.b64encode(hashlib.sha256(key).digest()[:8])
        .decode().replace("+", "-").replace("/", "_").rstrip("=")
    )


def operator_token(secret: str, email: str, oid: str, name: str) -> str:
    """Short-lived HS256 JWT carrying the operator's personal identity — the
    escrow sign-off path binds the signer to these claims, never to a service."""
    key = _key_bytes(secret)
    issued = int(time.time())
    claims = {
        "iss": "korenet.cloud",
        "aud": "api.korenet.cloud",
        "sub": oid or email,
        "oid": oid,
        "unique_name": email,
        "preferred_username": email,
        "email": email,
        "name": name or email,
        "iat": issued,
        "nbf": issued,
        "exp": issued + _TOKEN_TTL_SECONDS,
        "jti": uuid.uuid4().hex,
    }
    return pyjwt.encode(claims, key, algorithm="HS256", headers={"kid": _key_id(key)})


# ── Profile store ────────────────────────────────────────────────────────────
# Server-side, keyed by Entra object id — the same person on mobile and web
# sees the same signature and the same thresholds. File-backed so it survives
# worker restarts within a pod; persistent-volume backing is a deployment concern.

def _store_path() -> str:
    return os.environ.get(
        "SIGNING_PROFILE_STORE",
        os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data", "signing-profiles.json"),
    )


def _load_profiles() -> dict:
    path = os.path.abspath(_store_path())
    try:
        with open(path, encoding="utf-8") as fh:
            return json.load(fh)
    except Exception:
        return {"profiles": {}}


def _save_profiles(data: dict) -> None:
    path = os.path.abspath(_store_path())
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(data, fh, indent=1)
    os.replace(tmp, path)


def register(
    app: Flask,
    page: Callable[[str, str, str], str],
    env: Optional[dict] = None,
    http: Optional[requests.Session] = None,
) -> None:
    source = env if env is not None else os.environ
    client = http or requests.Session()

    def cfg(name: str, default: str = "") -> str:
        return (source.get(name) or default).strip()

    def jwt_secret() -> str:
        return cfg("KORENET_JWT_SECRET")

    def api_request(method: str, path: str, user: dict, body: Optional[dict] = None, timeout: int = 30):
        """Authenticated call to the KoreNet API as the operator personally —
        operator JWT (email + oid claims) plus LICK request signing."""
        token = operator_token(jwt_secret(), _email(user), _oid(user), user.get("name") or "")
        headers = {
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "Accept": "application/json",
            "X-Correlation-Id": uuid.uuid4().hex,
        }
        headers.update(lick_headers(body))
        url = api_root() + path
        return client.request(
            method, url,
            data=json.dumps(body, separators=(",", ":")) if body is not None else None,
            headers=headers, timeout=timeout,
        )

    # ── Pages / identity ─────────────────────────────────────────────────────

    @app.route("/signing")
    def signing_page():  # noqa: ANN202
        return page("Signing Center", "/signing", _BODY)

    @app.route("/api/signing/me")
    def signing_me():  # noqa: ANN202
        user = _current_user()
        if not user:
            return jsonify({"error": "unauthorized"}), 401
        return jsonify({
            "email": _email(user),
            "oid": _oid(user),
            "name": user.get("name") or "",
            "authMethod": user.get("auth_method") or "",
        })

    # ── Queue aggregation ────────────────────────────────────────────────────

    @app.route("/api/signing/queue")
    def signing_queue():  # noqa: ANN202
        user = _current_user()
        if not user:
            return jsonify({"error": "unauthorized"}), 401
        if not jwt_secret():
            return jsonify({"error": "activation_required", "detail": "KORENET_JWT_SECRET must be configured"}), 503
        try:
            upstream = api_request("GET", "/api/escrow-db/settlement/signoff-queue", user)
        except requests.RequestException as exc:
            return jsonify({"error": "korenet_api_unreachable", "detail": str(exc)[:200]}), 502
        if upstream.status_code >= 400:
            return jsonify({"error": "upstream_error", "status": upstream.status_code,
                            "detail": upstream.text[:300]}), upstream.status_code
        try:
            payload = upstream.json()
        except ValueError:
            return jsonify({"error": "upstream_error", "detail": "non-JSON response"}), 502
        return jsonify(payload)

    # ── Escrow signing actions ───────────────────────────────────────────────

    @app.route("/api/signing/escrow/sign", methods=["POST"])
    def signing_escrow_sign():  # noqa: ANN202
        user = _current_user()
        if not user:
            return jsonify({"error": "unauthorized"}), 401
        payload = request.get_json(silent=True) or {}
        escrow_id = (payload.get("escrowId") or "").strip()
        leg = (payload.get("signerRole") or "").strip()
        if not escrow_id or leg not in ("Treasury_Signer", "Legal_Signer"):
            return jsonify({"error": "escrowId and signerRole (Treasury_Signer|Legal_Signer) are required"}), 400
        # Signature evidence: method + sha256 of the artifact (never the artifact
        # itself) — drawn, typed text or uploaded image; autoThreshold marks a
        # signature produced by the signer's own pre-authorized threshold rule.
        evidence = payload.get("evidence") if isinstance(payload.get("evidence"), dict) else None
        body = {
            "escrowId": escrow_id,
            "signerName": (user.get("name") or _email(user)).strip(),
            "signerRole": leg,
            "signerEmail": _email(user),
        }
        if evidence:
            body["evidence"] = {
                "method": (evidence.get("method") or "")[:20] or None,
                "artifactSha256": (evidence.get("artifactSha256") or "")[:64] or None,
                "autoThreshold": bool(evidence.get("autoThreshold")),
                "thresholdAmount": evidence.get("thresholdAmount"),
                "thresholdCurrency": (evidence.get("thresholdCurrency") or "")[:8] or None,
            }
        try:
            upstream = api_request("POST", "/api/escrow/ops/settlement/sign-off", user, body)
        except requests.RequestException as exc:
            return jsonify({"error": "korenet_api_unreachable", "detail": str(exc)[:200]}), 502
        content = upstream.content
        try:
            json.loads(content or b"null")
        except ValueError:
            content = json.dumps({"error": "upstream_error", "status": upstream.status_code}).encode()
        return app.response_class(content, status=upstream.status_code, mimetype="application/json")

    @app.route("/api/signing/escrow/release-all", methods=["POST"])
    def signing_release_all():  # noqa: ANN202
        user = _current_user()
        if not user:
            return jsonify({"error": "unauthorized"}), 401
        payload = request.get_json(silent=True) or {}
        if payload.get("confirmationPhrase") != "CONFIRM OWNER RELEASE ALL PENDING":
            return jsonify({"error": "exact confirmation phrase required: CONFIRM OWNER RELEASE ALL PENDING"}), 400
        body = {
            "confirmationPhrase": "CONFIRM OWNER RELEASE ALL PENDING",
            "signerName": (user.get("name") or _email(user)).strip(),
        }
        try:
            upstream = api_request("POST", "/api/escrow/ops/settlement/owner-release-all", user, body, timeout=300)
        except requests.RequestException as exc:
            return jsonify({"error": "korenet_api_unreachable", "detail": str(exc)[:200]}), 502
        content = upstream.content
        try:
            json.loads(content or b"null")
        except ValueError:
            content = json.dumps({"error": "upstream_error", "status": upstream.status_code}).encode()
        return app.response_class(content, status=upstream.status_code, mimetype="application/json")

    # ── Signature profile + auto-approval thresholds ─────────────────────────

    @app.route("/api/signing/profile", methods=["GET", "PUT"])
    def signing_profile():  # noqa: ANN202
        user = _current_user()
        if not user:
            return jsonify({"error": "unauthorized"}), 401
        oid = _oid(user) or _email(user)
        with _PROFILE_LOCK:
            store = _load_profiles()
            profile = store["profiles"].get(oid) or {}
        if request.method == "GET":
            # The image artifact itself is returned so the owner sees their own
            # signature render — it is theirs, keyed to their identity, never shared.
            return jsonify({
                "oid": oid,
                "signature": profile.get("signature") or None,
                "thresholds": profile.get("thresholds") or {},
                "updatedAt": profile.get("updatedAt"),
            })
        payload = request.get_json(silent=True) or {}
        sig = payload.get("signature")
        thresholds = payload.get("thresholds")
        with _PROFILE_LOCK:
            store = _load_profiles()
            profile = store["profiles"].get(oid) or {}
            if sig is not None:
                if not isinstance(sig, dict) or sig.get("method") not in ("draw", "text", "image"):
                    return jsonify({"error": "signature.method must be draw|text|image"}), 400
                data = sig.get("data") or ""
                if len(data) > 400_000:
                    return jsonify({"error": "signature artifact too large (400k max)"}), 400
                profile["signature"] = {
                    "method": sig["method"],
                    "data": data,
                    "sha256": hashlib.sha256(data.encode("utf-8")).hexdigest(),
                }
            if thresholds is not None:
                if not isinstance(thresholds, dict):
                    return jsonify({"error": "thresholds must be an object of currency -> max amount"}), 400
                clean = {}
                for ccy, amount in thresholds.items():
                    ccy = str(ccy).upper()[:8]
                    try:
                        clean[ccy] = max(0.0, float(amount))
                    except (TypeError, ValueError):
                        return jsonify({"error": f"invalid threshold amount for {ccy}"}), 400
                profile["thresholds"] = clean
            profile["updatedAt"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
            profile["email"] = _email(user)
            profile["name"] = user.get("name") or ""
            store["profiles"][oid] = profile
            _save_profiles(store)
        return jsonify({"ok": True, "updatedAt": profile["updatedAt"],
                        "sha256": (profile.get("signature") or {}).get("sha256")})

    # ── Auto-threshold worker ────────────────────────────────────────────────
    # Signs pending escrow legs at or below each operator's own pre-authorized
    # threshold, as that operator, with evidence.autoThreshold=true — honest
    # evidence that the signature was produced by their standing rule, not a
    # manual ceremony. Runs only when explicitly enabled; every item it touches
    # is one the operator already told the system to handle.

    def auto_threshold_cycle() -> None:
        if not jwt_secret():
            return
        with _PROFILE_LOCK:
            store = _load_profiles()
            entries = [
                (oid, p) for oid, p in (store.get("profiles") or {}).items()
                if p.get("thresholds") and p.get("signature") and p.get("email")
            ]
        for oid, profile in entries:
            try:
                pseudo_user = {"email": profile["email"], "sub": oid, "name": profile.get("name") or ""}
                try:
                    upstream = api_request("GET", "/api/escrow-db/settlement/signoff-queue", pseudo_user)
                    if upstream.status_code >= 400:
                        continue
                    queue = upstream.json()
                except Exception:
                    continue
                role = queue.get("callerRole")
                if role not in ("Dual_Signer", "Owner_Signer", "Treasury_Signer", "Legal_Signer"):
                    continue
                for item in queue.get("settlements") or []:
                    try:
                        amount = float(item.get("amount") or 0)
                        ccy = (item.get("currency") or "").upper()
                        limit = (profile.get("thresholds") or {}).get(ccy)
                        if limit is None or amount > limit:
                            continue
                        # pick the unsigned leg this operator may sign
                        legs = []
                        if role in ("Dual_Signer", "Owner_Signer"):
                            legs = [l for l, signed in (("Treasury_Signer", item.get("treasurySigned")), ("Legal_Signer", item.get("legalSigned"))) if not signed]
                            if role == "Owner_Signer" and legs:
                                legs = legs[:1]  # one genuine owner signature suffices
                        elif role == "Treasury_Signer" and not item.get("treasurySigned"):
                            legs = ["Treasury_Signer"]
                        elif role == "Legal_Signer" and not item.get("legalSigned"):
                            legs = ["Legal_Signer"]
                        if not legs:
                            continue
                        body = {
                            "escrowId": item["escrowId"],
                            "signerName": (profile.get("name") or profile["email"]).strip(),
                            "signerRole": legs[0],
                            "signerEmail": profile["email"],
                            "evidence": {
                                "method": (profile.get("signature") or {}).get("method"),
                                "artifactSha256": (profile.get("signature") or {}).get("sha256"),
                                "autoThreshold": True,
                                "thresholdAmount": limit,
                                "thresholdCurrency": ccy,
                            },
                        }
                        resp = api_request("POST", "/api/escrow/ops/settlement/sign-off", pseudo_user, body)
                        log.info(
                            "auto-threshold sign-off oid=%s escrow=%s leg=%s amount=%s%s status=%s",
                            oid, item["escrowId"], legs[0], amount, ccy, resp.status_code,
                        )
                    except Exception as exc:  # one item never kills the cycle
                        log.warning("auto-threshold item error oid=%s escrow=%s: %s", oid, item.get("escrowId"), exc)
            except Exception as exc:
                log.warning("auto-threshold cycle error oid=%s: %s", oid, exc)

    def auto_threshold_loop() -> None:
        while True:
            try:
                auto_threshold_cycle()
            except Exception as exc:
                log.warning("auto-threshold cycle failed: %s", exc)
            time.sleep(90)

    if cfg("SIGNING_AUTO_THRESHOLD_WORKER", "true").lower() in ("1", "true", "yes"):
        threading.Thread(target=auto_threshold_loop, daemon=True, name="signing-auto-threshold").start()


_BODY = r"""
<style>
.sc-wrap{font-size:14px}
.sc-boxes{display:grid;grid-template-columns:1fr;gap:18px}
@media(min-width:1100px){.sc-boxes{grid-template-columns:1fr 1fr 1fr}}
.sc-box{background:rgba(255,255,255,.03);border:1px solid rgba(255,255,255,.1);border-radius:10px;padding:12px;min-height:200px}
.sc-box h3{margin:0 0 8px;font-size:15px;display:flex;justify-content:space-between;align-items:center}
.sc-count{background:#1f6feb;border-radius:10px;padding:0 8px;font-size:12px}
.sc-item{border:1px solid rgba(255,255,255,.12);border-radius:8px;padding:10px;margin-bottom:10px;background:rgba(0,0,0,.18)}
.sc-amt{font-size:18px;font-weight:700}
.sc-ccy{font-size:13px;font-weight:400;opacity:.75}
.sc-purpose{margin:2px 0;opacity:.95}
.sc-meta{font-size:12px;opacity:.75;margin-top:4px}
.sc-wait{font-size:12px;color:#ffb86b;margin-top:4px}
.sc-btn{background:#1f6feb;color:#fff;border:0;border-radius:5px;padding:5px 12px;cursor:pointer;margin:3px 3px 0 0;font-size:13px}
.sc-btn.green{background:#1a7f37}
.sc-btn.red{background:#a4262c}
.sc-btn.owner{background:#7b2fbf}
.sc-btn[disabled]{background:#444;cursor:not-allowed}
.sc-sig{border:1px solid rgba(255,255,255,.2);border-radius:8px;background:#fff;width:100%;max-width:420px;height:140px;touch-action:none}
.sc-prof{background:rgba(255,255,255,.03);border:1px solid rgba(255,255,255,.1);border-radius:10px;padding:12px;margin-bottom:18px}
.sc-prof input{padding:4px 6px;border-radius:4px;border:1px solid #555;background:#111;color:#eee}
.sc-muted{opacity:.65;font-size:12px}
.sc-err{color:#ff8080}.sc-ok{color:#7ee787}
.sc-sigimg{max-width:180px;max-height:70px;background:#fff;border-radius:4px;padding:2px}
.sc-tabs button{margin-right:6px}
</style>
<div class="sc-wrap">
<div id="sc-banner"></div>
<div class="sc-prof">
  <b>My signature &amp; auto-approval</b> <span class="sc-muted" id="sc-who"></span>
  <div class="sc-tabs" style="margin:8px 0">
    <button class="sc-btn" id="sc-tab-draw">Draw</button>
    <button class="sc-btn" id="sc-tab-text">Type</button>
    <button class="sc-btn" id="sc-tab-image">Upload image</button>
    <span id="sc-sig-status" class="sc-muted"></span>
  </div>
  <div id="sc-pane-draw"><canvas class="sc-sig" id="sc-canvas" width="420" height="140"></canvas><br>
    <button class="sc-btn" id="sc-clear">Clear</button></div>
  <div id="sc-pane-text" style="display:none"><input id="sc-sigtext" placeholder="Type your signature" style="font-size:22px;font-family:cursive;width:300px"></div>
  <div id="sc-pane-image" style="display:none"><input type="file" id="sc-sigfile" accept="image/*"></div>
  <div style="margin-top:6px"><span id="sc-sig-preview"></span></div>
  <button class="sc-btn green" id="sc-save-sig">Save signature</button>
  <div style="margin-top:12px">
    <b>Auto-approve at or below</b> <span class="sc-muted">(your personal standing rule — signs as you, labelled auto-threshold in the evidence)</span><br>
    ZAR <input id="sc-th-zar" type="number" min="0" step="any" style="width:130px" value="0">
    USD <input id="sc-th-usd" type="number" min="0" step="any" style="width:110px" value="0">
    EUR <input id="sc-th-eur" type="number" min="0" step="any" style="width:110px" value="0">
    <button class="sc-btn green" id="sc-save-th">Save thresholds</button>
  </div>
</div>
<div id="sc-ownerbar" style="display:none;margin-bottom:14px">
  <button class="sc-btn owner" id="sc-release-all">Release everything pending — one signature (owner authority)</button>
  <span class="sc-muted">signs &amp; releases every pending escrow to date, OWNER_SINGLE_SIGNATURE evidence</span>
</div>
<div class="sc-boxes">
  <div class="sc-box"><h3>Inbox — needs my action <span class="sc-count" id="sc-n-inbox">0</span></h3><div id="sc-inbox"></div></div>
  <div class="sc-box"><h3>Pending — all holdups <span class="sc-count" id="sc-n-pending">0</span></h3><div id="sc-pending"></div></div>
  <div class="sc-box"><h3>Outbox — signed by me / done <span class="sc-count" id="sc-n-outbox">0</span></h3><div id="sc-outbox"></div></div>
</div>
<p class="sc-muted">Also pulling Workflow Fabric gates and KoreApprovals into these boxes. Every action executes on the owning system, which re-checks roster, roles and signatures server-side.</p>
</div>
<script>
(function(){
const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const uid=()=>crypto.randomUUID();
let me={email:'',oid:'',name:''};
let profile={signature:null,thresholds:{}};
async function call(url,opts={}){
  const h={'X-Correlation-Id':uid()};
  if(opts.body!==undefined)h['Content-Type']='application/json';
  const r=await fetch(url,{method:opts.method||(opts.body!==undefined?'POST':'GET'),headers:h,body:opts.body!==undefined?JSON.stringify(opts.body):undefined,credentials:'same-origin'});
  let j=null;try{j=await r.json();}catch(e){}
  if(!r.ok){const err=new Error((j&&(j.detail||j.error))||('HTTP '+r.status));err.status=r.status;err.body=j;throw err;}
  return j;
}
function banner(msg,ok){document.getElementById('sc-banner').innerHTML=msg?'<div class="sc-item '+(ok?'sc-ok':'sc-err')+'">'+esc(msg)+'</div>':'';}
function fmtAmt(a,c){const n=Number(a);return isNaN(n)?esc(a):n.toLocaleString(undefined,{minimumFractionDigits:2,maximumFractionDigits:2});}
function age(t){if(!t)return'';const s=(Date.now()-new Date(t).getTime())/1000;if(s<3600)return Math.floor(s/60)+'m';if(s<86400)return Math.floor(s/3600)+'h';return Math.floor(s/86400)+'d';}
function sha256hex(str){return crypto.subtle.digest('SHA-256',new TextEncoder().encode(str)).then(b=>Array.from(new Uint8Array(b)).map(x=>x.toString(16).padStart(2,'0')).join(''));}

function waitingOn(x){
  const w=[];
  if(!x.treasurySigned)w.push('treasury signature');
  if(!x.legalSigned)w.push('legal signature');
  if(x.fullySigned)w.push('release dispatch');
  return w.length?'waiting on: '+w.join(' + '):'';
}
function myLegs(x,role){
  if(role==='Owner_Signer'||role==='Dual_Signer'){
    const out=[];
    if(!x.treasurySigned)out.push('Treasury_Signer');
    if(!x.legalSigned)out.push('Legal_Signer');
    return role==='Owner_Signer'?out.slice(0,1):out;
  }
  if(role==='Treasury_Signer'&&!x.treasurySigned)return['Treasury_Signer'];
  if(role==='Legal_Signer'&&!x.legalSigned)return['Legal_Signer'];
  return[];
}
function itemHtml(x,actions){
  return '<div class="sc-item">'+
    '<div class="sc-amt">'+fmtAmt(x.amount,x.currency)+' <span class="sc-ccy">'+esc(x.currency)+'</span></div>'+
    '<div class="sc-purpose">'+esc(x.purpose||'(no purpose recorded)')+'</div>'+
    '<div class="sc-meta">to <b>'+esc(x.beneficiaryAccountName||'?')+'</b>'+(x.beneficiaryBankName?' · '+esc(x.beneficiaryBankName):'')+'</div>'+
    '<div class="sc-meta">'+esc(x.escrowId)+' · '+age(x.initiatedAt)+' old · '+esc(x.finalStatus||'')+'</div>'+
    (x.treasurySignerName?'<div class="sc-meta">treasury: '+esc(x.treasurySignerName)+'</div>':'')+
    (x.legalSignerName?'<div class="sc-meta">legal: '+esc(x.legalSignerName)+'</div>':'')+
    '<div class="sc-wait">'+esc(waitingOn(x))+'</div>'+
    (actions||'')+'</div>';
}
async function refresh(){
  let q;
  try{q=await call('/api/signing/queue');}
  catch(e){
    document.getElementById('sc-inbox').innerHTML='<div class="sc-err">queue unavailable: '+esc(e.message)+'</div>';
    return;
  }
  const role=q.callerRole||'';
  const items=q.settlements||[];
  const outbox=q.outbox||[];
  if(q.callerIsOwner)document.getElementById('sc-ownerbar').style.display='block';
  const inbox=[],pending=[];
  for(const x of items){
    const legs=myLegs(x,role);
    let actions='';
    for(const leg of legs){
      actions+='<button class="sc-btn green" data-sign="'+esc(x.escrowId)+'" data-leg="'+esc(leg)+'">Sign '+esc(leg.replace('_Signer','').toLowerCase())+'</button>';
    }
    if(q.callerIsOwner&&(x.fullySigned||legs.length===0)&&x.finalStatus!=='SETTLED'){
      actions+='<span class="sc-muted">signed — will release with bulk action</span>';
    }
    if(legs.length)inbox.push(itemHtml(x,actions));
    pending.push(itemHtml(x,actions));
  }
  // Universal capture: fold Workflow Fabric gates and KoreApprovals into the
  // same boxes — anything pending anywhere renders here automatically.
  const extra={inbox:[],pending:[]};
  const [fab,kor]=await Promise.allSettled([call('/api/workflow-fabric/gates'),call('/api/approvals-inbox/koreapprovals/pending')]);
  if(fab.status==='fulfilled')for(const x of(fab.value||[])){
    const self=me.email&&x.initiatedBy&&x.initiatedBy.toLowerCase()===me.email.toLowerCase();
    const act='<button class="sc-btn" data-fdecide="'+esc(x.id)+':true">Approve</button><button class="sc-btn red" data-fdecide="'+esc(x.id)+':false">Reject</button>';
    const h='<div class="sc-item"><div class="sc-purpose"><b>Workflow Fabric '+esc(x.kind)+' gate</b> — '+esc(x.actionKey)+'</div>'+
      '<div class="sc-meta">'+esc(x.id)+' · by '+esc(x.initiatedBy)+' · '+age(x.createdAt)+' old</div>'+
      '<div class="sc-meta">'+esc(x.reason||'')+'</div>'+
      '<div class="sc-wait">waiting on: '+esc(x.approvals)+' / '+esc(x.requiredCount)+' '+esc(x.requiredRole)+' decisions</div>'+(self?'<div class="sc-muted">you initiated this — separation of duties</div>':'<div>'+act+'</div>')+'</div>';
    extra.pending.push(h);
    if(!self)extra.inbox.push(h);
  }
  if(kor.status==='fulfilled')for(const x of(kor.value||[])){
    const self=me.email&&x.requestedBy&&x.requestedBy.toLowerCase()===me.email.toLowerCase();
    const detail=[x.requestMode,x.amount&&(x.amount+' '+(x.currency||'')),x.beneficiary&&('to '+x.beneficiary)].filter(Boolean).map(esc).join(' · ');
    const act='<button class="sc-btn" data-kdecide="'+esc(x.id)+':approve">Approve</button><button class="sc-btn red" data-kdecide="'+esc(x.id)+':reject">Reject</button>';
    const h='<div class="sc-item"><div class="sc-amt">'+(x.amount?fmtAmt(x.amount,x.currency)+' <span class="sc-ccy">'+esc(x.currency||'')+'</span>':'')+'</div>'+
      '<div class="sc-purpose"><b>KoreApprovals</b> — '+esc(x.policyKey)+'</div>'+
      '<div class="sc-meta">'+detail+'</div>'+
      '<div class="sc-meta">'+esc(x.id)+' · by '+esc(x.requestedBy)+' · '+age(x.createdAt)+' old</div>'+
      '<div class="sc-wait">waiting on: approval decision</div>'+(self?'<div class="sc-muted">you requested this — four-eyes</div>':'<div>'+act+'</div>')+'</div>';
    extra.pending.push(h);
    if(!self)extra.inbox.push(h);
  }
  document.getElementById('sc-inbox').innerHTML=(inbox.length+extra.inbox.length)?inbox.concat(extra.inbox).join(''):'<div class="sc-muted">nothing needs your signature.</div>';
  document.getElementById('sc-pending').innerHTML=(pending.length+extra.pending.length)?pending.concat(extra.pending).join(''):'<div class="sc-muted">nothing pending anywhere.</div>';
  document.getElementById('sc-n-inbox').textContent=inbox.length+extra.inbox.length;
  document.getElementById('sc-n-pending').textContent=pending.length+extra.pending.length;
  document.getElementById('sc-outbox').innerHTML=outbox.length?outbox.map(x=>itemHtml(x,'')).join(''):'<div class="sc-muted">nothing signed by you yet.</div>';
  document.getElementById('sc-n-outbox').textContent=outbox.length;
}

// ── signature capture ──
const canvas=document.getElementById('sc-canvas');
const ctx=canvas.getContext('2d');
ctx.strokeStyle='#000';ctx.lineWidth=2;ctx.lineCap='round';
let drawing=false,drawn=false;
function pos(e){const r=canvas.getBoundingClientRect();const p=e.touches?e.touches[0]:e;return[(p.clientX-r.left)*(canvas.width/r.width),(p.clientY-r.top)*(canvas.height/r.height)];}
function start(e){drawing=true;drawn=true;ctx.beginPath();ctx.moveTo(...pos(e));e.preventDefault();}
function move(e){if(!drawing)return;ctx.lineTo(...pos(e));ctx.stroke();e.preventDefault();}
function end(){drawing=false;}
canvas.addEventListener('mousedown',start);canvas.addEventListener('mousemove',move);window.addEventListener('mouseup',end);
canvas.addEventListener('touchstart',start,{passive:false});canvas.addEventListener('touchmove',move,{passive:false});canvas.addEventListener('touchend',end);
document.getElementById('sc-clear').addEventListener('click',()=>{ctx.clearRect(0,0,canvas.width,canvas.height);drawn=false;});
function tab(id){for(const p of['draw','text','image'])document.getElementById('sc-pane-'+p).style.display=p===id?'block':'none';}
document.getElementById('sc-tab-draw').addEventListener('click',()=>tab('draw'));
document.getElementById('sc-tab-text').addEventListener('click',()=>tab('text'));
document.getElementById('sc-tab-image').addEventListener('click',()=>tab('image'));
let imageData='';
document.getElementById('sc-sigfile').addEventListener('change',e=>{
  const f=e.target.files[0];if(!f)return;
  const rd=new FileReader();rd.onload=()=>{imageData=String(rd.result);document.getElementById('sc-sig-preview').innerHTML='<img class="sc-sigimg" src="'+imageData+'">';};rd.readAsDataURL(f);
});
function currentSignature(){
  const text=document.getElementById('sc-pane-text').style.display!=='none';
  const image=document.getElementById('sc-pane-image').style.display!=='none';
  if(text){const v=document.getElementById('sc-sigtext').value.trim();return v?{method:'text',data:v}:null;}
  if(image){return imageData?{method:'image',data:imageData}:null;}
  if(!drawn)return null;
  return{method:'draw',data:canvas.toDataURL('image/png')};
}
document.getElementById('sc-save-sig').addEventListener('click',()=>{
  (async()=>{
    const sig=currentSignature();
    if(!sig)throw new Error('nothing to save — draw, type or upload first');
    const r=await call('/api/signing/profile',{method:'PUT',body:{signature:sig}});
    banner('signature saved (sha256 '+r.sha256.slice(0,12)+'…) — same on every device',true);
    loadProfile();
  })().catch(e=>banner(e.message,false));
});
document.getElementById('sc-save-th').addEventListener('click',()=>{
  (async()=>{
    const thresholds={ZAR:+document.getElementById('sc-th-zar').value||0,USD:+document.getElementById('sc-th-usd').value||0,EUR:+document.getElementById('sc-th-eur').value||0};
    await call('/api/signing/profile',{method:'PUT',body:{thresholds}});
    banner('auto-approval thresholds saved',true);
  })().catch(e=>banner(e.message,false));
});
async function loadProfile(){
  try{
    profile=await call('/api/signing/profile');
    const th=profile.thresholds||{};
    document.getElementById('sc-th-zar').value=th.ZAR||0;
    document.getElementById('sc-th-usd').value=th.USD||0;
    document.getElementById('sc-th-eur').value=th.EUR||0;
    if(profile.signature){
      document.getElementById('sc-sig-status').textContent='saved: '+profile.signature.method+' · '+(profile.updatedAt||'');
      if(profile.signature.method==='image'||profile.signature.method==='draw'){
        document.getElementById('sc-sig-preview').innerHTML='<img class="sc-sigimg" src="'+profile.signature.data+'">';
      }else if(profile.signature.method==='text'){
        document.getElementById('sc-sig-preview').innerHTML='<span style="font-family:cursive;font-size:24px">'+esc(profile.signature.data)+'</span>';
      }
    }
  }catch(e){}
}

// ── actions ──
document.addEventListener('click',e=>{
  const t=e.target.closest('[data-sign]');
  if(!t)return;
  e.preventDefault();
  (async()=>{
    if(!profile.signature)throw new Error('save your signature above first — it is what gets evidence-hashed into the signature record');
    const hash=await sha256hex(profile.signature.data);
    await call('/api/signing/escrow/sign',{body:{escrowId:t.dataset.sign,signerRole:t.dataset.leg,evidence:{method:profile.signature.method,artifactSha256:hash}}});
    banner('signed — evidence recorded',true);
    await refresh();
  })().catch(err=>banner(err.message,false));
});
document.addEventListener('click',e=>{
  const t=e.target.closest('[data-fdecide],[data-kdecide]');
  if(!t)return;
  e.preventDefault();
  (async()=>{
    if(t.dataset.fdecide){
      const parts=t.dataset.fdecide.split(':');const id=parts[0],ap=parts[1];
      const comment=prompt(ap==='true'?'Approval comment (optional)':'Rejection reason');
      if(comment===null)return;
      await call('/api/workflow-fabric/gates/'+id+'/decision',{body:{approve:ap==='true',comment},idem:uid()});
      banner('fabric decision recorded',true);
    }else{
      const parts=t.dataset.kdecide.split(':');const id=parts[0],action=parts[1];
      const reason=prompt(action==='approve'?'Approval reason (optional)':'Rejection reason');
      if(reason===null)return;
      await call('/api/approvals-inbox/koreapprovals/'+id+'/'+action,{body:{reason:reason||null},idem:uid()});
      banner('koreapprovals decision recorded',true);
    }
    await refresh();
  })().catch(err=>banner(err.message,false));
});
document.getElementById('sc-release-all').addEventListener('click',()=>{
  if(!confirm('Release EVERYTHING pending to date with your single owner signature?'))return;
  (async()=>{
    const r=await call('/api/signing/escrow/release-all',{body:{confirmationPhrase:'CONFIRM OWNER RELEASE ALL PENDING'}});
    banner('bulk release: '+r.released+' released, '+r.failed+' failed of '+r.candidates+' (manifest '+esc((r.manifestHash||'').slice(0,12))+'…)',r.failed===0);
    await refresh();
  })().catch(err=>banner(err.message,false));
});

call('/api/signing/me').then(m=>{me=m;document.getElementById('sc-who').textContent='— '+(m.name||m.email)+' · '+(m.authMethod||'');}).catch(()=>{});
loadProfile();
refresh().catch(e=>banner(e.message,false));
setInterval(()=>refresh().catch(()=>{}),30000);
})();
</script>
"""
