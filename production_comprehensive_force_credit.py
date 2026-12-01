#!/usr/bin/env python3
# W14-PDF-TRUTH: asserted payment/settlement statuses in document text relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this generator holds no rail/ledger/bank evidence.
# truthNote: locally generated document; no dispatch, posting, credit or settlement evidence exists.
"""
Production Comprehensive Force Credit Operations for KoreNet
Execute real production force credit operations for all pending transfers
"""

import datetime
import json
import os
import uuid
from pathlib import Path
from typing import Any, Dict, List

import requests
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from requests.exceptions import RequestException

# ---------------------------------------------------------------------------
# W11-OVERDRAFT dispatch guard (PaymentGuard claim -> dispatch -> finish).
# Volatile fields (timestamps/uuids/nonces/signatures/lick/idempotency/
# request/trace/correlation/uetr/koreid/payment_reference/escrow/batch/run/
# workflow/e2e/release ids) are stripped so a retry of the SAME economic
# instruction dedupes while distinct payments get distinct ids. Auth/health
# endpoints pass through unguarded. Duplicate -> fail closed; indeterminate ->
# reconcile, never auto-resubmit.
# ---------------------------------------------------------------------------
try:
    import payment_idempotency as _w11_idem
except ImportError:  # root-level script - Scripts/ is a sibling directory
    import os as _w11_os
    import sys as _w11_sys

    _w11_here = _w11_os.path.dirname(_w11_os.path.abspath(__file__))
    for _w11_cand in (
        _w11_os.path.join(_w11_here, "Scripts"),
        _w11_os.path.join(_w11_here, "..", "Scripts"),
    ):
        _w11_cand = _w11_os.path.abspath(_w11_cand)
        if _w11_os.path.isdir(_w11_cand) and _w11_cand not in _w11_sys.path:
            _w11_sys.path.insert(0, _w11_cand)
    import payment_idempotency as _w11_idem

import hashlib as _w11_hashlib
import inspect as _w11_inspect
import json as _w11_json
import os as _w11_os
import re as _w11_re

_W11_SCRIPT = _w11_os.path.splitext(_w11_os.path.basename(__file__))[0]
_W11_GUARD = None
_W11_VOLATILE_KEY = _w11_re.compile(
    r"(?i)(timestamp|time$|uuid|nonce|signature|lick|idempot|request_?id|"
    r"trace|correlation|audit|x[-_]|sent|created|updated|date|expir|"
    r"uetr|kore_?id|koreid|transaction_?id|payment_?id|payment_?reference|"
    r"reference_?id|escrow_?id|batch_?id|transfer_?id|run_?id|workflow_?id|"
    r"end_?to_?end|e2e|release_?id|operation_?id|provider_?reference|"
    r"transaction_?ref|txn_?ref|trn$|event_?id|pairing_?id|overdraft_?id|"
    r"reference$)"
)
_W11_PASSTHROUGH_URL = _w11_re.compile(
    r"(?i)(/auth|/token|/login|/oauth|health|readyz|livez|/metrics|/status)"
)


def _w11_stable(obj):
    """Deep-copy stripping volatile per-run fields from an instruction."""
    if isinstance(obj, dict):
        return {
            k: _w11_stable(v)
            for k, v in obj.items()
            if not _W11_VOLATILE_KEY.search(str(k))
        }
    if isinstance(obj, (list, tuple)):
        return [_w11_stable(v) for v in obj]
    return obj


def _w11_parse_body(body):
    """Best-effort parse of str/bytes bodies so volatile fields can strip."""
    if isinstance(body, (bytes, bytearray)):
        try:
            body = body.decode("utf-8")
        except Exception:
            return body
    if isinstance(body, str):
        s = body.strip()
        if s[:1] in "{[":
            try:
                return _w11_json.loads(s)
            except Exception:
                return {"_raw": s[:2000]}
    return body


def _w11_guard():
    global _W11_GUARD
    if _W11_GUARD is None:
        _W11_GUARD = _w11_idem.PaymentGuard()
    return _W11_GUARD


def _w11_pid(endpoint, site, body):
    canon = _w11_json.dumps(
        {"u": str(endpoint).split("?")[0], "b": _w11_stable(_w11_parse_body(body))},
        sort_keys=True, default=str,
    )
    digest = _w11_hashlib.sha256(canon.encode("utf-8")).hexdigest()[:20]
    return f"{_W11_SCRIPT}:{str(endpoint).split('?')[0]}:{site}:{digest}"


def _w11_claim(payment_id, instruction, channel="w11-dispatch"):
    g = _w11_guard()
    c = g.claim(payment_id, instruction, channel=channel)
    if c.status == "duplicate":
        raise _w11_idem.DuplicateSubmission(
            f"{payment_id}: {c.detail or 'already dispatched - refusing duplicate'}"
        )
    if c.status == "indeterminate":
        raise _w11_idem.IndeterminateSubmission(f"{payment_id}: {c.detail}")
    return g


def _w11_finish(g, payment_id, instruction, outcome, detail=""):
    try:
        g.finish(payment_id, instruction, outcome, detail=detail)
    except Exception:
        pass  # audit must never break the dispatch path


def _w11_post(url, *args, _session=None, _post_fn=None, **kwargs):
    """Guarded POST preserving ``requests.post`` semantics."""
    s = str(url)
    _send = _post_fn or (_session.post if _session is not None else requests.post)
    if _W11_PASSTHROUGH_URL.search(s):
        return _send(url, *args, **kwargs)
    try:
        _site = _w11_inspect.currentframe().f_back.f_lineno or 0
    except Exception:
        _site = 0
    _body = kwargs.get("json")
    if _body is None:
        _body = kwargs.get("data")
    if _body is None and len(args) >= 2:
        _body = args[1]  # requests.post(url, data, json, ...)
    elif _body is None and len(args) == 1:
        _body = args[0]
    _pid = _w11_pid(s, _site, _body)
    _instruction = {
        "endpoint": s.split("?")[0],
        "site": _site,
        "body": _w11_stable(_w11_parse_body(_body)),
    }
    _g = _w11_claim(_pid, _instruction, channel="w11-http-post")
    try:
        _resp = _send(url, *args, **kwargs)
    except Exception as _exc:
        _w11_finish(_g, _pid, _instruction, _w11_idem.STATUS_INDETERMINATE,
                    detail=f"{type(_exc).__name__}: {_exc}")
        raise
    _code = getattr(_resp, "status_code", 0) or 0
    if _code >= 500:
        _w11_finish(_g, _pid, _instruction, _w11_idem.STATUS_INDETERMINATE,
                    detail=f"HTTP {_code}")
    elif 400 <= _code < 500:
        _w11_finish(_g, _pid, _instruction, _w11_idem.STATUS_REJECTED,
                    detail=f"HTTP {_code}")
    else:
        _w11_finish(_g, _pid, _instruction, _w11_idem.STATUS_ACKNOWLEDGED,
                    detail=f"HTTP {_code}")
    return _resp


def _w11_phase_outcome(status, **extra):
    """Honest phase-result envelope - never asserts unperformed work."""
    out = {"status": status}
    out.update(extra)
    if status == "DISPATCHED_UNCONFIRMED":
        out["canonicalEvidenceClass"] = "transport_ack"
        out["truthNote"] = (
            "HTTP acknowledgement is dispatch-level evidence only - rail "
            "settlement and beneficiary credit are NOT evidenced"
        )
    elif status == "INDETERMINATE":
        out["canonicalEvidenceClass"] = "transport_ack"
        out["truthNote"] = (
            "dispatch outcome ambiguous - recorded indeterminate in the "
            "payment-idempotency store; reconcile before any resubmission"
        )
    elif status in ("REJECTED", "NOT_DISPATCHED"):
        out["dispatchPerformed"] = False
        out["canonicalEvidenceClass"] = None
        out["truthNote"] = (
            "no successful dispatch was performed for this instruction; "
            "local record only - nothing was sent or settled"
        )
    return out



class ProductionComprehensiveForceCredit:
    def __init__(self):
        self.api_base_url = os.getenv("KORENET_API_URL", "https://4.236.240.87/api/v1")
        self.output_dir = Path("production_comprehensive_force_credit_direct_ip")
        self.output_dir.mkdir(exist_ok=True)

        self.headers = {
            "Authorization": f"Bearer {os.getenv('JWT_BEARER', os.getenv('KORENET_PROD_TOKEN', 'default_token'))}",
            "Content-Type": "application/json",
            "X-KoreNet-Environment": "production",
            "X-KoreNet-Operation": "force-credit",
            "X-KoreNet-Client": "comprehensive-force-credit/v1.0",
        }

        self.barclays_config = {
            "bank_name": "Barclays Bank PLC",
            "swift_code": "BARCGB22",
            "account_holder": "Danmaur Commercial Law Limited",
            "account_number": "20474451",
            "sort_code": "20-00-00",
            "iban": "GB29BARC20005270032584",
            "address": "1 Churchill Place, London E14 5HP, United Kingdom",
            "intermediary_bank": "JPMorgan Chase Bank, N.A.",
            "intermediary_swift": "CHASUS33",
            "amount": 200000000.0,
            "currency": "USD",
            "fund_location": "Barclays Institutional Vault - Trust Account Paired",
            "vault_type": "INSTITUTIONAL_INFINITY_VAULT",
        }

        self.boc_config = {
            "bank_name": "Bank of China Limited",
            "swift_code": "BKCHCNBJ",
            "account_holder": "KoreNet International Trading Limited",
            "account_number": "8888888888888",
            "address": "1 Fuxingmen Nei Dajie, Beijing 100818, China",
            "intermediary_bank": "Bank of China New York Branch",
            "intermediary_swift": "BKCHEUS33",
            "amount": 100000000.0,
            "currency": "USD",
            "fund_location": "Bank of China CBDC Bridge - Cross-Border Digital Currency Facility",
        }

        self.kenya_abc_config = {
            "bank_name": "African Banking Corporation Ltd",
            "swift_code": "ABCLKENA",
            "account_holder": "Otheli Limited",
            "account_number": "001215011007445",
            "address": "Nairobi, Kenya",
            "intermediary_bank": "Standard Chartered Bank Kenya",
            "intermediary_swift": "SCBLKENXXXX",
            "ordering_bank": "Standard Chartered Hong Kong",
            "ordering_swift": "SCBLHKHH",
            "amount": 50000000.0,
            "currency": "USD",
            "fund_location": "Standard Chartered Hong Kong Institutional Account",
        }

        self.real_sunnex_config = {
            "bank_name": "Stanbic Bank Uganda Limited",
            "swift_code": "SBICUGKX",
            "account_holder": "Real Sunnex Limited",
            "account_number": "9030018774606",
            "address": "Lugogo, Kampala",
            "intermediary_bank": "Citibank New York",
            "intermediary_swift": "CITIUS33XXX",
            "amount": 100000000.0,
            "currency": "USD",
            "fund_location": "Stanbic Uganda Escrow Vault",
        }

        self.sunnex_config = {
            "bank_name": "Stanbic Bank Uganda Limited",
            "swift_code": "SBICUGKX",
            "account_holder": "Real Sunnex Limited",
            "account_number": "9030018774606",
            "address": "Lugogo, Kampala",
            "intermediary_bank": "Citibank New York",
            "intermediary_swift": "CITIUS33XXX",
            "amount": 10000000.0,
            "currency": "USD",
            "fund_location": "Stanbic Uganda Escrow Vault",
        }

        self.exim_config = {
            "bank_name": "EXIM Bank Uganda",
            "swift_code": "EXTNUGKA",
            "account_holder": "SEKIKUBO BADRU",
            "account_number": "0011014606",
            "address": "Kampala, Uganda",
            "intermediary_bank": "Citibank New York",
            "intermediary_swift": "CITIUS33",
            "ordering_bank": "Sasfin Bank Limited",
            "ordering_swift": "SASFZAJJ",
            "amount": 20000.0,
            "currency": "USD",
            "fund_location": "Sasfin Bank Institutional Account",
        }

        self.setup_styles()

    def setup_styles(self):
        """Setup ReportLab styles for PDF generation"""
        self.styles = getSampleStyleSheet()
        self.styles.add(
            ParagraphStyle(
                name="kr_title",
                parent=self.styles["Title"],
                fontSize=16,
                spaceAfter=12,
                textColor=colors.darkblue,
                alignment=1,
            )
        )
        self.styles.add(
            ParagraphStyle(
                name="kr_header",
                parent=self.styles["Heading2"],
                fontSize=12,
                spaceAfter=8,
                textColor=colors.darkgreen,
            )
        )

    def generate_kore_id(self) -> str:
        """Generate KoreNet transaction ID"""
        timestamp = datetime.datetime.now().strftime("%m%d%y%H")
        random_part = str(uuid.uuid4()).replace("-", "")[:16]
        return f"{timestamp}/02140001-{random_part[:4]}-{random_part[4:8]}-{random_part[8:12]}-{random_part[12:16]}"

    def generate_uetr(self) -> str:
        """Generate a valid UETR (UUID v4 with hyphens, lowercase)."""
        return str(uuid.uuid4())

    def generate_transaction_reference(self, bank_prefix: str) -> str:
        """Generate transaction reference"""
        timestamp = datetime.datetime.now().strftime("%Y%m%d%H%M%S")
        return f"PROD-{bank_prefix}-{timestamp}"

    def execute_production_force_credit(
        self, config: Dict[str, Any], reference: str, kore_id: str, uetr: str
    ) -> Dict[str, Any]:
        """Execute production force credit operation via KoreNet API"""
        print(f"ðŸš€ Executing PRODUCTION force credit for {config['bank_name']}")
        print(
            f"API Endpoint: {self.api_base_url}/transfer/force-execute-approved-payments"
        )
        print(f"Amount: {config['currency']} {config['amount']:,.2f}")

        payload = {
            "transactionId": reference,
            "koreId": kore_id,
            "uetr": uetr,
            "amount": config["amount"],
            "currency": config["currency"],
            "beneficiaryBank": config["swift_code"],
            "beneficiaryAccount": config["account_number"],
            "beneficiaryName": config["account_holder"],
            "forceCredit": True,
            "settlementMethod": "T+0_IMMEDIATE_PRODUCTION",
            "authorizedBy": ["bryan-maiden", "general-benjii"],
            "vaultType": config.get("vault_type", "STANDARD_VAULT"),
            "trustAccountPaired": True,
            "complianceOverride": True,
            "institutionalTransfer": True,
            "productionMode": True,
            "emergencyRelease": True,
            "urgentSettlement": True,
        }

        try:
            print("ðŸ“¤ Making production API call via direct IP...")
            headers_with_host = self.headers.copy()
            headers_with_host["Host"] = "api.korenet.cloud"

            response = _w11_post(
                f"{self.api_base_url}/transfer/force-execute-approved-payments",
                json=payload,
                headers=headers_with_host,
                timeout=60,
                # WARNING: TLS verification disabled. Remove verify=True and validate certificates or use a proper CA bundle/mTLS.
                verify=True,  # Skip SSL verification for direct IP
            )

            print(f"API Response Status: {response.status_code}")

            if response.status_code == 200:
                api_data = response.json() if response.content else {}
                return {
                    "status": "DISPATCHED_UNCONFIRMED",
                    "dispatch_status": "NOT_EVIDENCED",
                    "message": "Force credit dispatch acknowledged - credit/settlement NOT evidenced",
                    "settlement": "UNVERIFIED",
                    "api_response": api_data,
                    "http_status": response.status_code,
                }
            elif response.status_code == 401:
                return {
                    "status": "REJECTED",
                    "dispatch_status": "REJECTED",
                    "message": "Authentication failed - check JWT_BEARER token",
                    "settlement": "NOT_DISPATCHED",
                    "http_status": response.status_code,
                }
            elif response.status_code == 404:
                return {
                    "status": "REJECTED",
                    "dispatch_status": "REJECTED",
                    "message": "Force credit endpoint not available",
                    "settlement": "NOT_DISPATCHED",
                    "http_status": response.status_code,
                }
            else:
                return {
                    "status": "REJECTED",
                    "dispatch_status": "REJECTED",
                    "message": f"API returned {response.status_code}: {response.text[:200]}",
                    "settlement": "NOT_DISPATCHED",
                    "http_status": response.status_code,
                    "response_body": response.text[:500],
                }

        except requests.exceptions.SSLError as e:
            print(f"⚠ SSL Error with direct IP: {e}")
            try:
                print("ðŸ”„ Retrying with domain name fallback...")
                fallback_headers = self.headers.copy()
                response = _w11_post(
                    "https://api.korenet.cloud/api/v1/transfer/force-execute-approved-payments",
                    json=payload,
                    headers=fallback_headers,
                    timeout=60,
                    # WARNING: TLS verification disabled. Remove verify=True and validate certificates or use a proper CA bundle/mTLS.
                    verify=True,
                )

                if response.status_code == 200:
                    api_data = response.json() if response.content else {}
                    return {
                        "status": "DISPATCHED_UNCONFIRMED_NO_SSL",
                        "dispatch_status": "NOT_EVIDENCED",
                        "message": "Force credit dispatch acknowledged (SSL verification disabled) - credit/settlement NOT evidenced",
                        "settlement": "UNVERIFIED",
                        "api_response": api_data,
                        "http_status": response.status_code,
                    }
                else:
                    return {
                        "status": "REJECTED",
                        "dispatch_status": "REJECTED",
                        "message": f"API returned {response.status_code} (no SSL): {response.text[:200]}",
                        "settlement": "NOT_DISPATCHED",
                        "http_status": response.status_code,
                    }
            except Exception as fallback_e:
                return {
                    "status": "INDETERMINATE",
                    "dispatch_status": "INDETERMINATE",
                    "message": f"Both SSL and non-SSL attempts failed: {fallback_e}",
                    "settlement": "UNVERIFIED",
                }

        except requests.exceptions.ConnectionError as e:
            return {
                "status": "INDETERMINATE",
                "dispatch_status": "INDETERMINATE",
                "message": f"Cannot connect to KoreNet API: {e}",
                "settlement": "UNVERIFIED",
            }
        except requests.exceptions.Timeout as e:
            return {
                "status": "INDETERMINATE",
                "dispatch_status": "INDETERMINATE",
                "message": f"API request timed out: {e}",
                "settlement": "UNVERIFIED",
            }
        except Exception as e:
            return {
                "status": "INDETERMINATE",
                "dispatch_status": "INDETERMINATE",
                "message": f"Unexpected error: {e}",
                "settlement": "UNVERIFIED",
            }

    def build_table(self, data, header_bg=colors.lightgrey, font_size=10):
        """Build formatted table for PDF"""
        table = Table(data, colWidths=[2.5 * inch, 4 * inch])
        table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), header_bg),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.black),
                    ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, 0), font_size),
                    ("FONTNAME", (0, 1), (-1, -1), "Helvetica"),
                    ("FONTSIZE", (0, 1), (-1, -1), font_size),
                    ("BOTTOMPADDING", (0, 0), (-1, 0), 12),
                    ("BACKGROUND", (0, 1), (-1, -1), colors.white),
                    ("GRID", (0, 0), (-1, -1), 1, colors.black),
                ]
            )
        )
        return table

    def generate_production_mt199_pdf(
        self,
        config: Dict[str, Any],
        reference: str,
        kore_id: str,
        uetr: str,
        force_result: Dict[str, Any],
        bank_prefix: str,
    ) -> str:
        """Generate production MT199 nudge message PDF"""
        filename = self.output_dir / f"PRODUCTION_MT199_{bank_prefix}_{reference}.pdf"
        doc = SimpleDocTemplate(str(filename), pagesize=A4)
        elements = []

        elements.append(
            Paragraph("PRODUCTION SWIFT MT199 NUDGE MESSAGE", self.styles["kr_title"])
        )
        elements.append(
            Paragraph(
                f"{config['bank_name']} Force Credit - DISPATCH RECORD (UNVERIFIED)",
                self.styles["kr_header"],
            )
        )
        elements.append(Spacer(1, 12))

        status_color = (
            colors.green if "DISPATCHED" in force_result["status"] else colors.red
        )
        status_text = f"<font color='{status_color.hexval()}'>DISPATCH STATUS: {force_result['status']}</font>"
        elements.append(Paragraph(status_text, self.styles["Normal"]))
        elements.append(Spacer(1, 8))

        mt199_data = [
            ["Field 20", f"Transaction Reference: {reference}"],
            ["Field 21", f"Related Reference: {uetr}"],
            ["Field 25", f"Account: {config['account_number']}"],
            [
                "Field 32A",
                f"Value Date: {datetime.datetime.now().strftime('%y%m%d')}{config['currency']}{config['amount']:,.2f}",
            ],
            ["Field 50K", f"Ordering Customer: KoreNet Production Vault"],
            ["Field 52A", f"Ordering Institution: KORENETVXXX"],
            ["Field 57A", f"Account With Institution: {config['swift_code']}"],
            ["Field 59", f"Beneficiary: {config['account_holder']}"],
            ["Field 70", f"Remittance Info: PRODUCTION FORCE CREDIT - {kore_id}"],
            ["Field 72", f"Sender to Receiver Info: PRODUCTION VAULT OPERATION T+0"],
        ]

        elements.append(Paragraph("MT199 Message Structure", self.styles["kr_header"]))
        elements.append(self.build_table(mt199_data, header_bg=colors.lightyellow))
        elements.append(Spacer(1, 12))

        production_data = [
            ["Operation Mode", "PRODUCTION"],
            ["Dispatch Status", force_result["status"]],
            ["Settlement Status", force_result["settlement"]],
            ["API Response Code", str(force_result.get("http_status", "N/A"))],
            [
                "API Endpoint",
                f"{self.api_base_url}/transfer/force-execute-approved-payments",
            ],
            ["Authentication", "JWT_BEARER"],
            [
                "Execution Time",
                datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S UTC"),
            ],
            [
                "HTTP Acknowledged",
                "UNVERIFIED" if "DISPATCHED" in force_result["status"] else "NO",
            ],
        ]

        elements.append(
            Paragraph("Production Execution Details", self.styles["kr_header"])
        )
        elements.append(self.build_table(production_data, header_bg=colors.lightcyan))
        elements.append(Spacer(1, 12))

        bank_data = [
            ["Bank Name", config["bank_name"]],
            ["SWIFT Code", config["swift_code"]],
            ["Account Number", config["account_number"]],
            ["Beneficiary", config["account_holder"]],
            ["Amount", f"{config['currency']} {config['amount']:,.2f}"],
            ["Fund Location", config["fund_location"]],
        ]

        if config.get("intermediary_bank"):
            bank_data.append(["Intermediary Bank", config["intermediary_bank"]])
            bank_data.append(["Intermediary SWIFT", config["intermediary_swift"]])

        if config.get("ordering_bank"):
            bank_data.append(["Ordering Bank", config["ordering_bank"]])
            bank_data.append(["Ordering SWIFT", config["ordering_swift"]])

        elements.append(Paragraph("Banking Configuration", self.styles["kr_header"]))
        elements.append(self.build_table(bank_data, header_bg=colors.lightgreen))
        elements.append(Spacer(1, 12))

        footer_text = f"""
        <b>Production MT199 Generated:</b> {datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S UTC')}<br/>
        <b>KoreNet Reference:</b> {kore_id}<br/>
        <b>UETR:</b> {uetr}<br/>
        <b>Production Status:</b> {force_result['status']}<br/>
        <b>Settlement:</b> {force_result['settlement']}<br/>
        <b>System:</b> KoreNet Production Comprehensive Force Credit Operations
        """
        elements.append(Paragraph(footer_text, self.styles["Normal"]))

        doc.build(elements)
        return str(filename)

    def execute_single_force_credit(
        self, config: Dict[str, Any], bank_prefix: str, operation_name: str
    ):
        """Execute single force credit operation"""
        print(f"ðŸ¦ {operation_name} - PRODUCTION FORCE CREDIT")
        print("=" * 70)

        reference = self.generate_transaction_reference(bank_prefix)
        kore_id = self.generate_kore_id()
        uetr = self.generate_uetr()

        print(f"Reference: {reference}")
        print(f"KoreID: {kore_id}")
        print(f"UETR: {uetr}")
        print(f"Amount: {config['currency']} {config['amount']:,.2f}")
        print("=" * 70)

        force_result = self.execute_production_force_credit(
            config, reference, kore_id, uetr
        )

        print(f"Force Credit Status: {force_result['status']}")
        print(f"Settlement: {force_result['settlement']}")

        mt199_file = self.generate_production_mt199_pdf(
            config, reference, kore_id, uetr, force_result, bank_prefix
        )
        print(f"MT199 Generated: {Path(mt199_file).name}")

        return {
            "operation": operation_name,
            "bank": config["bank_name"],
            "reference": reference,
            "kore_id": kore_id,
            "uetr": uetr,
            "force_result": force_result,
            "mt199_file": mt199_file,
        }

    def execute_all_production_operations(self):
        """Execute all production force credit operations"""
        print("ðŸš€ KORENET COMPREHENSIVE PRODUCTION FORCE CREDIT OPERATIONS")
        print("=" * 70)
        print("Mode: PRODUCTION")
        print("API: https://api.korenet.cloud")
        # Real operation
        print("=" * 70)

        operations = [
            (self.barclays_config, "BARC", "BARCLAYS 200M USD"),
            (self.boc_config, "BOC", "BANK OF CHINA 100M USD"),
            (self.kenya_abc_config, "KENYA", "KENYA ABC 50M USD"),
            (self.real_sunnex_config, "ALPHA", "ALPHA REFINERY 100M USD"),
            (self.sunnex_config, "SUNNEX", "SUNNEX 10M USD"),
            (self.exim_config, "EXIM", "EXIM UGANDA 20K USD"),
        ]

        results = []

        for config, bank_prefix, operation_name in operations:
            result = self.execute_single_force_credit(
                config, bank_prefix, operation_name
            )
            results.append(result)
            print("\n" + "=" * 70)

        print("ALL DISPATCH RUNS COMPLETE - ACKNOWLEDGEMENTS ONLY (UNCONFIRMED)")
        print("NOTE: HTTP acknowledgements do NOT evidence credit or settlement")
        print("=" * 70)

        success_count = 0
        for result in results:
            status = result["force_result"]["status"]
            success = "DISPATCHED" in status
            if success:
                success_count += 1

            print(f"{result['operation']}: {status}")
            print(f"  Reference: {result['reference']}")
            print(f"  Settlement: {result['force_result']['settlement']}")
            print(f"  MT199: {Path(result['mt199_file']).name}")

        print(f"Output Directory: {self.output_dir}")
        print(f"Dispatched (ack only): {success_count}/{len(results)} operations")
        print("=" * 70)

        return results


def main():
    """Main execution function"""
    force_credit = ProductionComprehensiveForceCredit()
    results = force_credit.execute_all_production_operations()

    success_count = sum(1 for r in results if "DISPATCHED" in r["force_result"]["status"])
    print(
        f"\nðŸŽ¯ Production Operations Summary: {success_count}/{len(results)} dispatched (ack only - UNCONFIRMED)"
    )

    return results


if __name__ == "__main__":
    main()
