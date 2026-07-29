<<<<<<< HEAD
using KoreIdBankSettlement.Module.Models;

namespace KoreIdBankSettlement.Module.Services;

/// <summary>
/// Strongly-typed service abstractions for the KoreID bank settlement workflow.
/// Every implementation calls a real configured production endpoint. If a required
/// endpoint or credential is missing the module fails closed at startup. No method
/// fabricates a settlement reference, bank acknowledgement, PACS.028 id, or
/// reconciliation result — each returns the actual downstream status.
/// </summary>
public interface IAccountResolutionService
{
    /// <summary>Resolve a KoreID to its linked bank account and eligibility (real service).</summary>
    Task<AccountResult> ResolveAsync(string koreId, string? accountIdentifier, string correlationId, CancellationToken ct);
}

public interface ISettlementOrchestrationService
{
    /// <summary>Execute a real FORCE RESETTLE against the production settlement orchestrator.</summary>
    Task<SettlementResult> ForceResettleAsync(ForceBankSettlementRequest request, AccountResult account, CancellationToken ct);
}

public interface IResyncService
{
    /// <summary>Force KoreNet state back to the linked bank account (real service).</summary>
    Task<ResyncResult> ForceResyncAsync(ForceBankSettlementRequest request, AccountResult account, CancellationToken ct);
}

public interface IPacs028InvestigationService
{
    /// <summary>
    /// Submit a real PACS.028 investigation/nudge where the rail/bank supports it.
    /// Returns the actual unsupported response when the rail does not support it —
    /// never a fabricated PACS.028 identifier.
    /// </summary>
    Task<Pacs028Result> SubmitNudgeAsync(ForceBankSettlementRequest request, AccountResult account, SettlementResult settlement, CancellationToken ct);
}

public interface IBankAcknowledgementService
{
    /// <summary>Capture the actual bank acknowledgement / bank-issued response (real service).</summary>
    Task<BankAcknowledgementResult> CaptureAsync(ForceBankSettlementRequest request, SettlementResult settlement, CancellationToken ct);
}

public interface IBankConfirmationSlipService
{
    /// <summary>Retrieve a real bank-issued confirmation / slip document (real service).</summary>
    Task<BankConfirmationSlipResult> RetrieveAsync(RetrieveBankConfirmationRequest request, CancellationToken ct);
}

public interface IPaymentConfirmationReconciler
{
    /// <summary>
    /// Populate the deployed Payment Confirmation Reconciler for a dispatched settlement:
    /// optionally insert the dispatched-but-unconfirmed pending row (gated), then request a
    /// real historical reconcile for the UETR and return the reconciler's actual result.
    /// </summary>
    Task<ReconciliationResult> ReconcileAsync(ForceBankSettlementRequest request, AccountResult account, SettlementResult settlement, CancellationToken ct);
}

public interface IIdempotencyService
{
    /// <summary>Returns a prior stored response for the key, or null when none exists.</summary>
    Task<ForceBankSettlementResponse?> TryGetAsync(string idempotencyKey, CancellationToken ct);

    /// <summary>Persist the final response against the idempotency key (real store).</summary>
    Task StoreAsync(string idempotencyKey, ForceBankSettlementResponse response, CancellationToken ct);
}

public interface IForcedSettlementAttemptStore
{
    Task StartAsync(ForceBankSettlementRequest request, CancellationToken ct);
    Task CompleteAsync(ForceBankSettlementRequest request, string status, object result, CancellationToken ct);
}

public interface ISettlementAuditService
{
    /// <summary>Persist the immutable audit trail and return the real audit/event ids.</summary>
    Task<AuditResult> RecordAsync(ForceBankSettlementRequest request, ForceBankSettlementResponse response, CancellationToken ct);
}

public interface ICorrelationService
{
    string NewCorrelationId();
    string NewIdempotencyKey();
}
=======
using KoreIdBankSettlement.Module.Models;

namespace KoreIdBankSettlement.Module.Services;

/// <summary>
/// Strongly-typed service abstractions for the KoreID bank settlement workflow.
/// Every implementation calls a real configured production endpoint. If a required
/// endpoint or credential is missing the module fails closed at startup. No method
/// fabricates a settlement reference, bank acknowledgement, PACS.028 id, or
/// reconciliation result — each returns the actual downstream status.
/// </summary>
public interface IAccountResolutionService
{
    /// <summary>Resolve a KoreID to its linked bank account and eligibility (real service).</summary>
    Task<AccountResult> ResolveAsync(string koreId, string? accountIdentifier, string correlationId, CancellationToken ct);
}

public interface ISettlementOrchestrationService
{
    /// <summary>Execute a real FORCE RESETTLE against the production settlement orchestrator.</summary>
    Task<SettlementResult> ForceResettleAsync(ForceBankSettlementRequest request, AccountResult account, CancellationToken ct);
}

public interface IResyncService
{
    /// <summary>Force KoreNet state back to the linked bank account (real service).</summary>
    Task<ResyncResult> ForceResyncAsync(ForceBankSettlementRequest request, AccountResult account, CancellationToken ct);
}

public interface IPacs028InvestigationService
{
    /// <summary>
    /// Submit a real PACS.028 investigation/nudge where the rail/bank supports it.
    /// Returns the actual unsupported response when the rail does not support it —
    /// never a fabricated PACS.028 identifier.
    /// </summary>
    Task<Pacs028Result> SubmitNudgeAsync(ForceBankSettlementRequest request, AccountResult account, SettlementResult settlement, CancellationToken ct);
}

public interface IBankAcknowledgementService
{
    /// <summary>Capture the actual bank acknowledgement / bank-issued response (real service).</summary>
    Task<BankAcknowledgementResult> CaptureAsync(ForceBankSettlementRequest request, SettlementResult settlement, CancellationToken ct);
}

public interface IBankConfirmationSlipService
{
    /// <summary>Retrieve a real bank-issued confirmation / slip document (real service).</summary>
    Task<BankConfirmationSlipResult> RetrieveAsync(RetrieveBankConfirmationRequest request, CancellationToken ct);
}

public interface IPaymentConfirmationReconciler
{
    /// <summary>
    /// Populate the deployed Payment Confirmation Reconciler for a dispatched settlement:
    /// optionally insert the dispatched-but-unconfirmed pending row (gated), then request a
    /// real historical reconcile for the UETR and return the reconciler's actual result.
    /// </summary>
    Task<ReconciliationResult> ReconcileAsync(ForceBankSettlementRequest request, AccountResult account, SettlementResult settlement, CancellationToken ct);
}

public interface IIdempotencyService
{
    /// <summary>Returns a prior stored response for the key, or null when none exists.</summary>
    Task<ForceBankSettlementResponse?> TryGetAsync(string idempotencyKey, CancellationToken ct);

    /// <summary>Persist the final response against the idempotency key (real store).</summary>
    Task StoreAsync(string idempotencyKey, ForceBankSettlementResponse response, CancellationToken ct);
}

public interface IForcedSettlementAttemptStore
{
    Task StartAsync(ForceBankSettlementRequest request, CancellationToken ct);
    Task CompleteAsync(ForceBankSettlementRequest request, string status, object result, CancellationToken ct);
}

public interface ISettlementAuditService
{
    /// <summary>Persist the immutable audit trail and return the real audit/event ids.</summary>
    Task<AuditResult> RecordAsync(ForceBankSettlementRequest request, ForceBankSettlementResponse response, CancellationToken ct);
}

public interface ICorrelationService
{
    string NewCorrelationId();
    string NewIdempotencyKey();
}
>>>>>>> origin/main
