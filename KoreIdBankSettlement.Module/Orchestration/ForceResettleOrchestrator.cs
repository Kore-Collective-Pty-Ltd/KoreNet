<<<<<<< HEAD
using KoreIdBankSettlement.Module.Config;
using KoreIdBankSettlement.Module.Models;
using KoreIdBankSettlement.Module.Services;

namespace KoreIdBankSettlement.Module.Orchestration;

/// <summary>
/// Runs the full production force-bank-resettle/resync workflow in strict sequence.
/// Every step calls a real downstream service and records the ACTUAL status. No step is
/// simulated and no reference/acknowledgement/reconciliation result is fabricated. The
/// overall status is derived from the real per-step outcomes.
/// </summary>
public sealed class ForceResettleOrchestrator(
    IAccountResolutionService accountResolution,
    ISettlementOrchestrationService settlementOrchestration,
    IResyncService resync,
    IPacs028InvestigationService pacs028,
    IBankAcknowledgementService bankAck,
    IPaymentConfirmationReconciler reconciler,
    ISettlementAuditService audit,
    IIdempotencyService idempotency,
    ILogger<ForceResettleOrchestrator> logger)
{
    public async Task<ForceBankSettlementResponse> ExecuteAsync(ForceBankSettlementRequest request, CancellationToken ct)
    {
        var requestedAt = request.RequestedAtUtc ?? DateTime.UtcNow.ToString("O");

        // Step 4: idempotency. A prior result is returned verbatim unless a sovereign
        // override explicitly re-executes (audited).
        var prior = await idempotency.TryGetAsync(request.IdempotencyKey, ct);
        if (prior is not null && !request.SovereignOverride)
        {
            logger.LogInformation("{CorrelationId} idempotency hit; returning prior result", request.CorrelationId);
            return prior;
        }

        var response = new ForceBankSettlementResponse
        {
            KoreId = request.KoreId,
            RequestedBy = request.RequestedBy,
            BankRequestReference = request.BankRequestReference,
            IdempotencyKey = request.IdempotencyKey,
            CorrelationId = request.CorrelationId,
            OverallStatus = "PENDING",
            Audit = new AuditResult { RequestTimestampUtc = requestedAt },
        };

        try
        {
            // Step 5: resolve KoreID -> linked bank account.
            var account = await accountResolution.ResolveAsync(request.KoreId, request.AccountIdentifier, request.CorrelationId, ct);
            account.BankName = string.IsNullOrWhiteSpace(account.BankName) ? request.BankName : account.BankName;
            response.Account = account;

            if (!account.Resolved)
            {
                response.Errors.Add(new SettlementError { Step = "KoreID resolved", Code = "ACCOUNT_NOT_RESOLVED", Message = "The KoreID could not be resolved to a linked bank account." });
                return await Finalize(request, response, "FAILED", ct);
            }

            // Step 6: eligibility.
            if (!account.Eligible)
            {
                response.Errors.Add(new SettlementError { Step = "Linked bank account validated", Code = "ACCOUNT_INELIGIBLE", Message = "The resolved linked bank account is not eligible for settlement." });
                return await Finalize(request, response, "REJECTED", ct);
            }

            // Step 7: ensure a bank request reference exists for the audit trail. It is
            // optional for the operator -- if absent, generate an auditable reference here
            // rather than failing the settlement.
            if (string.IsNullOrWhiteSpace(request.BankRequestReference))
            {
                request.BankRequestReference = $"AUTO-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid().ToString("N")[..8].ToUpperInvariant()}";
            }

            // Step 8: FORCE RESETTLE.
            if (request.ForceResettle)
            {
                response.Settlement = await settlementOrchestration.ForceResettleAsync(request, account, ct);
                if (IsHardFailure(response.Settlement.Status))
                {
                    response.Errors.Add(new SettlementError { Step = "Force resettle submitted", Code = "SETTLEMENT_FAILED", Message = $"Settlement returned '{response.Settlement.Status}'.", RawResponse = response.Settlement.RawResponse });
                    return await Finalize(request, response, MapStatus(response.Settlement.Status), ct);
                }
            }

            // Step 9: FORCE RESYNC.
            if (request.ForceResync)
            {
                response.Resync = await resync.ForceResyncAsync(request, account, ct);
                if (IsHardFailure(response.Resync.Status))
                {
                    response.Errors.Add(new SettlementError { Step = "Force resync submitted", Code = "RESYNC_FAILED", Message = $"Resync returned '{response.Resync.Status}'.", RawResponse = response.Resync.RawResponse });
                }
            }

            // Step 12/13: PACS.028 nudge where supported.
            if (request.Pacs028NudgeRequired)
            {
                response.Pacs028 = await pacs028.SubmitNudgeAsync(request, account, response.Settlement, ct);
            }

            // Step 14/15: bank acknowledgement + bank-issued response.
            response.BankAcknowledgement = await bankAck.CaptureAsync(request, response.Settlement, ct);

            // Step 16/17: payment confirmation reconciliation (populate PCR + real reconcile).
            if (request.PaymentConfirmationReconciliationRequired)
            {
                response.Reconciliation = await reconciler.ReconcileAsync(request, account, response.Settlement, ct);
            }

            var overall = DeriveOverall(request, response);
            return await Finalize(request, response, overall, ct);
        }
        catch (DownstreamCallException ex)
        {
            logger.LogError(ex, "{CorrelationId} downstream failure during force settlement", request.CorrelationId);
            response.Errors.Add(new SettlementError { Step = "Downstream call", Code = "DOWNSTREAM_UNAVAILABLE", Message = ex.Message, RawResponse = ex.RawResponse });
            return await Finalize(request, response, "FAILED", ct);
        }
    }

    private async Task<ForceBankSettlementResponse> Finalize(
        ForceBankSettlementRequest request, ForceBankSettlementResponse response, string overallStatus, CancellationToken ct)
    {
        response.OverallStatus = overallStatus;

        // Step 18: immutable audit. If audit fails we fail closed (cannot claim success without a trail).
        try
        {
            response.Audit = await audit.RecordAsync(request, response, ct);
        }
        catch (Exception ex)
        {
            logger.LogError(ex, "{CorrelationId} audit persistence FAILED — failing closed", request.CorrelationId);
            response.OverallStatus = "FAILED";
            response.Errors.Add(new SettlementError { Step = "Audit trail recorded", Code = "AUDIT_PERSIST_FAILED", Message = "Immutable audit persistence failed; result cannot be reported as successful." });
        }

        // Persist idempotency record with the final result.
        try
        {
            await idempotency.StoreAsync(request.IdempotencyKey, response, ct);
        }
        catch (Exception ex)
        {
            logger.LogWarning(ex, "{CorrelationId} idempotency store failed (non-fatal)", request.CorrelationId);
        }

        response.Audit.CompletionTimestampUtc = DateTime.UtcNow.ToString("O");
        return response;
    }

    private static bool IsHardFailure(string status) =>
        status is "FAILED" or "REJECTED" or "ERROR";

    private static string MapStatus(string status) => status switch
    {
        "REJECTED" => "REJECTED",
        "PENDING" => "PENDING",
        _ => "FAILED",
    };

    /// <summary>Derives the overall status from the real per-step outcomes. Success requires all mandatory steps to have succeeded.</summary>
    private static string DeriveOverall(ForceBankSettlementRequest request, ForceBankSettlementResponse r)
    {
        if (r.Errors.Count > 0) return "PARTIAL";

        bool StepOk(string status) => status is "SUCCESS" or "COMPLETED" or "CONFIRMED" or "ACCEPTED" or "ACSC" or "ACCC";
        bool StepPending(string status) => status is "PENDING" or "PROCESSING" or "ACSP" or "UNCONFIRMED";

        var settlementOk = !request.ForceResettle || StepOk(r.Settlement.Status);
        var resyncOk = !request.ForceResync || StepOk(r.Resync.Status);
        var ackOk = StepOk(r.BankAcknowledgement.Status);
        var reconOk = !request.PaymentConfirmationReconciliationRequired || StepOk(r.Reconciliation.Status);
        // PACS.028 UNSUPPORTED does not fail the overall operation (it is honestly surfaced).
        var pacsOk = !request.Pacs028NudgeRequired || r.Pacs028.Status is "SUCCESS" or "COMPLETED" or "ACCEPTED" or "UNSUPPORTED";

        if (settlementOk && resyncOk && ackOk && reconOk && pacsOk) return "SUCCESS";

        if (StepPending(r.Settlement.Status) || StepPending(r.Reconciliation.Status) ||
            StepPending(r.BankAcknowledgement.Status) || StepPending(r.Resync.Status))
            return "PENDING";

        return "PARTIAL";
    }
}
=======
using KoreIdBankSettlement.Module.Config;
using KoreIdBankSettlement.Module.Models;
using KoreIdBankSettlement.Module.Services;

namespace KoreIdBankSettlement.Module.Orchestration;

/// <summary>
/// Runs the full production force-bank-resettle/resync workflow in strict sequence.
/// Every step calls a real downstream service and records the ACTUAL status. No step is
/// simulated and no reference/acknowledgement/reconciliation result is fabricated. The
/// overall status is derived from the real per-step outcomes.
/// </summary>
public sealed class ForceResettleOrchestrator(
    IAccountResolutionService accountResolution,
    ISettlementOrchestrationService settlementOrchestration,
    IResyncService resync,
    IPacs028InvestigationService pacs028,
    IBankAcknowledgementService bankAck,
    IPaymentConfirmationReconciler reconciler,
    ISettlementAuditService audit,
    IIdempotencyService idempotency,
    ILogger<ForceResettleOrchestrator> logger)
{
    public async Task<ForceBankSettlementResponse> ExecuteAsync(ForceBankSettlementRequest request, CancellationToken ct)
    {
        var requestedAt = request.RequestedAtUtc ?? DateTime.UtcNow.ToString("O");

        // Step 4: idempotency. A prior result is returned verbatim unless a sovereign
        // override explicitly re-executes (audited).
        var prior = await idempotency.TryGetAsync(request.IdempotencyKey, ct);
        if (prior is not null && !request.SovereignOverride)
        {
            logger.LogInformation("{CorrelationId} idempotency hit; returning prior result", request.CorrelationId);
            return prior;
        }

        var response = new ForceBankSettlementResponse
        {
            KoreId = request.KoreId,
            RequestedBy = request.RequestedBy,
            BankRequestReference = request.BankRequestReference,
            IdempotencyKey = request.IdempotencyKey,
            CorrelationId = request.CorrelationId,
            OverallStatus = "PENDING",
            Audit = new AuditResult { RequestTimestampUtc = requestedAt },
        };

        try
        {
            // Step 5: resolve KoreID -> linked bank account.
            var account = await accountResolution.ResolveAsync(request.KoreId, request.AccountIdentifier, request.CorrelationId, ct);
            account.BankName = string.IsNullOrWhiteSpace(account.BankName) ? request.BankName : account.BankName;
            response.Account = account;

            if (!account.Resolved)
            {
                response.Errors.Add(new SettlementError { Step = "KoreID resolved", Code = "ACCOUNT_NOT_RESOLVED", Message = "The KoreID could not be resolved to a linked bank account." });
                return await Finalize(request, response, "FAILED", ct);
            }

            // Step 6: eligibility.
            if (!account.Eligible)
            {
                response.Errors.Add(new SettlementError { Step = "Linked bank account validated", Code = "ACCOUNT_INELIGIBLE", Message = "The resolved linked bank account is not eligible for settlement." });
                return await Finalize(request, response, "REJECTED", ct);
            }

            // Step 7: ensure a bank request reference exists for the audit trail. It is
            // optional for the operator -- if absent, generate an auditable reference here
            // rather than failing the settlement.
            if (string.IsNullOrWhiteSpace(request.BankRequestReference))
            {
                request.BankRequestReference = $"AUTO-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid().ToString("N")[..8].ToUpperInvariant()}";
            }

            // Step 8: FORCE RESETTLE.
            if (request.ForceResettle)
            {
                response.Settlement = await settlementOrchestration.ForceResettleAsync(request, account, ct);
                if (IsHardFailure(response.Settlement.Status))
                {
                    response.Errors.Add(new SettlementError { Step = "Force resettle submitted", Code = "SETTLEMENT_FAILED", Message = $"Settlement returned '{response.Settlement.Status}'.", RawResponse = response.Settlement.RawResponse });
                    return await Finalize(request, response, MapStatus(response.Settlement.Status), ct);
                }
            }

            // Step 9: FORCE RESYNC.
            if (request.ForceResync)
            {
                response.Resync = await resync.ForceResyncAsync(request, account, ct);
                if (IsHardFailure(response.Resync.Status))
                {
                    response.Errors.Add(new SettlementError { Step = "Force resync submitted", Code = "RESYNC_FAILED", Message = $"Resync returned '{response.Resync.Status}'.", RawResponse = response.Resync.RawResponse });
                }
            }

            // Step 12/13: PACS.028 nudge where supported.
            if (request.Pacs028NudgeRequired)
            {
                response.Pacs028 = await pacs028.SubmitNudgeAsync(request, account, response.Settlement, ct);
            }

            // Step 14/15: bank acknowledgement + bank-issued response.
            response.BankAcknowledgement = await bankAck.CaptureAsync(request, response.Settlement, ct);

            // Step 16/17: payment confirmation reconciliation (populate PCR + real reconcile).
            if (request.PaymentConfirmationReconciliationRequired)
            {
                response.Reconciliation = await reconciler.ReconcileAsync(request, account, response.Settlement, ct);
            }

            var overall = DeriveOverall(request, response);
            return await Finalize(request, response, overall, ct);
        }
        catch (DownstreamCallException ex)
        {
            logger.LogError(ex, "{CorrelationId} downstream failure during force settlement", request.CorrelationId);
            response.Errors.Add(new SettlementError { Step = "Downstream call", Code = "DOWNSTREAM_UNAVAILABLE", Message = ex.Message, RawResponse = ex.RawResponse });
            return await Finalize(request, response, "FAILED", ct);
        }
    }

    private async Task<ForceBankSettlementResponse> Finalize(
        ForceBankSettlementRequest request, ForceBankSettlementResponse response, string overallStatus, CancellationToken ct)
    {
        response.OverallStatus = overallStatus;

        // Step 18: immutable audit. If audit fails we fail closed (cannot claim success without a trail).
        try
        {
            response.Audit = await audit.RecordAsync(request, response, ct);
        }
        catch (Exception ex)
        {
            logger.LogError(ex, "{CorrelationId} audit persistence FAILED — failing closed", request.CorrelationId);
            response.OverallStatus = "FAILED";
            response.Errors.Add(new SettlementError { Step = "Audit trail recorded", Code = "AUDIT_PERSIST_FAILED", Message = "Immutable audit persistence failed; result cannot be reported as successful." });
        }

        // Persist idempotency record with the final result.
        try
        {
            await idempotency.StoreAsync(request.IdempotencyKey, response, ct);
        }
        catch (Exception ex)
        {
            logger.LogWarning(ex, "{CorrelationId} idempotency store failed (non-fatal)", request.CorrelationId);
        }

        response.Audit.CompletionTimestampUtc = DateTime.UtcNow.ToString("O");
        return response;
    }

    private static bool IsHardFailure(string status) =>
        status is "FAILED" or "REJECTED" or "ERROR";

    private static string MapStatus(string status) => status switch
    {
        "REJECTED" => "REJECTED",
        "PENDING" => "PENDING",
        _ => "FAILED",
    };

    /// <summary>Derives the overall status from the real per-step outcomes. Success requires all mandatory steps to have succeeded.</summary>
    private static string DeriveOverall(ForceBankSettlementRequest request, ForceBankSettlementResponse r)
    {
        if (r.Errors.Count > 0) return "PARTIAL";

        bool StepOk(string status) => status is "SUCCESS" or "COMPLETED" or "CONFIRMED" or "ACCEPTED" or "ACSC" or "ACCC";
        bool StepPending(string status) => status is "PENDING" or "PROCESSING" or "ACSP" or "UNCONFIRMED";

        var settlementOk = !request.ForceResettle || StepOk(r.Settlement.Status);
        var resyncOk = !request.ForceResync || StepOk(r.Resync.Status);
        var ackOk = StepOk(r.BankAcknowledgement.Status);
        var reconOk = !request.PaymentConfirmationReconciliationRequired || StepOk(r.Reconciliation.Status);
        // PACS.028 UNSUPPORTED does not fail the overall operation (it is honestly surfaced).
        var pacsOk = !request.Pacs028NudgeRequired || r.Pacs028.Status is "SUCCESS" or "COMPLETED" or "ACCEPTED" or "UNSUPPORTED";

        if (settlementOk && resyncOk && ackOk && reconOk && pacsOk) return "SUCCESS";

        if (StepPending(r.Settlement.Status) || StepPending(r.Reconciliation.Status) ||
            StepPending(r.BankAcknowledgement.Status) || StepPending(r.Resync.Status))
            return "PENDING";

        return "PARTIAL";
    }
}
>>>>>>> origin/main
