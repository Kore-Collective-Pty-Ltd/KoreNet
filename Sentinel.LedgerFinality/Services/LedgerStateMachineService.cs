using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging;
using Sentinel.LedgerFinality.Data;
using Sentinel.LedgerFinality.Entities;
using Sentinel.LedgerFinality.Enums;
using Sentinel.LedgerFinality.Models;

namespace Sentinel.LedgerFinality.Services;

/// <summary>
/// Phase 0 & 1: Canonical Ledger State Machine Service
/// Implements the single source of truth for ledger state transitions.
/// Enforces global invariants and raises LedgerStateMismatchException on violations.
/// </summary>
public interface ILedgerStateMachineService
{
    Task<LedgerFinalityTransaction> CreateTransactionAsync(CreateTransactionRequest request);
    Task<LedgerFinalityTransaction> TransitionStateAsync(Guid transactionId, LedgerState newState, StateTransitionEvidence evidence);
    Task<LedgerFinalityTransaction?> GetTransactionAsync(Guid transactionId);
    Task<LedgerFinalityTransaction?> GetTransactionByKoreIdAsync(string koreId);
    Task<IEnumerable<LedgerFinalityTransaction>> GetTransactionsInStateAsync(LedgerState state);
    Task<IEnumerable<LedgerFinalityTransaction>> GetTransactionsInViolationAsync();
    Task ValidateInvariantsAsync(Guid transactionId);
    Task<bool> IsValidTransitionAsync(LedgerState fromState, LedgerState toState);
}

public class LedgerStateMachineService : ILedgerStateMachineService
{
    private readonly LedgerFinalityDbContext _dbContext;
    private readonly ILickSignatureService _lickService;
    private readonly ILogger<LedgerStateMachineService> _logger;

    // Valid state transitions
    private static readonly Dictionary<LedgerState, LedgerState[]> ValidTransitions = new()
    {
        [LedgerState.INITIATED] = new[] { LedgerState.ACKNOWLEDGED, LedgerState.FAILED, LedgerState.REJECTED },
        [LedgerState.ACKNOWLEDGED] = new[] { LedgerState.SETTLED, LedgerState.FAILED, LedgerState.REJECTED },
        [LedgerState.SETTLED] = new[] { LedgerState.POSTED, LedgerState.RETURNED, LedgerState.VIOLATION },
        [LedgerState.POSTED] = new[] { LedgerState.AVAILABLE, LedgerState.FROZEN, LedgerState.VIOLATION },
        [LedgerState.AVAILABLE] = new[] { LedgerState.SPENDABLE, LedgerState.FROZEN, LedgerState.VIOLATION },
        [LedgerState.SPENDABLE] = Array.Empty<LedgerState>(), // Terminal state
        [LedgerState.FAILED] = Array.Empty<LedgerState>(), // Terminal state
        [LedgerState.REJECTED] = Array.Empty<LedgerState>(), // Terminal state
        [LedgerState.RETURNED] = Array.Empty<LedgerState>(), // Terminal state
        [LedgerState.FROZEN] = new[] { LedgerState.POSTED, LedgerState.AVAILABLE, LedgerState.SPENDABLE, LedgerState.VIOLATION },
        [LedgerState.VIOLATION] = new[] { LedgerState.FROZEN } // Can only be frozen after violation
    };

    public LedgerStateMachineService(
        LedgerFinalityDbContext dbContext,
        ILickSignatureService lickService,
        ILogger<LedgerStateMachineService> logger)
    {
        _dbContext = dbContext;
        _lickService = lickService;
        _logger = logger;
    }

    public async Task<LedgerFinalityTransaction> CreateTransactionAsync(CreateTransactionRequest request)
    {
        var transaction = new LedgerFinalityTransaction
        {
            KoreId = request.KoreId,
            Uetr = request.Uetr,
            Imad = request.Imad,
            Omad = request.Omad,
            AmountMinorUnits = request.AmountMinorUnits,
            Currency = request.Currency,
            SenderBankCode = request.SenderBankCode,
            ReceiverBankCode = request.ReceiverBankCode,
            Corridor = request.Corridor,
            AccountType = request.AccountType,
            RailType = request.RailType,
            CurrentState = LedgerState.INITIATED,
            InitiatedAt = DateTime.UtcNow
        };

        // Generate LICK signature for initial state
        var signatureData = BuildSignatureData(transaction, LedgerState.INITIATED);
        transaction.LickSignature = await _lickService.GenerateSignatureAsync(signatureData);
        transaction.LickSignedAt = DateTime.UtcNow;

        // Create initial state transition record
        var initialTransition = CreateStateTransition(
            transaction.Id,
            LedgerState.INITIATED,
            LedgerState.INITIATED,
            transaction.KoreId,
            "TRANSACTION_CREATED",
            "Transaction initiated",
            null);

        transaction.StateTransitions.Add(initialTransition);
        transaction.StateChainHash = initialTransition.TransitionHash;

        _dbContext.Transactions.Add(transaction);
        await _dbContext.SaveChangesAsync();

        _logger.LogInformation(
            "Created ledger finality transaction {TransactionId} with KoreId {KoreId} in state {State}",
            transaction.Id, transaction.KoreId, transaction.CurrentState);

        return transaction;
    }

    public async Task<LedgerFinalityTransaction> TransitionStateAsync(
        Guid transactionId,
        LedgerState newState,
        StateTransitionEvidence evidence)
    {
        var transaction = await _dbContext.Transactions
            .Include(t => t.StateTransitions)
            .FirstOrDefaultAsync(t => t.Id == transactionId);

        if (transaction == null)
        {
            throw new LedgerStateMismatchException(
                $"Transaction {transactionId} not found",
                LedgerViolationType.INVARIANT_VIOLATION);
        }

        // Validate transition is allowed
        if (!await IsValidTransitionAsync(transaction.CurrentState, newState))
        {
            throw new LedgerStateMismatchException(
                $"Invalid state transition from {transaction.CurrentState} to {newState} for transaction {transactionId}",
                LedgerViolationType.INVARIANT_VIOLATION);
        }

        var previousState = transaction.CurrentState;
        var previousHash = transaction.StateChainHash;

        // Update transaction state
        transaction.PreviousState = previousState;
        transaction.CurrentState = newState;
        transaction.StateVersion++;
        transaction.UpdatedAt = DateTime.UtcNow;

        // Update state-specific timestamps
        UpdateStateTimestamp(transaction, newState);

        // Generate new LICK signature
        var signatureData = BuildSignatureData(transaction, newState);
        transaction.LickSignature = await _lickService.GenerateSignatureAsync(signatureData);
        transaction.LickSignedAt = DateTime.UtcNow;

        // Create state transition record
        var transition = CreateStateTransition(
            transaction.Id,
            previousState,
            newState,
            transaction.KoreId,
            evidence.EvidenceType,
            evidence.TriggerEvidence,
            previousHash);

        // Calculate SLA deadline for next transition
        transition.NextTransitionSlaDeadline = CalculateNextSlaDeadline(transaction, newState);

        transaction.StateTransitions.Add(transition);
        // Entity keys are pre-populated by the constructor, so EF's "key is set" heuristic would
        // classify a transition discovered via the tracked parent's navigation as Modified and
        // emit an UPDATE for a row that was never inserted. Add explicitly to force Added.
        _dbContext.StateTransitions.Add(transition);
        transaction.StateChainHash = transition.TransitionHash;

        await _dbContext.SaveChangesAsync();

        _logger.LogInformation(
            "Transitioned transaction {TransactionId} from {FromState} to {ToState}",
            transactionId, previousState, newState);

        // Validate invariants after transition
        await ValidateInvariantsAsync(transactionId);

        return transaction;
    }

    public async Task<LedgerFinalityTransaction?> GetTransactionAsync(Guid transactionId)
    {
        return await _dbContext.Transactions
            .Include(t => t.StateTransitions)
            .Include(t => t.PostingAttestations)
            .Include(t => t.SpendabilityTests)
            .Include(t => t.NarrativeLocks)
            .Include(t => t.ViolationEvents)
            .FirstOrDefaultAsync(t => t.Id == transactionId);
    }

    public async Task<LedgerFinalityTransaction?> GetTransactionByKoreIdAsync(string koreId)
    {
        return await _dbContext.Transactions
            .Include(t => t.StateTransitions)
            .FirstOrDefaultAsync(t => t.KoreId == koreId);
    }

    public async Task<IEnumerable<LedgerFinalityTransaction>> GetTransactionsInStateAsync(LedgerState state)
    {
        return await _dbContext.Transactions
            .Where(t => t.CurrentState == state)
            .ToListAsync();
    }

    public async Task<IEnumerable<LedgerFinalityTransaction>> GetTransactionsInViolationAsync()
    {
        return await _dbContext.Transactions
            .Where(t => t.IsInViolation)
            .Include(t => t.ViolationEvents)
            .ToListAsync();
    }

    public async Task ValidateInvariantsAsync(Guid transactionId)
    {
        var transaction = await _dbContext.Transactions
            .Include(t => t.StateTransitions.OrderBy(s => s.TransitionedAt))
            .FirstOrDefaultAsync(t => t.Id == transactionId);

        if (transaction == null) return;

        // Check each invariant rule
        foreach (var rule in GlobalInvariantRules.AllRules)
        {
            await ValidateInvariantRule(transaction, rule);
        }
    }

    public Task<bool> IsValidTransitionAsync(LedgerState fromState, LedgerState toState)
    {
        if (!ValidTransitions.TryGetValue(fromState, out var validTargets))
        {
            return Task.FromResult(false); // Production: sync result wrapped
        }

        return Task.FromResult(validTargets.Contains(toState));
    }

    private async Task ValidateInvariantRule(LedgerFinalityTransaction transaction, InvariantRule rule)
    {
        // Find if transaction has been in the "from" state
        var fromStateTransition = transaction.StateTransitions
            .FirstOrDefault(t => t.ToState == rule.FromState);

        if (fromStateTransition == null) return;

        // Check if transaction has progressed to "to" state
        var toStateTransition = transaction.StateTransitions
            .FirstOrDefault(t => t.ToState == rule.ToState && t.TransitionedAt > fromStateTransition.TransitionedAt);

        if (toStateTransition != null) return; // Invariant satisfied

        // Check if SLA has been breached
        var slaDeadline = fromStateTransition.NextTransitionSlaDeadline;
        if (slaDeadline.HasValue && DateTime.UtcNow > slaDeadline.Value)
        {
            // Invariant violated - raise exception and record violation
            await RecordViolation(transaction, rule, fromStateTransition.TransitionedAt, slaDeadline.Value);

            throw new LedgerStateMismatchException(
                $"Invariant {rule.RuleCode} violated: {rule.Description}. " +
                $"Transaction {transaction.KoreId} stuck in {rule.FromState} since {fromStateTransition.TransitionedAt:O}",
                rule.ViolationType);
        }
    }

    private async Task RecordViolation(
        LedgerFinalityTransaction transaction,
        InvariantRule rule,
        DateTime stuckSince,
        DateTime slaDeadline)
    {
        var violation = new LedgerViolationEvent
        {
            TransactionId = transaction.Id,
            ViolationType = rule.ViolationType,
            ViolationCode = rule.RuleCode,
            Description = $"{rule.Description}. Transaction stuck in {rule.FromState} since {stuckSince:O}",
            Severity = rule.Severity,
            ExpectedState = rule.ToState,
            ActualState = transaction.CurrentState,
            BreachedSla = $"{rule.FromState}_TO_{rule.ToState}",
            SlaDeadline = slaDeadline,
            SlaOverage = DateTime.UtcNow - slaDeadline,
            ResponsibleBankCode = transaction.ReceiverBankCode,
            HasTriggeredAutoEscalation = true,
            AutoEscalationTriggeredAt = DateTime.UtcNow,
            EscalationTierAtViolation = transaction.EscalationTier,
            RecordHash = ComputeHash($"{transaction.Id}|{rule.RuleCode}|{DateTime.UtcNow:O}")
        };

        violation.LickSignature = await _lickService.GenerateSignatureAsync(
            $"{violation.Id}|{violation.ViolationCode}|{violation.DetectedAt:O}");

        transaction.IsInViolation = true;
        transaction.ViolationType = rule.ViolationType;
        transaction.ViolationDetectedAt = DateTime.UtcNow;

        _dbContext.ViolationEvents.Add(violation);
        await _dbContext.SaveChangesAsync();

        _logger.LogWarning(
            "Recorded violation {ViolationCode} for transaction {TransactionId}: {Description}",
            rule.RuleCode, transaction.Id, violation.Description);
    }

    private LedgerStateTransition CreateStateTransition(
        Guid transactionId,
        LedgerState fromState,
        LedgerState toState,
        string koreId,
        string evidenceType,
        string? triggerEvidence,
        string? previousHash)
    {
        var transitionedAt = DateTime.UtcNow;
        // Bind the exact stored timestamp, evidence and previous chain link.
        // Local LICK integrity does not establish institutional provenance.
        var transitionData = JsonSerializer.Serialize(new
        {
            Schema = "sentinel-ledger-transition.v2",
            TransactionId = transactionId,
            FromState = fromState.ToString(),
            ToState = toState.ToString(),
            TransitionedAt = transitionedAt.ToString("O"),
            KoreId = koreId,
            EvidenceType = evidenceType,
            TriggerEvidence = triggerEvidence,
            PreviousTransitionHash = previousHash
        });
        var transitionHash = ComputeHash(transitionData);

        return new LedgerStateTransition
        {
            TransactionId = transactionId,
            FromState = fromState,
            ToState = toState,
            TransitionedAt = transitionedAt,
            EvidenceType = evidenceType,
            TriggerEvidence = triggerEvidence,
            KoreId = koreId,
            TransitionHash = transitionHash,
            PreviousTransitionHash = previousHash,
            LickSignature = _lickService.GenerateSignatureAsync(transitionData).Result,
            WithinSla = true
        };
    }

    private void UpdateStateTimestamp(LedgerFinalityTransaction transaction, LedgerState newState)
    {
        switch (newState)
        {
            case LedgerState.ACKNOWLEDGED:
                transaction.AcknowledgedAt = DateTime.UtcNow;
                break;
            case LedgerState.SETTLED:
                transaction.SettledAt = DateTime.UtcNow;
                break;
            case LedgerState.POSTED:
                transaction.PostedAt = DateTime.UtcNow;
                break;
            case LedgerState.AVAILABLE:
                transaction.AvailableAt = DateTime.UtcNow;
                break;
            case LedgerState.SPENDABLE:
                transaction.SpendableAt = DateTime.UtcNow;
                break;
        }
    }

    private DateTime? CalculateNextSlaDeadline(LedgerFinalityTransaction transaction, LedgerState currentState)
    {
        // Get rail-specific SLA or default
        var railOverride = HardSlaConfiguration.RailOverrides.GetValueOrDefault(transaction.RailType);
        
        var baseHours = currentState switch
        {
            LedgerState.SETTLED => railOverride?.TXHours ?? HardSlaConfiguration.SlaTiers["T+X"].HoursFromSettlement,
            LedgerState.POSTED => 4, // POSTED to AVAILABLE should be quick
            LedgerState.AVAILABLE => 1, // AVAILABLE to SPENDABLE should be immediate
            _ => null as int?
        };

        return baseHours.HasValue ? DateTime.UtcNow.AddHours(baseHours.Value) : null;
    }

    private string BuildSignatureData(LedgerFinalityTransaction transaction, LedgerState state)
    {
        return JsonSerializer.Serialize(new
        {
            transaction.Id,
            transaction.KoreId,
            transaction.Uetr,
            transaction.Imad,
            transaction.Omad,
            State = state.ToString(),
            Timestamp = DateTime.UtcNow.ToString("O")
        });
    }

    private static string ComputeHash(string data)
    {
        var bytes = SHA256.HashData(Encoding.UTF8.GetBytes(data));
        return Convert.ToHexString(bytes).ToLowerInvariant();
    }
}

public class CreateTransactionRequest
{
    public required string KoreId { get; set; }
    public string? Uetr { get; set; }
    public string? Imad { get; set; }
    public string? Omad { get; set; }
    public long AmountMinorUnits { get; set; }
    public required string Currency { get; set; }
    public required string SenderBankCode { get; set; }
    public required string ReceiverBankCode { get; set; }
    public required string Corridor { get; set; }
    public required string AccountType { get; set; }
    public required string RailType { get; set; }
}

public class StateTransitionEvidence
{
    public required string EvidenceType { get; set; }
    public string? TriggerEvidence { get; set; }
    public string? RawEvidenceJson { get; set; }
}

/// <summary>
/// Exception raised when ledger state invariants are violated.
/// </summary>
public class LedgerStateMismatchException : Exception
{
    public LedgerViolationType ViolationType { get; }

    public LedgerStateMismatchException(string message, LedgerViolationType violationType)
        : base(message)
    {
        ViolationType = violationType;
    }
}
