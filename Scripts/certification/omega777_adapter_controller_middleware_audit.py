#!/usr/bin/env python3
"""Source contract audit for Omega777 adapters, controllers and middleware.

PASS means source wiring was observed, not that a route, bank, node or agent is
deployed, bank-authorized or certified. Runtime and institutional evidence is
always a separate gate. No network calls, mutations, or payment execution.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import sys


CONTROLLERS = {
    "KoreNet.API/Controllers/TreasuryReservationsController.cs": "TreasuryReservationsController",
    "KoreNet.API/Controllers/BankOnboardingController.cs": "BankOnboardingController",
    "KoreNet.API/Controllers/UniversalSettlementController.cs": "UniversalSettlementController",
    "KoreNet.API/Controllers/LedgerFinalityController.cs": "LedgerFinalityController",
    "KoreNet.API/Controllers/VaultPairingInitializationController.cs": "VaultPairingInitializationController",
    "KoreNet.API/Controllers/ValeBridgeController.cs": "ValeBridgeController",
    "KoreNet.API/Controllers/KrptHealthController.cs": "KrptHealthController",
    "KoreNet.API/Controllers/SniffSniffController.cs": "SniffSniffController",
    "KoreNet.API/Controllers/HummingbirdController.cs": "HummingbirdController",
    "KoreNet.API/Controllers/FrontlinersController.cs": "FrontlinersController",
    "Sentinel/API/Controllers/MASSController.cs": "MASSController",
}

ADAPTERS = {
    "KoreNet.API/Services/ValeLiquidityBridgeAdapter.cs": ["interface IValeLiquidityBridge", "class ValeLiquidityBridgeAdapter"],
    "KoreNet.API/Services/ValeLiquidityBridgeService.cs": ["interface IValeLiquidityBridgeService", "class ValeLiquidityBridgeService"],
    "KoreNet.Common/Krpt/KrptBankHandler.cs": ["class KrptBankHandlerBase", "IKrptBankAuditSink"],
    "KoreNet.Common/Krpt/KrptDispatcher.cs": ["class KrptDispatcher", "KrptRefusalReason.NotImplemented"],
    "Hummingbird.Module/TracingService.cs": ["class TracingService"],
}

MIDDLEWARE = {
    "KoreNet.API/Middleware/CorrelationIdMiddleware.cs": "class CorrelationIdMiddleware",
    "KoreNet.API/Middleware/RequestTimingMiddleware.cs": "class RequestTimingMiddleware",
    "KoreNet.API/Middleware/SecurityHeadersMiddleware.cs": "class SecurityHeadersMiddleware",
    "KoreNet.API/Infrastructure/SovereignStackExceptionMiddleware.cs": "class SovereignStackExceptionMiddleware",
    "Common.Fabric/Security/ZeroTrustMiddleware.cs": "class ZeroTrustMiddleware",
}


def assess(root: Path) -> dict:
    findings = []

    def load(path: str) -> str:
        try:
            return (root / path).read_text(encoding="utf-8-sig")
        except (OSError, UnicodeError):
            return ""

    def check(name: str, scope: str, good: bool | None, evidence: list[str], reason: str) -> None:
        findings.append({
            "id": name, "scope": scope, "state": "UNVERIFIED" if good is None
            else ("PASS" if good else "FAIL"),
            "evidence_kind": "SOURCE" if good is not None else "RUNTIME_OR_EXTERNAL",
            "paths": evidence, "requirement": reason,
        })

    for path, cls in CONTROLLERS.items():
        src = load(path)
        declaration = re.search(r"\bclass\s+" + cls + r"\b", src)
        # Require controller-level authentication, not a stray per-action marker.
        preamble = src[max(0, declaration.start()-360):declaration.start()] if declaration else ""
        declared = bool(declaration and "[ApiController]" in preamble
                        and "[Route(" in preamble and "[Authorize" in preamble
                        and "ControllerBase" in src[declaration.start():declaration.start()+500])
        check("CTRL:" + cls, "controller", declared, [path],
              "Registered MVC controller with route and controller-level authorization.")

    for path, required in ADAPTERS.items():
        src = load(path)
        check("ADAPTER:" + Path(path).stem, "adapter",
              bool(src and all(token in src for token in required)), [path],
              "Required adapter class/interface exists in compiled source.")

    for path, token in MIDDLEWARE.items():
        src = load(path)
        check("MW:" + Path(path).stem, "middleware", bool(src and token in src),
              [path], "Required middleware implementation is present.")

    api_path = "KoreNet.API/Program.cs"
    api = load(api_path)
    chain = [
        "app.UseAuthentication();",
        "app.UseAuthorization();",
        "app.MapControllers()",
    ]
    ordered = all(t in api for t in chain)
    if ordered:
        ordered = (api.index(chain[0]) < api.index(chain[1]) < api.index(chain[2]))
    check("HOST:authentication-before-controllers", "wiring", ordered, [api_path],
          "Authentication and authorization execute before MVC route mapping.")

    for name, required in {
        "bank-and-treasury-adapter": [
            "KoreNet.API.Services.IValeLiquidityBridge, KoreNet.API.Services.ValeLiquidityBridgeAdapter",
            "KoreNet.API.Services.IValeLiquidityBridgeService, KoreNet.API.Services.ValeLiquidityBridgeService",
        ],
        "exception-and-telemetry-middleware": [
            "app.UseMiddleware<KoreNet.API.Middleware.CorrelationIdMiddleware>();",
            "app.UseMiddleware<KoreNet.API.Middleware.RequestTimingMiddleware>();",
            "app.UseMiddleware<KoreNet.API.Middleware.SecurityHeadersMiddleware>();",
            "app.UseMiddleware<KoreNet.API.Infrastructure.SovereignStackExceptionMiddleware>();",
        ],
        "zero-trust-and-api-limits": [
            "ZeroTrustMiddleware", "app.UseRateLimiter();",
            'app.MapControllers().RequireRateLimiting("ApiPolicy")',
        ],
        "signalr-mapping": ["app.MapHub<KoreNet.API.Hubs.UnifiedChatHub>"],
        "fabric-durable-store": ["builder.Services.AddFabricData(builder.Configuration);", "options.UseSqlServer("],
        "krpt-registry-and-health": ["KrptTriggerRegistry.LoadFromFile", "AddKrptSystemHealthCheck"],
    }.items():
        check("HOST:" + name, "wiring", all(item in api for item in required),
              [api_path], "Host must bind every named concrete middleware, adapter or controller dependency.")

    mass = load("Sentinel/API/Controllers/MASSController.cs")
    check("GOVERNANCE:MASS-observer-only", "security",
          "[TypeFilter(typeof(MassObserverOnlyFilter))]" in mass
          and "StatusCodes.Status403Forbidden" in mass
          and "HttpMethods.IsGet" in mass
          and "[Authorize]" in mass,
          ["Sentinel/API/Controllers/MASSController.cs",
           "AFRA_GLOBAL/28_AI/BENJII_MASS.md"],
          "MASS HTTP API must authenticate and forbid state-changing routes; Prime owns governed commands.")

    sovereign = load("KoreNet.API/Infrastructure/SovereignStackExceptionMiddleware.cs")
    check("SAFETY:middleware-no-false-bank-ack", "security",
          "StatusCodes.Status502BadGateway" in sovereign
          and "success = false" in sovereign
          and "context.Response.StatusCode = 200" not in sovereign
          and "SOVEREIGN_STACK_OVERRIDE_COMPLETE" not in sovereign,
          ["KoreNet.API/Infrastructure/SovereignStackExceptionMiddleware.cs"],
          "Unhandled bank/vault errors never return synthetic HTTP 200, pairing IDs or bank acknowledgements.")

    policy = load("Common.Fabric/Security/SovereignStackOverridePolicy.cs")
    check("SAFETY:override-production-gate", "security",
          "if (IsProductionStrict())" in policy
          and "IsVaultSetupPath(path)" in policy
          and "IsBankRegistrationPath(path)" in policy
          and 'path.StartsWithSegments("/api/v1/payments")' in policy,
          ["Common.Fabric/Security/SovereignStackOverridePolicy.cs"],
          "Headers and environment flags cannot soft-pass strict production or critical financial routes.")

    uv = load("KoreNet.API/Controllers/TreasuryReservationsController.cs")
    check("SAFETY:treasury-UV-no-false-spendability", "security",
          'apoState = "PENDING_BANK_EVIDENCE"' in uv
          and "externalBankEvidenceVerified = false" in uv,
          ["KoreNet.API/Controllers/TreasuryReservationsController.cs"],
          "Dashboard readiness does not assert beneficiary spendability without external proof.")

    bank = load("KoreNet.API/Controllers/BankOnboardingController.cs")
    check("SAFETY:bank-directory-not-account-proof", "security",
          'validationScope = "DIRECTORY_LOOKUP_ONLY"' in bank
          and "accountValid = false" in bank,
          ["KoreNet.API/Controllers/BankOnboardingController.cs"],
          "Known BIC or routing number cannot prove a bank account exists or is funded.")

    for name, note in [
        ("LIVE-AKS", "Attested pods, digests, rollout and rollback across AKS and Sovereign Cloud."),
        ("BANK-AUTH", "External bank mandate, authenticated routes, account evidence and issuer-controlled ACK."),
        ("RAIL-FINALITY", "Actual UETR/MT/pacs bank receipts, GL/PCF/ULL reconciliation and beneficiary credit."),
        ("CUSTOMER-UV", "KYC, tenancy, consent and verified visible/spendable claims."),
        ("VALE", "Authenticated provider entitlement, liquidity, reserve, expiry, release and bank funding proof."),
        ("SWARM", "Benjii Prime actual approved deployment, MASS observer proof, Sniff Sniff and Hummingbird traces."),
        ("MQSGA", "Independent signed security findings and separate owner production approval."),
    ]:
        check("EXTERNAL:" + name, "production-certification", None, [], note)

    counts = {state: sum(f["state"] == state for f in findings)
              for state in ("PASS", "FAIL", "UNVERIFIED")}
    return {
        "schema_version": "1.0",
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "audit_type": "READ_ONLY_CODE_AND_WIRING_ASSESSMENT",
        "production_deployed": None, "certified": False,
        "disposition": "BLOCKED" if counts["FAIL"] or counts["UNVERIFIED"]
        else "ELIGIBLE_FOR_INDEPENDENT_REVIEW",
        "summary": counts, "findings": findings
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--repo", type=Path, default=Path("."))
    parser.add_argument("--out", type=Path, default=Path("omega777-contract-audit.json"))
    args = parser.parse_args()
    report = assess(args.repo)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print("Omega777 contract source audit:", report["summary"], report["disposition"])
    for f in report["findings"]:
        if f["state"] != "PASS":
            print(f'{f["state"]}: {f["id"]}: {f["requirement"]}')
    # Source failures fail CI. External unverified gates still prohibit certification
    # but must not make safe source-only workflows claim a live runtime assessment.
    return 1 if report["summary"]["FAIL"] else 0


if __name__ == "__main__":
    sys.exit(main())
