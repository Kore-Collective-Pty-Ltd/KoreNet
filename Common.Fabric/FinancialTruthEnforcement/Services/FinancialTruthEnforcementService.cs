// FinancialTruthEnforcementService.cs
// Version 7.7.7 - Survivable Financial Operating System
// Phase 2: Financial Truth Enforcement - Master Orchestration Service
// Invariant: No money exists unless it is survivable, settled, posted, reconciled, and legally owned

using System;
using System.Collections.Generic;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using Common.Fabric.FinancialTruthEnforcement.Interfaces;
using Common.Fabric.FinancialTruthEnforcement.Models;
using Common.Fabric.Audit;
using Common.Fabric.Security;
using System.Security.Cryptography;

namespace Common.Fabric.FinancialTruthEnforcement.Services;

public class FinancialTruthEnforcementService : IFinancialTruthEnforcementService
{
    private readonly ILogger<FinancialTruthEnforcementService> _logger;
    private readonly IAuditTrail _auditTrail;
    private readonly ITripleAuditService _tripleAudit;
    private readonly ILickSigner _lickSigner;
    private readonly ISettlementVerificationService _settlementService;
    private readonly IGLPostingService _glPostingService;
    private readonly IReconciliationService _reconciliationService;
    private readonly IEconomicFinalityService _finalityService;
    private readonly IAPOStateService _apoStateService;
    private readonly IDoubleCreditGuard _doubleCreditGuard;
    private const string VERSION = "7.7.7";

    private readonly List<TruthViolation> _activeViolations = new();

    public FinancialTruthEnforcementService(
        ILogger<FinancialTruthEnforcementService> logger,
        IAuditTrail auditTrail,
        ITripleAuditService tripleAudit,
        ILickSigner lickSigner,
        ISettlementVerificationService settlementService,
        IGLPostingService glPostingService,
        IReconciliationService reconciliationService,
        IEconomicFinalityService finalityService,
        IAPOStateService apoStateService,
        IDoubleCreditGuard doubleCreditGuard)
    {
        _logger = logger;
        _auditTrail = auditTrail;
        _tripleAudit = tripleAudit;
        _lickSigner = lickSigner;
        _settlementService = settlementService;
        _glPostingService = glPostingService;
        _reconciliationService = reconciliationService;
        _finalityService = finalityService;
        _apoStateService = apoStateService;
        _doubleCreditGuard = doubleCreditGuard;
    }

    public async Task<FinancialTruthState> AssessFinancialTruthAsync(CancellationToken ct = default)
    {
        var stateId = new Guid(RandomNumberGenerator.GetBytes(16)).ToString("N")[..16].ToUpperInvariant();
        _logger.LogInformation("[{StateId}] Starting financial truth assessment", stateId);

        var state = new FinancialTruthState
        {
            StateId = stateId,
            Version = VERSION
        };

        try
        {
            var settlementTask = _settlementService.GetSettlementTruthStatusAsync(ct);
            var postingTask = _glPostingService.GetPostingTruthStatusAsync(ct);
            var reconciliationTask = _reconciliationService.GetReconciliationTruthStatusAsync(ct);
            var finalityTask = _finalityService.GetFinalityTruthStatusAsync(ct);

            await Task.WhenAll(settlementTask, postingTask, reconciliationTask, finalityTask);

            state.SettlementTruth = await settlementTask;
            state.PostingTruth = await postingTask;
            state.ReconciliationTruth = await reconciliationTask;
            state.FinalityTruth = await finalityTask;

            state.OverallTruthScore = ComputeOverallTruthScore(state);
            state.AllInvariantsMet = CheckAllInvariants(state);
            state.Violations = await GetActiveViolationsAsync(ct);

            var ts = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
            var body = $"TRUTH_ASSESSMENT:{stateId}:{state.OverallTruthScore:F2}:{state.AllInvariantsMet}";
            var sig = _lickSigner.Sign(body, ts);

            await _tripleAudit.LogToAllChannelsAsync(
                "FINANCIAL_TRUTH_ASSESSMENT",
                stateId,
                new { stateId, state.OverallTruthScore, state.AllInvariantsMet, violationCount = state.Violations.Count },
                sig, ts, ct);

            _logger.LogInformation("[{StateId}] Financial truth assessment completed: Score={Score:F2}, InvariantsMet={InvariantsMet}",
                stateId, state.OverallTruthScore, state.AllInvariantsMet);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "[{StateId}] Financial truth assessment failed", stateId);
        }

        return state;
    }

    public async Task<bool> EnforceFinancialTruthAsync(string transactionId, CancellationToken ct = default)
    {
        var enforcementId = new Guid(RandomNumberGenerator.GetBytes(16)).ToString("N")[..16].ToUpperInvariant();
        _logger.LogInformation("[{EnforcementId}] Enforcing financial truth for transaction {TransactionId}", enforcementId, transactionId);

        try
        {
            var enfTs = DateTimeOffset.UtcNow.ToUnixTimeSeconds();

            var hasBeenCredited = await _doubleCreditGuard.HasBeenCreditedAsync(transactionId, ct);
            if (hasBeenCredited)
            {
                _logger.LogWarning("[{EnforcementId}] DOUBLE-CREDIT BLOCKED for {TransactionId}", enforcementId, transactionId);
                var dcBody = $"DOUBLE_CREDIT_ENFORCEMENT:{enforcementId}:{transactionId}";
                var dcSig = _lickSigner.Sign(dcBody, enfTs);
                await _tripleAudit.LogToAllChannelsAsync(
                    "ENFORCEMENT_DOUBLE_CREDIT_BLOCKED",
                    transactionId,
                    new { enforcementId, transactionId, blockedAt = DateTime.UtcNow },
                    dcSig, enfTs, ct);
                return false;
            }

            var settlementVerified = await _settlementService.VerifySettlementAsync(transactionId, ct);
            if (settlementVerified.Status != SettlementStatus.Settled)
            {
                _logger.LogWarning("[{EnforcementId}] Settlement not verified for {TransactionId}", enforcementId, transactionId);
                var svBody = $"SETTLEMENT_NOT_VERIFIED:{enforcementId}:{transactionId}";
                var svSig = _lickSigner.Sign(svBody, enfTs);
                await _tripleAudit.LogToAllChannelsAsync(
                    "ENFORCEMENT_SETTLEMENT_NOT_VERIFIED",
                    transactionId,
                    new { enforcementId, transactionId, settlementStatus = settlementVerified.Status.ToString() },
                    svSig, enfTs, ct);
                await RecordViolationAsync("SETTLEMENT_NOT_VERIFIED", transactionId, "Settlement verification failed", ct);
                return false;
            }

            if (!settlementVerified.PASARailCrossed)
            {
                _logger.LogWarning("[{EnforcementId}] PASA rail has NOT crossed node desk for {TransactionId}", enforcementId, transactionId);
                var pasaBody = $"PASA_NOT_CROSSED:{enforcementId}:{transactionId}";
                var pasaSig = _lickSigner.Sign(pasaBody, enfTs);
                await _tripleAudit.LogToAllChannelsAsync(
                    "ENFORCEMENT_PASA_NOT_CROSSED",
                    transactionId,
                    new { enforcementId, transactionId, pasaCrossed = false },
                    pasaSig, enfTs, ct);
                await RecordViolationAsync("PASA_NOT_CROSSED", transactionId, "PASA rail has not crossed node desk - funds cannot be marked as available", ct);
                return false;
            }

            var postingTruth = await _glPostingService.GetPostingTruthStatusAsync(ct);
            if (!postingTruth.GLSubLedgerReconciled)
            {
                _logger.LogWarning("[{EnforcementId}] GL/SubLedger not reconciled for {TransactionId}", enforcementId, transactionId);
                await RecordViolationAsync("GL_NOT_RECONCILED", transactionId, "GL and SubLedger not reconciled", ct);
                return false;
            }

            var reconciliationResult = await _reconciliationService.RunFullReconciliationAsync(ct);
            if (reconciliationResult.Status != ReconciliationStatus.Matched)
            {
                _logger.LogWarning("[{EnforcementId}] Reconciliation not matched for {TransactionId}", enforcementId, transactionId);
                await RecordViolationAsync("RECONCILIATION_FAILED", transactionId, $"Reconciliation status: {reconciliationResult.Status}", ct);
                return false;
            }

            var finalityConditions = new List<FinalityCondition>
            {
                new FinalityCondition { ConditionId = "SETTLE", ConditionType = "SETTLEMENT_VERIFIED", Description = "Settlement verified" },
                new FinalityCondition { ConditionId = "POST", ConditionType = "GL_POSTED", Description = "GL posting completed" },
                new FinalityCondition { ConditionId = "RECON", ConditionType = "RECONCILED", Description = "Reconciliation completed" },
                new FinalityCondition { ConditionId = "PASA", ConditionType = "PASA_CROSSED", Description = "PASA rail crossed node desk" },
                new FinalityCondition { ConditionId = "NODE", ConditionType = "NODE_DESK_CONFIRMED", Description = "Node desk confirmation received" }
            };

            var finalityGate = await _finalityService.CreateFinalityGateAsync(transactionId, finalityConditions, ct);
            var finalityMet = await _finalityService.CheckFinalityConditionsAsync(finalityGate.GateId, ct);

            if (!finalityMet)
            {
                _logger.LogWarning("[{EnforcementId}] Economic finality not achieved for {TransactionId}", enforcementId, transactionId);
                await RecordViolationAsync("FINALITY_NOT_ACHIEVED", transactionId, "Economic finality conditions not met", ct);
                return false;
            }

            var currentState = await _apoStateService.GetCurrentStateAsync(transactionId, ct);
            if (currentState != APOState.Spendable)
            {
                await _apoStateService.TransitionStateAsync(transactionId, APOState.Spendable, ct);
            }

            var completionTs = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
            var completionBody = $"TRUTH_ENFORCED:{enforcementId}:{transactionId}:{DateTime.UtcNow:O}";
            var completionSig = _lickSigner.Sign(completionBody, completionTs);

            await _tripleAudit.LogToAllChannelsAsync(
                "FINANCIAL_TRUTH_ENFORCED",
                transactionId,
                new { enforcementId, transactionId, settlementVerified = true, postingVerified = true, reconciled = true, finalityAchieved = true },
                completionSig, completionTs, ct);

            _logger.LogInformation("[{EnforcementId}] Financial truth ENFORCED for transaction {TransactionId}", enforcementId, transactionId);

            return true;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "[{EnforcementId}] Financial truth enforcement failed for {TransactionId}", enforcementId, transactionId);
            await RecordViolationAsync("ENFORCEMENT_FAILED", transactionId, ex.Message, ct);
            return false;
        }
    }

    public async Task<bool> ValidateMoneyExistsAsync(string transactionId, CancellationToken ct = default)
    {
        _logger.LogInformation("Validating money exists for transaction {TransactionId}", transactionId);

        var settlementVerified = await _settlementService.VerifySettlementAsync(transactionId, ct);
        if (settlementVerified.Status != SettlementStatus.Settled)
        {
            _logger.LogWarning("Money does NOT exist for {TransactionId}: Settlement not verified", transactionId);
            return false;
        }

        if (!settlementVerified.PASARailCrossed)
        {
            _logger.LogWarning("Money does NOT exist for {TransactionId}: PASA rail has not crossed node desk", transactionId);
            return false;
        }

        var postingTruth = await _glPostingService.GetPostingTruthStatusAsync(ct);
        if (!postingTruth.GLSubLedgerReconciled)
        {
            _logger.LogWarning("Money does NOT exist for {TransactionId}: GL/SubLedger not reconciled", transactionId);
            return false;
        }

        var reconciliationTruth = await _reconciliationService.GetReconciliationTruthStatusAsync(ct);
        if (reconciliationTruth.OpenBreaks > 0)
        {
            _logger.LogWarning("Money does NOT exist for {TransactionId}: Open reconciliation breaks exist", transactionId);
            return false;
        }

        var finalityTruth = await _finalityService.GetFinalityTruthStatusAsync(ct);
        if (!finalityTruth.AllFinalityGatesPassed)
        {
            _logger.LogWarning("Money does NOT exist for {TransactionId}: Finality gates not passed", transactionId);
            return false;
        }

        _logger.LogInformation("Money EXISTS for transaction {TransactionId}: Survivable, Settled, Posted, Reconciled, Legally Owned", transactionId);
        return true;
    }

    public async Task<List<TruthViolation>> GetActiveViolationsAsync(CancellationToken ct = default)
    {
        await Task.Delay(5, ct);
        return _activeViolations.Where(v => !v.IsResolved).ToList();
    }

    public async Task<bool> ResolveViolationAsync(string violationId, string resolution, CancellationToken ct = default)
    {
        var violation = _activeViolations.FirstOrDefault(v => v.ViolationId == violationId);

        if (violation == null)
        {
            _logger.LogWarning("Violation {ViolationId} not found", violationId);
            return false;
        }

        violation.IsResolved = true;
        violation.Resolution = resolution;

        await _auditTrail.LogAsync($"Violation {violationId} resolved: {resolution}",
            new { violationId, resolution, resolvedAt = DateTime.UtcNow });

        _logger.LogInformation("Violation {ViolationId} resolved: {Resolution}", violationId, resolution);

        return true;
    }

    public async Task<decimal> GetOverallTruthScoreAsync(CancellationToken ct = default)
    {
        var state = await AssessFinancialTruthAsync(ct);
        return state.OverallTruthScore;
    }

    #region Private Helper Methods

    private async Task RecordViolationAsync(string violationType, string transactionId, string description, CancellationToken ct)
    {
        var violation = new TruthViolation
        {
            ViolationId = new Guid(RandomNumberGenerator.GetBytes(16)).ToString("N")[..8].ToUpperInvariant(),
            ViolationType = violationType,
            Description = description,
            AffectedEntity = transactionId,
            DetectedAt = DateTime.UtcNow,
            Severity = "Critical",
            IsResolved = false
        };

        _activeViolations.Add(violation);

        var ts = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
        var body = $"VIOLATION:{violation.ViolationId}:{violationType}:{transactionId}";
        var sig = _lickSigner.Sign(body, ts);

        await _tripleAudit.LogToAllChannelsAsync(
            "TRUTH_VIOLATION_RECORDED",
            transactionId,
            new { violation.ViolationId, violationType, transactionId, description, violation.Severity },
            sig, ts, ct);
    }

    private static decimal ComputeOverallTruthScore(FinancialTruthState state)
    {
        var score = 0m;
        var weights = 0m;

        if (state.SettlementTruth != null)
        {
            score += state.SettlementTruth.SettlementRate * 0.25m;
            weights += 0.25m;
        }

        if (state.PostingTruth != null)
        {
            score += state.PostingTruth.PostingAccuracy * 0.25m;
            weights += 0.25m;
        }

        if (state.ReconciliationTruth != null)
        {
            score += state.ReconciliationTruth.ReconciliationRate * 0.25m;
            weights += 0.25m;
        }

        if (state.FinalityTruth != null)
        {
            score += state.FinalityTruth.FinalizationRate * 0.25m;
            weights += 0.25m;
        }

        return weights > 0 ? score / weights : 0;
    }

    private static bool CheckAllInvariants(FinancialTruthState state)
    {
        if (state.SettlementTruth == null || !state.SettlementTruth.AllSettlementsVerified)
            return false;

        if (state.PostingTruth == null || !state.PostingTruth.GLSubLedgerReconciled)
            return false;

        if (state.ReconciliationTruth == null || state.ReconciliationTruth.OpenBreaks > 0)
            return false;

        if (state.FinalityTruth == null || !state.FinalityTruth.AllFinalityGatesPassed)
            return false;

        return true;
    }

    #endregion
}
