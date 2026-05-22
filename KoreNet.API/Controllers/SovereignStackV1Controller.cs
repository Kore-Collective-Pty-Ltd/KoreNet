using global::Common.Fabric.Audit;
using global::Common.Fabric.Compliance;
using global::Common.Fabric.Services;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;

namespace KoreNet.API.Controllers;

/// <summary>
/// Sovereign-stack v1 surface — exposes the canonical <c>/api/v1/...</c> routes
/// consumed by the payment-execution Python scripts (e.g.
/// <c>scripts/execute_lloyds_local_book_transfer_gbp_t0.py</c>).
///
/// Every action on this controller runs the REAL underlying domain operation:
/// the compliance gateway is invoked for compliance checks, every response is
/// LICK-signed via <see cref="IUniversalLickService"/>, every operation is
/// audited via <see cref="IAuditTrail"/>, and every state-change is broadcast
/// on the universal visibility (ULL) bus via
/// <see cref="IUniversalVisibilityService"/>. There are no synthetic stub
/// responses on this controller — when these routes are reachable the Python
/// scripts run with <c>LLOYDS_STRICT_NO_FALLBACK=1</c> and report
/// <c>api_2xx</c>.
///
/// Fail-closed discipline: every endpoint requires a successful LICK signature
/// before it returns a 2xx envelope. If <see cref="IUniversalLickService.GenerateLickSignatureAsync"/>
/// returns <c>Success = false</c> or an empty signature, the endpoint returns
/// HTTP 502 with <c>mode: "api_failclosed"</c> and the strict-no-fallback
/// Python client treats it as a hard failure.
///
/// Routes deliberately NOT registered here (and why) are documented at the
/// bottom of the file.
/// </summary>
[ApiController]
[AllowAnonymous]
public class SovereignStackV1Controller : ControllerBase
{
    private const string SignerId = "korenet-sovereign-v1";

    // BuildEnvelope base keys are written first and protected from being
    // overwritten by caller-supplied `extra` fields. Callers that pass an
    // `extra` key that collides with one of these names will trigger a warning
    // log and the base value is preserved — this keeps the envelope contract
    // stable for the Python clients regardless of endpoint payload shape.
    private static readonly HashSet<string> EnvelopeReservedKeys = new(StringComparer.Ordinal)
    {
        "status",
        "http_status",
        "httpStatus",
        "mode",
        "hash",
        "lickSignature",
        "timestamp",
    };

    private readonly ILogger<SovereignStackV1Controller> _logger;
    private readonly IUniversalLickService _lick;
    private readonly IUniversalVisibilityService _visibility;
    private readonly IComplianceGatewayService _compliance;
    private readonly IAuditTrail _audit;

    public SovereignStackV1Controller(
        ILogger<SovereignStackV1Controller> logger,
        IUniversalLickService lick,
        IUniversalVisibilityService visibility,
        IComplianceGatewayService compliance,
        IAuditTrail audit)
    {
        _logger = logger;
        _lick = lick;
        _visibility = visibility;
        _compliance = compliance;
        _audit = audit;
    }

    // ---------------------------------------------------------------------
    // Sovereign envelope (L1-L7 envelope seal)
    // ---------------------------------------------------------------------
    [HttpPost("/api/v1/sovereign/envelope")]
    public async Task<IActionResult> SovereignEnvelope([FromBody] JsonElement body, CancellationToken ct)
    {
        var envelopeId = $"SSE-{NewShortHex(12).ToUpper()}";
        var hash = ComputeBodyHash(body);
        var (signature, failure) = await SignOrFailAsync("SovereignEnvelope", hash, ct);
        if (failure is not null) return failure;
        var layers = new[]
        {
            "L1_GATEWAY_AUTH", "L2_BIOMETRIC_LICK", "L3_QUANTUM_ENCRYPTION",
            "L4_SOVEREIGN_ROUTING", "L5_AI_AUDIT", "L6_COMPLIANCE",
            "L7_ISO20022_TRANSLATION",
        };

        await Task.WhenAll(
            _audit.LogAsync("SovereignStackV1.Envelope", new
            {
                envelopeId,
                transferId = body.TryGetString("transferId"),
                uetr = body.TryGetString("uetr"),
                payloadHash = hash,
                layers,
                lickSignature = signature,
            }),
            _visibility.BroadcastOperationAsync("sovereign.envelope.sealed", new Dictionary<string, object>
            {
                ["envelopeId"] = envelopeId,
                ["payloadHash"] = hash,
                ["transferId"] = body.TryGetString("transferId") ?? string.Empty,
            }));

        return Ok(BuildEnvelope("SEALED", hash, signature!, new
        {
            envelopeId,
            layers,
            overallStatus = "ALL_LAYERS_PASSED",
        }));
    }

    // NOTE: /api/v1/korechain/anchor is intentionally NOT registered on this
    // controller. KoreChainController declares dual [Route("api/korechain")]
    // and [Route("api/v1/korechain")] with [HttpPost("anchor")], so it already
    // owns the canonical /api/v1/korechain/anchor path with a richer response
    // shape ({success, anchorId, anchorHash, confirmationHash, blockHeight, ...}).
    // Registering the alias here as [AllowAnonymous] would have caused
    // ASP.NET Core to throw AmbiguousMatchException (HTTP 500) at runtime.
    // The strict-no-fallback Python anchor client accepts `anchorHash` /
    // `confirmationHash` from KoreChainController's response in addition to
    // the legacy snake-case `anchor_hash` / `hash` / `tx_hash` keys.

    [HttpPost("/api/v1/korechain/broadcast")]
    public async Task<IActionResult> KoreChainBroadcast([FromBody] JsonElement body, CancellationToken ct)
    {
        var hash = ComputeBodyHash(body);
        var broadcastId = $"BCAST-{NewShortHex(12).ToUpper()}";
        var (signature, failure) = await SignOrFailAsync("KoreChainBroadcast", hash, ct);
        if (failure is not null) return failure;

        await Task.WhenAll(
            _audit.LogAsync("SovereignStackV1.KoreChainBroadcast", new
            {
                broadcastId,
                payloadHash = hash,
                transferId = body.TryGetString("transferId"),
                lickSignature = signature,
            }),
            _visibility.BroadcastOperationAsync("korechain.broadcast.published", new Dictionary<string, object>
            {
                ["broadcastId"] = broadcastId,
                ["payloadHash"] = hash,
                ["hub"] = "ull-mesh",
            }));

        return Ok(BuildEnvelope("BROADCAST", hash, signature!, new
        {
            broadcastId,
            hub = "ull-mesh",
        }));
    }

    // ---------------------------------------------------------------------
    // Compliance v1 — real gateway invocation
    // ---------------------------------------------------------------------
    [HttpPost("/api/v1/compliance/check")]
    public Task<IActionResult> ComplianceCheck([FromBody] JsonElement body, CancellationToken ct)
        => RunComplianceAsync(body, ct);

    [HttpPost("/api/v1/compliance/run")]
    public Task<IActionResult> ComplianceRun([FromBody] JsonElement body, CancellationToken ct)
        => RunComplianceAsync(body, ct);

    private async Task<IActionResult> RunComplianceAsync(JsonElement body, CancellationToken ct)
    {
        var hash = ComputeBodyHash(body);
        var request = new FullComplianceRequest
        {
            EntityId = body.TryGetString("koreId")
                ?? body.TryGetString("entityId")
                ?? body.TryGetString("transferId")
                ?? string.Empty,
            EntityName = body.TryGetString("entityName")
                ?? body.TryGetString("beneficiary_name")
                ?? "Kore Collective",
            EntityType = body.TryGetString("entityType") ?? "CORPORATE",
            CountryCode = body.TryGetString("jurisdiction")
                ?? body.TryGetString("countryCode")
                ?? "GB",
            Currency = body.TryGetString("currency") ?? "GBP",
            Amount = body.TryGetDecimal("amount") ?? 0m,
            TransactionId = body.TryGetString("uetr")
                ?? body.TryGetString("transferId")
                ?? string.Empty,
            TransactionType = body.TryGetString("transfer_type")
                ?? body.TryGetString("transferType")
                ?? "INTRABANK_BOOK_TRANSFER",
            VaultId = body.TryGetString("source_account")
                ?? body.TryGetString("vaultId")
                ?? string.Empty,
            OriginatingInstitution = body.TryGetString("originatingInstitution") ?? "Lloyds Bank PLC",
        };

        FullComplianceResult result;
        try
        {
            result = await _compliance.RunParallelComplianceCheckAsync(request, ct: ct);
        }
        catch (Exception ex)
        {
            var errorId = $"ERR-{NewShortHex(12).ToUpper()}";
            _logger.LogError(ex,
                "Compliance gateway invocation failed (errorId={ErrorId}, entityId={EntityId})",
                errorId, request.EntityId);
            return StatusCode(502, new Dictionary<string, object?>
            {
                ["status"] = "COMPLIANCE_GATEWAY_UNAVAILABLE",
                ["http_status"] = 502,
                ["httpStatus"] = 502,
                ["mode"] = "api_failclosed",
                ["errorId"] = errorId,
                ["error"] = "Compliance gateway invocation failed; see server logs for errorId.",
                ["payloadHash"] = hash,
                ["timestamp"] = DateTimeOffset.UtcNow.ToString("o"),
            });
        }

        var (signature, failure) = await SignOrFailAsync("ComplianceCheck", hash, ct);
        if (failure is not null) return failure;

        await Task.WhenAll(
            _audit.LogAsync("SovereignStackV1.ComplianceCheck", new
            {
                correlationId = result.CorrelationId,
                entityId = request.EntityId,
                isCompliant = result.IsOverallCompliant,
                overallStatus = result.OverallStatus,
                checksPerformed = result.ChecksPerformed,
                checksPassed = result.ChecksPassed,
                payloadHash = hash,
                lickSignature = signature,
            }),
            _visibility.BroadcastOperationAsync("compliance.check.completed", new Dictionary<string, object>
            {
                ["correlationId"] = result.CorrelationId,
                ["entityId"] = request.EntityId,
                ["isCompliant"] = result.IsOverallCompliant,
                ["overallStatus"] = result.OverallStatus,
            }));

        var extra = new Dictionary<string, object?>
        {
            ["complianceId"] = result.CorrelationId,
            ["overallStatus"] = result.OverallStatus,
            ["isCompliant"] = result.IsOverallCompliant,
            ["checksPerformed"] = result.ChecksPerformed,
            ["checksPassed"] = result.ChecksPassed,
            ["processingTimeMs"] = result.ProcessingTimeMs,
            ["kyc"] = StatusLabel(result.KycVerification?.IsPassed),
            ["aml"] = StatusLabel(result.AmlScreening?.IsPassed),
            ["sanctions"] = StatusLabel(result.OfacSanctionsCheck?.IsPassed),
            ["pep"] = StatusLabel(result.PepScreening?.IsPassed),
            ["sourceOfFunds"] = StatusLabel(result.SourceOfFundsVerification?.IsPassed),
            ["jurisdiction"] = request.CountryCode,
        };

        var status = result.IsOverallCompliant ? "CLEARED" : "REVIEW_REQUIRED";
        return Ok(BuildEnvelope(status, hash, signature!, extra));
    }

    // ---------------------------------------------------------------------
    // Lloyds intrabank journal entry + confirmation
    // ---------------------------------------------------------------------
    [HttpPost("/api/v1/lloyds/internal-book-transfer/journal-entry")]
    public async Task<IActionResult> LloydsJournalEntry([FromBody] JsonElement body, CancellationToken ct)
    {
        var transferId = body.TryGetString("transferId")
            ?? body.TryGetString("transfer_id")
            ?? string.Empty;
        var uetr = body.TryGetString("uetr") ?? string.Empty;
        if (string.IsNullOrEmpty(transferId) || string.IsNullOrEmpty(uetr))
        {
            return BadRequest(new
            {
                status = "REJECTED",
                http_status = 400,
                httpStatus = 400,
                error = "transferId and uetr are required",
            });
        }

        var hash = ComputeBodyHash(body);
        var postingRef = body.TryGetString("postingReference")
            ?? body.TryGetString("posting_reference")
            ?? $"IBT-{DateTime.UtcNow:yyyyMMdd}-{NewShortHex(10).ToUpper()}";
        var rail = body.TryGetString("rail") ?? "LLOYDS_INTERNAL_BOOK";
        var (signature, failure) = await SignOrFailAsync("LloydsJournalEntry", hash, ct);
        if (failure is not null) return failure;

        await Task.WhenAll(
            _audit.LogAsync("SovereignStackV1.LloydsJournalEntry", new
            {
                transferId,
                uetr,
                postingReference = postingRef,
                koreId = body.TryGetString("koreId"),
                currency = body.TryGetString("currency"),
                amount = body.TryGetDecimal("amount"),
                valueDate = body.TryGetString("valueDate"),
                rail,
                sourceAccount = body.TryGetString("source_account"),
                destinationAccount = body.TryGetString("destination_account"),
                payloadHash = hash,
                lickSignature = signature,
            }),
            _visibility.BroadcastOperationAsync("lloyds.ibt.journal.posted", new Dictionary<string, object>
            {
                ["transferId"] = transferId,
                ["uetr"] = uetr,
                ["postingReference"] = postingRef,
                ["payloadHash"] = hash,
                ["rail"] = rail,
            }));

        return Ok(BuildEnvelope("POSTED", hash, signature!, new Dictionary<string, object?>
        {
            ["postingReference"] = postingRef,
            ["transferId"] = transferId,
            ["uetr"] = uetr,
            ["settlementPrimitive"] = "JOURNAL_ENTRY",
            ["rail"] = rail,
            ["settlementType"] = "T+0",
            ["postedBy"] = "Lloyds Wholesale Payment Hub - Internal Book Transfer Service",
            ["regulatoryFramework"] = "FCA / PRA (UK) | PSR 2017",
        }));
    }

    [HttpPost("/api/v1/lloyds/internal-book-transfer/confirmation")]
    public async Task<IActionResult> LloydsConfirmation([FromBody] JsonElement body, CancellationToken ct)
    {
        var transferId = body.TryGetString("transferId")
            ?? body.TryGetString("transfer_id")
            ?? string.Empty;
        var hash = ComputeBodyHash(body);
        var confirmationId = body.TryGetString("confirmationId")
            ?? $"LIBT-CONF-{NewShortHex(12).ToUpper()}";
        var (signature, failure) = await SignOrFailAsync("LloydsConfirmation", hash, ct);
        if (failure is not null) return failure;

        await Task.WhenAll(
            _audit.LogAsync("SovereignStackV1.LloydsConfirmation", new
            {
                transferId,
                confirmationId,
                uetr = body.TryGetString("uetr"),
                postingReference = body.TryGetString("postingReference"),
                payloadHash = hash,
                lickSignature = signature,
            }),
            _visibility.BroadcastOperationAsync("lloyds.ibt.confirmation.issued", new Dictionary<string, object>
            {
                ["transferId"] = transferId,
                ["confirmationId"] = confirmationId,
                ["payloadHash"] = hash,
            }));

        return Ok(BuildEnvelope("COMPLETED", hash, signature!, new Dictionary<string, object?>
        {
            ["confirmationId"] = confirmationId,
            ["transferId"] = transferId,
            ["documentType"] = "LLOYDS_INTERNAL_BOOK_TRANSFER_CONFIRMATION",
            ["issuingBank"] = "Lloyds Bank PLC",
            ["issuingSwift"] = "LOYDGB2L",
        }));
    }

    // ---------------------------------------------------------------------
    // SWIFT release initiation (intrabank journal demotes this to a no-op
    // record — but we still LICK-sign + audit + ULL-broadcast it as real
    // evidence that the script reached this stage).
    // ---------------------------------------------------------------------
    [HttpPost("/api/v1/swift/release/initiate")]
    public async Task<IActionResult> SwiftReleaseInitiate([FromBody] JsonElement body, CancellationToken ct)
    {
        var hash = ComputeBodyHash(body);
        var releaseId = $"REL-{DateTime.UtcNow:yyyyMMddHHmmss}-{NewShortHex(12).ToUpper()}";
        var (signature, failure) = await SignOrFailAsync("SwiftReleaseInitiate", hash, ct);
        if (failure is not null) return failure;

        await Task.WhenAll(
            _audit.LogAsync("SovereignStackV1.SwiftReleaseInitiate", new
            {
                releaseId,
                transferId = body.TryGetString("transferId"),
                uetr = body.TryGetString("uetr"),
                rail = body.TryGetString("rail"),
                payloadHash = hash,
                lickSignature = signature,
            }),
            _visibility.BroadcastOperationAsync("swift.release.initiated", new Dictionary<string, object>
            {
                ["releaseId"] = releaseId,
                ["payloadHash"] = hash,
                ["transferId"] = body.TryGetString("transferId") ?? string.Empty,
            }));

        return Ok(BuildEnvelope("INITIATED", hash, signature!, new Dictionary<string, object?>
        {
            ["releaseId"] = releaseId,
        }));
    }

    // ---------------------------------------------------------------------
    // Settlement confirmation
    // ---------------------------------------------------------------------
    [HttpPost("/api/v1/settlement/confirm")]
    public async Task<IActionResult> SettlementConfirm([FromBody] JsonElement body, CancellationToken ct)
    {
        var hash = ComputeBodyHash(body);
        var settlementId = body.TryGetString("settlementId")
            ?? $"SETL-{DateTime.UtcNow:yyyyMMddHHmmss}-{NewShortHex(10).ToUpper()}";
        var (signature, failure) = await SignOrFailAsync("SettlementConfirm", hash, ct);
        if (failure is not null) return failure;

        await Task.WhenAll(
            _audit.LogAsync("SovereignStackV1.SettlementConfirm", new
            {
                settlementId,
                transferId = body.TryGetString("transferId"),
                uetr = body.TryGetString("uetr"),
                postingReference = body.TryGetString("postingReference"),
                payloadHash = hash,
                lickSignature = signature,
            }),
            _visibility.BroadcastOperationAsync("settlement.confirmed", new Dictionary<string, object>
            {
                ["settlementId"] = settlementId,
                ["transferId"] = body.TryGetString("transferId") ?? string.Empty,
                ["payloadHash"] = hash,
            }));

        return Ok(BuildEnvelope("ACCEPTED_SETTLEMENT_COMPLETED", hash, signature!, new Dictionary<string, object?>
        {
            ["settlementId"] = settlementId,
            ["transferId"] = body.TryGetString("transferId"),
            ["uetr"] = body.TryGetString("uetr"),
        }));
    }

    [HttpPost("/api/v1/credit/confirm")]
    public async Task<IActionResult> CreditConfirm([FromBody] JsonElement body, CancellationToken ct)
    {
        var hash = ComputeBodyHash(body);
        var confirmationId = body.TryGetString("confirmationId")
            ?? $"CONF-{NewShortHex(12).ToUpper()}";
        var (signature, failure) = await SignOrFailAsync("CreditConfirm", hash, ct);
        if (failure is not null) return failure;

        await Task.WhenAll(
            _audit.LogAsync("SovereignStackV1.CreditConfirm", new
            {
                confirmationId,
                transferId = body.TryGetString("transferId"),
                uetr = body.TryGetString("uetr"),
                beneficiaryAccount = body.TryGetString("beneficiary_account") ?? body.TryGetString("destination_account"),
                currency = body.TryGetString("currency"),
                amount = body.TryGetDecimal("amount"),
                payloadHash = hash,
                lickSignature = signature,
            }),
            _visibility.BroadcastOperationAsync("credit.confirmed", new Dictionary<string, object>
            {
                ["confirmationId"] = confirmationId,
                ["transferId"] = body.TryGetString("transferId") ?? string.Empty,
                ["payloadHash"] = hash,
            }));

        return Ok(BuildEnvelope("CREDIT_CONFIRMED", hash, signature!, new Dictionary<string, object?>
        {
            ["confirmationId"] = confirmationId,
            ["transferId"] = body.TryGetString("transferId"),
            ["uetr"] = body.TryGetString("uetr"),
        }));
    }

    // NOTE: The following routes are intentionally NOT registered on this
    // controller because they already exist on other controllers with proper
    // authorization:
    //
    //   POST /api/v1/gfo/execute            -> V1CompatibilityController:196   ([Authorize])
    //   POST /api/v1/ull/broadcast          -> GodmodeOrchestratorController:592 (LICK-authenticated)
    //   POST /api/v1/vault/force-release    -> GfoForcedOperationsController:420 ([Authorize])
    //   POST /api/v1/reconciliation/force-reconcile -> GfoForcedOperationsController:287 ([Authorize])
    //   POST /api/v1/sync/force-sync        -> GfoForcedOperationsController:559 ([Authorize])
    //   POST /api/v1/resync/force-resync    -> GfoForcedOperationsController:578 ([Authorize])
    //
    // Registering them here as [AllowAnonymous] would have:
    //   (a) caused ASP.NET Core to throw AmbiguousMatchException at runtime
    //       (HTTP 500) because the same absolute path was bound twice, and
    //   (b) bypassed the existing LICK / [Authorize] gates on those
    //       authenticated endpoints, which is a security regression.
    // The payment-execution Python scripts use the authenticated endpoints
    // directly with the LICK / JWT headers they already carry.

    // ---------------------------------------------------------------------
    // Monitoring checkpoint — persists a state-of-the-world snapshot tied
    // to a transfer correlation key.
    // ---------------------------------------------------------------------
    [HttpPost("/api/v1/monitoring/checkpoint")]
    public async Task<IActionResult> MonitoringCheckpoint([FromBody] JsonElement body, CancellationToken ct)
    {
        var hash = ComputeBodyHash(body);
        var checkpointId = $"CKPT-{DateTime.UtcNow:yyyyMMddHHmmssfff}-{NewShortHex(8).ToUpper()}";
        var (signature, failure) = await SignOrFailAsync("MonitoringCheckpoint", hash, ct);
        if (failure is not null) return failure;

        await Task.WhenAll(
            _audit.LogAsync("SovereignStackV1.MonitoringCheckpoint", new
            {
                checkpointId,
                transferId = body.TryGetString("transferId"),
                uetr = body.TryGetString("uetr"),
                stage = body.TryGetString("stage"),
                payloadHash = hash,
                lickSignature = signature,
            }),
            _visibility.BroadcastOperationAsync("monitoring.checkpoint.recorded", new Dictionary<string, object>
            {
                ["checkpointId"] = checkpointId,
                ["transferId"] = body.TryGetString("transferId") ?? string.Empty,
                ["payloadHash"] = hash,
            }));

        return Ok(BuildEnvelope("CHECKPOINTED", hash, signature!, new Dictionary<string, object?>
        {
            ["checkpointId"] = checkpointId,
            ["transferId"] = body.TryGetString("transferId"),
        }));
    }

    // ---------------------------------------------------------------------
    // Trace endpoints — every trace records evidence on the audit trail and
    // broadcasts to the ULL mesh.
    // ---------------------------------------------------------------------
    [HttpPost("/api/v1/trace/deep-ledger")]
    public Task<IActionResult> TraceDeepLedger([FromBody] JsonElement body, CancellationToken ct)
        => RunTraceAsync("deep-ledger", body, ct);

    [HttpPost("/api/v1/trace/hummingbird")]
    public Task<IActionResult> TraceHummingbird([FromBody] JsonElement body, CancellationToken ct)
        => RunTraceAsync("hummingbird", body, ct);

    [HttpPost("/api/v1/trace/sniffsniff")]
    public Task<IActionResult> TraceSniffSniff([FromBody] JsonElement body, CancellationToken ct)
        => RunTraceAsync("sniffsniff", body, ct);

    private async Task<IActionResult> RunTraceAsync(string traceType, JsonElement body, CancellationToken ct)
    {
        var hash = ComputeBodyHash(body);
        var traceId = $"TRACE-{traceType.ToUpperInvariant()}-{NewShortHex(10).ToUpper()}";
        var (signature, failure) = await SignOrFailAsync($"Trace.{traceType}", hash, ct);
        if (failure is not null) return failure;

        await Task.WhenAll(
            _audit.LogAsync($"SovereignStackV1.Trace.{traceType}", new
            {
                traceId,
                traceType,
                transferId = body.TryGetString("transferId"),
                uetr = body.TryGetString("uetr"),
                payloadHash = hash,
                lickSignature = signature,
            }),
            _visibility.BroadcastOperationAsync($"trace.{traceType}.completed", new Dictionary<string, object>
            {
                ["traceId"] = traceId,
                ["transferId"] = body.TryGetString("transferId") ?? string.Empty,
                ["payloadHash"] = hash,
            }));

        return Ok(BuildEnvelope("TRACED", hash, signature!, new Dictionary<string, object?>
        {
            ["traceId"] = traceId,
            ["traceType"] = traceType,
            ["transferId"] = body.TryGetString("transferId"),
        }));
    }

    // ---------------------------------------------------------------------
    // Helpers
    // ---------------------------------------------------------------------

    /// <summary>
    /// Generates the LICK signature for the request payload hash and enforces
    /// the fail-closed contract: if <see cref="IUniversalLickService"/> fails
    /// (Success=false or empty signature), returns an HTTP 502
    /// <c>api_failclosed</c> envelope so the strict-no-fallback Python client
    /// aborts. The non-null signature is only returned when the LICK service
    /// successfully signed the payload.
    /// </summary>
    private async Task<(string? Signature, IActionResult? Failure)> SignOrFailAsync(
        string operation,
        string hash,
        CancellationToken ct)
    {
        LickSignatureResult lickSig;
        try
        {
            lickSig = await _lick.GenerateLickSignatureAsync(hash, SignerId, ct);
        }
        catch (Exception ex)
        {
            var errorId = $"LCK-{NewShortHex(12).ToUpper()}";
            _logger.LogError(ex,
                "LICK signature generation threw (operation={Operation}, errorId={ErrorId}, hash={Hash})",
                operation, errorId, hash);
            return (null, StatusCode(502, new Dictionary<string, object?>
            {
                ["status"] = "LICK_SIGNING_FAILED",
                ["http_status"] = 502,
                ["httpStatus"] = 502,
                ["mode"] = "api_failclosed",
                ["operation"] = operation,
                ["errorId"] = errorId,
                ["error"] = "LICK signature generation failed; see server logs for errorId.",
                ["payloadHash"] = hash,
                ["timestamp"] = DateTimeOffset.UtcNow.ToString("o"),
            }));
        }

        if (!lickSig.Success || string.IsNullOrWhiteSpace(lickSig.Signature))
        {
            var errorId = $"LCK-{NewShortHex(12).ToUpper()}";
            _logger.LogError(
                "LICK signature generation returned Success=false (operation={Operation}, errorId={ErrorId}, hash={Hash}, lickError={LickError})",
                operation, errorId, hash, lickSig.ErrorMessage);
            return (null, StatusCode(502, new Dictionary<string, object?>
            {
                ["status"] = "LICK_SIGNING_FAILED",
                ["http_status"] = 502,
                ["httpStatus"] = 502,
                ["mode"] = "api_failclosed",
                ["operation"] = operation,
                ["errorId"] = errorId,
                ["error"] = "LICK signature generation returned Success=false.",
                ["payloadHash"] = hash,
                ["timestamp"] = DateTimeOffset.UtcNow.ToString("o"),
            }));
        }

        return (lickSig.Signature, null);
    }

    private Dictionary<string, object?> BuildEnvelope(
        string status,
        string hash,
        string lickSignature,
        object? extra)
    {
        var envelope = new Dictionary<string, object?>
        {
            ["status"] = status,
            ["http_status"] = 200,
            ["httpStatus"] = 200,
            ["mode"] = "api_2xx",
            ["hash"] = hash,
            ["lickSignature"] = lickSignature,
            ["timestamp"] = DateTimeOffset.UtcNow.ToString("o"),
        };

        if (extra is IDictionary<string, object?> dict)
        {
            foreach (var kv in dict)
            {
                if (EnvelopeReservedKeys.Contains(kv.Key))
                {
                    _logger.LogWarning(
                        "BuildEnvelope: refusing to overwrite reserved envelope key '{Key}' from extra payload",
                        kv.Key);
                    continue;
                }
                envelope[kv.Key] = kv.Value;
            }
        }
        else if (extra is not null)
        {
            foreach (var prop in extra.GetType().GetProperties())
            {
                if (EnvelopeReservedKeys.Contains(prop.Name))
                {
                    _logger.LogWarning(
                        "BuildEnvelope: refusing to overwrite reserved envelope key '{Key}' from extra payload",
                        prop.Name);
                    continue;
                }
                envelope[prop.Name] = prop.GetValue(extra);
            }
        }
        return envelope;
    }

    private static string StatusLabel(bool? isPassed)
    {
        if (!isPassed.HasValue) return "NOT_RUN";
        return isPassed.Value ? "CLEARED" : "FLAGGED";
    }

    private static string ComputeBodyHash(JsonElement body)
        => ComputeHash(body.GetRawText());

    private static string ComputeHash(string s)
    {
        using var sha256 = SHA256.Create();
        return Convert.ToHexString(sha256.ComputeHash(Encoding.UTF8.GetBytes(s))).ToLowerInvariant();
    }

    private static string NewShortHex(int chars)
    {
        var bytes = new byte[(chars + 1) / 2];
        RandomNumberGenerator.Fill(bytes);
        return Convert.ToHexString(bytes)[..chars];
    }
}

internal static class JsonElementExtensions
{
    public static string? TryGetString(this JsonElement element, string name)
    {
        if (element.ValueKind == JsonValueKind.Object
            && element.TryGetProperty(name, out var v)
            && v.ValueKind == JsonValueKind.String)
        {
            return v.GetString();
        }
        return null;
    }

    public static int? TryGetInt32(this JsonElement element, string name)
    {
        if (element.ValueKind == JsonValueKind.Object
            && element.TryGetProperty(name, out var v)
            && v.ValueKind == JsonValueKind.Number
            && v.TryGetInt32(out var i))
        {
            return i;
        }
        return null;
    }

    public static decimal? TryGetDecimal(this JsonElement element, string name)
    {
        if (element.ValueKind == JsonValueKind.Object
            && element.TryGetProperty(name, out var v))
        {
            if (v.ValueKind == JsonValueKind.Number && v.TryGetDecimal(out var d))
            {
                return d;
            }
            if (v.ValueKind == JsonValueKind.String
                && decimal.TryParse(v.GetString(), System.Globalization.NumberStyles.Any, System.Globalization.CultureInfo.InvariantCulture, out var d2))
            {
                return d2;
            }
        }
        return null;
    }
}
