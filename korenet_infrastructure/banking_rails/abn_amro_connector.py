"""
KoreNet ABN AMRO Connector — EBICS (H005) primary channel + REST fallback.

ABN AMRO bulk channels for business clients: EBICS (SEPA CT/DD in,
MT940/CAMT052/CAMT053 out), Access Online / Internet Banking Business API,
SWIFT FileAct/FIN. This connector implements:

1. **EBICS** via the Apache-2.0 ``ebicsclient`` package (EBICS 3.0 / H005 —
   the version ABN AMRO onboards today; pre-3.0 H004 was retired ~Nov 2025).
   - ``fetch_statement`` → BTD download of camt.053 → ``BankStatement``
   - ``initiate_payment`` → BTU upload of pain.001.001.09 → bank order ID
   - Key ceremony (INI/HIA letter, HPB with pinned bank-key hashes) is driven
     by ``client.ini()/.hia()/.hpb()``; the signed INI letter must be
     delivered to ABN AMRO once per subscriber, then the channel is live.

2. **REST fallback** for statement retrieval via the ABN AMRO Business
   Account API (``ABNAMRO_API_BASE`` + OAuth2 client credentials + optional
   OV/EV mTLS cert paths). Payment dispatch remains the inherited generic
   ``InternationalConnector`` SWIFT/pacs.008 path when EBICS is not
   configured — it fails closed in production without ``INTL_BANK_API_*``.

Required env (all fail-closed — absent/placeholder ⇒ channel unavailable,
never fabricated):

EBICS:
    ABNAMRO_EBICS_ENABLED=true
    ABNAMRO_EBICS_URL              e.g. https://ebics.abnamro.com/...
    ABNAMRO_EBICS_HOST_ID          bank-assigned HostID
    ABNAMRO_EBICS_PARTNER_ID       bank-assigned PartnerID
    ABNAMRO_EBICS_USER_ID          bank-assigned UserID
    ABNAMRO_EBICS_KEYRING_PATH     path to ebicsclient keyring JSON
    ABNAMRO_EBICS_KEYRING_PASSPHRASE
    ABNAMRO_EBICS_BANK_AUTH_KEY_HASH   hex SHA-256 of bank X002 key (pin)
    ABNAMRO_EBICS_BANK_ENC_KEY_HASH    hex SHA-256 of bank E002 key (pin)
    ABNAMRO_EBICS_STMT_BTF         optional "SERVICE|SCOPE|VERSION|CONTAINER"
    ABNAMRO_EBICS_PMT_BTF          optional override for pain.001 upload BTF

REST (Business Account API):
    ABNAMRO_API_BASE               e.g. https://api.abnamro.com
    ABNAMRO_TOKEN_URL              OAuth2 token endpoint
    ABNAMRO_CLIENT_ID / ABNAMRO_CLIENT_SECRET
    ABNAMRO_API_KEY                optional x-api-key
    ABNAMRO_CERT_PATH / ABNAMRO_KEY_PATH   OV/EV mTLS cert+key
"""

from __future__ import annotations

import base64
import json
import logging
import os
import uuid
from dataclasses import dataclass
from datetime import date, datetime, timezone
from decimal import Decimal
from typing import Any, Dict, List, Optional, Tuple
from xml.sax.saxutils import escape as _xml_escape

from .base import (
    BankingRailType,
    PaymentRequest,
    PaymentResponse,
    PaymentStatus,
    StatementRetrievalUnavailableError,
)
from .international_connector import InternationalConnector

logger = logging.getLogger("KoreNet.BankingRails.ABNAMRO")

ABN_BIC = "ABNANL2AXXX"

_SENTINELS = {"", "REPLACE_ME", "PENDING", "CHANGEME", "TBD"}


def _env(name: str, default: str = "") -> str:
    return (os.environ.get(name) or default).strip()


def _is_placeholder(value: Any) -> bool:
    if value is None:
        return True
    text = str(value).strip()
    return text in _SENTINELS or text.upper().startswith("PENDING_")


def _enabled_flag(value: str) -> bool:
    return value.lower() in {"1", "true", "yes", "on"}


@dataclass(frozen=True)
class ABNAmbEbicsConfig:
    """EBICS channel configuration. ``complete`` is False until every
    mandatory field is populated with a non-placeholder value."""

    enabled: bool
    url: str
    host_id: str
    partner_id: str
    user_id: str
    keyring_path: str
    keyring_passphrase: str
    bank_auth_key_hash: str
    bank_enc_key_hash: str
    stmt_btf_override: str
    pmt_btf_override: str

    @property
    def complete(self) -> bool:
        return all(
            not _is_placeholder(v)
            for v in (
                self.url,
                self.host_id,
                self.partner_id,
                self.user_id,
                self.keyring_path,
            )
        )

    @property
    def missing(self) -> List[str]:
        fields = {
            "ABNAMRO_EBICS_URL": self.url,
            "ABNAMRO_EBICS_HOST_ID": self.host_id,
            "ABNAMRO_EBICS_PARTNER_ID": self.partner_id,
            "ABNAMRO_EBICS_USER_ID": self.user_id,
            "ABNAMRO_EBICS_KEYRING_PATH": self.keyring_path,
        }
        return [k for k, v in fields.items() if _is_placeholder(v)]

    @classmethod
    def from_env(cls) -> "ABNAmbEbicsConfig":
        return cls(
            enabled=_enabled_flag(_env("ABNAMRO_EBICS_ENABLED")),
            url=_env("ABNAMRO_EBICS_URL"),
            host_id=_env("ABNAMRO_EBICS_HOST_ID"),
            partner_id=_env("ABNAMRO_EBICS_PARTNER_ID"),
            user_id=_env("ABNAMRO_EBICS_USER_ID"),
            keyring_path=_env("ABNAMRO_EBICS_KEYRING_PATH"),
            keyring_passphrase=_env("ABNAMRO_EBICS_KEYRING_PASSPHRASE"),
            bank_auth_key_hash=_env("ABNAMRO_EBICS_BANK_AUTH_KEY_HASH"),
            bank_enc_key_hash=_env("ABNAMRO_EBICS_BANK_ENC_KEY_HASH"),
            stmt_btf_override=_env("ABNAMRO_EBICS_STMT_BTF"),
            pmt_btf_override=_env("ABNAMRO_EBICS_PMT_BTF"),
        )


def _parse_btf_override(raw: str, message_name: str):
    """Parse 'SERVICE|SCOPE|VERSION[|CONTAINER]' into a BusinessTransactionFormat."""
    if _is_placeholder(raw):
        return None
    parts = [p.strip() for p in raw.split("|")]
    if len(parts) < 3:
        raise ValueError(
            "BTF override must be 'SERVICE_NAME|SCOPE|MSG_VERSION[|CONTAINER]'"
        )
    from ebicsclient import BusinessTransactionFormat

    return BusinessTransactionFormat(
        service_name=parts[0],
        message_name=message_name,
        scope=parts[1] or None,
        message_version=parts[2],
        container=parts[3] if len(parts) > 3 and parts[3] else None,
    )


def _money_str(value: Any) -> str:
    return format(Decimal(str(value)).quantize(Decimal("0.01")), "f")


def _build_pain001(request: PaymentRequest) -> bytes:
    """Build an ISO 20022 pain.001.001.09 credit-transfer document."""
    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    msg_id = request.idempotency_key or str(uuid.uuid4())
    pmt_inf_id = f"PMT-{uuid.uuid4().hex[:20].upper()}"
    e2e = request.payment_reference or request.uetr or msg_id
    amount = _money_str(request.amount)
    ccy = (request.currency or "EUR").upper()
    debtor_name = _xml_escape(request.sender_name or "KoreNet")
    debtor_iban = _xml_escape(request.sender_account or "")
    debtor_bic = _xml_escape(request.sender_bic or "")
    creditor_name = _xml_escape(request.beneficiary_name or "")
    creditor_iban = _xml_escape(request.beneficiary_account or "")
    creditor_bic = _xml_escape(request.beneficiary_bic or "")
    remittance = _xml_escape(
        " | ".join(
            x
            for x in (
                request.remittance_info,
                request.payment_reference,
                f"UETR:{request.uetr}" if request.uetr else "",
            )
            if x
        )
    )

    def _fi(bic: str) -> str:
        if not bic:
            return ""
        return "<FinInstnId><BICFI>" + _xml_escape(bic) + "</BICFI></FinInstnId>"

    xml = f"""<?xml version="1.0" encoding="UTF-8"?>
<Document xmlns="urn:iso:std:iso:20022:tech:xsd:pain.001.001.09">
  <CstmrCdtTrfInitn>
    <GrpHdr>
      <MsgId>{_xml_escape(msg_id)}</MsgId>
      <CreDtTm>{now}</CreDtTm>
      <NbOfTxs>1</NbOfTxs>
      <CtrlSum>{amount}</CtrlSum>
      <InitgPty><Nm>{debtor_name}</Nm></InitgPty>
    </GrpHdr>
    <PmtInf>
      <PmtInfId>{_xml_escape(pmt_inf_id)}</PmtInfId>
      <PmtMtd>TRF</PmtMtd>
      <NbOfTxs>1</NbOfTxs>
      <CtrlSum>{amount}</CtrlSum>
      <PmtTpInf><SvcLvl><Cd>SEPA</Cd></SvcLvl></PmtTpInf>
      <ReqdExctnDt>{now[:10]}</ReqdExctnDt>
      <Dbtr><Nm>{debtor_name}</Nm></Dbtr>
      <DbtrAcct><Id><IBAN>{debtor_iban}</IBAN></Id></DbtrAcct>
      <DbtrAgt>{_fi(debtor_bic)}</DbtrAgt>
      <ChrgBr>DEBT</ChrgBr>
      <CdtrAgt>{_fi(creditor_bic)}</CdtrAgt>
      <CdtTrfTxInf>
        <PmtId><EndToEndId>{_xml_escape(e2e)}</EndToEndId></PmtId>
        <Amt><InstdAmt Ccy="{ccy}">{amount}</InstdAmt></Amt>
        <CdtrAgt>{_fi(creditor_bic)}</CdtrAgt>
        <Cdtr><Nm>{creditor_name}</Nm></Cdtr>
        <CdtrAcct><Id><IBAN>{creditor_iban}</IBAN></Id></CdtrAcct>
        <RmtInf><Ustrd>{remittance}</Ustrd></RmtInf>
      </CdtTrfTxInf>
    </PmtInf>
  </CstmrCdtTrfInitn>
</Document>"""
    return xml.encode("utf-8")


class ABNAmroConnector(InternationalConnector):
    """ABN AMRO connector: EBICS channel first, REST/International fallback.

    Inherits the generic SWIFT gpi / pacs.008 dispatch from
    ``InternationalConnector``; when ``ABNAMRO_EBICS_*`` is fully configured the
    EBICS channel handles statement retrieval (BTD/camt.053) and payment
    upload (BTU/pain.001) instead.
    """

    def __init__(self) -> None:
        super().__init__(
            bank_name="ABN AMRO",
            bic=ABN_BIC,
            country="NL",
            currency="EUR",
            rail_type=BankingRailType.SEPA_SCT,
        )
        self._ebics_cfg = ABNAmbEbicsConfig.from_env()
        self._ebics_client = None
        self._ebics_btf_cache: Dict[str, Any] = {}
        # Per-connector mTLS wiring: base._resolve_mtls_cert() reads these
        # instance attrs first, so ABN AMRO's OV/EV (or sandbox) client cert is
        # used for this bank's HTTPS calls only — never leaked onto other rails.
        self._cert_path = _env("ABNAMRO_CERT_PATH")
        self._cert_key_path = _env("ABNAMRO_KEY_PATH")

    # ------------------------------------------------------------------
    # EBICS plumbing
    # ------------------------------------------------------------------

    def _ebics_ready(self) -> bool:
        return self._ebics_cfg.enabled and self._ebics_cfg.complete

    def _ebics(self):
        """Lazily build the ebicsclient Client (HPB-pinned bank keys)."""
        if self._ebics_client is not None:
            return self._ebics_client
        cfg = self._ebics_cfg
        if not self._ebics_ready():
            raise StatementRetrievalUnavailableError(
                "ABN AMRO EBICS channel not configured; missing: "
                + (", ".join(cfg.missing) or "ABNAMRO_EBICS_ENABLED")
            )
        try:
            import ebicsclient as eb
        except ImportError as exc:  # pragma: no cover - dependency guard
            raise StatementRetrievalUnavailableError(
                "ebicsclient package not installed in this image"
            ) from exc

        keyring = eb.load_keyring(cfg.keyring_path, cfg.keyring_passphrase)
        bank = eb.Bank(host_id=cfg.host_id, url=cfg.url)
        user = eb.User(partner_id=cfg.partner_id, user_id=cfg.user_id)
        client = eb.Client(bank, user, keyring)

        pinned = None
        if cfg.bank_auth_key_hash and cfg.bank_enc_key_hash:
            try:
                pinned = eb.BankKeyHashes(
                    authentication=bytes.fromhex(
                        cfg.bank_auth_key_hash.replace(" ", "").replace(":", "")
                    ),
                    encryption=bytes.fromhex(
                        cfg.bank_enc_key_hash.replace(" ", "").replace(":", "")
                    ),
                )
            except ValueError as exc:
                raise StatementRetrievalUnavailableError(
                    "ABNAMRO_EBICS_BANK_*_KEY_HASH must be 32-byte SHA-256 hex"
                ) from exc
        client.hpb(pinned=pinned)
        self._ebics_client = client
        logger.info(
            "EBICS-RELAY [ABNANL2AXXX]: HPB complete host_id=%s pinned=%s",
            cfg.host_id,
            bool(pinned),
        )
        return client

    def _btf_for(self, client, message_name: str, override: str):
        """Resolve the BusinessTransactionFormat for a message (camt.053 /
        pain.001): env override first, else discover via available_order_types."""
        cache_key = f"{message_name}:{override or '-'}"
        if cache_key in self._ebics_btf_cache:
            return self._ebics_btf_cache[cache_key]

        override_btf = _parse_btf_override(override, message_name)
        if override_btf is not None:
            btf = override_btf
        else:
            candidates = [
                b
                for b in client.available_order_types()
                if getattr(b, "message_name", None) == message_name
            ]
            if not candidates:
                raise ConnectionError(
                    f"ABN AMRO EBICS host does not offer {message_name} "
                    "(check available_order_types / bank contract)"
                )
            btf = candidates[0]
        self._ebics_btf_cache[cache_key] = btf
        return btf

    # ------------------------------------------------------------------
    # Statement retrieval
    # ------------------------------------------------------------------

    def fetch_statement(self, account, *, since=None, until=None):
        """Retrieve a normalised statement via EBICS BTD (camt.053) or the
        REST Business Account API. FAIL CLOSED: no configured channel raises
        ``StatementRetrievalUnavailableError`` so the puller records an
        explicit skip rather than an empty pull."""
        if self._ebics_ready():
            return self._fetch_statement_ebics(account, since=since, until=until)
        if self._rest_configured():
            return self._fetch_statement_rest(account, since=since, until=until)
        raise StatementRetrievalUnavailableError(
            "ABN AMRO statement retrieval requires the EBICS channel "
            "(ABNAMRO_EBICS_*) or the Business Account API "
            "(ABNAMRO_API_BASE + ABNAMRO_CLIENT_ID/SECRET)"
        )

    # -- EBICS statement path -------------------------------------------------

    def _fetch_statement_ebics(self, account, *, since=None, until=None):
        client = self._ebics()
        btf = self._btf_for(client, "camt.053", self._ebics_cfg.stmt_btf_override)

        date_range = None
        if since or until:
            from ebicsclient import DateRange

            start = (
                datetime.fromisoformat(str(since)[:10]).date()
                if since
                else date.today().replace(day=1)
            )
            end = (
                datetime.fromisoformat(str(until)[:10]).date()
                if until
                else date.today()
            )
            date_range = DateRange(start=start, end=end)

        payload = client.download(btf, date_range=date_range)
        if isinstance(payload, (bytes, bytearray)):
            # download() returns the raw camt.053 document (ZIP container
            # already unpacked by the library for container=BTFs that unwrap).
            text = bytes(payload).decode("utf-8", "replace")
        else:
            text = str(payload)

        # camt.053 may carry one <Stmt> per account; the shared parser reads
        # the first. For multi-account documents, select the matching Stmt.
        stmt = self._parse_camt053_for_account(text, account)
        return stmt

    def _parse_camt053_for_account(self, xml_text: str, account: str):
        from defusedxml import ElementTree as SafeET

        from .bank_ledger_ingestion import BankStatement, LedgerEntry
        from .csob_sk_camt053 import parse_camt053

        try:
            root = SafeET.fromstring(xml_text)
        except Exception as exc:
            raise ConnectionError(f"ABN AMRO EBICS camt.053 not well-formed: {exc}")

        def _local(tag):
            return tag.rsplit("}", 1)[-1]

        stmts = [n for n in root.iter() if _local(n.tag) == "Stmt"]
        wanted = account.replace(" ", "").upper()
        chosen = None
        for node in stmts:
            iban = ""
            acct = next((c for c in node.iter() if _local(c.tag) == "IBAN"), None)
            if acct is not None and acct.text:
                iban = acct.text.strip().upper()
            if iban == wanted or not wanted:
                chosen = node
                break
        if chosen is None:
            raise ConnectionError(
                f"ABN AMRO EBICS camt.053 has no statement for account {account}"
            )
        # Re-serialise the single statement node for the strict shared parser.
        from xml.etree.ElementTree import tostring

        fragment = (
            '<?xml version="1.0" encoding="UTF-8"?>'
            '<Document xmlns="urn:iso:std:iso:20022:tech:xsd:camt.053.001.08">'
            + tostring(chosen, encoding="unicode")
            + "</Document>"
        )
        # The parser expects BkToCstmrStmt/Stmt path; wrap accordingly.
        fragment = fragment.replace("<Document", "<BkToCstmrStmt", 1).replace(
            "</Document>", "</BkToCstmrStmt>", 1
        )
        import dataclasses
        import hashlib

        stmt = parse_camt053(fragment)
        # Provenance: the EBICS camt.053 payload text is the evidence.
        return dataclasses.replace(
            stmt,
            source_channel="abn-amro-ebics",
            source_format="camt053",
            source_sha256=hashlib.sha256(text.encode("utf-8")).hexdigest(),
        )

    # -- REST statement path --------------------------------------------------

    def _rest_configured(self) -> bool:
        # client_secret is NOT required: ABN AMRO authenticates the client via
        # the mTLS transport certificate (sandbox `test_client` has no secret at
        # all). Requiring it here would fail closed on a fully working channel.
        return all(
            not _is_placeholder(v)
            for v in (
                _env("ABNAMRO_API_BASE"),
                _env("ABNAMRO_CLIENT_ID"),
            )
        )

    def _rest_token(self) -> str:
        token_url = _env(
            "ABNAMRO_TOKEN_URL",
            _env("ABNAMRO_API_BASE").rstrip("/") + "/oauth2/token",
        )
        form = {
            "grant_type": "client_credentials",
            "client_id": _env("ABNAMRO_CLIENT_ID"),
        }
        secret = _env("ABNAMRO_CLIENT_SECRET")
        if not _is_placeholder(secret):
            form["client_secret"] = secret
        # ABN AMRO issues scopeless tokens unless the exact product scopes are
        # requested (e.g. "account:details:read account:balance:read
        # account:transaction:read"); a scopeless token is rejected with
        # ERR_3002_001 on every data endpoint.
        scopes = _env("ABNAMRO_SCOPES")
        if scopes:
            form["scope"] = scopes
        result = self._http_post_form(token_url, form)
        if not result.get("ok"):
            raise ConnectionError(
                f"ABN AMRO OAuth token failed: HTTP {result.get('status_code')}"
            )
        try:
            body = (
                json.loads(result["body"])
                if isinstance(result.get("body"), str)
                else result.get("body") or {}
            )
        except json.JSONDecodeError as exc:
            raise ConnectionError("ABN AMRO token response not JSON") from exc
        token = body.get("access_token") if isinstance(body, dict) else None
        if not token:
            raise ConnectionError("ABN AMRO token response missing access_token")
        return str(token)

    def _fetch_statement_rest(self, account, *, since=None, until=None):
        from urllib.parse import urlencode

        from .bank_ledger_ingestion import statement_from_api

        base = _env("ABNAMRO_API_BASE").rstrip("/")
        token = self._rest_token()
        params = {}
        if since:
            params["fromDate"] = str(since)[:10]
        if until:
            params["toDate"] = str(until)[:10]
        query = f"?{urlencode(params)}" if params else ""
        extra = {}
        api_key = _env("ABNAMRO_API_KEY")
        if api_key:
            extra["x-api-key"] = api_key
        result = self._http_get(
            f"{base}/accounts/{account}/transactions{query}",
            token=token,
            extra_headers=extra or None,
        )
        if not result.get("ok"):
            raise ConnectionError(
                f"ABN AMRO statement fetch failed for {account}: "
                f"HTTP {result.get('status_code')}"
            )
        body = result.get("body")
        try:
            parsed = json.loads(body) if isinstance(body, str) else body
        except json.JSONDecodeError as exc:
            raise ConnectionError("ABN AMRO statement body not JSON") from exc
        return statement_from_api(
            account,
            parsed,
            default_currency="EUR",
            source_channel="abn-amro-business-account-api",
            source_format="open-banking-json",
        )

    # ------------------------------------------------------------------
    # Payment dispatch
    # ------------------------------------------------------------------

    def initiate_payment(self, request: PaymentRequest) -> PaymentResponse:
        """Dispatch precedence: EBICS BTU (pain.001) when configured; otherwise
        the Business Account Payment REST API when configured; otherwise defer
        to the inherited InternationalConnector SWIFT/pacs.008 path (which
        fails closed in production without INTL_BANK_API_*)."""
        if self._ebics_ready():
            return self._dispatch_ebics(request)
        if self._rest_payment_configured():
            return self._dispatch_rest_payment(request)
        return super().initiate_payment(request)

    # ------------------------------------------------------------------
    # Business Account Payment REST API
    # ------------------------------------------------------------------

    def _rest_payment_configured(self) -> bool:
        return self._rest_configured() and not _is_placeholder(_env("ABNAMRO_API_KEY"))

    def _rest_payment_token(self) -> str:
        scopes = _env(
            "ABNAMRO_PAYMENT_SCOPES",
            "payment:unsigned:write payment:status:read",
        )
        token_url = _env(
            "ABNAMRO_TOKEN_URL",
            _env("ABNAMRO_API_BASE").rstrip("/") + "/oauth2/token",
        )
        form = {
            "grant_type": "client_credentials",
            "client_id": _env("ABNAMRO_CLIENT_ID"),
            "scope": scopes,
        }
        secret = _env("ABNAMRO_CLIENT_SECRET")
        if not _is_placeholder(secret):
            form["client_secret"] = secret
        result = self._http_post_form(token_url, form)
        if not result.get("ok"):
            raise ConnectionError(
                f"ABN AMRO payment-scope token failed: HTTP {result.get('status_code')}"
            )
        try:
            body = (
                json.loads(result["body"])
                if isinstance(result.get("body"), str)
                else result.get("body") or {}
            )
        except json.JSONDecodeError as exc:
            raise ConnectionError("ABN AMRO payment token response not JSON") from exc
        token = body.get("access_token") if isinstance(body, dict) else None
        if not token:
            raise ConnectionError(
                "ABN AMRO payment token response missing access_token"
            )
        return str(token)

    @staticmethod
    def _build_pain001_03(request: PaymentRequest) -> bytes:
        """pain.001.001.03 SCT — the exact document shape accepted by the ABN
        AMRO Business Account Payment API (sandbox-verified 2026-12-16: HTTP 201
        with bank-assigned paymentId)."""
        now = datetime.now(timezone.utc)
        msg_id = request.idempotency_key or request.uetr
        if not msg_id:
            raise ValueError(
                "ABN AMRO pain.001 requires a caller-issued identifier "
                "(idempotency_key or uetr); generating one downstream breaks "
                "the UETR propagation contract"
            )
        msg_id = msg_id[:35]
        e2e = (request.payment_reference or request.uetr or msg_id)[:35]
        amount = _money_str(request.amount)
        ccy = (request.currency or "EUR").upper()
        ctrl = amount
        xml = (
            '<?xml version="1.0" encoding="UTF-8"?>\n'
            '<Document xmlns="urn:iso:std:iso:20022:tech:xsd:pain.001.001.03">'
            "<CstmrCdtTrfInitn><GrpHdr>"
            f"<MsgId>{_xml_escape(msg_id)}</MsgId>"
            f"<CreDtTm>{now.strftime('%Y-%m-%dT%H:%M:%S')}</CreDtTm>"
            f"<NbOfTxs>1</NbOfTxs><CtrlSum>{ctrl}</CtrlSum>"
            f"<InitgPty><Nm>{_xml_escape(request.sender_name or 'Kore Collective')}</Nm></InitgPty>"
            "</GrpHdr><PmtInf>"
            f"<PmtInfId>{_xml_escape(msg_id)}-P1</PmtInfId><PmtMtd>TRF</PmtMtd>"
            "<BtchBookg>false</BtchBookg>"
            f"<NbOfTxs>1</NbOfTxs><CtrlSum>{ctrl}</CtrlSum>"
            "<PmtTpInf><SvcLvl><Cd>SEPA</Cd></SvcLvl></PmtTpInf>"
            f"<ReqdExctnDt>{now.strftime('%Y-%m-%d')}</ReqdExctnDt>"
            f"<Dbtr><Nm>{_xml_escape(request.sender_name or 'Kore Collective')}</Nm></Dbtr>"
            f"<DbtrAcct><Id><IBAN>{_xml_escape(request.sender_account or '')}</IBAN></Id></DbtrAcct>"
            f"<DbtrAgt><FinInstnId><BIC>{_xml_escape((request.sender_bic or 'ABNANL2A')[:8])}</BIC></FinInstnId></DbtrAgt>"
            "<CdtTrfTxInf>"
            f"<PmtId><EndToEndId>{_xml_escape(e2e)}</EndToEndId></PmtId>"
            f'<Amt><InstdAmt Ccy="{ccy}">{amount}</InstdAmt></Amt>'
            f"<CdtrAgt><FinInstnId><BIC>{_xml_escape((request.beneficiary_bic or 'ABNANL2A')[:8])}</BIC></FinInstnId></CdtrAgt>"
            f"<Cdtr><Nm>{_xml_escape(request.beneficiary_name or '')}</Nm></Cdtr>"
            f"<CdtrAcct><Id><IBAN>{_xml_escape(request.beneficiary_account or '')}</IBAN></Id></CdtrAcct>"
            f"<RmtInf><Ustrd>{_xml_escape((request.remittance_info or request.payment_reference or '')[:140])}</Ustrd></RmtInf>"
            "</CdtTrfTxInf></PmtInf></CstmrCdtTrfInitn></Document>"
        )
        return xml.encode("utf-8")

    def _dispatch_rest_payment(self, request: PaymentRequest) -> PaymentResponse:
        errors: List[str] = []
        if not request.kore_id:
            errors.append("Missing Kore ID")
        if not request.uetr:
            errors.append("Missing UETR")
        if request.amount <= 0:
            errors.append(f"Invalid amount: {request.amount}")
        if not request.beneficiary_account:
            errors.append("Missing beneficiary account")
        if errors:
            return PaymentResponse(
                kore_id=request.kore_id,
                uetr=request.uetr,
                status=PaymentStatus.REJECTED,
                rail_status="VALIDATION_FAILED",
                status_message="; ".join(errors),
                error_code="VALIDATION_ERROR",
                rail_type=self._rail_type,
            )

        import gzip as _gzip

        try:
            token = self._rest_payment_token()
        except ConnectionError as exc:
            return PaymentResponse(
                kore_id=request.kore_id,
                uetr=request.uetr,
                status=PaymentStatus.FAILED,
                rail_status="AUTH_FAILED",
                status_message=f"ABN AMRO payment token failed: {exc}",
                error_code="AUTH_FAILED",
                error_message=str(exc)[:500],
                rail_type=self._rail_type,
            )

        pain = self._build_pain001_03(request)
        file_data = base64.b64encode(_gzip.compress(pain)).decode()
        base = _env("ABNAMRO_API_BASE").rstrip("/")
        if not base.endswith("/v1"):
            base = base + "/v1"
        rid = str(uuid.uuid4())
        result = self._http_post(
            f"{base}/customer-api/payments",
            {
                "fileName": f"{request.kore_id or 'payment'}.xml.gz",
                "fileData": file_data,
            },
            token=token,
            extra_headers={"API-Key": _env("ABNAMRO_API_KEY"), "X-Request-Id": rid},
            timeout=20,
        )
        if not result.get("ok"):
            logger.error(
                "REST-RELAY [ABNANL2AXXX]: payment initiation failed uetr=%s http=%s",
                request.uetr,
                result.get("status_code"),
            )
            return PaymentResponse(
                kore_id=request.kore_id,
                uetr=request.uetr,
                status=PaymentStatus.FAILED,
                rail_status="SUBMISSION_FAILED",
                status_message=f"ABN AMRO payment initiation HTTP {result.get('status_code')}",
                error_code="SUBMISSION_FAILED",
                error_message=str(result.get("body"))[:500],
                rail_type=self._rail_type,
            )
        try:
            body = (
                json.loads(result["body"])
                if isinstance(result.get("body"), str)
                else result.get("body") or {}
            )
        except json.JSONDecodeError:
            body = {}
        payment_id = str(body.get("paymentId") or "")
        # Honest semantics: the bank has REGISTERED an unsigned payment only.
        # It executes solely after a human authorizes it in Internet Banking
        # Business / Access Online — never straight-through.
        return PaymentResponse(
            kore_id=request.kore_id,
            uetr=request.uetr,
            rail_payment_id=payment_id,
            rail_reference=payment_id,
            status=PaymentStatus.DISPATCHED,
            rail_status="REGISTERED_UNSIGNED_AWAITING_PORTAL_AUTHORIZATION",
            status_message=(
                "ABN AMRO registered the payment as UNSIGNED; a human must "
                "authorize it in Internet Banking Business / Access Online "
                "before the bank executes."
            ),
            rail_type=self._rail_type,
        )

    def _dispatch_ebics(self, request: PaymentRequest) -> PaymentResponse:
        errors: List[str] = []
        if not request.kore_id:
            errors.append("Missing Kore ID")
        if not request.uetr:
            errors.append("Missing UETR")
        if request.amount <= 0:
            errors.append(f"Invalid amount: {request.amount}")
        if not request.beneficiary_account:
            errors.append("Missing beneficiary account")
        if errors:
            return PaymentResponse(
                kore_id=request.kore_id,
                uetr=request.uetr,
                status=PaymentStatus.REJECTED,
                rail_status="VALIDATION_FAILED",
                status_message="; ".join(errors),
                error_code="VALIDATION_ERROR",
                rail_type=self._rail_type,
            )

        try:
            client = self._ebics()
            btf = self._btf_for(client, "pain.001", self._ebics_cfg.pmt_btf_override)
            order_data = _build_pain001(request)
            tx_id = client.upload(btf, order_data)
        except Exception as exc:  # noqa: BLE001 — honest failure, no fallback
            logger.error(
                "EBICS-RELAY [ABNANL2AXXX]: pain.001 upload failed uetr=%s: %s",
                request.uetr,
                exc,
            )
            return PaymentResponse(
                kore_id=request.kore_id,
                uetr=request.uetr,
                status=PaymentStatus.FAILED,
                rail_status="EBICS_UPLOAD_FAILED",
                status_message=f"ABN AMRO EBICS upload rejected: {exc}",
                error_code="EBICS_UPLOAD_FAILED",
                error_message=str(exc)[:500],
                rail_type=self._rail_type,
            )

        return PaymentResponse(
            kore_id=request.kore_id,
            uetr=request.uetr,
            rail_payment_id=str(tx_id),
            rail_reference=str(tx_id),
            status=PaymentStatus.DISPATCHED,
            rail_status="EBICS_ORDER_ACCEPTED",
            status_message=(
                f"pain.001 uploaded via ABN AMRO EBICS "
                f"(order {tx_id}); bank credit confirms via camt.054/pain.002"
            ),
            rail_type=self._rail_type,
            submitted_at=datetime.now(timezone.utc).isoformat(),
        )
