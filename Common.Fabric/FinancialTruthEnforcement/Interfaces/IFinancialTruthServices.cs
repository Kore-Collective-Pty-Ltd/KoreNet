// IFinancialTruthServices.cs
// Version 777777.7.7 - Survivable Financial Operating System
// Phase 2: Financial Truth Enforcement Interfaces
// Invariant: No money exists unless it is survivable, settled, posted, reconciled, and legally owned

using System;
using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;
using Common.Fabric.FinancialTruthEnforcement.Models;

namespace Common.Fabric.FinancialTruthEnforcement.Interfaces;

public interface ISettlementVerificationService
{
    Task<SettlementVerification> VerifySettlementAsync(string transactionId, CancellationToken ct = default);
    Task<SettlementBatch> ProcessSettlementBatchAsync(List<string> transactionIds, SettlementRail rail, CancellationToken ct = default);
    Task<bool> VerifyPASARailCrossingAsync(string transactionId, CancellationToken ct = default);
    Task<bool> VerifyNodeDeskConfirmationAsync(string transactionId, CancellationToken ct = default);
    Task<SettlementTruthStatus> GetSettlementTruthStatusAsync(CancellationToken ct = default);
}

public interface IGLPostingService
{
    Task<GLPosting> CreatePostingAsync(string transactionId, List<GLEntry> entries, CancellationToken ct = default);
    Task<GLPosting> GetPostingAsync(string postingId, CancellationToken ct = default);
    Task<bool> ValidatePostingBalanceAsync(string postingId, CancellationToken ct = default);
    Task<GLPosting> ReversePostingAsync(string postingId, string reason, CancellationToken ct = default);
    Task<PostingTruthStatus> GetPostingTruthStatusAsync(CancellationToken ct = default);
    Task<decimal> GetGLBalanceAsync(string accountCode, CancellationToken ct = default);
}

public interface ISubLedgerPostingService
{
    Task<SubLedgerPosting> CreateSubLedgerPostingAsync(string transactionId, string subLedgerId, List<SubLedgerEntry> entries, CancellationToken ct = default);
    Task<SubLedgerPosting> GetSubLedgerPostingAsync(string postingId, CancellationToken ct = default);
    Task<bool> ReconcileWithGLAsync(string subLedgerId, CancellationToken ct = default);
    Task<SubLedger> GetSubLedgerAsync(string subLedgerId, CancellationToken ct = default);
    Task<decimal> GetSubLedgerBalanceAsync(string subLedgerId, CancellationToken ct = default);
}

public interface IReconciliationService
{
    Task<ReconciliationResult> ReconcileAsync(string sourceId, string targetId, ReconciliationRule rule, CancellationToken ct = default);
    Task<ReconciliationResult> RunFullReconciliationAsync(CancellationToken ct = default);
    Task<List<ReconciliationBreak>> GetOpenBreaksAsync(CancellationToken ct = default);
    Task<bool> ResolveBreakAsync(string breakId, string resolution, CancellationToken ct = default);
    Task<ReconciliationTruthStatus> GetReconciliationTruthStatusAsync(CancellationToken ct = default);
}

public interface IEconomicFinalityService
{
    Task<EconomicFinalityGate> CreateFinalityGateAsync(string transactionId, List<FinalityCondition> conditions, CancellationToken ct = default);
    Task<EconomicFinalityGate> GetFinalityGateAsync(string gateId, CancellationToken ct = default);
    Task<bool> CheckFinalityConditionsAsync(string gateId, CancellationToken ct = default);
    Task<FinalityProof> GenerateFinalityProofAsync(string transactionId, CancellationToken ct = default);
    Task<bool> AnchorToBlockchainAsync(string transactionId, CancellationToken ct = default);
    Task<FinalityTruthStatus> GetFinalityTruthStatusAsync(CancellationToken ct = default);
}

public interface IAPOStateService
{
    Task<APOState> GetCurrentStateAsync(string transactionId, CancellationToken ct = default);
    Task<APOStateTransition> TransitionStateAsync(string transactionId, APOState targetState, CancellationToken ct = default);
    Task<bool> ValidateStateTransitionAsync(string transactionId, APOState fromState, APOState toState, CancellationToken ct = default);
    Task<APOStateRequirements> GetStateRequirementsAsync(APOState state, CancellationToken ct = default);
    Task<List<APOStateTransition>> GetTransitionHistoryAsync(string transactionId, CancellationToken ct = default);
    Task SetLedgerStateAsync(string transactionId, CoreStatus coreStatus, KoreStatus koreStatus, string uetr = "", string uip = "");
}

public interface IFinancialTruthEnforcementService
{
    Task<FinancialTruthState> AssessFinancialTruthAsync(CancellationToken ct = default);
    Task<bool> EnforceFinancialTruthAsync(string transactionId, CancellationToken ct = default);
    Task<bool> ValidateMoneyExistsAsync(string transactionId, CancellationToken ct = default);
    Task<List<TruthViolation>> GetActiveViolationsAsync(CancellationToken ct = default);
    Task<bool> ResolveViolationAsync(string violationId, string resolution, CancellationToken ct = default);
    Task<decimal> GetOverallTruthScoreAsync(CancellationToken ct = default);
}
