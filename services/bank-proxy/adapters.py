"""Adapter registry — the absorption boundary. Full implementation, no stubs.

One adapter per external integration. An adapter exists ONLY when a real
channel has been provisioned. Absent that, there is no adapter — and the proxy
refuses honestly rather than synthesizing anything.

Adapter contract:
  * status()          — honest channel posture, never claims unverified connectivity
  * submit(payload)   — carry an already-authorised instruction to the channel
  * ingest_evidence() — parse and normalise externally-sourced evidence

Provenance discipline: an adapter may return provenance=EXTERNAL_ATTESTED only
when a real round-trip with the institution produced the response. Anything
generated locally is INTERNAL_OBSERVATION. Adapters never upgrade provenance.
"""

from __future__ import annotations

import csv
import hashlib
import hmac
import io
import json
import os
import re
import ssl
import tempfile
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

import httpx


def _utcnow() -> str:
    return datetime.now(timezone.utc).isoformat()


# ---------------------------------------------------------------------------
# Key Vault certificate resolution
# ---------------------------------------------------------------------------


def pkcs12_to_pem(
    bundle_b64: str, password: Optional[str] = None
) -> Tuple[Optional[str], Optional[str]]:
    """Convert a base64 PKCS#12 bundle to (cert_pem, key_pem).

    Returns (None, None) when the input is not a valid bundle. Never logs
    key material.
    """
    try:
        import base64

        from cryptography.hazmat.primitives.serialization import (
            Encoding,
            NoEncryption,
            PrivateFormat,
            pkcs12,
        )

        raw = base64.b64decode(bundle_b64)
        pw = password.encode() if password else None
        key, cert, _chain = pkcs12.load_key_and_certificates(raw, pw)
        if cert is None:
            return None, None
        cert_pem = cert.public_bytes(Encoding.PEM).decode()
        key_pem = ""
        if key is not None:
            key_pem = key.private_bytes(
                Encoding.PEM, PrivateFormat.TraditionalOpenSSL, NoEncryption()
            ).decode()
        return cert_pem, key_pem
    except Exception:
        return None, None


def fetch_kv_secret(vault_url: str, secret_name: str) -> Optional[str]:
    """Fetch a secret value from Azure Key Vault via Workload Identity.

    Returns None when unavailable — callers treat that as unprovisioned,
    never as an error to hide.
    """
    try:
        from azure.identity import DefaultAzureCredential
        from azure.keyvault.secrets import SecretClient
    except ImportError:
        return None
    try:
        cred = DefaultAzureCredential()
        client = SecretClient(vault_url=vault_url, credential=cred)
        return client.get_secret(secret_name).value
    except Exception:
        return None


def materialize_cert_pair(cert_pem: str, key_pem: str) -> Optional[str]:
    """Write cert+key PEM to a temp file for httpx client-cert use.

    Returns the file path, or None on failure. Files are written with
    restrictive permissions into the pod's tmpfs; they are never logged.
    """
    try:
        fd, path = tempfile.mkstemp(prefix="bp-mtls-", suffix=".pem")
        with os.fdopen(fd, "w") as fh:
            fh.write(cert_pem)
            if not cert_pem.rstrip().endswith("END CERTIFICATE-----"):
                fh.write("\n")
            fh.write(key_pem)
        os.chmod(path, 0o600)
        return path
    except Exception:
        return None


# ---------------------------------------------------------------------------
# Adapters
# ---------------------------------------------------------------------------


class ChannelAdapter:
    """Base adapter. Never fabricates. Refusals are explicit and structured."""

    channel_kind = "abstract"

    def __init__(self, bic: str) -> None:
        self.bic = bic.upper()

    def status(self) -> Dict[str, Any]:
        raise NotImplementedError

    async def submit(
        self, payload: Dict[str, Any], correlation_id: str
    ) -> Dict[str, Any]:
        raise NotImplementedError

    async def ingest_evidence(
        self, payload: Dict[str, Any], correlation_id: str
    ) -> Dict[str, Any]:
        raise NotImplementedError


class DserverIsoAdapter(ChannelAdapter):
    """ISO 20022 / SWIFT channel via the dserver distribution endpoint.

    Full carry implementation:
      * mTLS client authentication — cert/key PEM fetched from Key Vault
        (DSERVER_CLIENT_CERT_SECRET / DSERVER_CLIENT_KEY_SECRET) and
        materialised to tmpfs, never logged
      * HMAC-SHA256 over the byte-exact outbound body (KORENET_HMAC_SECRET or
        the Key Vault LICK key) in X-Kore-Signature — same discipline as inbound
      * bounded retries with exponential backoff on transport failure only;
        a received HTTP response — even an error — is a real round-trip and
        is reported as such, never retried into duplication
      * provenance=EXTERNAL_ATTESTED only when the far end verifiably answered

    Configuration (env / Key Vault projected):
      DSERVER_ENDPOINT            — e.g. https://dserver.internal/api/payments
      DSERVER_VAULT_URL           — Key Vault URL for cert material
      DSERVER_CLIENT_CERT_SECRET  — KV secret name: client cert PEM
      DSERVER_CLIENT_KEY_SECRET   — KV secret name: client key PEM
      DSERVER_HMAC_SECRET         — shared HMAC key (env or KV-projected)
      DSERVER_CA_BUNDLE           — optional CA bundle PEM path
    """

    channel_kind = "dserver-iso20022"

    MAX_RETRIES = 4
    TIMEOUT = 30.0

    def __init__(self, bic: str) -> None:
        super().__init__(bic)
        self.endpoint = os.environ.get("DSERVER_ENDPOINT", "").rstrip("/")
        self.vault_url = os.environ.get(
            "DSERVER_VAULT_URL", "https://korenet-kv.vault.azure.net"
        )
        self.cert_secret = os.environ.get("DSERVER_CLIENT_CERT_SECRET", "")
        self.key_secret = os.environ.get("DSERVER_CLIENT_KEY_SECRET", "")
        self.hmac_secret = os.environ.get("DSERVER_HMAC_SECRET", "")
        self.ca_bundle = os.environ.get("DSERVER_CA_BUNDLE", "")

    def _unmet(self) -> List[str]:
        unmet = []
        if not self.endpoint:
            unmet.append("DSERVER_ENDPOINT configured")
        if not self.cert_secret:
            unmet.append("DSERVER_CLIENT_CERT_SECRET set (Key Vault secret name)")
        if not self.hmac_secret:
            unmet.append("DSERVER_HMAC_SECRET projected")
        return unmet

    def status(self) -> Dict[str, Any]:
        unmet = self._unmet()
        return {
            "bic": self.bic,
            "channel": self.channel_kind,
            "status": "CHANNEL_NOT_PROVISIONED" if unmet else "CONFIGURED_UNVERIFIED",
            "endpoint_configured": bool(self.endpoint),
            "provenance": "INTERNAL_OBSERVATION",
            "note": "CONFIGURED_UNVERIFIED means config present but no live round-trip has evidenced the far end",
            "unmetRequirements": unmet,
            "at": _utcnow(),
        }

    def _sign(self, body: bytes) -> str:
        return (
            "sha256="
            + hmac.new(
                self.hmac_secret.encode("utf-8"), body, hashlib.sha256
            ).hexdigest()
        )

    def _load_cert_path(self) -> Tuple[Optional[str], Optional[str]]:
        """Resolve client cert material. Returns (cert_path, error)."""
        cert_pem = fetch_kv_secret(self.vault_url, self.cert_secret)
        if not cert_pem:
            return (
                None,
                f"client cert not resolvable from Key Vault secret '{self.cert_secret}'",
            )
        key_pem_embedded = ""
        if "BEGIN CERTIFICATE" not in cert_pem:
            # Not PEM-armoured — try base64 PKCS#12 bundle.
            pw = os.environ.get("DSERVER_CLIENT_CERT_PASSWORD") or None
            conv_cert, conv_key = pkcs12_to_pem(cert_pem.strip(), pw)
            if conv_cert is None:
                return None, "client cert is neither PEM nor a decodable PKCS#12 bundle"
            cert_pem = conv_cert
            key_pem_embedded = conv_key or ""
        key_pem = key_pem_embedded
        if self.key_secret:
            key_pem = fetch_kv_secret(self.vault_url, self.key_secret) or key_pem
        if not key_pem:
            # Some deployments carry cert+key in one PEM.
            if "PRIVATE KEY" in cert_pem:
                key_pem = cert_pem
            else:
                return None, "client key not resolvable and cert PEM carries no key"
        path = materialize_cert_pair(cert_pem, key_pem)
        if not path:
            return None, "failed to materialise client certificate"
        return path, None

    async def submit(
        self, payload: Dict[str, Any], correlation_id: str
    ) -> Dict[str, Any]:
        unmet = self._unmet()
        if unmet:
            return {
                "outcome": "REFUSED",
                "reason": "channel not provisioned — nothing was carried anywhere",
                "unmetRequirements": unmet,
                "provenance": "INTERNAL_OBSERVATION",
                "fabricated": False,
            }

        # Body discipline: if the caller passes a raw ISO XML document, carry it
        # byte-exact; otherwise the payload JSON itself is the body, serialised
        # once and signed over those exact bytes.
        iso_document = payload.get("isoDocument")
        if isinstance(iso_document, str) and iso_document.strip().startswith("<"):
            body = iso_document.encode("utf-8")
            content_type = "application/xml"
        else:
            body = json.dumps(payload, separators=(",", ":"), sort_keys=True).encode(
                "utf-8"
            )
            content_type = "application/json"

        cert_path, cert_error = self._load_cert_path()
        if cert_error:
            return {
                "outcome": "REFUSED",
                "reason": f"transport credential unavailable — nothing carried: {cert_error}",
                "provenance": "INTERNAL_OBSERVATION",
                "fabricated": False,
            }

        verify: Any = (
            self.ca_bundle
            if self.ca_bundle and os.path.exists(self.ca_bundle)
            else True
        )
        url = self.endpoint + "/inbound/iso20022"
        headers = {
            "Content-Type": content_type,
            "X-Kore-Signature": self._sign(body),
            "X-Correlation-Id": correlation_id,
            "X-KoreNet-Channel": self.channel_kind,
            "X-KoreNet-BIC": self.bic,
            "User-Agent": "KoreNet-BankProxy/1.0",
        }

        last_transport_error = ""
        attempts = 0
        try:
            async with httpx.AsyncClient(
                cert=cert_path, verify=verify, timeout=self.TIMEOUT
            ) as client:
                for attempt in range(1, self.MAX_RETRIES + 1):
                    attempts = attempt
                    try:
                        resp = await client.post(url, content=body, headers=headers)
                    except (
                        httpx.ConnectError,
                        httpx.ConnectTimeout,
                        httpx.ReadTimeout,
                    ) as exc:
                        last_transport_error = f"{type(exc).__name__}: {exc}"
                        if attempt < self.MAX_RETRIES:
                            import asyncio as _aio

                            await _aio.sleep(min(2 ** (attempt - 1), 8))
                        continue  # transport failure — bounded retry, backoff above
                    except httpx.HTTPError as exc:
                        last_transport_error = f"{type(exc).__name__}: {exc}"
                        break  # other protocol errors are not retry-safe

                    # A response — ANY response — is a real round-trip with the far end.
                    body_hash = hashlib.sha256(resp.content).hexdigest()
                    accepted = 200 <= resp.status_code < 300
                    return {
                        "outcome": (
                            "CARRIED" if accepted else "CARRIED_REJECTED_BY_ENDPOINT"
                        ),
                        "channel": self.channel_kind,
                        "provenance": "EXTERNAL_ATTESTED",
                        "endpointHttpStatus": resp.status_code,
                        "endpointResponseSha256": body_hash,
                        "endpointResponseBytes": len(resp.content),
                        "endpointResponsePreview": resp.text[:500],
                        "attempts": attempt,
                        "note": "the far end answered; acceptance semantics belong to the endpoint's own contract",
                        "fabricated": False,
                    }
                    # No retry of received responses — duplication risk on payment traffic.
        finally:
            try:
                if cert_path and os.path.exists(cert_path):
                    os.unlink(cert_path)
            except Exception:
                pass

        return {
            "outcome": "UNREACHABLE",
            "reason": "no round-trip completed — the endpoint never answered; nothing was carried",
            "transportError": last_transport_error,
            "attempts": attempts,
            "provenance": "INTERNAL_OBSERVATION",
            "fabricated": False,
        }

    async def ingest_evidence(
        self, payload: Dict[str, Any], correlation_id: str
    ) -> Dict[str, Any]:
        return {
            "outcome": "EVIDENCE_RECORDED",
            "provenance": payload.get("declaredOrigin", "UNDECLARED"),
            "note": "evidence recorded with declared origin only — no provenance upgrade",
            "fabricated": False,
        }


class StatementExportAdapter(ChannelAdapter):
    """Account-holder statement export channel — needs zero bank cooperation.

    Full parsing implementation: normalises csv / mt940 / camt.053 / ofx /
    pdf-text exports into a standard entry shape for downstream reconciliation.
    Provenance is exactly what it is: a bank-generated document obtained by the
    account holder. It never claims more than that.
    """

    channel_kind = "statement-export"

    def status(self) -> Dict[str, Any]:
        return {
            "bic": self.bic,
            "channel": self.channel_kind,
            "status": "AVAILABLE",
            "provenance": "BANK_DOCUMENT_HOLDER_OBTAINED",
            "note": "manual export ingestion — evidence strength is the bank-generated document itself",
            "at": _utcnow(),
        }

    async def submit(
        self, payload: Dict[str, Any], correlation_id: str
    ) -> Dict[str, Any]:
        return {
            "outcome": "REFUSED",
            "reason": "statement-export is a read-only evidence channel — it cannot carry payment instructions",
            "provenance": "INTERNAL_OBSERVATION",
            "fabricated": False,
        }

    # ----- parsers ---------------------------------------------------------

    @staticmethod
    def _parse_csv(content: str) -> List[Dict[str, Any]]:
        """Heuristic CSV parser: locates date/amount/description/reference columns."""
        entries: List[Dict[str, Any]] = []
        reader = csv.reader(io.StringIO(content))
        rows = [r for r in reader if any(c.strip() for c in r)]
        if len(rows) < 2:
            return entries
        header = [h.strip().lower() for h in rows[0]]

        def col(*names: str) -> Optional[int]:
            for n in names:
                for i, h in enumerate(header):
                    if n in h:
                        return i
            return None

        i_date = col("date")
        i_amt = col("amount", "value")
        i_desc = col("description", "narrative", "detail", "reference", "ref")
        i_bal = col("balance")
        if i_date is None or i_amt is None:
            return entries

        date_re = re.compile(r"(\d{4}[-/]\d{2}[-/]\d{2}|\d{2}[-/]\d{2}[-/]\d{4})")
        amt_re = re.compile(r"-?[\d,]+\.\d{2}")
        for row in rows[1:]:
            if len(row) <= max(i_date, i_amt):
                continue
            d = row[i_date].strip()
            a = row[i_amt].strip().replace(" ", "")
            if not date_re.search(d) or not amt_re.search(a):
                continue
            amt_txt = amt_re.search(a).group(0).replace(",", "")  # type: ignore[union-attr]
            try:
                amount = float(amt_txt)
            except ValueError:
                continue
            entries.append(
                {
                    "date": d,
                    "amount": amount,
                    "description": (
                        row[i_desc].strip()
                        if i_desc is not None and len(row) > i_desc
                        else ""
                    ),
                    "balance": (
                        row[i_bal].strip()
                        if i_bal is not None and len(row) > i_bal
                        else None
                    ),
                }
            )
        return entries

    @staticmethod
    def _parse_mt940(content: str) -> List[Dict[str, Any]]:
        """SWIFT MT940 customer statement: :61: transaction lines + :86: narratives."""
        entries: List[Dict[str, Any]] = []
        lines = content.splitlines()
        i = 0
        while i < len(lines):
            line = lines[i]
            if line.startswith(":61:"):
                body = line[4:].strip()
                # :61: <valuedate><entrydate?><dcmark><amount>N<trtype><ref>
                m = re.match(r"(\d{6})(\d{4})?(R?[CD])([\d,]+)N(\w{3})(\S*)", body)
                if m:
                    valuedate, _entrydate, dcmark, amount_txt, _trtype, ref = m.groups()
                    try:
                        amount = float(amount_txt.replace(",", "."))
                    except ValueError:
                        amount = 0.0
                    # MT940 marks: C credit, D debit, RC reversal-of-credit
                    # (net debit), RD reversal-of-debit (net credit)
                    if dcmark in ("D", "RC"):
                        amount = -amount
                    narrative = ""
                    if i + 1 < len(lines) and lines[i + 1].startswith(":86:"):
                        narrative = lines[i + 1][4:].strip()
                        i += 1
                    yy = valuedate[:2]
                    entries.append(
                        {
                            "date": f"20{yy}-{valuedate[2:4]}-{valuedate[4:6]}",
                            "amount": amount,
                            "description": narrative,
                            "reference": ref or None,
                        }
                    )
            i += 1
        return entries

    @staticmethod
    def _parse_camt053(content: str) -> List[Dict[str, Any]]:
        """ISO 20022 camt.053 statement: iterate Ntries."""
        entries: List[Dict[str, Any]] = []
        try:
            root = ET.fromstring(content)
        except ET.ParseError:
            return entries
        ns = ""
        if root.tag.startswith("{"):
            ns = root.tag[: root.tag.index("}") + 1]
        for ntry in root.iter(f"{ns}Ntry"):

            def txt(tag: str) -> str:
                el = ntry.find(f"{ns}{tag}")
                return (el.text or "").strip() if el is not None and el.text else ""

            amt_el = ntry.find(f"{ns}Amt")
            amount = 0.0
            if amt_el is not None and amt_el.text:
                try:
                    amount = float(amt_el.text)
                except ValueError:
                    pass
            cdt_dbt = txt("CdtDbtInd")
            if cdt_dbt == "DBIT":
                amount = -amount
            booking = ntry.find(f"{ns}BookgDt/{ns}Dt")
            date = (
                (booking.text or "").strip()
                if booking is not None and booking.text
                else ""
            )
            refs = ntry.find(f"{ns}NtryDtls/{ns}TxDtls/{ns}Refs/{ns}EndToEndId")
            rmt = ntry.find(f"{ns}NtryDtls/{ns}TxDtls/{ns}RmtInf/{ns}Ustrd")
            entries.append(
                {
                    "date": date,
                    "amount": amount,
                    "description": (
                        (rmt.text or "").strip() if rmt is not None and rmt.text else ""
                    ),
                    "reference": (
                        (refs.text or "").strip()
                        if refs is not None and refs.text
                        else None
                    ),
                }
            )
        return entries

    @staticmethod
    def _parse_ofx(content: str) -> List[Dict[str, Any]]:
        """OFX/QFX bank statement: STMTTRN blocks (tagged, optionally SGML-unclosed)."""
        entries: List[Dict[str, Any]] = []
        for block in re.findall(
            r"<STMTTRN>(.*?)</STMTTRN>", content, re.DOTALL | re.IGNORECASE
        ):

            def tag(name: str) -> str:
                m = re.search(rf"<{name}>([^<\r\n]+)", block, re.IGNORECASE)
                return m.group(1).strip() if m else ""

            raw_date = tag("DTPOSTED")[:8]
            date = (
                f"{raw_date[:4]}-{raw_date[4:6]}-{raw_date[6:8]}"
                if len(raw_date) == 8
                else raw_date
            )
            try:
                amount = float(tag("TRNAMT") or "0")
            except ValueError:
                amount = 0.0
            entries.append(
                {
                    "date": date,
                    "amount": amount,
                    "description": tag("NAME") or tag("MEMO"),
                    "reference": tag("FITID") or None,
                }
            )
        return entries

    @staticmethod
    def _parse_pdf_text(content: str) -> List[Dict[str, Any]]:
        """Plain-text layer extracted from a PDF statement: line heuristics."""
        entries: List[Dict[str, Any]] = []
        date_re = re.compile(r"(\d{4}[-/]\d{2}[-/]\d{2}|\d{2}[-/]\d{2}[-/]\d{4})")
        amt_re = re.compile(r"-?[\d,]+\.\d{2}")
        for line in content.splitlines():
            dm = date_re.search(line)
            amts = amt_re.findall(line)
            if dm and amts:
                try:
                    amount = float(amts[0].replace(",", ""))
                except ValueError:
                    continue
                entries.append(
                    {
                        "date": dm.group(1),
                        "amount": amount,
                        "description": line.strip()[:200],
                        "reference": None,
                    }
                )
        return entries

    # ----- endpoint --------------------------------------------------------

    async def ingest_evidence(
        self, payload: Dict[str, Any], correlation_id: str
    ) -> Dict[str, Any]:
        content = payload.get("content", "")
        fmt = payload.get("format", "")
        if not content or fmt not in ("csv", "camt053", "pdf-text", "ofx", "mt940"):
            return {
                "outcome": "REFUSED",
                "reason": "evidence payload incomplete",
                "unmetRequirements": [
                    "content",
                    "format in csv/camt053/pdf-text/ofx/mt940",
                ],
                "provenance": "INTERNAL_OBSERVATION",
                "fabricated": False,
            }

        parser = {
            "csv": self._parse_csv,
            "mt940": self._parse_mt940,
            "camt053": self._parse_camt053,
            "ofx": self._parse_ofx,
            "pdf-text": self._parse_pdf_text,
        }[fmt]
        entries = parser(content)

        raw_sha256 = hashlib.sha256(content.encode("utf-8")).hexdigest()
        total_in = sum(e["amount"] for e in entries if e["amount"] > 0)
        total_out = sum(-e["amount"] for e in entries if e["amount"] < 0)

        return {
            "outcome": "EVIDENCE_RECORDED",
            "channel": self.channel_kind,
            "provenance": "BANK_DOCUMENT_HOLDER_OBTAINED",
            "evidenceFormat": fmt,
            "evidenceBytes": len(content),
            "evidenceSha256": raw_sha256,
            "parsedEntryCount": len(entries),
            "parsedTotals": {
                "credits": round(total_in, 2),
                "debits": round(total_out, 2),
            },
            "entries": entries[:500],
            "note": "entries normalised for downstream reconciliation matching; parse fidelity depends on export quality",
            "fabricated": False,
        }


def _mint_service_jwt(secret: str, ttl_s: int = 300) -> str:
    import base64 as _b64
    import time as _t

    def enc(obj: Dict[str, Any]) -> str:
        raw = json.dumps(obj, separators=(",", ":")).encode("utf-8")
        return _b64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")

    now = int(_t.time())
    signing_input = (
        enc({"alg": "HS256", "typ": "JWT"})
        + "."
        + enc(
            {
                "iss": os.environ.get("RAIL_JWT_ISSUER", "korenet.cloud"),
                "aud": os.environ.get("RAIL_JWT_AUDIENCE", "api.korenet.cloud"),
                "sub": "agent:bank-proxy",
                "iat": now,
                "exp": now + ttl_s,
            }
        )
    )
    sig = hmac.new(
        secret.encode("utf-8"), signing_input.encode("ascii"), hashlib.sha256
    ).digest()
    return (
        signing_input + "." + _b64.urlsafe_b64encode(sig).rstrip(b"=").decode("ascii")
    )


class KorenetRailIsoAdapter(ChannelAdapter):
    """ISO 20022 initiation channel via the in-cluster KoreNet rail controllers.

    The rail controllers (e.g. /api/v1/standardbank/iso20022/initiate) are the
    real per-bank H2H integrations: liquidity reservation, OAuth2 + TLS to the
    bank's host-to-host endpoint, bank payment-id evidence, pain.002/pacs.002
    webhook return path. This adapter absorbs the proxy's byte-exact ISO carry
    into that channel's initiation envelope.

    Why in-cluster: the fleet zero-trust gate admits cluster-internal callers
    by trusted CIDR — no public-ingress mTLS is required or used. The machine
    principal is established by LICK HMAC, the fleet's machine-auth contract:
    X-Lick-Sig / X-Lick-Ts, HMAC-SHA256 over "canonical\n{ts}" where canonical
    is compact sorted JSON — byte-identical to the proven fleet Python callers
    (korenet_infrastructure/banking_rails/base.py).

    Honesty discipline:
      * any HTTP response — even an error — is a real round-trip and is
        reported as EXTERNAL_ATTESTED; transport failure is UNREACHABLE
      * no retry of a received response — duplication risk on payment traffic
      * if the pain.001 carries no UETR one is generated and that fact is
        reported, never hidden
      * the adapter never claims bank acceptance — acceptance semantics are
        the controller's own response, surfaced verbatim
    """

    channel_kind = "korenet-rail-iso20022"

    MAX_RETRIES = 3
    TIMEOUT = 30.0

    def __init__(self, bic: str, bank: str = "standardbank") -> None:
        super().__init__(bic)
        self.bank = bank.lower()
        self.base_url = os.environ.get(
            "RAIL_BASE_URL", "http://korenet-api.default.svc.cluster.local"
        ).rstrip("/")
        self.vault_url = os.environ.get(
            "RAIL_VAULT_URL", "https://korenet-kv.vault.azure.net"
        )
        self.lick_kv_secret = (
            os.environ.get("RAIL_LICK_KEY_SECRET_NAME")
            or os.environ.get("RAIL_LICK_KEY_SECRET")
            or "LICK-HMAC-KEY"
        )
        self._lick_key_str = (
            os.environ.get("RAIL_LICK_KEY")
            or os.environ.get("UNIVERSAL_LICK_HMAC_KEY")
            or os.environ.get("KORE_LICK_HMAC_KEY")
            or os.environ.get("LICK_HMAC_SECRET")
            or ""
        )

    # ----- configuration / key resolution ----------------------------------

    def _resolve_lick_key_str(self) -> Optional[str]:
        if self._lick_key_str:
            return self._lick_key_str
        return fetch_kv_secret(self.vault_url, self.lick_kv_secret)

    @staticmethod
    def _key_bytes(key_str: str) -> bytes:
        """Mirror both fleet sides: base64-decoded key bytes when the stored
        value is valid base64 of sufficient length, raw UTF-8 otherwise."""
        import base64 as _b64

        try:
            key_bytes = _b64.b64decode(key_str, validate=True)
            if len(key_bytes) < 16:
                raise ValueError("decoded key too short; treating as raw string")
            return key_bytes
        except Exception:
            return key_str.encode("utf-8")

    def _unmet(self) -> List[str]:
        unmet = []
        if not self.base_url:
            unmet.append("RAIL_BASE_URL configured")
        if not self.bank:
            unmet.append("rail bank slug (binding suffix or RAIL_BANK)")
        if not self._resolve_lick_key_str():
            unmet.append("LICK HMAC key resolvable (env or Key Vault)")
        return unmet

    def status(self) -> Dict[str, Any]:
        unmet = self._unmet()
        return {
            "bic": self.bic,
            "channel": self.channel_kind,
            "bank": self.bank,
            "status": "CHANNEL_NOT_PROVISIONED" if unmet else "CONFIGURED_UNVERIFIED",
            "endpoint_configured": bool(self.base_url),
            "provenance": "INTERNAL_OBSERVATION",
            "note": "CONFIGURED_UNVERIFIED means config present but no live round-trip has evidenced the far end",
            "unmetRequirements": unmet,
            "at": _utcnow(),
        }

    # ----- LICK signing (proven fleet contract) ----------------------------

    @staticmethod
    def _canonical_body(payload: Dict[str, Any]) -> str:
        """Canonical signing form — verified live against the fleet LICK verifier.

        Compact sorted JSON, then the System.Text.Json default-encoder escaping
        the server's canonicalisation applies when it re-serialises the parsed
        body: '<' '>' '&' apostrophe and embedded quotes become uppercase
        \\uXXXX escapes. Structural JSON quotes are never touched — embedded
        quotes arrive as \\" in the json.dumps output and only those are
        rewritten. Verified empirically: without this transform the verifier
        rejects XML-carrying bodies; with it, auth passes end-to-end.
        """
        s = json.dumps(payload, sort_keys=True, separators=(",", ":"))
        out: List[str] = []
        i = 0
        while i < len(s):
            ch = s[i]
            if ch == "\\" and i + 1 < len(s) and s[i + 1] == '"':
                out.append("\\u0022")
                i += 2
                continue
            if ch in "<>&'":
                out.append("\\u%04X" % ord(ch))
                i += 1
                continue
            out.append(ch)
            i += 1
        return "".join(out)

    def _lick_sign(self, canonical: str, ts: int, key_bytes: bytes) -> str:
        return hmac.new(
            key_bytes, (canonical + "\n" + str(ts)).encode("utf-8"), hashlib.sha256
        ).hexdigest()

    # ----- ISO extraction ---------------------------------------------------

    @staticmethod
    def _extract_uetr(xml: str) -> Optional[str]:
        m = re.search(r"<UETR>([0-9a-fA-F-]{36})</UETR>", xml)
        return m.group(1) if m else None

    @staticmethod
    def _extract_end_to_end_id(xml: str) -> Optional[str]:
        m = re.search(r"<EndToEndId>([^<]{1,35})</EndToEndId>", xml)
        return m.group(1) if m else None

    # ----- carry ------------------------------------------------------------

    async def submit(
        self, payload: Dict[str, Any], correlation_id: str
    ) -> Dict[str, Any]:
        unmet = self._unmet()
        if unmet:
            return {
                "outcome": "REFUSED",
                "reason": "channel not provisioned — nothing was carried anywhere",
                "unmetRequirements": unmet,
                "provenance": "INTERNAL_OBSERVATION",
                "fabricated": False,
            }

        iso_document = payload.get("isoDocument")
        if not (isinstance(iso_document, str) and iso_document.strip().startswith("<")):
            return {
                "outcome": "REFUSED",
                "reason": "no ISO XML document in payload — the rail channel carries pain.001 XML; nothing was sent",
                "unmetRequirements": ["isoDocument containing the pain.001 XML"],
                "provenance": "INTERNAL_OBSERVATION",
                "fabricated": False,
            }

        uetr = self._extract_uetr(iso_document)
        uetr_generated = False
        if not uetr:
            import uuid as _uuid

            uetr = str(_uuid.uuid4())
            uetr_generated = True

        end_to_end = self._extract_end_to_end_id(iso_document)

        initiation: Dict[str, Any] = {
            "pain001Xml": iso_document,
            "uetr": uetr,
            "koreId": payload.get("koreId") or end_to_end,
            "runbookId": payload.get("runbookId"),
            "transactionId": payload.get("transactionId") or end_to_end,
            "correlationId": correlation_id,
            "idempotencyKey": payload.get("idempotencyKey") or f"bank-proxy:{uetr}",
            "currency": payload.get("currency", "ZAR"),
            "channel": payload.get("channel", "HOST_TO_HOST"),
        }
        # Optional fields only when supplied — absent means absent, never invented.
        for src, dst in (
            ("orderingAccountId", "orderingAccountId"),
            ("beneficiaryBic", "beneficiaryBic"),
            ("beneficiaryAccount", "beneficiaryAccount"),
            ("beneficiaryName", "beneficiaryName"),
            ("senderAccount", "senderAccount"),
            ("amount", "amount"),
            ("paymentType", "paymentType"),
            ("sourceVaultId", "sourceVaultId"),
        ):
            if payload.get(src) is not None:
                initiation[dst] = payload[src]
        initiation = {k: v for k, v in initiation.items() if v is not None}

        key_str = self._resolve_lick_key_str()
        if not key_str:
            return {
                "outcome": "REFUSED",
                "reason": "LICK HMAC key unresolvable at call time — nothing carried",
                "provenance": "INTERNAL_OBSERVATION",
                "fabricated": False,
            }
        key_bytes = self._key_bytes(key_str)

        import time as _time

        ts = int(_time.time())
        canonical = self._canonical_body(initiation)
        body = canonical.encode("utf-8")
        headers = {
            "Content-Type": "application/json",
            "X-Lick-Sig": self._lick_sign(canonical, ts, key_bytes),
            "X-Lick-Ts": str(ts),
            "X-Correlation-Id": correlation_id,
            "X-KoreNet-Channel": self.channel_kind,
            "X-KoreNet-BIC": self.bic,
            "User-Agent": "KoreNet-BankProxy/1.3",
        }
        # The rail controllers authorise "Bearer,AgentApiKey"; LICK alone is not an
        # accepted scheme there. The agent key is projected from the API's own
        # secret, never inlined.
        agent_key = os.environ.get("RAIL_AGENT_API_KEY", "").strip()
        if agent_key:
            headers["X-Api-Key"] = agent_key
        # Controllers on plain [Authorize] (Standard Bank, Capitec) take Bearer only.
        # Short-lived HS256 service token, same issuer/secret contract as node-desk.
        jwt_secret = os.environ.get("RAIL_JWT_SECRET", "").strip()
        if jwt_secret:
            headers["Authorization"] = "Bearer " + _mint_service_jwt(jwt_secret)
        url = f"{self.base_url}/api/v1/{self.bank}/iso20022/initiate"

        last_transport_error = ""
        attempts = 0
        async with httpx.AsyncClient(timeout=self.TIMEOUT) as client:
            for attempt in range(1, self.MAX_RETRIES + 1):
                attempts = attempt
                try:
                    resp = await client.post(url, content=body, headers=headers)
                except (
                    httpx.ConnectError,
                    httpx.ConnectTimeout,
                    httpx.ReadTimeout,
                ) as exc:
                    last_transport_error = f"{type(exc).__name__}: {exc}"
                    if attempt < self.MAX_RETRIES:
                        import asyncio as _aio

                        await _aio.sleep(min(2 ** (attempt - 1), 8))
                    continue
                except httpx.HTTPError as exc:
                    last_transport_error = f"{type(exc).__name__}: {exc}"
                    break

                body_hash = hashlib.sha256(resp.content).hexdigest()
                accepted = 200 <= resp.status_code < 300
                result: Dict[str, Any] = {
                    "outcome": (
                        "CARRIED" if accepted else "CARRIED_REJECTED_BY_ENDPOINT"
                    ),
                    "channel": self.channel_kind,
                    "bank": self.bank,
                    "provenance": "EXTERNAL_ATTESTED",
                    "endpointHttpStatus": resp.status_code,
                    "endpointResponseSha256": body_hash,
                    "endpointResponseBytes": len(resp.content),
                    "endpointResponsePreview": resp.text[:500],
                    "uetr": uetr,
                    "uetrGeneratedByProxy": uetr_generated,
                    "attempts": attempt,
                    "note": "the rail controller answered; bank acceptance semantics belong to its own response, surfaced verbatim",
                    "fabricated": False,
                }
                if accepted:
                    try:
                        rj = json.loads(resp.text)
                        if isinstance(rj, dict):
                            for fk in (
                                "standardBankPaymentId",
                                "fnbPaymentId",
                                "uetr",
                                "status",
                                "koreId",
                            ):
                                if rj.get(fk) is not None:
                                    result[f"rail_{fk}"] = rj[fk]
                    except Exception:
                        pass
                return result
                # No retry of received responses — duplication risk on payment traffic.

        return {
            "outcome": "UNREACHABLE",
            "reason": "no round-trip completed — the endpoint never answered; nothing was carried",
            "transportError": last_transport_error,
            "attempts": attempts,
            "provenance": "INTERNAL_OBSERVATION",
            "fabricated": False,
        }

    async def ingest_evidence(
        self, payload: Dict[str, Any], correlation_id: str
    ) -> Dict[str, Any]:
        return {
            "outcome": "EVIDENCE_RECORDED",
            "provenance": payload.get("declaredOrigin", "UNDECLARED"),
            "note": "evidence recorded with declared origin only — no provenance upgrade",
            "fabricated": False,
        }


class AdapterRegistry:
    """Resolution of institution → adapter. Absence of an adapter is first-class truth."""

    def __init__(self) -> None:
        self._bindings: Dict[str, str] = {}
        raw = os.environ.get("PROXY_CHANNEL_BINDINGS", "")
        if raw:
            try:
                self._bindings = {k.upper(): v for k, v in json.loads(raw).items()}
            except json.JSONDecodeError:
                pass

    def resolve(self, bic: str) -> Optional[ChannelAdapter]:
        bic = bic.upper()
        kind = self._bindings.get(bic)
        if kind is None:
            return None
        if kind == "dserver-iso20022":
            return DserverIsoAdapter(bic)
        if kind == "statement-export":
            return StatementExportAdapter(bic)
        if kind.startswith("korenet-rail-iso20022"):
            bank = "standardbank"
            if ":" in kind:
                bank = kind.split(":", 1)[1].strip().lower() or bank
            return KorenetRailIsoAdapter(bic, bank=bank)
        return None

    def registered_channels(self) -> Dict[str, str]:
        return dict(self._bindings)
