"""Symbolic - sovereign symbolic representation of a KoreAcademy credential.

This adapter turns an earned, LICK-stamped credential record into its
*Symbolic* sovereign form: a deterministic seal/glyph, a compact verifiable
token, and a Bond-of-Honour symbolic attestation that can be embedded on a
certificate (including as an inline SVG sigil).

Design contract (see ``integrations/__init__.py`` and ``AGENTS.md``):
  * Self-contained: imports only the Python standard library, never another
    ``integrations`` module, ``app.py``, ``courses.py``, or ``curriculum.py``.
  * Constructs with zero environment and no optional dependencies; never
    raises on import.
  * FAIL-OPEN: degrades to a deterministic dev key when no LICK key is
    configured rather than refusing to mint.
  * Never stores, logs, or transmits secrets or PII.

Determinism guarantee: for a given ``credential_record`` the ``symbol_id``,
``glyph``, ``token`` and ``render_svg`` output are byte-for-byte identical
across processes and machines. ``minted_at`` (and therefore the over-the-wire
``lick``, which signs ``minted_at``) is the only time-varying field; it is
self-consistent so :meth:`SymbolicEngine.verify_symbol` recomputes the LICK
from the symbol's own fields.

LICK = HMAC-SHA256 keyed (in priority order) by env
``KORENET_LICK_HMAC_KEY`` | ``UNIVERSAL_LICK_HMAC_KEY`` | ``KORENET_SIGNING_KEY``
with a deterministic dev fallback.

Public symbols:
  * ``SymbolicEngine`` - engine class.
  * ``get_symbolic_engine()`` - process-wide singleton accessor.
  * ``symbolic_status()`` - ``{"keyed": bool}`` posture probe.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import math
import os
import threading
from datetime import datetime, timezone
from typing import Any, Dict, Optional

__all__ = ["SymbolicEngine", "get_symbolic_engine", "symbolic_status"]

# W26 credential scrub: no literal dev fallback committed. Dev mode must
# supply KOREACADEMY_DEV_LICK_KEY explicitly; production uses the LICK env
# chain. Presence of a real key is what ``symbolic_status()["keyed"]`` reports.
_DEV_FALLBACK_KEY = os.environ.get("KOREACADEMY_DEV_LICK_KEY")

# Ordered env keys consulted to derive the LICK HMAC key.
_LICK_ENV_KEYS = (
    "KORENET_LICK_HMAC_KEY",
    "UNIVERSAL_LICK_HMAC_KEY",
    "KORENET_SIGNING_KEY",
)

# Curated BMP glyph alphabet - compact sovereign sigil characters. Indexing is
# deterministic against the credential hash, so the rendered glyph is stable.
# Declared as escapes to keep this source ASCII-only (encoding-independent).
_SIGIL_ALPHABET = (
    "\u25c6\u25c7\u25cb\u25cf\u25b3\u25bd\u25a1\u25a3\u2b21\u2b22"
    "\u2726\u2727\u2756\u232c\u2388\u2687\u27c1\u27d0\u27e1\u2b20"
    "\u2b23\u2736\u2737\u2738\u2739\u273a\u2742\u229b\u2295\u2297"
    "\u2299\u229a"
)

# Frame brackets that wrap the derived glyph (also escaped for ASCII source).
_GLYPH_OPEN = "\u27e6"  # LEFT WHITE SQUARE BRACKET
_GLYPH_CLOSE = "\u27e7"  # RIGHT WHITE SQUARE BRACKET


def _resolve_lick_key() -> bytes:
    """Resolve the LICK HMAC key from the environment. Fail closed (W26):
    raises when neither a real LICK key nor an explicit dev key is set."""
    for env_key in _LICK_ENV_KEYS:
        val = os.environ.get(env_key)
        if val:
            return val.encode("utf-8")
    if _DEV_FALLBACK_KEY:
        return _DEV_FALLBACK_KEY.encode("utf-8")
    raise RuntimeError(
        "LICK HMAC key not configured — set KORENET_LICK_HMAC_KEY / "
        "UNIVERSAL_LICK_HMAC_KEY / KORENET_SIGNING_KEY (or "
        "KOREACADEMY_DEV_LICK_KEY for local dev). No literal fallback (W26)."
    )


def _is_keyed() -> bool:
    """True when a real (non-dev-fallback) LICK key is configured."""
    return any(os.environ.get(k) for k in _LICK_ENV_KEYS)


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _canonical_json(payload: Dict[str, Any]) -> bytes:
    """Stable, compact, key-sorted JSON encoding for signing."""
    return json.dumps(
        payload,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
    ).encode("utf-8")


class SymbolicEngine:
    """Mints and verifies the Symbolic sovereign form of a credential.

    The engine is cheap to construct and holds no mutable per-credential
    state, so a single shared instance (see :func:`get_symbolic_engine`) is
    safe for concurrent use.
    """

    # Bumped if the symbolic encoding scheme ever changes; signed into LICK.
    SCHEME_VERSION = "symbolic-1"

    def __init__(self, lick_key: Optional[bytes] = None) -> None:
        self._lick_key = lick_key if lick_key is not None else _resolve_lick_key()

    # -- internal helpers --------------------------------------------------- #

    def _hmac_hex(self, message: bytes) -> str:
        return hmac.new(self._lick_key, message, hashlib.sha256).hexdigest()

    def _hmac_digest(self, message: bytes) -> bytes:
        return hmac.new(self._lick_key, message, hashlib.sha256).digest()

    @staticmethod
    def _credential_anchor(credential_record: Dict[str, Any]) -> str:
        """The deterministic anchor a symbol is derived from.

        Prefers ``credential_id`` + credential ``lick`` (the spec's
        "credentialId+lick"); falls back to other stable fields so minting
        never fails on a partial record (fail-open).
        """
        cid = str(
            credential_record.get("credential_id")
            or credential_record.get("credentialId")
            or credential_record.get("credential")
            or ""
        )
        lick = str(credential_record.get("lick") or "")
        if cid or lick:
            return f"{cid}|{lick}"
        # Last-resort anchor from any other identifying fields present.
        fallback = "|".join(
            str(credential_record.get(k, ""))
            for k in ("course_id", "email", "score", "issued", "title")
        )
        return fallback

    def _base_hash(self, credential_record: Dict[str, Any]) -> str:
        anchor = self._credential_anchor(credential_record)
        return hashlib.sha256(
            f"{self.SCHEME_VERSION}|{anchor}".encode("utf-8")
        ).hexdigest()

    @staticmethod
    def _derive_glyph(base_hash: str) -> str:
        """Compact unicode sigil deterministically derived from the hash."""
        raw = bytes.fromhex(base_hash)
        n = len(_SIGIL_ALPHABET)
        chars = [_SIGIL_ALPHABET[raw[i] % n] for i in range(4)]
        return _GLYPH_OPEN + "".join(chars) + _GLYPH_CLOSE

    def _derive_token(self, base_hash: str) -> str:
        """Base32 of a truncated HMAC over the base hash (padding stripped)."""
        digest = self._hmac_digest(f"token|{base_hash}".encode("utf-8"))
        return base64.b32encode(digest[:10]).decode("ascii").rstrip("=")

    @staticmethod
    def _bond_attestation(symbol_id: str, glyph: str) -> str:
        """Human-readable Bond-of-Honour symbolic attestation line."""
        return (
            f"Bond of Honour {glyph} - sovereign symbolic seal {symbol_id} "
            f"is borne with integrity and verifiable by its LICK."
        )

    def _sign_symbol(self, fields: Dict[str, Any]) -> str:
        """LICK over the canonical symbol fields (excluding the LICK itself)."""
        return self._hmac_hex(_canonical_json(fields))

    @staticmethod
    def _signable_fields(symbol: Dict[str, Any]) -> Dict[str, Any]:
        return {
            "scheme": symbol.get("scheme"),
            "symbol_id": symbol.get("symbol_id"),
            "glyph": symbol.get("glyph"),
            "token": symbol.get("token"),
            "bond_attestation": symbol.get("bond_attestation"),
            "minted_at": symbol.get("minted_at"),
        }

    # -- public API --------------------------------------------------------- #

    def mint_symbol(
        self,
        credential_record: Dict[str, Any],
        *,
        correlation_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Mint the Symbolic form of an earned credential.

        Returns a dict with ``symbol_id``, ``glyph``, ``token``,
        ``bond_attestation``, ``lick`` and ``minted_at``. The first four are
        deterministic for a given ``credential_record``.
        """
        if not isinstance(credential_record, dict):
            raise TypeError("credential_record must be a dict")

        base_hash = self._base_hash(credential_record)
        symbol_id = "SYM-" + base_hash[:16].upper()
        glyph = self._derive_glyph(base_hash)
        token = self._derive_token(base_hash)
        bond_attestation = self._bond_attestation(symbol_id, glyph)
        minted_at = _now_iso()

        symbol: Dict[str, Any] = {
            "scheme": self.SCHEME_VERSION,
            "symbol_id": symbol_id,
            "glyph": glyph,
            "token": token,
            "bond_attestation": bond_attestation,
            "minted_at": minted_at,
        }
        symbol["lick"] = self._sign_symbol(self._signable_fields(symbol))
        # correlation_id is accepted for call-site tracing parity but is not
        # part of the signed, embeddable emblem.
        if correlation_id is not None:
            symbol["correlationId"] = correlation_id
        return symbol

    def verify_symbol(self, symbol: Dict[str, Any]) -> Dict[str, Any]:
        """Verify a minted symbol's LICK against its own fields."""
        if not isinstance(symbol, dict):
            return {"valid": False, "reason": "symbol must be a dict"}

        required = (
            "scheme",
            "symbol_id",
            "glyph",
            "token",
            "bond_attestation",
            "minted_at",
            "lick",
        )
        missing = [k for k in required if not symbol.get(k)]
        if missing:
            return {"valid": False, "reason": f"missing fields: {','.join(missing)}"}

        expected = self._sign_symbol(self._signable_fields(symbol))
        if not hmac.compare_digest(expected, str(symbol.get("lick"))):
            return {"valid": False, "reason": "lick mismatch"}
        return {"valid": True, "reason": "ok"}

    def render_svg(self, symbol: Dict[str, Any]) -> str:
        """Render a small, self-contained SVG sigil for the symbol.

        Geometry is deterministic: vertex radii and the accent hue are derived
        from a hash of the symbol's stable fields, so the same symbol always
        renders identically.
        """
        seed_src = "|".join(
            str(symbol.get(k, "")) for k in ("symbol_id", "glyph", "token")
        )
        seed = hashlib.sha256(seed_src.encode("utf-8")).digest()

        size = 120
        cx = cy = size / 2.0
        hue = seed[0] * 360 // 256
        stroke = f"hsl({hue},70%,45%)"
        accent = f"hsl({(hue + 180) % 360},65%,55%)"

        points = []
        spikes = 12
        for i in range(spikes):
            # Radius alternates with hash-derived jitter for a star/rune look.
            base_r = 46.0 if i % 2 == 0 else 26.0
            jitter = (seed[(i + 1) % len(seed)] / 255.0) * 8.0 - 4.0
            r = base_r + jitter
            angle = (math.pi * 2.0 * i / spikes) - math.pi / 2.0
            px = cx + r * math.cos(angle)
            py = cy + r * math.sin(angle)
            points.append(f"{px:.2f},{py:.2f}")
        polygon = " ".join(points)

        inner_r = 12 + (seed[1] % 8)
        glyph = str(symbol.get("glyph", ""))
        # Escape the glyph for safe XML embedding.
        glyph_xml = (
            glyph.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
        )

        return (
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{size}" '
            f'height="{size}" viewBox="0 0 {size} {size}" '
            f'role="img" aria-label="KoreNet symbolic seal">'
            f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{size / 2 - 4:.1f}" '
            f'fill="none" stroke="{stroke}" stroke-width="2"/>'
            f'<polygon points="{polygon}" fill="none" stroke="{stroke}" '
            f'stroke-width="1.5"/>'
            f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{inner_r}" fill="none" '
            f'stroke="{accent}" stroke-width="1.5"/>'
            f'<text x="{cx:.1f}" y="{cy + 5:.1f}" text-anchor="middle" '
            f'font-family="serif" font-size="14" fill="{accent}">{glyph_xml}</text>'
            f"</svg>"
        )


# --------------------------------------------------------------------------- #
# Singleton + status
# --------------------------------------------------------------------------- #

_ENGINE: Optional[SymbolicEngine] = None
_ENGINE_LOCK = threading.Lock()


def get_symbolic_engine() -> SymbolicEngine:
    """Return the process-wide :class:`SymbolicEngine` singleton."""
    global _ENGINE
    if _ENGINE is None:
        with _ENGINE_LOCK:
            if _ENGINE is None:
                _ENGINE = SymbolicEngine()
    return _ENGINE


def symbolic_status() -> Dict[str, Any]:
    """Posture probe: ``{"keyed": bool}`` - True iff a real LICK key is set."""
    return {"keyed": _is_keyed()}
