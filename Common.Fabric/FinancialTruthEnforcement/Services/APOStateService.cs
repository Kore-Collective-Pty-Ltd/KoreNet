using System;
using System.Collections.Concurrent;
using System.Collections.Generic;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using Common.Fabric.FinancialTruthEnforcement.Interfaces;
using Common.Fabric.FinancialTruthEnforcement.Models;
using Common.Fabric.Audit;
using Common.Fabric.Security;
using Common.Fabric.SettlementTruth;

namespace Common.Fabric.FinancialTruthEnforcement.Services;

public class APOStateService : IAPOStateService
{
    private readonly ILogger<APOStateService> _logger;
    private readonly IAuditTrail _auditTrail;
    private readonly ITripleAuditService _tripleAudit;
    private readonly ILickSigner _lickSigner;
    private readonly IDoubleCreditGuard _doubleCreditGuard;
    private readonly INodeDeskVerificationService _nodeDeskVerification;

    private static readonly ConcurrentDictionary<string, APOState> _transactionStates = new();
    private static readonly ConcurrentDictionary<string, List<APOStateTransition>> _transitionHistory = new();
    private static readonly ConcurrentDictionary<string, TransactionLedgerState> _ledgerStates = new();

    private static readonly Dictionary<APOState, APOStateRequirements> StateRequirements = new()
    {
        [APOState.Invisible] = new APOStateRequirements
        {
            State = APOState.Invisible,
            RequiredConditions = new List<string> { "Transaction initiated" },
            RequiresPASARailCrossing = false,
            RequiresNodeDeskConfirmation = false,
            RequiresSettlementVerification = false,
            RequiresGLPosting = false,
            RequiresReconciliation = false,
            MinimumHoldTime = TimeSpan.Zero
        },
        [APOState.Visible] = new APOStateRequirements
        {
            State = APOState.Visible,
            RequiredConditions = new List<string>
            {
                "Transaction acknowledged by receiving institution",
                "Initial compliance checks passed",
                "AML screening completed",
                "Ledger status filter passed: CoreStatus IN (POSTED, SETTLED) AND KoreStatus IN (SYNCED, ANCHORED, VERIFIED)"
            },
            RequiresPASARailCrossing = false,
            RequiresNodeDeskConfirmation = false,
            RequiresSettlementVerification = false,
            RequiresGLPosting = false,
            RequiresReconciliation = false,
            MinimumHoldTime = TimeSpan.Zero
        },
        [APOState.Dependable] = new APOStateRequirements
        {
            State = APOState.Dependable,
            RequiredConditions = new List<string>
            {
                "Settlement rail confirmation (PASA node desk crossing VERIFIED -OR- SWIFT gpi status ACSP/ACCC)",
                "Settlement instruction accepted",
                "Counterparty confirmation received",
                "Ledger status filter passed: CoreStatus IN (POSTED, SETTLED) AND KoreStatus IN (SYNCED, ANCHORED, VERIFIED)"
            },
            RequiresPASARailCrossing = true,
            AcceptsSwiftGpiConfirmation = true,
            RequiresNodeDeskConfirmation = false,
            RequiresSettlementVerification = true,
            RequiresGLPosting = false,
            RequiresReconciliation = false,
            MinimumHoldTime = TimeSpan.FromMinutes(15)
        },
        [APOState.Available] = new APOStateRequirements
        {
            State = APOState.Available,
            RequiredConditions = new List<string>
            {
                "Settlement rail finalized (PASA node desk FINAL -OR- SWIFT gpi status ACCC)",
                "Node desk or gpi confirmation received",
                "Settlement verified and finalized",
                "GL posting completed",
                "Sub-ledger posting completed",
                "Ledger status filter passed: CoreStatus IN (POSTED, SETTLED) AND KoreStatus IN (SYNCED, ANCHORED, VERIFIED)"
            },
            RequiresPASARailCrossing = true,
            AcceptsSwiftGpiConfirmation = true,
            RequiresNodeDeskConfirmation = true,
            RequiresSettlementVerification = true,
            RequiresGLPosting = true,
            RequiresReconciliation = false,
            MinimumHoldTime = TimeSpan.FromMinutes(30)
        },
        [APOState.Spendable] = new APOStateRequirements
        {
            State = APOState.Spendable,
            RequiredConditions = new List<string>
            {
                "All AVAILABLE conditions met",
                "Reconciliation completed",
                "Economic finality achieved",
                "No legal holds",
                "No fraud holds",
                "No AML holds",
                "No internal review holds",
                "Ledger status filter passed: CoreStatus IN (POSTED, SETTLED) AND KoreStatus IN (SYNCED, ANCHORED, VERIFIED)"
            },
            RequiresPASARailCrossing = true,
            AcceptsSwiftGpiConfirmation = true,
            RequiresNodeDeskConfirmation = true,
            RequiresSettlementVerification = true,
            RequiresGLPosting = true,
            RequiresReconciliation = true,
            MinimumHoldTime = TimeSpan.FromHours(1)
        }
    };

    public APOStateService(
        ILogger<APOStateService> logger,
        IAuditTrail auditTrail,
        ITripleAuditService tripleAudit,
        ILickSigner lickSigner,
        IDoubleCreditGuard doubleCreditGuard,
        INodeDeskVerificationService nodeDeskVerification)
    {
        _logger = logger;
        _auditTrail = auditTrail;
        _tripleAudit = tripleAudit;
        _lickSigner = lickSigner;
        _doubleCreditGuard = doubleCreditGuard;
        _nodeDeskVerification = nodeDeskVerification;
    }

    public Task<APOState> GetCurrentStateAsync(string transactionId, CancellationToken ct = default)
    {
        if (_transactionStates.TryGetValue(transactionId, out var state))
        {
            return Task.FromResult(state);
        }

        return Task.FromResult(APOState.Invisible);
    }

    public async Task<APOStateTransition> TransitionStateAsync(string transactionId, APOState targetState, CancellationToken ct = default)
    {
        var currentState = await GetCurrentStateAsync(transactionId, ct);

        var ts = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
        var signBody = $"{transactionId}:{currentState}:{targetState}:{ts}";
        var lickSig = _lickSigner.Sign(signBody, ts);

        _logger.LogInformation(
            "APO transition attempt for {TransactionId}: {From} -> {To} [LICK-signed]",
            transactionId, currentState, targetState);

        var transition = new APOStateTransition
        {
            TransactionId = transactionId,
            FromState = currentState,
            ToState = targetState
        };

        var creditCheck = await _doubleCreditGuard.CheckAndReserveTransitionAsync(transactionId, targetState, ct);
        if (!creditCheck.IsAllowed)
        {
            _logger.LogWarning(
                "APO transition REJECTED (double-credit): {TransactionId} -> {To}: {Reason}",
                transactionId, targetState, creditCheck.Reason);

            await _tripleAudit.LogToAllChannelsAsync(
                "APO_TRANSITION_REJECTED_DOUBLE_CREDIT",
                transactionId,
                new { transactionId, currentState = currentState.ToString(), targetState = targetState.ToString(), creditCheck.Reason },
                lickSig, ts, ct);

            transition.Reason = creditCheck.Reason;
            return transition;
        }

        var transitionId = creditCheck.TransitionId;
        transition.TransitionId = transitionId;

        try
        {
            var isValid = await ValidateStateTransitionAsync(transactionId, currentState, targetState, ct);
            if (!isValid)
            {
                _logger.LogWarning(
                    "[{TransitionId}] APO transition REJECTED: {From} -> {To} - invalid transition",
                    transitionId, currentState, targetState);

                await _tripleAudit.LogToAllChannelsAsync(
                    "APO_TRANSITION_REJECTED_INVALID",
                    transactionId,
                    new { transitionId, transactionId, from = currentState.ToString(), to = targetState.ToString() },
                    lickSig, ts, ct);

                await _doubleCreditGuard.RollbackTransitionAsync(transactionId, targetState, transitionId, ct);
                return transition;
            }

            if (targetState >= APOState.Visible)
            {
                var ledgerValidation = ValidateLedgerStatus(transactionId);
                if (!ledgerValidation.IsValid)
                {
                    _logger.LogWarning(
                        "[{TransitionId}] APO transition BLOCKED: Ledger status filter failed - {Reason}",
                        transitionId, ledgerValidation.Reason);

                    await _tripleAudit.LogToAllChannelsAsync(
                        "APO_TRANSITION_BLOCKED_LEDGER_FILTER",
                        transactionId,
                        new
                        {
                            transitionId,
                            transactionId,
                            targetState = targetState.ToString(),
                            coreStatus = ledgerValidation.CoreStatus.ToString(),
                            koreStatus = ledgerValidation.KoreStatus.ToString(),
                            ledgerValidation.Reason
                        },
                        lickSig, ts, ct);

                    await _doubleCreditGuard.RollbackTransitionAsync(transactionId, targetState, transitionId, ct);
                    transition.Reason = $"Ledger status filter failed: {ledgerValidation.Reason}";
                    return transition;
                }
            }

            var requirements = await GetStateRequirementsAsync(targetState, ct);
            transition.Prerequisites = requirements.RequiredConditions;

            if (requirements.RequiresPASARailCrossing)
            {
                var nodeDeskStatus = await _nodeDeskVerification.GetNodeDeskStatusAsync(transactionId, ct);
                var isSwiftGpi = nodeDeskStatus.Found && nodeDeskStatus.Rail == PasaRail.SWIFT_GPI;

                if (isSwiftGpi && requirements.AcceptsSwiftGpiConfirmation)
                {
                    transition.PASARailVerified = nodeDeskStatus.CanProgressVisibility;

                    if (!nodeDeskStatus.CanProgressVisibility)
                    {
                        _logger.LogWarning(
                            "[{TransitionId}] APO transition BLOCKED: SWIFT gpi settlement NOT confirmed for {TransactionId} - NodeDeskStatus {Status}",
                            transitionId, transactionId, nodeDeskStatus.Status);

                        await _tripleAudit.LogToAllChannelsAsync(
                            "APO_TRANSITION_BLOCKED_SWIFT_GPI_NOT_CONFIRMED",
                            transactionId,
                            new
                            {
                                transitionId,
                                transactionId,
                                targetState = targetState.ToString(),
                                settlementRail = "SWIFT_GPI",
                                currentNodeDeskStatus = nodeDeskStatus.Status.ToString(),
                                requiredStatus = "FINAL (gpi ACCC)"
                            },
                            lickSig, ts, ct);

                        await _doubleCreditGuard.RollbackTransitionAsync(transactionId, targetState, transitionId, ct);
                        transition.Reason = $"SWIFT gpi settlement not confirmed. Current status: {nodeDeskStatus.Status}. Required: FINAL (gpi ACCC).";
                        return transition;
                    }

                    _logger.LogInformation(
                        "[{TransitionId}] SWIFT gpi settlement confirmed for {TransactionId} - bypassing PASA rail requirement",
                        transitionId, transactionId);
                }
                else
                {
                    var pasaVerification = await _nodeDeskVerification.CanProgressVisibilityAsync(
                        transactionId,
                        MapAPOStateToVisibilityState(targetState),
                        ct);

                    transition.PASARailVerified = pasaVerification.IsAllowed;

                    if (!pasaVerification.IsAllowed)
                    {
                        _logger.LogWarning(
                            "[{TransitionId}] APO transition BLOCKED: PASA rail node desk crossing NOT verified - {Reason}",
                            transitionId, pasaVerification.Reason);

                        await _tripleAudit.LogToAllChannelsAsync(
                            "APO_TRANSITION_BLOCKED_PASA_NOT_CROSSED",
                            transactionId,
                            new
                            {
                                transitionId,
                                transactionId,
                                targetState = targetState.ToString(),
                                currentNodeDeskStatus = pasaVerification.CurrentStatus.ToString(),
                                requiredNodeDeskStatus = pasaVerification.RequiredStatus.ToString(),
                                pasaVerification.Reason
                            },
                            lickSig, ts, ct);

                        await _doubleCreditGuard.RollbackTransitionAsync(transactionId, targetState, transitionId, ct);
                        transition.Reason = pasaVerification.Reason;
                        return transition;
                    }
                }
            }

            if (requirements.RequiresNodeDeskConfirmation)
            {
                var nodeDeskStatusForConfirm = await _nodeDeskVerification.GetNodeDeskStatusAsync(transactionId, ct);
                var isSwiftGpiForConfirm = nodeDeskStatusForConfirm.Found && nodeDeskStatusForConfirm.Rail == PasaRail.SWIFT_GPI;

                if (isSwiftGpiForConfirm && requirements.AcceptsSwiftGpiConfirmation)
                {
                    if (!nodeDeskStatusForConfirm.CanProgressVisibility)
                    {
                        _logger.LogWarning(
                            "[{TransitionId}] APO transition BLOCKED: SWIFT gpi node desk confirmation NOT received",
                            transitionId);

                        await _tripleAudit.LogToAllChannelsAsync(
                            "APO_TRANSITION_BLOCKED_SWIFT_GPI_NODE_DESK",
                            transactionId,
                            new { transitionId, transactionId, targetState = targetState.ToString(), nodeDeskStatus = nodeDeskStatusForConfirm.Status.ToString(), rail = "SWIFT_GPI" },
                            lickSig, ts, ct);

                        await _doubleCreditGuard.RollbackTransitionAsync(transactionId, targetState, transitionId, ct);
                        transition.Reason = "SWIFT gpi node desk confirmation not received";
                        return transition;
                    }

                    transition.NodeDeskConfirmation = $"SWIFT-GPI-{transitionId}-CONFIRMED";
                }
                else
                {
                    if (!nodeDeskStatusForConfirm.Found || !nodeDeskStatusForConfirm.CanProgressVisibility)
                    {
                        _logger.LogWarning(
                            "[{TransitionId}] APO transition BLOCKED: Node desk confirmation NOT received",
                            transitionId);

                        await _tripleAudit.LogToAllChannelsAsync(
                            "APO_TRANSITION_BLOCKED_NODE_DESK",
                            transactionId,
                            new { transitionId, transactionId, targetState = targetState.ToString(), nodeDeskStatus = nodeDeskStatusForConfirm.Status.ToString() },
                            lickSig, ts, ct);

                        await _doubleCreditGuard.RollbackTransitionAsync(transactionId, targetState, transitionId, ct);
                        transition.Reason = "Node desk confirmation not received";
                        return transition;
                    }

                    transition.NodeDeskConfirmation = $"NODEDESK-{transitionId}-CONFIRMED";
                }
            }

            transition.AllPrerequisitesMet = true;
            _transactionStates[transactionId] = targetState;

            _transitionHistory.AddOrUpdate(
                transactionId,
                _ => new List<APOStateTransition> { transition },
                (_, list) => { list.Add(transition); return list; });

            await _doubleCreditGuard.ConfirmTransitionAsync(transactionId, targetState, transitionId, ct);

            var confirmTs = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
            var confirmBody = $"COMPLETED:{transactionId}:{currentState}:{targetState}:{transitionId}";
            var confirmSig = _lickSigner.Sign(confirmBody, confirmTs);

            await _tripleAudit.LogToAllChannelsAsync(
                "APO_TRANSITION_COMPLETED",
                transactionId,
                new
                {
                    transitionId,
                    transactionId,
                    from = currentState.ToString(),
                    to = targetState.ToString(),
                    transition.PASARailVerified,
                    transition.NodeDeskConfirmation,
                    transition.AllPrerequisitesMet
                },
                confirmSig, confirmTs, ct);

            _logger.LogInformation(
                "[{TransitionId}] APO transition COMPLETED: {From} -> {To} [LICK-signed, triple-audited]",
                transitionId, currentState, targetState);

            return transition;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "[{TransitionId}] APO transition FAILED for {TransactionId}", transitionId, transactionId);
            await _doubleCreditGuard.RollbackTransitionAsync(transactionId, targetState, transitionId, ct);
            throw;
        }
    }

    public Task<bool> ValidateStateTransitionAsync(string transactionId, APOState fromState, APOState toState, CancellationToken ct = default)
    {
        var validTransitions = new Dictionary<APOState, List<APOState>>
        {
            [APOState.Invisible] = new List<APOState> { APOState.Visible },
            [APOState.Visible] = new List<APOState> { APOState.Dependable, APOState.Invisible },
            [APOState.Dependable] = new List<APOState> { APOState.Available, APOState.Visible },
            [APOState.Available] = new List<APOState> { APOState.Spendable, APOState.Dependable },
            [APOState.Spendable] = new List<APOState> { APOState.Available }
        };

        if (!validTransitions.TryGetValue(fromState, out var allowedTargets))
        {
            return Task.FromResult(false);
        }

        return Task.FromResult(allowedTargets.Contains(toState));
    }

    public Task<APOStateRequirements> GetStateRequirementsAsync(APOState state, CancellationToken ct = default)
    {
        if (StateRequirements.TryGetValue(state, out var requirements))
        {
            return Task.FromResult(requirements);
        }

        return Task.FromResult(new APOStateRequirements
        {
            State = state,
            RequiredConditions = new List<string>()
        });
    }

    public Task<List<APOStateTransition>> GetTransitionHistoryAsync(string transactionId, CancellationToken ct = default)
    {
        if (_transitionHistory.TryGetValue(transactionId, out var history))
        {
            return Task.FromResult(history);
        }

        return Task.FromResult(new List<APOStateTransition>());
    }

    public void SetLedgerState(string transactionId, CoreStatus coreStatus, KoreStatus koreStatus)
    {
        _ledgerStates[transactionId] = new TransactionLedgerState
        {
            TransactionId = transactionId,
            CoreStatus = coreStatus,
            KoreStatus = koreStatus,
            LastUpdated = DateTime.UtcNow,
            UpdatedBy = "APOStateService"
        };
    }

    private LedgerStatusValidationResult ValidateLedgerStatus(string transactionId)
    {
        if (!_ledgerStates.TryGetValue(transactionId, out var ledgerState))
        {
            return new LedgerStatusValidationResult
            {
                IsValid = false,
                CoreStatus = CoreStatus.PENDING,
                KoreStatus = KoreStatus.PENDING,
                Reason = $"No ledger state found for transaction {transactionId}. " +
                         "CoreStatus must be IN (POSTED, SETTLED) AND KoreStatus must be IN (SYNCED, ANCHORED, VERIFIED)."
            };
        }

        return LedgerStatusFilter.Validate(ledgerState.CoreStatus, ledgerState.KoreStatus);
    }

    private static VisibilityState MapAPOStateToVisibilityState(APOState apoState)
    {
        return apoState switch
        {
            APOState.Visible => VisibilityState.VISIBLE,
            APOState.Dependable => VisibilityState.DEPENDABLE,
            APOState.Available => VisibilityState.AVAILABLE,
            APOState.Spendable => VisibilityState.SPENDABLE,
            _ => VisibilityState.VISIBLE
        };
    }
}
