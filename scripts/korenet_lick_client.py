"""KoreNet LICK HMAC client — matches Common.Fabric.Security.LickHmac + LickSigner."""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import sys
import time
from pathlib import Path
from typing import Any, Dict, Mapping, Optional, Tuple, Union

BodyInput = Union[str, bytes, Mapping[str, Any], None]


def _env_keys() -> tuple[str, ...]:
    return (
        "KORE_LICK_HMAC_KEY",
        "LICK_HMAC_KEY",
        "UNIVERSAL_LICK_HMAC_KEY",
        "KORENET_ONBOARDING_SIGNING_SECRET",
    )


def load_lick_hmac_key() -> bytes:
    for name in _env_keys():
        raw = os.getenv(name)
        if raw and not _is_placeholder_key(raw):
            return _decode_key(raw)
    raise RuntimeError(
        "LICK HMAC key not set; set one of: " + ", ".join(_env_keys())
        + " or run fetch_lick_key_from_azure_kv.py"
    )


def _is_placeholder_key(raw: str) -> bool:
    low = raw.strip().lower()
    return low in (
        "changeme",
        "placeholder",
        "your-key-here",
        "replace-me",
        "test",
    ) or "placeholder" in low or low.startswith("local-")


def try_load_production_lick_key(repo_root: Optional[Path] = None) -> Optional[bytes]:
    """Load key from env; optionally fetch from Azure Key Vault (koreconfigsa)."""
    load_dotenv(repo_root)
    try:
        return load_lick_hmac_key()
    except RuntimeError:
        pass
    root = repo_root or Path(__file__).resolve().parents[1]
    fetcher = root / "fetch_lick_key_from_azure_kv.py"
    if not fetcher.is_file():
        return None
    try:
        import subprocess

        proc = subprocess.run(
            [sys.executable, str(fetcher)],
            capture_output=True,
            text=True,
            timeout=120,
            cwd=str(root),
        )
        if proc.returncode != 0:
            return None
        for line in proc.stdout.splitlines():
            if line.startswith("export KORE_LICK_HMAC_KEY="):
                val = line.split("=", 1)[1].strip().strip("'").strip('"')
                if val and not _is_placeholder_key(val):
                    os.environ["KORE_LICK_HMAC_KEY"] = val
                    return _decode_key(val)
    except Exception:
        return None
    return None


def _decode_key(raw: str) -> bytes:
    raw = raw.strip()
    try:
        return base64.b64decode(raw, validate=True)
    except Exception:
        return raw.encode("utf-8")


def canonicalize_body(body: BodyInput) -> str:
    """Alias used by sovereign onboarding scripts."""
    return canonicalize(body)


def canonicalize(body: BodyInput) -> str:
    if body is None:
        return ""
    if isinstance(body, bytes):
        text = body.decode("utf-8")
    elif isinstance(body, str):
        text = body
    else:
        text = json.dumps(body, separators=(",", ":"), ensure_ascii=False)
    text = text.strip()
    if not text:
        return ""
    try:
        obj = json.loads(text)
        return json.dumps(obj, separators=(",", ":"), ensure_ascii=False)
    except json.JSONDecodeError:
        return text


def sign_canonical(
    canonical: str, ts: Union[int, str], key: Optional[bytes] = None
) -> tuple[str, str]:
    """Return (timestamp_str, hex_hmac) matching Common.Fabric.Security.LickHmac."""
    stamp = str(int(ts))
    sig = compute_hex_hmac(canonical, stamp, key)
    return stamp, sig


def compute_hex_hmac(canonical: str, ts: Union[int, str], key: Optional[bytes] = None) -> str:
    key = key if key is not None else load_lick_hmac_key()
    msg = f"{canonical}\n{ts}".encode("utf-8")
    return hmac.new(key, msg, hashlib.sha256).hexdigest().lower()


def lick_headers(
    base: Optional[Dict[str, str]] = None,
    body: BodyInput = None,
    ts: Optional[int] = None,
    key: Optional[bytes] = None,
) -> Dict[str, str]:
    canonical = canonicalize(body)
    stamp = str(int(ts if ts is not None else time.time()))
    sig = compute_hex_hmac(canonical, stamp, key)
    out = dict(base or {})
    out["x-lick-ts"] = stamp
    out["x-lick-sig"] = sig
    return out


def tls_verify() -> Union[bool, str]:
    """GoDaddy fullchain trust bundle for api.korenet.cloud (see resolve_godaddy_korenetcloud_mtls)."""
    script_dir = Path(__file__).resolve().parent
    if str(script_dir) not in sys.path:
        sys.path.insert(0, str(script_dir))
    from resolve_godaddy_korenetcloud_mtls import tls_verify as _tls_verify

    return _tls_verify()


def mtls_client_cert() -> Optional[Tuple[str, str]]:
    """Optional (cert_pem, key_pem) paths when KORENET_MTLS=1."""
    script_dir = Path(__file__).resolve().parent
    if str(script_dir) not in sys.path:
        sys.path.insert(0, str(script_dir))
    from resolve_godaddy_korenetcloud_mtls import mtls_client_cert as _mtls

    pair = _mtls()
    return (str(pair[0]), str(pair[1])) if pair else None


def load_dotenv(repo_root: Optional[Path] = None) -> None:
    root = repo_root or Path(__file__).resolve().parents[1]
    env_path = root / ".env"
    if not env_path.is_file():
        return
    for line in env_path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, _, v = line.partition("=")
        k, v = k.strip(), v.strip().strip('"').strip("'")
        if k and k not in os.environ:
            os.environ[k] = v


def body_bytes(body: Mapping[str, Any]) -> bytes:
    return canonicalize(body).encode("utf-8")

def apply_lick_headers(base: Dict[str, str], payload: BodyInput = None) -> Dict[str, str]:
    return lick_headers(base, payload)


def lick_headers_for_method(
    base: Dict[str, str],
    method: str,
    body: Optional[Mapping[str, Any]] = None,
) -> Dict[str, str]:
    """Sign GET/HEAD/DELETE with canonical ``""``; POST with compact JSON or ``""`` when body is None."""
    if method.upper() in ("GET", "HEAD", "DELETE"):
        return lick_headers(base, "")
    if body is None:
        return lick_headers(base, "")
    return lick_headers(base, body)


def post_json_headers_and_data(
    base: Dict[str, str], body: Mapping[str, Any]
) -> tuple[Dict[str, str], bytes]:
    raw = body_bytes(body)
    headers = lick_headers(base, raw.decode("utf-8"))
    headers.setdefault("Content-Type", "application/json")
    return headers, raw
