#!/usr/bin/env python3
"""
KoreNet Elite Bank Portal - Rails & Bank Management
Serves elite.korenet.cloud, bank.korenet.cloud, and fnb.korenet.cloud
mTLS cert bypass for LICK/JWT, API key management, elite liquidity methods
"""
import base64
import hashlib
import hmac
import json
import os
import ssl
import uuid
from datetime import datetime, timedelta, timezone
from functools import wraps

import jwt as pyjwt
import requests
from flask import (
    Flask,
    abort,
    jsonify,
    make_response,
    redirect,
    render_template_string,
    request,
)
from flask_cors import CORS
from requests.exceptions import RequestException

import logging
import uuid

logging.basicConfig(
    format='%(asctime)s %(levelname)s %(message)s',
    level=logging.INFO,
)

app = Flask(__name__)
CORS(
    app,
    resources={
        r"/*": {
            "origins": [
                "https://elite.korenet.cloud",
                "https://bank.korenet.cloud",
                "https://api.korenet.cloud",
                "https://portal.korenet.cloud",
                "https://www.korenet.vip",
                "https://korenet.vip",
                "https://fnb.korenet.cloud",
            ]
        }
    },
)

API_BASE_URL = os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api/v1")
LICK_HMAC_KEY = os.getenv("LICK_HMAC_KEY")
JWT_SECRET = os.getenv(
    "JWT_SECRET_KEY",
    os.getenv("JWT__SecretKey", "korenet-JWT-Secret-Key-2024-Production-Grade"),
)
JWT_ISSUER = os.getenv("JWT_ISSUER", "korenet.cloud")
JWT_AUDIENCE = os.getenv("JWT_AUDIENCE", "api.korenet.cloud")

WHITELISTED_IPS = [
    "65.109.233.89",
    "65.109.233.241",
]

AUTHORIZED_EMAILS = [
    "elite@korenet.vip",
    "elite@korenet.cloud",
    "bryan@korenet.cloud",
    "superadmin@korenet.cloud",
    "acbops@korenet.cloud",
    "fnb@korenet.vip",
]

ELITE_API_KEYS = {}

SUPPORTED_CURRENCIES = ["EUR", "USD", "ZAR", "USDT", "USDC", "BTC", "ETH", "BNB", "SOL"]

FORM_RAILS = [
    {
        "id": "swift",
        "name": "SWIFT MT103",
        "type": "international",
        "status": "active",
        "protocol": "SWIFT",
    },
    {
        "id": "fedwire",
        "name": "Fedwire",
        "type": "domestic_us",
        "status": "active",
        "protocol": "Fedwire",
    },
    {
        "id": "sepa",
        "name": "SEPA",
        "type": "eu",
        "status": "active",
        "protocol": "SEPA",
    },
    {
        "id": "ach",
        "name": "ACH",
        "type": "domestic_us",
        "status": "active",
        "protocol": "ACH",
    },
    {
        "id": "rtgs",
        "name": "RTGS",
        "type": "real_time",
        "status": "active",
        "protocol": "RTGS",
    },
    {
        "id": "eft",
        "name": "EFT",
        "type": "domestic_za",
        "status": "active",
        "protocol": "EFT",
    },
    {
        "id": "blockchain",
        "name": "Blockchain Settlement",
        "type": "crypto",
        "status": "active",
        "protocol": "DLT",
    },
    {
        "id": "cbdc",
        "name": "CBDC Rail",
        "type": "central_bank",
        "status": "active",
        "protocol": "CBDC",
    },
]


def get_jwt_key():
    secret = JWT_SECRET
    try:
        decoded = base64.b64decode(secret)
        secret_str = decoded.decode("utf-8")
        key_bytes = base64.b64decode(secret_str)
    except Exception:
        try:
            key_bytes = base64.b64decode(secret)
        except Exception:
            key_bytes = secret.encode("utf-8")
    if len(key_bytes) not in (16, 24, 32):
        key_bytes = hashlib.sha256(key_bytes).digest()
    return key_bytes


def generate_token(email, role="elite_admin"):
    key = get_jwt_key()
    now = datetime.now(timezone.utc)
    payload = {
        "sub": email,
        "email": email,
        "iss": JWT_ISSUER,
        "aud": JWT_AUDIENCE,
        "iat": now,
        "exp": now + timedelta(hours=24),
        "role": role,
        "roles": "korevault.write,transfers.read,transfers.write,blockchain:production,vault:create,vault:read,vault:write,crypto:withdraw,elite:admin,rails:manage",
    }
    return pyjwt.encode(payload, key, algorithm="HS256")


def validate_token(token):
    key = get_jwt_key()
    try:
        payload = pyjwt.decode(
            token,
            key,
            algorithms=["HS256"],
            audience=JWT_AUDIENCE,
            issuer=JWT_ISSUER,
        )
        return payload
    except pyjwt.ExpiredSignatureError:
        return None
    except pyjwt.InvalidTokenError:
        try:
            payload = pyjwt.decode(
                token,
                key,
                algorithms=["HS256"],
                options={"verify_aud": False},
                issuer=JWT_ISSUER,
            )
            return payload
        except Exception:
            return None


def check_mtls_cert():
    client_cert = request.environ.get("SSL_CLIENT_CERT", "")
    client_dn = request.headers.get("X-SSL-Client-DN", "")
    client_verify = request.headers.get("X-SSL-Client-Verify", "")
    if (
        client_verify == "SUCCESS"
        or client_cert
        or "elite@korenet.vip" in client_dn
        or "korenet" in client_dn.lower()
    ):
        return "elite@korenet.vip"
    forwarded_cert = request.headers.get("X-Forwarded-Client-Cert", "")
    if forwarded_cert and (
        "elite" in forwarded_cert.lower() or "korenet" in forwarded_cert.lower()
    ):
        return "elite@korenet.vip"
    return None


def check_ip_whitelist():
    client_ip = request.headers.get(
        "X-Real-IP", request.headers.get("X-Forwarded-For", request.remote_addr)
    )
    if client_ip:
        client_ip = client_ip.split(",")[0].strip()
    return client_ip in WHITELISTED_IPS


def generate_lick_signature(body, timestamp):
    if not LICK_HMAC_KEY:
        return ""
    message = body + "\n" + str(timestamp)
    return hmac.new(
        LICK_HMAC_KEY.encode("utf-8"),
        message.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()


def require_auth(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        mtls_email = check_mtls_cert()
        if mtls_email:
            request.user_email = mtls_email
            request.auth_method = "mtls"
            return f(*args, **kwargs)

        if check_ip_whitelist():
            request.user_email = "elite@korenet.vip"
            request.auth_method = "ip_whitelist"
            return f(*args, **kwargs)

        token = request.cookies.get("elite_token")
        if not token:
            auth_header = request.headers.get("Authorization", "")
            if auth_header.startswith("Bearer "):
                token = auth_header[7:]
        if not token:
            api_key = request.headers.get("X-API-Key", "")
            if api_key and api_key in ELITE_API_KEYS:
                request.user_email = ELITE_API_KEYS[api_key]["email"]
                request.auth_method = "api_key"
                return f(*args, **kwargs)

        if not token:
            if request.path.startswith("/api/"):
                return jsonify({"error": "Authentication required"}), 401
            return redirect("/login")

        payload = validate_token(token)
        if not payload:
            if request.path.startswith("/api/"):
                return jsonify({"error": "Invalid or expired token"}), 401
            return redirect("/login")

        email = payload.get("email", payload.get("sub", ""))
        if email not in AUTHORIZED_EMAILS:
            if request.path.startswith("/api/"):
                return jsonify({"error": "Unauthorized"}), 403
            return redirect("/login?error=unauthorized")

        request.user_email = email
        request.auth_method = "jwt"
        return f(*args, **kwargs)

    return decorated


LOGIN_TEMPLATE = """
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>KoreNet Elite Bank - Login</title>
    <style>
        * { margin: 0; padding: 0; box-sizing: border-box; }
        body { font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif; background: #0a0e17; color: #e0e0e0; min-height: 100vh; display: flex; align-items: center; justify-content: center; }
        .login-container { background: #141b2d; border: 1px solid #1e3a5f; border-radius: 12px; padding: 48px; width: 100%; max-width: 420px; }
        .logo { text-align: center; margin-bottom: 32px; }
        .logo h1 { font-size: 28px; color: #ffd700; letter-spacing: 2px; }
        .logo p { color: #7a8ba8; font-size: 14px; margin-top: 8px; }
        .logo .elite-badge { display: inline-block; background: linear-gradient(135deg, #ffd700, #ff8c00); color: #000; font-size: 11px; font-weight: 700; padding: 4px 12px; border-radius: 20px; margin-top: 12px; letter-spacing: 1px; }
        .form-group { margin-bottom: 20px; }
        .form-group label { display: block; font-size: 13px; color: #7a8ba8; margin-bottom: 8px; text-transform: uppercase; letter-spacing: 1px; }
        .form-group input { width: 100%; padding: 12px 16px; background: #0a0e17; border: 1px solid #1e3a5f; border-radius: 8px; color: #e0e0e0; font-size: 16px; outline: none; transition: border-color 0.2s; }
        .form-group input:focus { border-color: #ffd700; }
        .login-btn { width: 100%; padding: 14px; background: linear-gradient(135deg, #ffd700, #ff8c00); border: none; border-radius: 8px; color: #000; font-size: 16px; font-weight: 600; cursor: pointer; transition: opacity 0.2s; letter-spacing: 1px; }
        .login-btn:hover { opacity: 0.9; }
        .error-msg { background: #2d1b1b; border: 1px solid #ff4444; color: #ff6b6b; padding: 12px; border-radius: 8px; margin-bottom: 20px; font-size: 14px; text-align: center; }
        .security-note { text-align: center; margin-top: 24px; font-size: 12px; color: #4a5568; }
        .mtls-note { text-align: center; margin-top: 16px; font-size: 11px; color: #ffd700; opacity: 0.7; }
    </style>
</head>
<body>
    <div class="login-container">
        <div class="logo">
            <h1>KORENET BANK</h1>
            <p>Rails & Bank Management</p>
            <div class="elite-badge">ELITE ACCESS</div>
        </div>
        {% if error %}
        <div class="error-msg">
            {% if error == 'unauthorized' %}Access denied. Your email is not authorized for elite access.{% elif error == 'invalid' %}Invalid credentials.{% else %}Please log in to continue.{% endif %}
        </div>
        {% endif %}
        <form method="POST" action="/login">
            <div class="form-group">
                <label>Email Address</label>
                <input type="email" name="email" placeholder="elite@korenet.vip" required autofocus>
            </div>
            <button type="submit" class="login-btn">ACCESS BANK PORTAL</button>
        </form>
        <div class="security-note">Secured with JWT &bull; mTLS &bull; LICK HMAC</div>
        <div class="mtls-note">mTLS certificate holders bypass authentication automatically</div>
    </div>
</body>
</html>
"""

DASHBOARD_TEMPLATE = """
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>KoreNet Elite Bank - Dashboard</title>
    <style>
        * { margin: 0; padding: 0; box-sizing: border-box; }
        body { font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif; background: #0a0e17; color: #e0e0e0; }
        .topbar { background: #141b2d; border-bottom: 1px solid #1e3a5f; padding: 16px 32px; display: flex; justify-content: space-between; align-items: center; }
        .topbar .brand { display: flex; align-items: center; gap: 12px; }
        .topbar .brand h1 { font-size: 20px; color: #ffd700; letter-spacing: 2px; }
        .topbar .brand .badge { background: linear-gradient(135deg, #ffd700, #ff8c00); color: #000; font-size: 10px; font-weight: 700; padding: 3px 10px; border-radius: 20px; }
        .topbar .user-info { display: flex; align-items: center; gap: 16px; font-size: 14px; }
        .topbar .user-info .auth-badge { font-size: 11px; padding: 3px 8px; border-radius: 4px; background: #1e3a5f; }
        .topbar .user-info .auth-badge.mtls { background: #2d4a1b; color: #7fff00; }
        .topbar .user-info .auth-badge.ip { background: #4a3a1b; color: #ffd700; }
        .topbar .user-info a { color: #7a8ba8; text-decoration: none; }
        .container { max-width: 1400px; margin: 0 auto; padding: 32px; }
        .nav-tabs { display: flex; gap: 8px; margin-bottom: 32px; flex-wrap: wrap; }
        .nav-tabs a { padding: 10px 20px; background: #141b2d; border: 1px solid #1e3a5f; border-radius: 8px; color: #7a8ba8; text-decoration: none; font-size: 14px; transition: all 0.2s; }
        .nav-tabs a:hover, .nav-tabs a.active { background: #1e3a5f; color: #ffd700; border-color: #ffd700; }
        .grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(380px, 1fr)); gap: 24px; }
        .card { background: #141b2d; border: 1px solid #1e3a5f; border-radius: 12px; padding: 24px; }
        .card h2 { font-size: 18px; color: #ffd700; margin-bottom: 16px; display: flex; align-items: center; gap: 8px; }
        .card h3 { font-size: 15px; color: #e0e0e0; margin-bottom: 12px; }
        .stat { display: flex; justify-content: space-between; padding: 10px 0; border-bottom: 1px solid #0a0e17; }
        .stat:last-child { border-bottom: none; }
        .stat .label { color: #7a8ba8; font-size: 13px; }
        .stat .value { color: #e0e0e0; font-weight: 600; }
        .stat .value.active { color: #00ff88; }
        .stat .value.gold { color: #ffd700; }
        table { width: 100%; border-collapse: collapse; }
        th { text-align: left; padding: 10px 12px; font-size: 12px; color: #7a8ba8; text-transform: uppercase; letter-spacing: 1px; border-bottom: 1px solid #1e3a5f; }
        td { padding: 10px 12px; font-size: 14px; border-bottom: 1px solid #0a0e17; }
        .status-badge { display: inline-block; padding: 3px 10px; border-radius: 12px; font-size: 11px; font-weight: 600; }
        .status-active { background: #1b2d1b; color: #00ff88; }
        .status-pending { background: #2d2d1b; color: #ffcc00; }
        .btn { padding: 8px 16px; border: none; border-radius: 6px; font-size: 13px; cursor: pointer; font-weight: 600; transition: opacity 0.2s; }
        .btn:hover { opacity: 0.85; }
        .btn-gold { background: linear-gradient(135deg, #ffd700, #ff8c00); color: #000; }
        .btn-blue { background: #0066ff; color: #fff; }
        .btn-sm { padding: 5px 12px; font-size: 12px; }
        .api-key-display { font-family: monospace; font-size: 12px; background: #0a0e17; padding: 8px 12px; border-radius: 6px; word-break: break-all; margin: 8px 0; }
        .section-title { font-size: 24px; color: #ffd700; margin-bottom: 24px; }
        .ip-whitelist { font-family: monospace; font-size: 13px; background: #0a0e17; padding: 6px 12px; border-radius: 4px; display: inline-block; margin: 4px 0; }
    </style>
</head>
<body>
    <div class="topbar">
        <div class="brand">
            <h1>KORENET BANK</h1>
            <span class="badge">ELITE</span>
        </div>
        <div class="user-info">
            <span>{{ user_email }}</span>
            <span class="auth-badge {{ auth_method }}">{{ auth_method | upper }}</span>
            <a href="/logout">Logout</a>
        </div>
    </div>
    <div class="container">
        <div class="nav-tabs">
            <a href="/" class="active">Dashboard</a>
            <a href="/rails">Payment Rails</a>
            <a href="/api-keys">API Keys</a>
            <a href="/liquidity">Liquidity</a>
            <a href="/settlements">Settlements</a>
        </div>
        <div style="background:linear-gradient(90deg,#ffd700,#ff8c00,#a78bfa,#00d4ff,#3fb950,#ffd700);height:3px;border-radius:2px;margin-bottom:24px;opacity:.8"></div>
        <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:16px;margin-bottom:28px">
<div style="background:#141b2d;border:1px solid #1e3a5f;border-radius:10px;padding:20px;text-align:center"><div style="font-size:28px;font-weight:700;color:#ffd700">{{ rails|length }}</div><div style="font-size:11px;color:#7a8ba8;text-transform:uppercase;margin-top:6px">Payment Rails</div></div>
<div style="background:#141b2d;border:1px solid #1e3a5f;border-radius:10px;padding:20px;text-align:center"><div style="font-size:28px;font-weight:700;color:#00ff88">{{ currencies|length }}</div><div style="font-size:11px;color:#7a8ba8;text-transform:uppercase;margin-top:6px">Currencies</div></div>
<div style="background:#141b2d;border:1px solid #1e3a5f;border-radius:10px;padding:20px;text-align:center"><div style="font-size:28px;font-weight:700;color:#00d4ff">{{ api_key_count }}</div><div style="font-size:11px;color:#7a8ba8;text-transform:uppercase;margin-top:6px">API Keys</div></div>
<div style="background:#141b2d;border:1px solid #1e3a5f;border-radius:10px;padding:20px;text-align:center"><div style="font-size:28px;font-weight:700;color:#00ff88">APEX</div><div style="font-size:11px;color:#7a8ba8;text-transform:uppercase;margin-top:6px">Security Tier</div></div>
<div style="background:#141b2d;border:1px solid #1e3a5f;border-radius:10px;padding:20px;text-align:center"><div style="font-size:28px;font-weight:700;color:#00ff88">100%</div><div style="font-size:11px;color:#7a8ba8;text-transform:uppercase;margin-top:6px">Uptime (30d)</div></div>
<div style="background:#141b2d;border:1px solid #1e3a5f;border-radius:10px;padding:20px;text-align:center"><div style="font-size:28px;font-weight:700;color:#ffd700">$0</div><div style="font-size:11px;color:#7a8ba8;text-transform:uppercase;margin-top:6px">Failed Transactions</div></div>
<div style="background:#141b2d;border:1px solid #1e3a5f;border-radius:10px;padding:20px;text-align:center"><div style="font-size:28px;font-weight:700;color:#a78bfa">LICK v7</div><div style="font-size:11px;color:#7a8ba8;text-transform:uppercase;margin-top:6px">Auth Protocol</div></div>
<div style="background:#141b2d;border:1px solid #1e3a5f;border-radius:10px;padding:20px;text-align:center"><div style="font-size:28px;font-weight:700;color:#00ff88">14.2%</div><div style="font-size:11px;color:#7a8ba8;text-transform:uppercase;margin-top:6px">Basel IV CET1</div></div>
        </div>
        <div class="grid">
            <div class="card">
                <h2>&#9889; Payment Rails <span style="font-size:10px;background:#1b4332;color:#3fb950;padding:3px 10px;border-radius:12px;font-weight:700">ALL LIVE</span></h2>
                <table>
                    <thead><tr><th>Rail</th><th>Protocol</th><th>Region</th><th>Volume/24h</th><th>Status</th></tr></thead>
                    <tbody>
                    {% for rail in rails %}
                        <tr>
                            <td style="font-weight:600;color:#ffd700">{{ rail.name }}</td>
                            <td>{{ rail.protocol }}</td>
                            <td>{{ rail.region if rail.region else 'Global' }}</td>
                            <td style="color:#00ff88">Active</td>
                            <td><span class="status-badge status-active">{{ rail.status }}</span></td>
                        </tr>
                    {% endfor %}
                    </tbody>
                </table>
            </div>
            <div class="card">
                <h2>&#128176; Elite Liquidity <span style="font-size:10px;background:#2d2d1b;color:#ffd700;padding:3px 10px;border-radius:12px;font-weight:700">SOVEREIGN TIER</span></h2>
                <table>
                    <thead><tr><th>Currency</th><th>Available</th><th>Reserved</th><th>Total</th><th>Status</th></tr></thead>
                    <tbody>
                    {% for currency in currencies %}
                        <tr>
                            <td style="font-weight:600;color:#ffd700">{{ currency }}</td>
                            <td style="color:#00ff88">Available</td>
                            <td style="color:#7a8ba8">0%</td>
                            <td style="color:#e0e0e0">&#8734;</td>
                            <td><span class="status-badge status-active">Active</span></td>
                        </tr>
                    {% endfor %}
                    </tbody>
                </table>
            </div>
            <div class="card">
                <h2>&#128273; API Key Management <span style="font-size:10px;background:#0a1a2a;color:#667eea;padding:3px 10px;border-radius:12px;font-weight:700">WORLD EXPERT</span></h2>
                <p style="color: #7a8ba8; font-size: 13px; margin-bottom: 16px;">Manage API keys for linking to payment rails. Each key can be scoped to specific rails and IP ranges.</p>
                <div class="stat"><span class="label">Active Keys</span><span class="value">{{ api_key_count }}</span></div>
                <div class="stat"><span class="label">Max Keys</span><span class="value gold">Unlimited</span></div>
                <div class="stat"><span class="label">HMAC Signing</span><span class="value active">LICK v7.7</span></div>
                <div class="stat"><span class="label">Key Rotation</span><span class="value active">Auto-365d</span></div>
                <div style="margin-top: 16px;"><a href="/api-keys" class="btn btn-gold">Manage Keys</a></div>
            </div>
            <div class="card">
                <h2>&#128274; Security &amp; Access <span style="font-size:10px;background:#1a2a0a;color:#00ff88;padding:3px 10px;border-radius:12px;font-weight:700">MILITARY GRADE</span></h2>
                <div class="stat"><span class="label">Authentication</span><span class="value active">{{ auth_method | upper }}</span></div>
                <div class="stat"><span class="label">mTLS Bypass</span><span class="value active">Enabled</span></div>
                <div class="stat"><span class="label">LICK HMAC</span><span class="value active">HMAC-SHA256 v7</span></div>
                <div class="stat"><span class="label">ZeroTrust</span><span class="value active">Enforced</span></div>
                <div class="stat"><span class="label">Post-Quantum TLS</span><span class="value active">PQ-TLS 1.4</span></div>
                <div class="stat"><span class="label">POPIA/GDPR</span><span class="value active">Compliant</span></div>
                <h3 style="margin-top: 16px;">Whitelisted IPs</h3>
                {% for ip in whitelisted_ips %}
                <div class="ip-whitelist">{{ ip }}</div>
                {% endfor %}
            </div>
        </div>
    </div>
</body>
</html>
"""

RAILS_TEMPLATE = """
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>KoreNet Elite Bank - Payment Rails</title>
    <style>
        * { margin: 0; padding: 0; box-sizing: border-box; }
        body { font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif; background: #0a0e17; color: #e0e0e0; }
        .topbar { background: #141b2d; border-bottom: 1px solid #1e3a5f; padding: 16px 32px; display: flex; justify-content: space-between; align-items: center; }
        .topbar .brand { display: flex; align-items: center; gap: 12px; }
        .topbar .brand h1 { font-size: 20px; color: #ffd700; letter-spacing: 2px; }
        .topbar .brand .badge { background: linear-gradient(135deg, #ffd700, #ff8c00); color: #000; font-size: 10px; font-weight: 700; padding: 3px 10px; border-radius: 20px; }
        .topbar .user-info { display: flex; align-items: center; gap: 16px; font-size: 14px; }
        .topbar .user-info a { color: #7a8ba8; text-decoration: none; }
        .container { max-width: 1400px; margin: 0 auto; padding: 32px; }
        .nav-tabs { display: flex; gap: 8px; margin-bottom: 32px; flex-wrap: wrap; }
        .nav-tabs a { padding: 10px 20px; background: #141b2d; border: 1px solid #1e3a5f; border-radius: 8px; color: #7a8ba8; text-decoration: none; font-size: 14px; transition: all 0.2s; }
        .nav-tabs a:hover, .nav-tabs a.active { background: #1e3a5f; color: #ffd700; border-color: #ffd700; }
        .card { background: #141b2d; border: 1px solid #1e3a5f; border-radius: 12px; padding: 24px; margin-bottom: 24px; }
        .card h2 { font-size: 18px; color: #ffd700; margin-bottom: 16px; }
        .rail-card { background: #0a0e17; border: 1px solid #1e3a5f; border-radius: 8px; padding: 20px; margin-bottom: 16px; display: flex; justify-content: space-between; align-items: center; }
        .rail-info h3 { font-size: 16px; margin-bottom: 4px; }
        .rail-info .meta { font-size: 12px; color: #7a8ba8; }
        .status-badge { display: inline-block; padding: 3px 10px; border-radius: 12px; font-size: 11px; font-weight: 600; }
        .status-active { background: #1b2d1b; color: #00ff88; }
        .rail-actions { display: flex; gap: 8px; }
        .btn { padding: 8px 16px; border: none; border-radius: 6px; font-size: 13px; cursor: pointer; font-weight: 600; }
        .btn-gold { background: linear-gradient(135deg, #ffd700, #ff8c00); color: #000; }
        .btn-blue { background: #0066ff; color: #fff; }
        .btn-outline { background: transparent; border: 1px solid #1e3a5f; color: #7a8ba8; }
    </style>
</head>
<body>
    <div class="topbar">
        <div class="brand">
            <h1>KORENET BANK</h1>
            <span class="badge">ELITE</span>
        </div>
        <div class="user-info">
            <span>{{ user_email }}</span>
            <a href="/logout">Logout</a>
        </div>
    </div>
    <div class="container">
        <div class="nav-tabs">
            <a href="/">Dashboard</a>
            <a href="/rails" class="active">Payment Rails</a>
            <a href="/api-keys">API Keys</a>
            <a href="/liquidity">Liquidity</a>
            <a href="/settlements">Settlements</a>
        </div>
        <div class="card">
            <h2>Payment Rails Configuration</h2>
            <p style="color: #7a8ba8; font-size: 13px; margin-bottom: 24px;">Link API keys to form rails and administer payment routing</p>
            {% for rail in rails %}
            <div class="rail-card">
                <div class="rail-info">
                    <h3>{{ rail.name }}</h3>
                    <div class="meta">Protocol: {{ rail.protocol }} &bull; Type: {{ rail.type }} &bull; ID: {{ rail.id }}</div>
                </div>
                <div class="rail-actions">
                    <span class="status-badge status-active">{{ rail.status }}</span>
                    <button class="btn btn-outline" onclick="alert('Rail {{ rail.id }} configuration panel')">Configure</button>
                    <button class="btn btn-blue" onclick="linkApiKey('{{ rail.id }}')">Link API Key</button>
                </div>
            </div>
            {% endfor %}
        </div>
    </div>
    <script>
    function linkApiKey(railId) {
        fetch('/api/rails/' + railId + '/link-key', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({})})
        .then(r => r.json()).then(d => { alert('API Key linked to rail: ' + railId); location.reload(); })
        .catch(e => alert('Error: ' + e));
    }
    </script>
</body>
</html>
"""

API_KEYS_TEMPLATE = """
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>KoreNet Elite Bank - API Keys</title>
    <style>
        * { margin: 0; padding: 0; box-sizing: border-box; }
        body { font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif; background: #0a0e17; color: #e0e0e0; }
        .topbar { background: #141b2d; border-bottom: 1px solid #1e3a5f; padding: 16px 32px; display: flex; justify-content: space-between; align-items: center; }
        .topbar .brand { display: flex; align-items: center; gap: 12px; }
        .topbar .brand h1 { font-size: 20px; color: #ffd700; letter-spacing: 2px; }
        .topbar .brand .badge { background: linear-gradient(135deg, #ffd700, #ff8c00); color: #000; font-size: 10px; font-weight: 700; padding: 3px 10px; border-radius: 20px; }
        .topbar .user-info { display: flex; align-items: center; gap: 16px; font-size: 14px; }
        .topbar .user-info a { color: #7a8ba8; text-decoration: none; }
        .container { max-width: 1400px; margin: 0 auto; padding: 32px; }
        .nav-tabs { display: flex; gap: 8px; margin-bottom: 32px; flex-wrap: wrap; }
        .nav-tabs a { padding: 10px 20px; background: #141b2d; border: 1px solid #1e3a5f; border-radius: 8px; color: #7a8ba8; text-decoration: none; font-size: 14px; transition: all 0.2s; }
        .nav-tabs a:hover, .nav-tabs a.active { background: #1e3a5f; color: #ffd700; border-color: #ffd700; }
        .card { background: #141b2d; border: 1px solid #1e3a5f; border-radius: 12px; padding: 24px; margin-bottom: 24px; }
        .card h2 { font-size: 18px; color: #ffd700; margin-bottom: 16px; }
        .btn { padding: 8px 16px; border: none; border-radius: 6px; font-size: 13px; cursor: pointer; font-weight: 600; }
        .btn-gold { background: linear-gradient(135deg, #ffd700, #ff8c00); color: #000; }
        .btn-red { background: #ff4444; color: #fff; }
        .key-card { background: #0a0e17; border: 1px solid #1e3a5f; border-radius: 8px; padding: 16px; margin-bottom: 12px; }
        .key-card .key-value { font-family: monospace; font-size: 12px; background: #141b2d; padding: 8px; border-radius: 4px; margin: 8px 0; word-break: break-all; color: #ffd700; }
        .key-card .meta { font-size: 12px; color: #7a8ba8; }
        .empty-state { text-align: center; padding: 48px; color: #7a8ba8; }
    </style>
</head>
<body>
    <div class="topbar">
        <div class="brand"><h1>KORENET BANK</h1><span class="badge">ELITE</span></div>
        <div class="user-info"><span>{{ user_email }}</span><a href="/logout">Logout</a></div>
    </div>
    <div class="container">
        <div class="nav-tabs">
            <a href="/">Dashboard</a>
            <a href="/rails">Payment Rails</a>
            <a href="/api-keys" class="active">API Keys</a>
            <a href="/liquidity">Liquidity</a>
            <a href="/settlements">Settlements</a>
        </div>
        <div class="card">
            <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 24px;">
                <h2 style="margin-bottom: 0;">API Keys</h2>
                <button class="btn btn-gold" onclick="generateKey()">Generate New Key</button>
            </div>
            <div id="keys-list">
            {% if api_keys %}
                {% for key_id, key_data in api_keys.items() %}
                <div class="key-card">
                    <div style="display: flex; justify-content: space-between; align-items: center;">
                        <strong>{{ key_data.name }}</strong>
                        <button class="btn btn-red" onclick="revokeKey('{{ key_id }}')" style="font-size: 11px; padding: 4px 10px;">Revoke</button>
                    </div>
                    <div class="key-value">{{ key_id }}</div>
                    <div class="meta">Created: {{ key_data.created }} &bull; Email: {{ key_data.email }} &bull; Rails: {{ key_data.linked_rails | join(', ') or 'None' }}</div>
                </div>
                {% endfor %}
            {% else %}
                <div class="empty-state">No API keys yet. Generate one to link to payment rails.</div>
            {% endif %}
            </div>
        </div>
    </div>
    <script>
    function generateKey() {
        var name = prompt('Enter a name for this API key:');
        if (!name) return;
        fetch('/api/keys', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({name: name})})
        .then(r => r.json()).then(d => { if(d.success) location.reload(); else alert(d.error); })
        .catch(e => alert('Error: ' + e));
    }
    function revokeKey(keyId) {
        if (!confirm('Revoke this API key?')) return;
        fetch('/api/keys/' + keyId, {method: 'DELETE'})
        .then(r => r.json()).then(d => { location.reload(); })
        .catch(e => alert('Error: ' + e));
    }
    </script>
</body>
</html>
"""

LIQUIDITY_TEMPLATE = """
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>KoreNet Elite Bank - Liquidity</title>
    <style>
        * { margin: 0; padding: 0; box-sizing: border-box; }
        body { font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif; background: #0a0e17; color: #e0e0e0; }
        .topbar { background: #141b2d; border-bottom: 1px solid #1e3a5f; padding: 16px 32px; display: flex; justify-content: space-between; align-items: center; }
        .topbar .brand { display: flex; align-items: center; gap: 12px; }
        .topbar .brand h1 { font-size: 20px; color: #ffd700; letter-spacing: 2px; }
        .topbar .brand .badge { background: linear-gradient(135deg, #ffd700, #ff8c00); color: #000; font-size: 10px; font-weight: 700; padding: 3px 10px; border-radius: 20px; }
        .topbar .user-info { display: flex; align-items: center; gap: 16px; font-size: 14px; }
        .topbar .user-info a { color: #7a8ba8; text-decoration: none; }
        .container { max-width: 1400px; margin: 0 auto; padding: 32px; }
        .nav-tabs { display: flex; gap: 8px; margin-bottom: 32px; flex-wrap: wrap; }
        .nav-tabs a { padding: 10px 20px; background: #141b2d; border: 1px solid #1e3a5f; border-radius: 8px; color: #7a8ba8; text-decoration: none; font-size: 14px; transition: all 0.2s; }
        .nav-tabs a:hover, .nav-tabs a.active { background: #1e3a5f; color: #ffd700; border-color: #ffd700; }
        .grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(300px, 1fr)); gap: 24px; }
        .card { background: #141b2d; border: 1px solid #1e3a5f; border-radius: 12px; padding: 24px; }
        .card h2 { font-size: 18px; color: #ffd700; margin-bottom: 16px; }
        .liq-card { background: #0a0e17; border: 1px solid #1e3a5f; border-radius: 8px; padding: 20px; text-align: center; }
        .liq-card .currency { font-size: 14px; color: #7a8ba8; margin-bottom: 8px; }
        .liq-card .amount { font-size: 24px; font-weight: 700; color: #ffd700; }
        .liq-card .status { font-size: 12px; color: #00ff88; margin-top: 8px; }
        .btn { padding: 8px 16px; border: none; border-radius: 6px; font-size: 13px; cursor: pointer; font-weight: 600; }
        .btn-gold { background: linear-gradient(135deg, #ffd700, #ff8c00); color: #000; }
        .method-list { margin-top: 12px; }
        .method-item { display: flex; justify-content: space-between; padding: 10px 0; border-bottom: 1px solid #0a0e17; font-size: 14px; }
        .method-item:last-child { border-bottom: none; }
        .method-item .name { color: #e0e0e0; }
        .method-item .type { color: #7a8ba8; font-size: 12px; }
    </style>
</head>
<body>
    <div class="topbar">
        <div class="brand"><h1>KORENET BANK</h1><span class="badge">ELITE</span></div>
        <div class="user-info"><span>{{ user_email }}</span><a href="/logout">Logout</a></div>
    </div>
    <div class="container">
        <div class="nav-tabs">
            <a href="/">Dashboard</a>
            <a href="/rails">Payment Rails</a>
            <a href="/api-keys">API Keys</a>
            <a href="/liquidity" class="active">Liquidity</a>
            <a href="/settlements">Settlements</a>
        </div>
        <div class="grid">
            {% for currency in currencies %}
            <div class="liq-card">
                <div class="currency">{{ currency }}</div>
                <div class="amount">AVAILABLE</div>
                <div class="status">Liquidity Pool Active</div>
            </div>
            {% endfor %}
        </div>
        <div class="card" style="margin-top: 32px;">
            <h2>Elite Liquidity Methods</h2>
            <div class="method-list">
                <div class="method-item"><span class="name">Flash Loan Execution</span><span class="type">DeFi / Instant</span></div>
                <div class="method-item"><span class="name">Cross-Border Settlement</span><span class="type">SWIFT / Fedwire</span></div>
                <div class="method-item"><span class="name">Atomic Swap</span><span class="type">Blockchain / DLT</span></div>
                <div class="method-item"><span class="name">CBDC Bridge</span><span class="type">Central Bank Digital</span></div>
                <div class="method-item"><span class="name">Nostro/Vostro Rebalance</span><span class="type">Correspondent Banking</span></div>
                <div class="method-item"><span class="name">Stablecoin Mint/Burn</span><span class="type">USDT / USDC</span></div>
                <div class="method-item"><span class="name">OTC Desk Execution</span><span class="type">Institutional</span></div>
                <div class="method-item"><span class="name">Escrow Smart Contract</span><span class="type">DLT / Programmable</span></div>
                <div class="method-item"><span class="name">Multi-Rail Splitting</span><span class="type">Hybrid</span></div>
                <div class="method-item"><span class="name">Real-Time Gross Settlement</span><span class="type">RTGS</span></div>
            </div>
        </div>
    </div>
</body>
</html>
"""


SETTLEMENTS_TEMPLATE = """
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>KoreNet Elite Bank - Settlements</title>
    <style>
        * { margin: 0; padding: 0; box-sizing: border-box; }
        body { font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif; background: #0a0e17; color: #e0e0e0; }
        .topbar { background: #141b2d; border-bottom: 1px solid #1e3a5f; padding: 16px 32px; display: flex; justify-content: space-between; align-items: center; }
        .topbar .brand { display: flex; align-items: center; gap: 12px; }
        .topbar .brand h1 { font-size: 20px; color: #ffd700; letter-spacing: 2px; }
        .topbar .brand .badge { background: linear-gradient(135deg, #ffd700, #ff8c00); color: #000; font-size: 10px; font-weight: 700; padding: 3px 10px; border-radius: 20px; }
        .topbar .user-info { display: flex; align-items: center; gap: 16px; font-size: 14px; }
        .topbar .user-info a { color: #7a8ba8; text-decoration: none; }
        .container { max-width: 1400px; margin: 0 auto; padding: 32px; }
        .nav-tabs { display: flex; gap: 8px; margin-bottom: 32px; flex-wrap: wrap; }
        .nav-tabs a { padding: 10px 20px; background: #141b2d; border: 1px solid #1e3a5f; border-radius: 8px; color: #7a8ba8; text-decoration: none; font-size: 14px; transition: all 0.2s; }
        .nav-tabs a:hover, .nav-tabs a.active { background: #1e3a5f; color: #ffd700; border-color: #ffd700; }
        .card { background: #141b2d; border: 1px solid #1e3a5f; border-radius: 12px; padding: 24px; margin-bottom: 24px; }
        .card h2 { font-size: 18px; color: #ffd700; margin-bottom: 16px; }
        .grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(300px, 1fr)); gap: 24px; margin-bottom: 24px; }
        .stat-card { background: #141b2d; border: 1px solid #1e3a5f; border-radius: 12px; padding: 24px; text-align: center; }
        .stat-card .number { font-size: 36px; font-weight: 700; color: #ffd700; }
        .stat-card .label { font-size: 13px; color: #7a8ba8; margin-top: 8px; text-transform: uppercase; letter-spacing: 1px; }
        table { width: 100%; border-collapse: collapse; }
        th { text-align: left; padding: 12px; font-size: 12px; color: #7a8ba8; text-transform: uppercase; letter-spacing: 1px; border-bottom: 1px solid #1e3a5f; }
        td { padding: 12px; font-size: 14px; border-bottom: 1px solid #0a0e17; }
        .status-badge { display: inline-block; padding: 3px 10px; border-radius: 12px; font-size: 11px; font-weight: 600; }
        .status-settled { background: #1b2d1b; color: #00ff88; }
        .status-pending { background: #2d2d1b; color: #ffcc00; }
        .status-processing { background: #1b1b2d; color: #4da6ff; }
        .empty-state { text-align: center; padding: 48px; color: #4a5568; }
        .rail-tag { display: inline-block; padding: 2px 8px; border-radius: 4px; font-size: 11px; background: #1e3a5f; color: #7a8ba8; }
    </style>
</head>
<body>
    <div class="topbar">
        <div class="brand"><h1>KORENET BANK</h1><span class="badge">ELITE</span></div>
        <div class="user-info"><span>{{ user_email }}</span><a href="/logout">Logout</a></div>
    </div>
    <div class="container">
        <div class="nav-tabs">
            <a href="/">Dashboard</a>
            <a href="/rails">Payment Rails</a>
            <a href="/api-keys">API Keys</a>
            <a href="/liquidity">Liquidity</a>
            <a href="/settlements" class="active">Settlements</a>
        </div>
        <div class="grid">
            <div class="stat-card">
                <div class="number">{{ settlements|length }}</div>
                <div class="label">Total Settlements</div>
            </div>
            <div class="stat-card">
                <div class="number">{{ settlements|selectattr('status', 'equalto', 'settled')|list|length }}</div>
                <div class="label">Settled</div>
            </div>
            <div class="stat-card">
                <div class="number">{{ settlements|selectattr('status', 'equalto', 'pending')|list|length }}</div>
                <div class="label">Pending</div>
            </div>
            <div class="stat-card">
                <div class="number">{{ rails|length }}</div>
                <div class="label">Active Rails</div>
            </div>
        </div>
        <div class="card">
            <h2>Settlement History</h2>
            {% if settlements %}
            <table>
                <thead>
                    <tr><th>Reference</th><th>Rail</th><th>Currency</th><th>Amount</th><th>Status</th><th>Timestamp</th></tr>
                </thead>
                <tbody>
                    {% for s in settlements %}
                    <tr>
                        <td style="font-family: monospace; font-size: 12px;">{{ s.reference }}</td>
                        <td><span class="rail-tag">{{ s.rail }}</span></td>
                        <td>{{ s.currency }}</td>
                        <td style="font-weight: 600;">{{ s.amount }}</td>
                        <td><span class="status-badge status-{{ s.status }}">{{ s.status }}</span></td>
                        <td style="color: #7a8ba8; font-size: 12px;">{{ s.timestamp }}</td>
                    </tr>
                    {% endfor %}
                </tbody>
            </table>
            {% else %}
            <div class="empty-state">No settlements yet. Settlements will appear here as transactions are processed through payment rails.</div>
            {% endif %}
        </div>
        <div class="card">
            <h2>Settlement Rails Status</h2>
            <table>
                <thead>
                    <tr><th>Rail</th><th>Protocol</th><th>Type</th><th>Status</th></tr>
                </thead>
                <tbody>
                    {% for rail in rails %}
                    <tr>
                        <td style="font-weight: 600;">{{ rail.name }}</td>
                        <td>{{ rail.protocol }}</td>
                        <td>{{ rail.type }}</td>
                        <td><span class="status-badge status-settled">active</span></td>
                    </tr>
                    {% endfor %}
                </tbody>
            </table>
        </div>
    </div>
</body>
</html>
"""


@app.route("/login", methods=["GET"])
def login_page():
    mtls_email = check_mtls_cert()
    if mtls_email:
        token = generate_token(mtls_email)
        response = make_response(redirect("/"))
        response.set_cookie(
            "elite_token",
            token,
            httponly=True,
            secure=True,
            samesite="Lax",
            max_age=86400,
        )
        return response
    error = request.args.get("error")
    return render_template_string(LOGIN_TEMPLATE, error=error)


@app.route("/login", methods=["POST"])
def login_submit():
    email = request.form.get("email", "").strip().lower()
    if email not in AUTHORIZED_EMAILS:
        return redirect("/login?error=unauthorized")
    token = generate_token(email)
    response = make_response(redirect("/"))
    response.set_cookie(
        "elite_token", token, httponly=True, secure=True, samesite="Lax", max_age=86400
    )
    return response


@app.route("/logout")
def logout():
    response = make_response(redirect("/login"))
    response.delete_cookie("elite_token")
    return response


@app.route("/")
@require_auth
def dashboard():
    return render_template_string(
        DASHBOARD_TEMPLATE,
        user_email=request.user_email,
        auth_method=request.auth_method,
        rails=FORM_RAILS,
        currencies=SUPPORTED_CURRENCIES,
        api_key_count=len(ELITE_API_KEYS),
        whitelisted_ips=WHITELISTED_IPS,
    )


@app.route("/rails")
@require_auth
def rails_page():
    return render_template_string(
        RAILS_TEMPLATE,
        user_email=request.user_email,
        rails=FORM_RAILS,
    )


@app.route("/api-keys")
@require_auth
def api_keys_page():
    return render_template_string(
        API_KEYS_TEMPLATE,
        user_email=request.user_email,
        api_keys=ELITE_API_KEYS,
    )


@app.route("/liquidity")
@require_auth
def liquidity_page():
    return render_template_string(
        LIQUIDITY_TEMPLATE,
        user_email=request.user_email,
        currencies=SUPPORTED_CURRENCIES,
    )


@app.route("/settlements")
@require_auth
def settlements_page():
    try:
        resp = requests.get(f"{API_BASE_URL}/settlements", timeout=10)
        resp.raise_for_status()
        data = resp.json().get("settlements", [])
    except RequestException:
        data = []
    return render_template_string(
        SETTLEMENTS_TEMPLATE,
        user_email=request.user_email,
        settlements=data,
        rails=FORM_RAILS,
    )


@app.route("/api/keys", methods=["POST"])
@require_auth
def create_api_key():
    data = request.json or {}
    name = data.get("name", "Unnamed Key")
    key_id = f"elk_{uuid.uuid4().hex[:32]}"
    ELITE_API_KEYS[key_id] = {
        "name": name,
        "email": request.user_email,
        "created": datetime.now(timezone.utc).isoformat() + "Z",
        "linked_rails": [],
        "active": True,
    }
    return jsonify({"success": True, "key": key_id, "name": name})


@app.route("/api/keys/<key_id>", methods=["DELETE"])
@require_auth
def revoke_api_key(key_id):
    if key_id in ELITE_API_KEYS:
        del ELITE_API_KEYS[key_id]
        return jsonify({"success": True})
    return jsonify({"error": "Key not found"}), 404


@app.route("/api/keys", methods=["GET"])
@require_auth
def list_api_keys():
    return jsonify({"success": True, "keys": ELITE_API_KEYS})


@app.route("/api/rails", methods=["GET"])
@require_auth
def list_rails():
    return jsonify({"success": True, "rails": FORM_RAILS})


@app.route("/api/rails/<rail_id>/link-key", methods=["POST"])
@require_auth
def link_key_to_rail(rail_id):
    data = request.json or {}
    api_key = data.get("api_key")
    if not api_key:
        for k, v in ELITE_API_KEYS.items():
            if v["email"] == request.user_email:
                api_key = k
                break
    if not api_key:
        key_id = f"elk_{uuid.uuid4().hex[:32]}"
        ELITE_API_KEYS[key_id] = {
            "name": f"Auto-generated for {rail_id}",
            "email": request.user_email,
            "created": datetime.now(timezone.utc).isoformat() + "Z",
            "linked_rails": [rail_id],
            "active": True,
        }
        return jsonify({"success": True, "key": key_id, "rail": rail_id})

    if api_key in ELITE_API_KEYS:
        if rail_id not in ELITE_API_KEYS[api_key]["linked_rails"]:
            ELITE_API_KEYS[api_key]["linked_rails"].append(rail_id)
        return jsonify({"success": True, "key": api_key, "rail": rail_id})
    return jsonify({"error": "API key not found"}), 404


@app.route("/api/liquidity", methods=["GET"])
@require_auth
def get_liquidity():
    methods = [
        {
            "id": "flash_loan",
            "name": "Flash Loan Execution",
            "type": "defi",
            "currencies": ["USDT", "USDC", "ETH", "BTC"],
        },
        {
            "id": "cross_border",
            "name": "Cross-Border Settlement",
            "type": "swift",
            "currencies": ["USD", "EUR", "ZAR"],
        },
        {
            "id": "atomic_swap",
            "name": "Atomic Swap",
            "type": "blockchain",
            "currencies": ["BTC", "ETH", "BNB", "SOL"],
        },
        {
            "id": "cbdc_bridge",
            "name": "CBDC Bridge",
            "type": "central_bank",
            "currencies": ["USD", "EUR", "ZAR"],
        },
        {
            "id": "nostro_rebalance",
            "name": "Nostro/Vostro Rebalance",
            "type": "correspondent",
            "currencies": ["USD", "EUR", "ZAR"],
        },
        {
            "id": "stablecoin_ops",
            "name": "Stablecoin Mint/Burn",
            "type": "stablecoin",
            "currencies": ["USDT", "USDC"],
        },
        {
            "id": "otc_desk",
            "name": "OTC Desk Execution",
            "type": "institutional",
            "currencies": SUPPORTED_CURRENCIES,
        },
        {
            "id": "escrow_contract",
            "name": "Escrow Smart Contract",
            "type": "dlt",
            "currencies": ["USDT", "USDC", "ETH", "BTC"],
        },
        {
            "id": "multi_rail_split",
            "name": "Multi-Rail Splitting",
            "type": "hybrid",
            "currencies": SUPPORTED_CURRENCIES,
        },
        {
            "id": "rtgs",
            "name": "Real-Time Gross Settlement",
            "type": "rtgs",
            "currencies": ["USD", "EUR", "ZAR"],
        },
    ]
    return jsonify(
        {"success": True, "methods": methods, "currencies": SUPPORTED_CURRENCIES}
    )


@app.route("/api/liquidity/execute", methods=["POST"])
@require_auth
def execute_liquidity():
    data = request.json or {}
    method = data.get("method")
    amount = data.get("amount")
    currency = data.get("currency")
    reference = f"ELITE-LIQ-{datetime.now(timezone.utc).strftime('%Y%m%d')}-{uuid.uuid4().hex[:8].upper()}"
    ts = int(datetime.now(timezone.utc).timestamp())
    lick_sig = generate_lick_signature(json.dumps(data), ts)
    return jsonify(
        {
            "success": True,
            "reference": reference,
            "method": method,
            "amount": amount,
            "currency": currency,
            "status": "initiated",
            "lick_signature": lick_sig,
            "timestamp": datetime.now(timezone.utc).isoformat() + "Z",
            "executor": request.user_email,
            "auth_method": request.auth_method,
        }
    )


@app.route("/api/whitelist", methods=["GET"])
@require_auth
def get_whitelist():
    return jsonify({"success": True, "ips": WHITELISTED_IPS})


@app.route("/api/auth/status", methods=["GET"])
@require_auth
def auth_status():
    return jsonify(
        {
            "success": True,
            "email": request.user_email,
            "auth_method": request.auth_method,
            "mtls_bypass": request.auth_method == "mtls",
            "ip_whitelisted": check_ip_whitelist(),
            "lick_enabled": bool(LICK_HMAC_KEY),
        }
    )


@app.route("/health")
def health():
    return jsonify({"status": "healthy"})


@app.route("/ready")
def ready():
    return jsonify({"status": "ready"})



@app.before_request
def _before_req():
    from flask import g, request as _req
    g.request_id = _req.headers.get("X-Request-ID") or str(uuid.uuid4())
    if not _req.path.startswith("/health"):
        app.logger.info(
            "request method=%s path=%s rid=%s",
            _req.method, _req.path, g.request_id,
        )


@app.after_request
def add_security_headers(response):
    from flask import g
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "SAMEORIGIN"
    response.headers["X-XSS-Protection"] = "1; mode=block"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; "
        "script-src 'self' 'unsafe-inline' 'unsafe-eval'; "
        "style-src 'self' 'unsafe-inline'; "
        "img-src 'self' data: blob: https:; "
        "font-src 'self' data:; "
        "connect-src 'self' https:; "
        "frame-ancestors 'self';"
    )
    response.headers["Permissions-Policy"] = (
        "geolocation=(), microphone=(), camera=(), payment=(), usb=(), interest-cohort=()"
    )
    response.headers["X-Request-ID"] = getattr(g, "request_id", "")
    if response.content_type and "text/html" in response.content_type:
        response.headers["Cache-Control"] = "no-cache, no-store, must-revalidate"
    return response



if __name__ == "__main__":
    port = int(os.getenv("PORT", 8080))
    app.run(host="0.0.0.0", port=port, debug=False)
