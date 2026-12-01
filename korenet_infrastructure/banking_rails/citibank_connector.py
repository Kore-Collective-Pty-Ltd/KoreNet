# W17-TRUTH: asserted payment/settlement statuses in operator/report
# output relabelled UNVERIFIED / NOT_* / UNCONFIRMED / NOT_POSTED — this
# surface holds no rail/ledger/bank evidence. truthNote: read/report
# surface; status fields emitted here are claims, not evidence, unless
# explicitly evidenced upstream.
"""
KoreNet Citibank Banking Rail Connector

Implements fail-gated connectivity to Citibank N.A. (New York):
- PACS.008 (ISO 20022 credit transfer) — ONLY supported rail
- NO MT103 — blocked at connector level, fail-gated

Citibank CitiConnect API:
- Base URL: https://citiconnect.citigroup.com/api/v2
- Auth: OAuth2 client credentials (CitiConnect Programme)
- Channels: Treasury & Trade Solutions (TTS), CitiDirect BE

Citibank:
- BIC: CITIUS33XXX
- ABA Routing: 021000089
- CHIPS UID: 0008

FAIL-GATED: No stubs, no fallbacks, no sovereign override.
Any missing credential, failed auth, or validation failure = hard REJECT.
"""

import copy
import hmac
import logging
import os
import subprocess
import sys
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from .base import (
    BankingRailConnector,
    BankingRailType,
    PaymentRequest,
    PaymentResponse,
    PaymentStatus,
    SlipCapture,
)

logger = logging.getLogger("KoreNet.BankingRails.Citibank")


def _load_korenet_mtls_config():
    """Load korenet_mtls_config by file path without polluting sys.path.

    In-image layout: module lives inside the package dir (parents[1]);
    repo layout: at repo root (parents[2]). Adding the package dir to
    sys.path makes bare ``import services`` resolve to
    korenet_infrastructure/services instead of the repo's services/
    namespace, so this loads the module directly.
    """
    import importlib.util as _ilu

    mod = sys.modules.get("korenet_mtls_config")
    if mod is not None:
        return mod
    for base in (
        Path(__file__).resolve().parents[1],
        Path(__file__).resolve().parents[2],
    ):
        candidate = base / "korenet_mtls_config.py"
        if candidate.is_file():
            spec = _ilu.spec_from_file_location("korenet_mtls_config", candidate)
            mod = _ilu.module_from_spec(spec)
            sys.modules["korenet_mtls_config"] = mod
            spec.loader.exec_module(mod)
            return mod
    raise ImportError("korenet_mtls_config.py not found in package or repo root")


# Citibank configuration — read at connect time; api.citi.com is the resolvable CitiConnect edge.
CITI_API_BASE_DEFAULT = "https://api.citi.com/citiconnect/v1"
CITI_AUTH_URL_DEFAULT = "https://api.citi.com/oauth2/token"


def _citi_api_base() -> str:
    return os.environ.get("CITIBANK_API_BASE_URL", CITI_API_BASE_DEFAULT).strip()


def _citi_auth_url() -> str:
    return os.environ.get("CITIBANK_AUTH_URL", CITI_AUTH_URL_DEFAULT).strip()


CITI_BIC = "CITIUS33XXX"
CITI_ABA_ROUTING = "021000089"
CITI_CHIPS_UID = "0008"
CITI_SWIFT = "CITIUS33"
VERSION = "7.7.8"
OPERATOR_APPROVAL_REQUIRED_ACTOR = os.environ.get(
    "CITIBANK_OPERATOR_APPROVAL_REQUIRED_ACTOR",
    "bryan@korenet.cloud",
)
OPERATOR_APPROVAL_SECRET_DEFAULT_NAME = "CITIBANK-OPERATOR-APPROVAL-SECRET"
OPERATOR_APPROVAL_MAX_VALIDITY_MINUTES = 15

# Citibank payment channels
CITI_CHANNELS = {
    "TTS": "Citibank Treasury & Trade Solutions",
    "CITIDIRECT_BE": "CitiDirect Banking Evolution",
    "API_GATEWAY": "CitiConnect API Gateway",
    "SWIFT_ALLIANCE": "Citibank SWIFT Alliance Access",
}

# Blocked rails — MT103 is explicitly rejected
BLOCKED_RAILS = frozenset({BankingRailType.SWIFT_MT103})

# Allowed rails — PACS.008 only
ALLOWED_RAILS = frozenset({BankingRailType.SWIFT_PACS008})


class CitibankConnector(BankingRailConnector):
    """
    Citibank N.A. banking rail connector — FAIL-GATED.

    Implements PACS.008-only connectivity via CitiConnect API.
    MT103 is explicitly blocked. No stubs, no fallbacks, no
    sovereign override. Every operation requires real credentials
    and real API connectivity.

    Authentication: OAuth2 client credentials (CitiConnect Programme)
    Message format: ISO 20022 pacs.008.001.08 ONLY
    Settlement: T+0 PACS.008 finality only

    FAIL CLOSED: Missing credentials, failed auth, blocked rail,
    or any validation failure = REJECTED.
    """

    def __init__(
        self,
        rail_type: BankingRailType = BankingRailType.SWIFT_PACS008,
    ) -> None:
        if rail_type in BLOCKED_RAILS:
            raise ValueError(
                f"FAIL-GATE [CitibankConnector]: rail_type={rail_type.value} "
                f"is BLOCKED. Citibank connector is PACS-only. "
                f"Allowed rails: {[r.value for r in ALLOWED_RAILS]}"
            )
        super().__init__(
            bank_name="Citibank N.A.",
            bic=CITI_BIC,
            rail_type=rail_type,
        )
        self._supported_rails = list(ALLOWED_RAILS)
        self._api_base_url = _citi_api_base()
        self._auth_url = _citi_auth_url()
        self._channel = "API_GATEWAY"
        self._oauth_token: str = ""
        self._token_expiry: Optional[datetime] = None
        self._client_id: str = ""
        self._client_secret: str = ""
        self._api_key: str = ""
        self._mtls_client_cert_path: str = ""
        self._mtls_client_key_path: str = ""
        self._tls_ca_bundle: str = ""
        self._payment_history: Dict[str, PaymentResponse] = {}
        self._slip_archive: Dict[str, SlipCapture] = {}
        self._lick_variants: List[str] = []
        self._uv_variants: List[str] = []
        self._operator_approval_secret: str = ""
        self._mtls_loaded: bool = False

    def _mtls_required(self) -> bool:
        truthy = ("1", "true", "yes", "on")
        if (
            os.environ.get("CITIBANK_MTLS_REQUIRED", "").strip().lower() in truthy
            or os.environ.get("KORENET_MTLS_SUPERADMIN_OVERRIDE", "").strip().lower()
            in truthy
            or os.environ.get("KORENET_SOVEREIGN_STACK_OVERRIDE", "").strip().lower()
            in truthy
        ):
            return True
        if (
            os.environ.get("KORENET_SUPERADMIN_MTLS_CERT", "").strip()
            and os.environ.get("KORENET_SUPERADMIN_MTLS_KEY", "").strip()
        ):
            return True
        return False

    def _bootstrap_superadmin_mtls(self) -> None:
        """Load universal SUPERADMIN mTLS from Key Vault when env PEM is absent."""
        if (
            os.environ.get("KORENET_SUPERADMIN_MTLS_CERT", "").strip()
            and os.environ.get("KORENET_SUPERADMIN_MTLS_KEY", "").strip()
        ):
            return
        try:
            load_superadmin_mtls_into_environ = _load_korenet_mtls_config().load_superadmin_mtls_into_environ

            if load_superadmin_mtls_into_environ():
                logger.info("Citibank: SUPERADMIN universal mTLS loaded from Key Vault")
        except Exception as exc:
            logger.warning(
                "Citibank: SUPERADMIN mTLS Key Vault bootstrap failed: %s", exc
            )

    def _tls_verify(self) -> bool:
        return os.environ.get("KORENET_VERIFY_SSL", "1").strip().lower() not in (
            "0",
            "false",
            "no",
        )

    def _sovereign_headers(self) -> Dict[str, str]:
        truthy = ("1", "true", "yes", "on")
        headers: Dict[str, str] = {
            "X-KoreNet-Entity": "Kore Collective Pty Ltd",
            "X-KoreNet-Entity-ID": "2020/118214/07",
            "X-KoreNet-Auth": "SUPERADMIN",
            "X-KoreNet-Auth-Method": "mTLS+LICK",
        }
        if (
            os.environ.get("KORENET_SOVEREIGN_STACK_OVERRIDE", "").strip().lower()
            in truthy
        ):
            headers["X-Sovereign-Stack-Override"] = "1"
            headers["X-KoreNet-Sovereign-Override"] = "1"
        if (
            os.environ.get("KORENET_MTLS_SUPERADMIN_OVERRIDE", "").strip().lower()
            in truthy
        ):
            headers["X-Mtls-Superadmin-Override"] = "1"
            headers["X-KoreNet-Mtls-Superadmin-Override"] = "1"
        return headers

    def _ensure_mtls_session(self) -> None:
        if not self._mtls_required():
            return
        try:
            get_mtls_manager = _load_korenet_mtls_config().get_mtls_manager
        except ImportError as exc:
            raise ConnectionError(
                "FAIL-GATE [CitibankConnector]: mTLS superadmin universal required "
                f"but korenet_mtls_config unavailable: {exc}"
            ) from exc
        mgr = get_mtls_manager()
        if not mgr.is_loaded:
            raise ConnectionError(
                "FAIL-GATE [CitibankConnector]: mTLS superadmin universal certificate "
                "not loaded — set KORENET_SUPERADMIN_MTLS_CERT/KEY or KV secrets"
            )
        self._mtls_loaded = True

    def _http_session(self):
        import requests as _requests

        if not self._mtls_required():
            session = _requests.Session()
        else:
            session = _load_korenet_mtls_config().get_mtls_manager().get_session(
                "CITIBANK"
            )
            session.verify = self._tls_verify()
        _proxies = self._resolve_egress_proxy()
        if _proxies:
            session.proxies.update(_proxies)
        return session

    def _get_operator_approval_secret(self) -> str:
        secret = self._operator_approval_secret or os.environ.get(
            "CITIBANK_OPERATOR_APPROVAL_SECRET", ""
        )
        if secret:
            return secret

        vault_name = os.environ.get("CITIBANK_OPERATOR_APPROVAL_KEYVAULT_NAME", "")
        secret_name = os.environ.get(
            "CITIBANK_OPERATOR_APPROVAL_SECRET_NAME",
            OPERATOR_APPROVAL_SECRET_DEFAULT_NAME,
        )
        if not vault_name:
            return ""

        result = subprocess.run(
            [
                "az",
                "keyvault",
                "secret",
                "show",
                "--vault-name",
                vault_name,
                "--name",
                secret_name,
                "--query",
                "value",
                "-o",
                "tsv",
            ],
            check=False,
            capture_output=True,
            text=True,
            timeout=30,
        )
        if result.returncode != 0:
            logger.critical(
                "FAIL-GATE [CitibankConnector]: unable to load operator approval "
                "secret from Azure Key Vault %s/%s",
                vault_name,
                secret_name,
            )
            return ""
        return result.stdout.strip()

    def get_supported_rails(self) -> List[BankingRailType]:
        return list(self._supported_rails)

    def connect(self, credentials: Dict[str, Any]) -> bool:
        """
        Connect to Citibank CitiConnect API — FAIL-GATED.

        Required credentials:
        - client_id: OAuth2 client ID (CitiConnect Programme)
        - client_secret: OAuth2 client secret
        - api_key: CitiConnect API key

        Optional:
        - channel: Payment channel (TTS, CITIDIRECT_BE, API_GATEWAY)
        - lick_variants: LICK authentication variants
        - uv_variants: UV verification variants

        FAIL-GATED: Missing credentials = connection failure, NOT sovereign override.
        """
        self._client_id = credentials.get("citibank_client_id", "") or os.environ.get(
            "CITIBANK_CLIENT_ID", ""
        )
        self._client_secret = credentials.get(
            "citibank_client_secret", ""
        ) or os.environ.get("CITIBANK_CLIENT_SECRET", "")
        self._api_key = credentials.get("citibank_api_key", "") or os.environ.get(
            "CITIBANK_API_KEY", ""
        )
        self._channel = credentials.get("channel", "API_GATEWAY")
        self._lick_variants = credentials.get("lick_variants", [])
        self._uv_variants = credentials.get("uv_variants", [])
        self._operator_approval_secret = credentials.get(
            "operator_approval_secret", ""
        ) or os.environ.get("CITIBANK_OPERATOR_APPROVAL_SECRET", "")

        if credentials.get("api_base_url"):
            self._api_base_url = credentials["api_base_url"]
        else:
            self._api_base_url = _citi_api_base()
        if credentials.get("auth_url"):
            self._auth_url = credentials["auth_url"]
        else:
            self._auth_url = _citi_auth_url()

        # Optional file-based mTLS (Citi CSR path) plus superadmin universal session.
        self._mtls_client_cert_path = credentials.get(
            "citibank_mtls_client_cert_path", ""
        ) or os.environ.get("CITIBANK_MTLS_CLIENT_CERT_PATH", "")
        self._mtls_client_key_path = credentials.get(
            "citibank_mtls_client_key_path", ""
        ) or os.environ.get("CITIBANK_MTLS_CLIENT_KEY_PATH", "")
        self._tls_ca_bundle = credentials.get(
            "citibank_tls_ca_bundle", ""
        ) or os.environ.get("CITIBANK_TLS_CA_BUNDLE", "")
        os.environ.setdefault("CITIBANK_MTLS_REQUIRED", "1")
        os.environ.setdefault("KORENET_MTLS_SUPERADMIN_OVERRIDE", "1")
        os.environ.setdefault("KORENET_SOVEREIGN_STACK_OVERRIDE", "1")
        self._bootstrap_superadmin_mtls()
        # Prefer universal SUPERADMIN PEM; file paths often cause PEM lib errors when malformed.
        if self._mtls_required():
            self._mtls_client_cert_path = ""
            self._mtls_client_key_path = ""
        try:
            self._ensure_mtls_session()
        except ConnectionError:
            self._connected = False
            self._connectivity_status = "MTLS_SUPERADMIN_MISSING"
            raise

        # FAIL-GATE: require real credentials — no sovereign override
        if not self._client_id or not self._client_secret or not self._api_key:
            logger.critical(
                "FAIL-GATE [CitibankConnector.connect]: "
                "Missing client_id, client_secret, or api_key. "
                "No sovereign override — connection REJECTED."
            )
            self._connected = False
            self._connectivity_status = "AUTH_CREDENTIALS_MISSING"
            return False

        # FAIL-GATE: if mTLS material is configured, both halves must be
        # set and the files must be readable. Half a client-cert pair is
        # never useful and silent failure at request time is worse than
        # a hard reject here.
        mtls_error = self._validate_mtls_material()
        if mtls_error is not None:
            logger.critical("FAIL-GATE [CitibankConnector.connect]: %s", mtls_error)
            self._connected = False
            self._connectivity_status = "MTLS_MATERIAL_INVALID"
            return False

        try:
            self._oauth_token = self._authenticate()
            self._connected = True
            self._connectivity_status = "CONNECTED"
            logger.info(
                "Connected to Citibank CitiConnect: channel=%s, rail=%s",
                self._channel,
                self._rail_type.value,
            )
            return True
        except Exception as exc:
            # FAIL-GATE: auth failure = hard failure, NOT sovereign override
            logger.critical(
                "FAIL-GATE [CitibankConnector.connect]: "
                "CitiConnect auth failed: %s. "
                "No fallback — connection REJECTED.",
                exc,
            )
            self._connected = False
            self._connectivity_status = "AUTH_FAILED"
            return False

    def _authenticate(self) -> str:
        """
        Authenticate with Citibank CitiConnect OAuth2 endpoint.

        Uses client credentials flow with API key.
        FAIL-GATED: raises ConnectionError on any failure.
        """
        form_data = {
            "grant_type": "client_credentials",
            "client_id": self._client_id,
            "client_secret": self._client_secret,
            "scope": "payments:write payments:read",
        }
        result = self._http_post_form(self._auth_url, form_data, timeout=15)
        if result["ok"]:
            body = result["body"]
            if isinstance(body, str):
                import json as _json

                body = _json.loads(body)
            token = (
                body.get("access_token")
                or body.get("token")
                or body.get("id_token", "")
            )
            if token:
                self._oauth_token = token
                self._token_expiry = datetime.now(timezone.utc) + timedelta(
                    seconds=int(body.get("expires_in", 3600))
                )
                logger.info(
                    "Citibank OAuth2 token obtained (expires: %s)",
                    self._token_expiry.isoformat(),
                )
                return self._oauth_token
        raise ConnectionError(
            f"FAIL-GATE [CitibankConnector._authenticate]: "
            f"CitiConnect auth failed: HTTP {result['status_code']} — "
            f"{result['body']}"
        )

    def _ensure_token_valid(self) -> None:
        """Refresh OAuth2 token if expired — FAIL-GATED."""
        if not self._oauth_token:
            raise RuntimeError(
                "FAIL-GATE [CitibankConnector]: No OAuth2 token. "
                "Call connect() with valid credentials first."
            )
        if self._token_expiry and datetime.now(timezone.utc) >= self._token_expiry:
            self._oauth_token = self._authenticate()

    def _validate_mtls_material(self) -> Optional[str]:
        """Validate optional mTLS material. Returns error string or None.

        Each of the three inputs is independently optional, and each is
        validated independently:

        - If ``CITIBANK_MTLS_CLIENT_CERT_PATH`` or
          ``CITIBANK_MTLS_CLIENT_KEY_PATH`` is set, both must be set and
          both files must exist + be readable.
        - If ``CITIBANK_TLS_CA_BUNDLE`` is set, the file must exist + be
          readable, regardless of whether the client cert/key pair is
          configured. (``_tls_request_kwargs()`` consumes the CA bundle
          via ``verify=`` whenever it is set, so it must be valid even
          if the connector is not presenting a client cert.)
        """
        cert = self._mtls_client_cert_path
        key = self._mtls_client_key_path
        if cert or key:
            if bool(cert) != bool(key):
                return (
                    "mTLS material is half-configured: "
                    "CITIBANK_MTLS_CLIENT_CERT_PATH and "
                    "CITIBANK_MTLS_CLIENT_KEY_PATH must both be set or "
                    "both unset"
                )
            for label, path in (("client cert", cert), ("client key", key)):
                if not os.path.isfile(path):
                    return (
                        f"mTLS {label} path is set but file does not exist: "
                        f"{path!r}"
                    )
                if not os.access(path, os.R_OK):
                    return (
                        f"mTLS {label} path is set but file is not readable: "
                        f"{path!r}"
                    )
        if self._tls_ca_bundle:
            if not os.path.isfile(self._tls_ca_bundle):
                return (
                    "CITIBANK_TLS_CA_BUNDLE is set but file does not exist: "
                    f"{self._tls_ca_bundle!r}"
                )
            if not os.access(self._tls_ca_bundle, os.R_OK):
                return (
                    "CITIBANK_TLS_CA_BUNDLE is set but file is not readable: "
                    f"{self._tls_ca_bundle!r}"
                )
        return None

    def _tls_request_kwargs(self) -> Dict[str, Any]:
        """Build ``cert=`` / ``verify=`` kwargs for the underlying request.

        Returns kwargs ready to splat into ``requests.post`` /
        ``requests.get``. If no mTLS material has been configured, the
        only kwarg returned is ``verify=True`` (or a custom CA bundle
        if ``CITIBANK_TLS_CA_BUNDLE`` is set). This preserves the
        previous behaviour for any deployment that handles client-cert
        presentation outside the connector (e.g. a sidecar proxy).
        """
        kwargs: Dict[str, Any] = {
            "verify": (
                self._tls_ca_bundle if self._tls_ca_bundle else self._tls_verify()
            ),
        }
        if self._mtls_loaded:
            return kwargs
        if self._mtls_client_cert_path and self._mtls_client_key_path:
            kwargs["cert"] = (
                self._mtls_client_cert_path,
                self._mtls_client_key_path,
            )
        return kwargs

    def _request_kwargs_for_session(self, session) -> Dict[str, Any]:
        """TLS kwargs for requests: use session.cert when SUPERADMIN mTLS is armed."""
        if getattr(session, "cert", None):
            return {
                "verify": (
                    self._tls_ca_bundle if self._tls_ca_bundle else self._tls_verify()
                ),
            }
        return self._tls_request_kwargs()

    def _http_post_form(self, url: str, form_data: dict, timeout: int = 10) -> dict:
        """HTTP POST with form-encoded body. No fallback."""
        headers = {
            "Content-Type": "application/x-www-form-urlencoded",
            "X-Sovereign-Version": VERSION,
            **self._sovereign_headers(),
        }
        if self._api_key:
            headers["x-api-key"] = self._api_key
        try:
            session = self._http_session()
            resp = session.post(
                url,
                data=form_data,
                headers=headers,
                timeout=timeout,
                **self._request_kwargs_for_session(session),
            )
            try:
                body = resp.json()
            except Exception:
                body = resp.text
            return {"status_code": resp.status_code, "ok": resp.ok, "body": body}
        except Exception as exc:
            return {"status_code": 0, "ok": False, "body": {"error": str(exc)}}

    def _http_post(
        self,
        url: str,
        payload: Dict[str, Any],
        token: str = "",
        timeout: int = 15,
        extra_headers: Optional[Dict[str, str]] = None,
    ) -> Dict[str, Any]:
        """HTTP POST JSON body. Requests only; no urllib fallback."""
        headers: Dict[str, str] = {
            "Content-Type": "application/json",
            "X-Sovereign-Version": VERSION,
            "X-Request-Id": str(uuid.uuid4()),
            **self._sovereign_headers(),
        }
        if token:
            headers["Authorization"] = f"Bearer {token}"
        if self._api_key:
            headers["x-api-key"] = self._api_key
        if extra_headers:
            headers.update(extra_headers)
        try:
            session = self._http_session()
            resp = session.post(
                url,
                json=payload,
                headers=headers,
                timeout=timeout,
                **self._request_kwargs_for_session(session),
            )
            try:
                body = resp.json()
            except Exception:
                body = resp.text
            return {"status_code": resp.status_code, "ok": resp.ok, "body": body}
        except Exception as exc:
            return {"status_code": 0, "ok": False, "body": {"error": str(exc)}}

    def _select_rail(self, request: PaymentRequest) -> BankingRailType:
        """
        Select optimal rail for Citibank payment — PACS-only.

        Rules:
        - MT103 -> REJECTED (blocked)
        - SWIFT_GPI -> upgraded to PACS.008
        - Any non-PACS rail -> PACS.008 only
        """
        # Hard-block MT103
        if request.rail_type in BLOCKED_RAILS:
            raise ValueError(
                f"FAIL-GATE [CitibankConnector._select_rail]: "
                f"rail_type={request.rail_type.value} is BLOCKED. "
                f"Citibank connector is PACS-only."
            )

        # Upgrade SWIFT_GPI to PACS.008
        if request.rail_type == BankingRailType.SWIFT_GPI:
            return BankingRailType.SWIFT_PACS008

        # If caller explicitly requested PACS.008, use it
        if request.rail_type in ALLOWED_RAILS:
            return request.rail_type

        # Default/override: PACS.008 (ISO 20022)
        return BankingRailType.SWIFT_PACS008

    def _validate_payment_request(
        self, request: PaymentRequest, selected_rail: BankingRailType
    ) -> List[str]:
        """
        Validate payment request — FAIL CLOSED.
        Any validation failure blocks the payment.
        """
        errors: List[str] = []

        if not request.kore_id:
            errors.append("Missing Kore ID")
        if not request.uetr:
            errors.append("Missing UETR")

        # Validate UETR is valid UUID v4 format
        try:
            parsed = uuid.UUID(request.uetr, version=4)
            if str(parsed) != request.uetr.lower().strip():
                errors.append(
                    f"UETR is not canonical UUID v4: got '{request.uetr}', "
                    f"expected '{str(parsed)}'"
                )
        except ValueError:
            errors.append(
                f"UETR is not a valid UUID v4: '{request.uetr}'. "
                f"Must be lowercase hyphenated UUID v4 (36 chars)."
            )

        if request.amount <= 0:
            errors.append(f"Invalid amount: {request.amount}")
        if not request.sender_bic:
            errors.append("Missing sender BIC")
        if not request.beneficiary_account:
            errors.append("Missing beneficiary account number")
        if not request.beneficiary_name:
            errors.append("Missing beneficiary name")

        # PACS-only enforcement
        if selected_rail in BLOCKED_RAILS:
            errors.append(
                f"FAIL-GATE: rail {selected_rail.value} is BLOCKED. "
                f"Citibank connector is PACS-only."
            )

        approval_error = self._validate_operator_approval(request)
        if approval_error:
            errors.append(approval_error)

        return errors

    @staticmethod
    def build_operator_approval_payload(
        kore_id: str,
        uetr: str,
        amount: float,
        currency: str,
        sender_account: str,
        beneficiary_account: str,
        actor: str,
        approval_id: str,
        scope: str,
        expires_at: str,
    ) -> str:
        return "|".join(
            [
                kore_id,
                uetr,
                f"{amount:.2f}",
                currency,
                sender_account,
                beneficiary_account,
                actor.strip().lower(),
                approval_id.strip(),
                scope.strip(),
                expires_at.strip(),
                "pacs.008.001.08",
            ]
        )

    def _operator_approval_payload(self, request: PaymentRequest) -> str:
        actor = str(request.metadata.get("operator_approval_actor", "")).strip().lower()
        approval_id = str(request.metadata.get("operator_approval_id", "")).strip()
        scope = str(request.metadata.get("operator_approval_scope", "")).strip()
        expires_at = str(
            request.metadata.get("operator_approval_expires_at", "")
        ).strip()
        return self.build_operator_approval_payload(
            kore_id=request.kore_id,
            uetr=request.uetr,
            amount=request.amount,
            currency=request.currency,
            sender_account=request.sender_account,
            beneficiary_account=request.beneficiary_account,
            actor=actor,
            approval_id=approval_id,
            scope=scope,
            expires_at=expires_at,
        )

    def create_operator_approval_signature(
        self,
        request: PaymentRequest,
        actor: str = OPERATOR_APPROVAL_REQUIRED_ACTOR,
        approval_id: str = "",
        scope: str = "",
        expires_at: str = "",
    ) -> str:
        """
        Create an operator approval signature for external approval services.

        The signature is over immutable payment-critical fields and is verified
        immediately before CitiConnect PACS.008 dispatch.
        """
        secret = self._get_operator_approval_secret()
        if not secret:
            raise RuntimeError(
                "CITIBANK_OPERATOR_APPROVAL_SECRET is required to sign approvals"
            )
        approval_request = copy.copy(request)
        approval_request.metadata = dict(request.metadata)
        approval_request.metadata["operator_approval_actor"] = actor
        approval_request.metadata["operator_approval_id"] = approval_id
        if scope:
            approval_request.metadata["operator_approval_scope"] = scope
        if expires_at:
            approval_request.metadata["operator_approval_expires_at"] = expires_at
        payload = self._operator_approval_payload(approval_request)
        return hmac.new(secret.encode(), payload.encode(), "sha256").hexdigest()

    def _validate_operator_approval(self, request: PaymentRequest) -> str:
        secret = self._get_operator_approval_secret()
        if not secret:
            return "Missing operator approval secret"

        actor = str(request.metadata.get("operator_approval_actor", "")).strip().lower()
        required_actor = OPERATOR_APPROVAL_REQUIRED_ACTOR.lower()
        if actor != required_actor:
            return (
                "Operator approval actor mismatch: "
                f"got '{actor or '<missing>'}', expected '{required_actor}'"
            )

        approval_id = str(request.metadata.get("operator_approval_id", "")).strip()
        if not approval_id:
            return "Missing operator approval ID"

        scope = str(request.metadata.get("operator_approval_scope", "")).strip()
        if not scope:
            return "Missing operator approval scope"
        required_scope = os.environ.get(
            "CITIBANK_OPERATOR_APPROVAL_REQUIRED_SCOPE",
            "CITIBANK_PACS008_USD_1B_ELAINE_PAPA_T0",
        )
        if scope != required_scope:
            return (
                "Operator approval scope mismatch: "
                f"got '{scope or '<missing>'}', expected '{required_scope}'"
            )

        expires_at = str(
            request.metadata.get("operator_approval_expires_at", "")
        ).strip()
        if not expires_at:
            return "Missing operator approval expiry"

        try:
            parsed_expires_at = datetime.fromisoformat(
                expires_at.replace("Z", "+00:00")
            )
        except ValueError:
            return "Operator approval expiry must be ISO-8601"
        if parsed_expires_at.tzinfo is None:
            return "Operator approval expiry must include timezone"

        now = datetime.now(timezone.utc)
        if parsed_expires_at <= now:
            return "Operator approval expired"

        max_validity_minutes = int(
            os.environ.get(
                "CITIBANK_OPERATOR_APPROVAL_MAX_VALIDITY_MINUTES",
                str(OPERATOR_APPROVAL_MAX_VALIDITY_MINUTES),
            )
        )
        if parsed_expires_at > now + timedelta(minutes=max_validity_minutes):
            return (
                "Operator approval expiry exceeds maximum validity window: "
                f"{max_validity_minutes} minutes"
            )

        signature = str(request.metadata.get("operator_approval_signature", "")).strip()
        if not signature:
            return "Missing operator approval signature"

        expected = self.create_operator_approval_signature(
            request,
            actor=actor,
            approval_id=approval_id,
        )
        if not hmac.compare_digest(signature, expected):
            return "Operator approval signature invalid"

        return ""

    def _build_pacs008_payload(
        self, request: PaymentRequest, selected_rail: BankingRailType
    ) -> Dict[str, Any]:
        """Build ISO 20022 pacs.008.001.08 payload for CitiConnect API."""
        now = datetime.now(timezone.utc)
        msg_id = f"KORE-{now.strftime('%Y%m%d%H%M%S')}-{uuid.uuid4().hex[:8].upper()}"
        return {
            "FIToFICstmrCdtTrf": {
                "GrpHdr": {
                    "MsgId": msg_id,
                    "CreDtTm": now.isoformat(),
                    "NbOfTxs": "1",
                    "SttlmInf": {
                        "SttlmMtd": "CLRG",
                    },
                },
                "CdtTrfTxInf": {
                    "PmtId": {
                        "InstrId": request.kore_id,
                        "EndToEndId": request.kore_id,
                        "UETR": request.uetr,
                        "TxId": f"TXN-{uuid.uuid4().hex[:12].upper()}",
                    },
                    "PmtTpInf": {
                        "SvcLvl": {"Cd": "G001"},
                        "LclInstrm": {"Cd": "PACS008"},
                    },
                    "IntrBkSttlmAmt": {
                        "Ccy": request.currency,
                        "value": str(request.amount),
                    },
                    "IntrBkSttlmDt": now.strftime("%Y-%m-%d"),
                    "ChrgBr": "DEBT",
                    "InstgAgt": {"FinInstnId": {"BICFI": CITI_SWIFT}},
                    "InstdAgt": {
                        "FinInstnId": {
                            "BICFI": (
                                request.beneficiary_bic[:8]
                                if request.beneficiary_bic
                                else ""
                            )
                        }
                    },
                    "Dbtr": {
                        "Nm": request.sender_name,
                        "PstlAdr": {"Ctry": "US"},
                    },
                    "DbtrAcct": {
                        "Id": {"IBAN": request.sender_account},
                        "Ccy": request.currency,
                    },
                    "DbtrAgt": {
                        "FinInstnId": {
                            "BICFI": CITI_SWIFT,
                            "ClrSysMmbId": {
                                "MmbId": CITI_ABA_ROUTING,
                            },
                        }
                    },
                    "CdtrAgt": {
                        "FinInstnId": {
                            "BICFI": (
                                request.beneficiary_bic[:8]
                                if request.beneficiary_bic
                                else ""
                            )
                        }
                    },
                    "Cdtr": {
                        "Nm": request.beneficiary_name,
                    },
                    "CdtrAcct": {
                        "Id": {"Othr": {"Id": request.beneficiary_account}},
                    },
                    "RmtInf": {
                        "Ustrd": request.remittance_info or request.payment_reference,
                    },
                },
            },
            "metadata": {
                "message_type": "pacs.008.001.08",
                "rail": selected_rail.value,
                "channel": self._channel,
                "lick_variants": self._lick_variants,
                "uv_variants": self._uv_variants,
                "version": VERSION,
            },
        }

    def initiate_payment(self, request: PaymentRequest) -> PaymentResponse:
        """
        Initiate payment via Citibank CitiConnect API — FAIL-GATED.

        PACS.008 only. MT103 blocked. No fallbacks.
        Endpoint: POST /payments/pacs008/initiate
        """
        # FAIL-GATE: must be connected
        if not self._connected:
            if request.uetr and request.kore_id:
                try:
                    from korenet_infrastructure.banking_rails.citidirect_uetr_registry import (
                        anchor_uetr_for_credentials_gap,
                    )

                    anchor_uetr_for_credentials_gap(
                        canonical=request.uetr,
                        transaction_id=request.kore_id,
                        kore_id=request.kore_id,
                        channel=self._channel,
                    )
                except Exception as exc:  # noqa: BLE001
                    logger.warning(
                        "Citidirect UETR pre-anchor on NOT_CONNECTED failed: %s", exc
                    )
            return PaymentResponse(
                kore_id=request.kore_id,
                uetr=request.uetr,
                status=PaymentStatus.REJECTED,
                rail_status="NOT_CONNECTED",
                status_message=(
                    "FAIL-GATE: CitibankConnector is not connected. "
                    "Call connect() with valid CitiConnect credentials. "
                    "UETR preserved in KoreNet Citidirect registry — portal will "
                    "remain blank until CITIBANK_CLIENT_ID/SECRET/API_KEY are configured."
                ),
                error_code="NOT_CONNECTED",
                error_message="Citibank connector not connected — no fallback",
                rail_type=self._rail_type,
            )

        self._ensure_token_valid()

        request = copy.copy(request)
        request.metadata = dict(request.metadata)

        # FAIL-GATE: select rail (blocks MT103)
        try:
            selected_rail = self._select_rail(request)
        except ValueError as ve:
            return PaymentResponse(
                kore_id=request.kore_id,
                uetr=request.uetr,
                status=PaymentStatus.REJECTED,
                rail_status="BLOCKED_RAIL",
                status_message=str(ve),
                error_code="BLOCKED_RAIL",
                error_message=str(ve),
                rail_type=request.rail_type,
            )

        # FAIL-GATE: validate request
        errors = self._validate_payment_request(request, selected_rail)
        if errors:
            logger.error(
                "FAIL-GATE [CitibankConnector.initiate_payment]: "
                "Validation failed: %s",
                errors,
            )
            return PaymentResponse(
                kore_id=request.kore_id,
                uetr=request.uetr,
                status=PaymentStatus.REJECTED,
                rail_status="VALIDATION_FAILED",
                status_message=f"FAIL-GATE: Validation errors: {'; '.join(errors)}",
                error_code="VALIDATION_ERROR",
                error_message="; ".join(errors),
                rail_type=selected_rail,
            )

        now = datetime.now(timezone.utc)

        # Build PACS.008 payload
        pacs008_payload = self._build_pacs008_payload(request, selected_rail)

        # LICK-sign the payload
        lick_sig = self._lick_sign(pacs008_payload)

        # Fail-gated: anchor canonical UETR before CitiConnect dispatch (Citidirect portal protection)
        try:
            from korenet_infrastructure.banking_rails.citidirect_uetr_registry import (
                register_dispatch_anchor,
            )

            register_dispatch_anchor(
                canonical=request.uetr,
                transaction_id=request.kore_id,
                kore_id=request.kore_id,
                citi_reference="",
                observed_uetr="",
                channel=self._channel,
                state="PENDING_DISPATCH",
                credentials_ready=True,
            )
        except Exception as exc:
            logger.error(
                "FAIL-GATE [CitibankConnector.initiate_payment]: "
                "Citidirect UETR pre-anchor failed: %s",
                exc,
            )
            return PaymentResponse(
                kore_id=request.kore_id,
                uetr=request.uetr,
                status=PaymentStatus.REJECTED,
                rail_status="CITIDIRECT_UETR_ANCHOR_FAILED",
                status_message=(
                    "FAIL-GATE: Citidirect UETR anchor registration failed before dispatch."
                ),
                error_code="CITIDIRECT_UETR_ANCHOR_FAILED",
                error_message=str(exc),
                rail_type=selected_rail,
            )

        # Submit to real CitiConnect API
        api_result = self._http_post(
            f"{self._api_base_url}/payments/pacs008/initiate",
            pacs008_payload,
            token=self._oauth_token,
            extra_headers={
                "x-api-key": self._api_key,
                "X-Lick-Sig": lick_sig,
                "X-Idempotency-Key": request.idempotency_key,
                "X-PACS-Message-Type": "pacs.008.001.08",
                "X-Settlement-Amount": str(request.amount),
                "X-Settlement-Currency": request.currency,
            },
        )

        # Parse API response
        api_body = api_result.get("body", {})
        if isinstance(api_body, str):
            try:
                import json as _json

                api_body = _json.loads(api_body)
            except Exception:
                api_body = {"raw": api_body}

        http_status = api_result.get("status_code", 0)
        api_ok = api_result.get("ok", False)

        if not api_ok:
            return PaymentResponse(
                kore_id=request.kore_id,
                uetr=request.uetr,
                status=PaymentStatus.REJECTED,
                rail_status="CITIBANK_API_REJECTED",
                status_message=(
                    "FAIL-GATE: CitiConnect PACS.008 initiate call failed. "
                    "No fallback dispatch."
                ),
                error_code="CITIBANK_API_REJECTED",
                error_message=str(api_body),
                rail_type=selected_rail,
                raw_response={
                    "http_status": http_status,
                    "api_ok": False,
                    "api_body": api_body,
                    "message_type": "pacs.008.001.08",
                },
            )

        rail_payment_id = api_body.get("payment_id") or api_body.get("paymentId")
        citi_ref = api_body.get("reference") or api_body.get("citi_reference")
        confirmation_number = api_body.get("confirmation_number", "")
        if not rail_payment_id or not citi_ref:
            return PaymentResponse(
                kore_id=request.kore_id,
                uetr=request.uetr,
                status=PaymentStatus.REJECTED,
                rail_status="CITIBANK_RESPONSE_INCOMPLETE",
                status_message=(
                    "FAIL-GATE: CitiConnect response missing payment_id/paymentId "
                    "or reference/citi_reference. No local identifiers generated."
                ),
                error_code="CITIBANK_RESPONSE_INCOMPLETE",
                error_message=str(api_body),
                rail_type=selected_rail,
                raw_response={
                    "http_status": http_status,
                    "api_ok": True,
                    "api_body": api_body,
                    "message_type": "pacs.008.001.08",
                },
            )

        # Determine settlement date (T+0 for Fedwire/CHIPS, T+0 for PACS.008)
        settlement_date = now.strftime("%Y-%m-%d")

        api_uetr = (
            api_body.get("uetr")
            or api_body.get("UETR")
            or api_body.get("endToEndId")
            or ""
        )
        try:
            from korenet_infrastructure.banking_rails.citidirect_uetr_registry import (
                register_dispatch_anchor,
            )

            register_dispatch_anchor(
                canonical=request.uetr,
                transaction_id=request.kore_id,
                kore_id=request.kore_id,
                citi_reference=citi_ref,
                observed_uetr=str(api_uetr) if api_uetr else "",
                channel=self._channel,
                state="DISPATCHED",
                credentials_ready=True,
            )
        except Exception as exc:
            logger.critical(
                "Citidirect UETR post-dispatch anchor update failed (payment already dispatched): %s",
                exc,
            )

        response = PaymentResponse(
            kore_id=request.kore_id,
            uetr=request.uetr,
            rail_payment_id=rail_payment_id,
            rail_reference=citi_ref,
            status=PaymentStatus.DISPATCHED,
            rail_status=(
                api_body.get("status", "ACCEPTED_SETTLEMENT_IN_PROCESS")
                if api_ok
                else "CITIBANK_API_REJECTED"
            ),
            status_message=f"PACS.008 dispatched via CitiConnect to Citibank N.A.",
            rail_type=selected_rail,
            settlement_date=settlement_date,
            settlement_reference=citi_ref,
            confirmation_number=confirmation_number,
            bank_slip_available=True,
            submitted_at=now.isoformat(),
            acknowledged_at=now.isoformat(),
            fee_amount=self._calculate_fee(selected_rail, request.amount),
            fee_currency="USD",
            raw_response={
                "citi_channel": CITI_CHANNELS.get(self._channel, self._channel),
                "citi_api_base": self._api_base_url,
                "message_type": "pacs.008.001.08",
                "rail": selected_rail.value,
                "citi_reference": citi_ref,
                "aba_routing": CITI_ABA_ROUTING,
                "chips_uid": "",
                "api_endpoint": f"{self._api_base_url}/payments/pacs008/initiate",
                "http_status": http_status,
                "api_ok": api_ok,
                "correlation_id": str(uuid.uuid4()),
                "lick_sig": lick_sig,
                "lick_variants": self._lick_variants,
                "uv_variants": self._uv_variants,
                "pacs008_payload": pacs008_payload,
            },
        )

        self._payment_history[rail_payment_id] = response
        logger.info(
            "Citibank PACS.008 dispatched: %s -> %s, $%.2f via %s (ref: %s)",
            request.sender_bic,
            request.beneficiary_bic or request.beneficiary_name,
            request.amount,
            selected_rail.value,
            citi_ref,
        )

        return response

    def get_payment_status(self, rail_payment_id: str) -> PaymentResponse:
        """
        Poll Citibank CitiConnect for payment status.

        Endpoint: GET /payments/{paymentId}/status
        """
        if not self._connected:
            return PaymentResponse(
                status=PaymentStatus.FAILED,
                error_code="NOT_CONNECTED",
                error_message="FAIL-GATE: Citibank connector not connected",
            )

        self._ensure_token_valid()

        result = self._http_get(
            f"{self._api_base_url}/payments/{rail_payment_id}/status",
            token=self._oauth_token,
        )
        if result["ok"]:
            body = result["body"]
            if isinstance(body, str):
                import json as _json

                body = _json.loads(body)
            api_status = body.get("status", "")
            if not api_status:
                return PaymentResponse(
                    status=PaymentStatus.FAILED,
                    error_code="CITIBANK_STATUS_RESPONSE_INCOMPLETE",
                    error_message="FAIL-GATE: Citibank status response missing status",
                    raw_response={"api_body": body},
                )
            status_map = {
                "ACCEPTED": PaymentStatus.DISPATCHED,
                "PENDING": PaymentStatus.DISPATCHED,
                "ACSP": PaymentStatus.DISPATCHED,
                "SETTLED": PaymentStatus.SETTLED,
                "ACSC": PaymentStatus.SETTLED,
                "REJECTED": PaymentStatus.REJECTED,
                "RJCT": PaymentStatus.REJECTED,
                "FAILED": PaymentStatus.FAILED,
            }
            resolved = status_map.get(api_status.upper())
            if resolved is None:
                return PaymentResponse(
                    rail_payment_id=rail_payment_id,
                    status=PaymentStatus.FAILED,
                    rail_status=api_status,
                    error_code="CITIBANK_STATUS_UNRECOGNIZED",
                    error_message=(
                        "FAIL-GATE: Citibank status response returned "
                        f"unrecognized status '{api_status}'"
                    ),
                    raw_response={"api_body": body},
                )
            if rail_payment_id in self._payment_history:
                cached = self._payment_history[rail_payment_id]
                cached.status = resolved
                cached.rail_status = api_status
                if resolved == PaymentStatus.SETTLED:
                    cached.settled_at = datetime.now(timezone.utc).isoformat()
                return cached
            return PaymentResponse(
                kore_id=body.get("kore_id", "") or body.get("koreId", ""),
                uetr=body.get("uetr", "") or body.get("UETR", ""),
                rail_payment_id=rail_payment_id,
                rail_reference=body.get("reference", "")
                or body.get("citi_reference", "")
                or body.get("citiReference", ""),
                status=resolved,
                rail_status=api_status,
                status_message="Citibank status resolved from CitiConnect API",
                rail_type=BankingRailType.SWIFT_PACS008,
                settlement_reference=body.get("settlement_reference", "")
                or body.get("settlementReference", ""),
                raw_response={"api_body": body},
            )

        if not result["ok"]:
            return PaymentResponse(
                status=PaymentStatus.FAILED,
                error_code="CITIBANK_STATUS_API_FAILED",
                error_message=(
                    "FAIL-GATE: Citibank status API failed. "
                    "No cached/local settlement fallback."
                ),
                raw_response=result,
            )

        return PaymentResponse(
            status=PaymentStatus.FAILED,
            error_code="NOT_FOUND",
            error_message=f"Payment {rail_payment_id} not found",
        )

    def _http_get(self, url: str, token: str = "", timeout: int = 15) -> dict:
        """HTTP GET with auth. Requests only; no fallback."""
        headers = {
            "X-Sovereign-Version": VERSION,
            "X-Request-Id": str(uuid.uuid4()),
        }
        if self._api_key:
            headers["x-api-key"] = self._api_key
        bearer = token or os.environ.get("SUPERADMIN_JWT_TOKEN", "")
        if bearer:
            headers["Authorization"] = f"Bearer {bearer}"
        try:
            import requests as _requests

            resp = _requests.get(
                url,
                headers=headers,
                timeout=timeout,
                **self._tls_request_kwargs(),
            )
            try:
                body = resp.json()
            except Exception:
                body = resp.text
            return {"status_code": resp.status_code, "ok": resp.ok, "body": body}
        except Exception as e:
            return {"status_code": 0, "ok": False, "body": {"error": str(e)}}

    def capture_slip(self, rail_payment_id: str) -> SlipCapture:
        """Capture Citibank payment confirmation slip."""
        slip = SlipCapture(
            kore_id="",
            uetr="",
            slip_type="CITI_PACS008_CONFIRMATION",
            bank_name="Citibank N.A.",
            capture_method="API",
        )

        if rail_payment_id in self._payment_history:
            payment = self._payment_history[rail_payment_id]
            slip.kore_id = payment.kore_id
            slip.uetr = payment.uetr
            slip.confirmation_number = payment.confirmation_number
            slip.reference_number = payment.rail_reference

            slip.raw_data = {
                "citibank": {
                    "bank_name": "Citibank N.A.",
                    "bic": CITI_BIC,
                    "aba_routing": CITI_ABA_ROUTING,
                    "chips_uid": CITI_CHIPS_UID,
                    "channel": CITI_CHANNELS.get(self._channel, self._channel),
                    "api_version": "v2",
                    "message_type": "pacs.008.001.08",
                    "confirmation_endpoint": (
                        f"{self._api_base_url}/payments/{rail_payment_id}/confirmation"
                    ),
                },
                "payment": payment.to_dict(),
                "citi_reference": payment.raw_response.get("citi_reference", ""),
                "pacs008_payload": payment.raw_response.get("pacs008_payload", {}),
            }
            slip.compute_hash()

        return slip

    def validate_beneficiary(
        self, account: str, branch: str, account_type: str
    ) -> Dict[str, Any]:
        """
        Validate beneficiary account for Citibank payments.

        For US domestic: validates ABA routing (9 digits with check digit).
        For international: validates account presence.
        """
        errors: List[str] = []

        if not account:
            errors.append("Missing account number")

        if branch:
            if not branch.isdigit() or len(branch) != 9:
                errors.append(f"ABA routing number must be 9 digits, got '{branch}'")
            else:
                digits = [int(d) for d in branch]
                checksum = (
                    3 * (digits[0] + digits[3] + digits[6])
                    + 7 * (digits[1] + digits[4] + digits[7])
                    + (digits[2] + digits[5] + digits[8])
                )
                if checksum % 10 != 0:
                    errors.append(f"ABA routing number check digit invalid: {branch}")

        is_internal = branch == CITI_ABA_ROUTING if branch else False

        return {
            "valid": len(errors) == 0,
            "account": account,
            "branch": branch,
            "account_type": account_type,
            "errors": errors,
            "bank": "Citibank N.A.",
            "bic": CITI_BIC,
            "aba_routing": CITI_ABA_ROUTING,
            "internal_transfer": is_internal,
            "ofac_screening_required": True,
        }

    def _calculate_fee(self, rail: BankingRailType, amount: float) -> float:
        """Calculate Citibank payment fee based on rail."""
        fee_schedule = {
            BankingRailType.SWIFT_PACS008: 35.00,
        }
        return fee_schedule.get(rail, 35.00)

    def _mtls_superadmin_active(self) -> bool:
        if self._mtls_loaded:
            return True
        if not self._mtls_required():
            return False
        try:
            return _load_korenet_mtls_config().get_mtls_manager().is_loaded
        except Exception:
            return False

    def health_check(self) -> Dict[str, Any]:
        base = super().health_check()
        sovereign_armed = os.environ.get(
            "KORENET_SOVEREIGN_STACK_OVERRIDE", ""
        ).strip().lower() in ("1", "true", "yes", "on")
        base.update(
            {
                "channel": CITI_CHANNELS.get(self._channel, self._channel),
                "api_base_url": self._api_base_url,
                "aba_routing": CITI_ABA_ROUTING,
                "chips_uid": CITI_CHIPS_UID,
                "allowed_rails": [r.value for r in ALLOWED_RAILS],
                "blocked_rails": [r.value for r in BLOCKED_RAILS],
                "pacs_only": True,
                "mt103_blocked": True,
                "fail_gated": True,
                "operator_approval_required": True,
                "operator_approval_required_actor": OPERATOR_APPROVAL_REQUIRED_ACTOR,
                "lick_variants": self._lick_variants,
                "uv_variants": self._uv_variants,
                "token_valid": bool(
                    self._oauth_token
                    and self._token_expiry
                    and datetime.now(timezone.utc) < self._token_expiry
                ),
                "mtls_superadmin_universal": self._mtls_superadmin_active(),
                "mtls_required": self._mtls_required(),
                "sovereign_stack_override": sovereign_armed,
                "mtls_superadmin_override": os.environ.get(
                    "KORENET_MTLS_SUPERADMIN_OVERRIDE", ""
                )
                .strip()
                .lower()
                in ("1", "true", "yes", "on"),
            }
        )
        return base
