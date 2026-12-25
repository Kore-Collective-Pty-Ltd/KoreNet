using Azure.Messaging.ServiceBus;
using Common.Fabric.Messaging;
using Fabric.Data.Data;
using Fabric.Data.Data.Models;
using Microsoft.EntityFrameworkCore;
using System.Text.Json;

namespace FastPass.Module.Services;

public interface ISettlementService
{
    Task<SettlementInstruction> SubmitAsync(
        string debtorSovereignId, string creditSovereignId,
        string debtorJurisdiction, string creditJurisdiction,
        decimal amount, string currency, string reference,
        string? remittanceInfo, string settlementRail,
        CancellationToken ct);

    Task<SettlementInstruction?> GetAsync(Guid instructionId, CancellationToken ct);
    Task<SettlementInstruction?> GetByCorrelationAsync(Guid correlationId, CancellationToken ct);

    Task AdvanceAsync(Guid instructionId, string toState, string transitionEvent,
        string? railUsed, string? externalRef, string? detail, CancellationToken ct);

    Task FailAsync(Guid instructionId, string reason, string transitionEvent, CancellationToken ct);
}

public sealed class SettlementService : ISettlementService
{
    private static readonly Dictionary<string, HashSet<string>> _validTransitions = new()
    {
        [SettlementState.Submitted]         = new() { SettlementState.TreatyValidated,    SettlementState.Failed },
        [SettlementState.TreatyValidated]   = new() { SettlementState.LiquidityReserved,  SettlementState.Failed },
        [SettlementState.LiquidityReserved] = new() { SettlementState.RailSelected,       SettlementState.Failed },
        [SettlementState.RailSelected]      = new() { SettlementState.OperatorGate,       SettlementState.Failed },
        [SettlementState.OperatorGate]      = new() { SettlementState.InTransit,          SettlementState.Failed },
        [SettlementState.InTransit]         = new() { SettlementState.Confirmed,          SettlementState.Failed },
        [SettlementState.Confirmed]         = new() { SettlementState.Final },
        [SettlementState.Final]             = new(),
        [SettlementState.Failed]            = new()
    };

    private readonly FabricDbContext _db;
    private readonly ServiceBusSender _sender;
    private readonly ITreatyAuthority _treatyAuthority;
    private readonly ILogger<SettlementService> _logger;

    public SettlementService(
        FabricDbContext db,
        ServiceBusSender sender,
        ITreatyAuthority treatyAuthority,
        ILogger<SettlementService> logger)
    {
        _db = db;
        _sender = sender;
        _treatyAuthority = treatyAuthority;
        _logger = logger;
    }

    public async Task<SettlementInstruction> SubmitAsync(
        string debtorSovereignId, string creditSovereignId,
        string debtorJurisdiction, string creditJurisdiction,
        decimal amount, string currency, string reference,
        string? remittanceInfo, string settlementRail,
        CancellationToken ct)
    {
        if (amount <= 0)
            throw new ArgumentException("Amount must be positive. No zero or negative settlements.");

        // Doctrine: "No sovereign shall transact without a treaty." Enforced —
        // not advisory. Fail-closed on denial AND on registry unavailability.
        var authorized = await _treatyAuthority.IsAuthorizedAsync(
            debtorSovereignId, creditSovereignId, "SETTLEMENT", ct);
        if (!authorized)
        {
            _logger.LogWarning(
                "Settlement rejected: no active SETTLEMENT treaty. Debtor={Debtor} Credit={Credit} Amount={Amount} {Currency}",
                debtorSovereignId, creditSovereignId, amount, currency);
            throw new TreatyAuthorizationException(
                $"No active SETTLEMENT treaty between {debtorSovereignId} and {creditSovereignId}.");
        }

        var instruction = new SettlementInstruction
        {
            DebtorSovereignId = debtorSovereignId,
            CreditSovereignId = creditSovereignId,
            DebtorJurisdiction = debtorJurisdiction,
            CreditJurisdiction = creditJurisdiction,
            Amount = amount,
            Currency = currency,
            Reference = reference,
            RemittanceInfo = remittanceInfo,
            SettlementRail = settlementRail
        };

        var envelope = new TransitEnvelope
        {
            InstructionId = instruction.InstructionId,
            FromState = "NONE",
            ToState = SettlementState.Submitted,
            TransitionEvent = "SETTLEMENT_SUBMITTED",
            Detail = $"Instruction received. Rail={settlementRail}"
        };

        _db.FastPassInstructions.Add(instruction);
        _db.FastPassTransitLog.Add(envelope);
        await _db.SaveChangesAsync(ct);

        _logger.LogInformation(
            "Settlement submitted. InstructionId={InstructionId} CorrelationId={CorrelationId} Amount={Amount} {Currency} Debtor={Debtor} Credit={Credit}",
            instruction.InstructionId, instruction.CorrelationId, amount, currency,
            debtorSovereignId, creditSovereignId);

        _ = PublishEventAsync(instruction, "SETTLEMENT_SUBMITTED");
        return instruction;
    }

    public Task<SettlementInstruction?> GetAsync(Guid instructionId, CancellationToken ct) =>
        _db.FastPassInstructions.Include(i => i.TransitLog)
            .FirstOrDefaultAsync(i => i.InstructionId == instructionId, ct);

    public Task<SettlementInstruction?> GetByCorrelationAsync(Guid correlationId, CancellationToken ct) =>
        _db.FastPassInstructions.Include(i => i.TransitLog)
            .FirstOrDefaultAsync(i => i.CorrelationId == correlationId, ct);

    public async Task AdvanceAsync(
        Guid instructionId, string toState, string transitionEvent,
        string? railUsed, string? externalRef, string? detail,
        CancellationToken ct)
    {
        await using var tx = await _db.Database.BeginTransactionAsync(ct);
        try
        {
            var instruction = await _db.FastPassInstructions.FindAsync([instructionId], ct)
                ?? throw new KeyNotFoundException($"Instruction {instructionId} not found.");

            if (instruction.IsFinal)
                throw new InvalidOperationException(
                    $"Instruction {instructionId} is already in final state {instruction.State}.");

            if (!_validTransitions.TryGetValue(instruction.State, out var allowed) || !allowed.Contains(toState))
                throw new InvalidOperationException(
                    $"Invalid transition: {instruction.State} → {toState} for instruction {instructionId}.");

            var envelope = new TransitEnvelope
            {
                InstructionId = instructionId,
                FromState = instruction.State,
                ToState = toState,
                TransitionEvent = transitionEvent,
                RailUsed = railUsed,
                ExternalRef = externalRef,
                Detail = detail
            };

            var fromState = instruction.State;
            instruction.State = toState;

            if (toState == SettlementState.Final)
                instruction.FinalizedAt = DateTimeOffset.UtcNow;

            _db.FastPassTransitLog.Add(envelope);
            await _db.SaveChangesAsync(ct);
            await tx.CommitAsync(ct);

            _logger.LogInformation(
                "Settlement advanced. InstructionId={InstructionId} {From}→{To} Event={Event} Rail={Rail}",
                instructionId, fromState, toState, transitionEvent, railUsed ?? "n/a");

            _ = PublishEventAsync(instruction, transitionEvent);
        }
        catch (Exception ex)
        {
            await tx.RollbackAsync(ct);
            _logger.LogError(ex,
                "Settlement advance failed. InstructionId={InstructionId} TargetState={ToState}",
                instructionId, toState);
            throw;
        }
    }

    public async Task FailAsync(Guid instructionId, string reason, string transitionEvent, CancellationToken ct)
    {
        await using var tx = await _db.Database.BeginTransactionAsync(ct);
        try
        {
            var instruction = await _db.FastPassInstructions.FindAsync([instructionId], ct)
                ?? throw new KeyNotFoundException($"Instruction {instructionId} not found.");

            if (instruction.IsFinal)
                throw new InvalidOperationException($"Instruction {instructionId} already final.");

            var envelope = new TransitEnvelope
            {
                InstructionId = instructionId,
                FromState = instruction.State,
                ToState = SettlementState.Failed,
                TransitionEvent = transitionEvent,
                Detail = reason
            };

            instruction.State = SettlementState.Failed;
            instruction.FailureReason = reason;

            _db.FastPassTransitLog.Add(envelope);
            await _db.SaveChangesAsync(ct);
            await tx.CommitAsync(ct);

            _logger.LogError(
                "Settlement failed. InstructionId={InstructionId} Reason={Reason} Event={Event}",
                instructionId, reason, transitionEvent);

            _ = PublishSettlementErrorAsync(instruction, reason, transitionEvent);
        }
        catch (Exception ex)
        {
            await tx.RollbackAsync(ct);
            _logger.LogError(ex, "Failed to record settlement failure. InstructionId={InstructionId}", instructionId);
            throw;
        }
    }

    private async Task PublishEventAsync(SettlementInstruction instruction, string eventType)
    {
        try
        {
            var payload = new
            {
                EventType = eventType,
                instruction.InstructionId,
                instruction.CorrelationId,
                instruction.State,
                instruction.DebtorSovereignId,
                instruction.CreditSovereignId,
                instruction.Amount,
                instruction.Currency,
                Timestamp = DateTimeOffset.UtcNow
            };
            var message = new ServiceBusMessage(JsonSerializer.Serialize(payload))
            {
                CorrelationId = instruction.CorrelationId.ToString(),
                Subject = eventType
            };
            EventEnvelopeStamping.Apply(message, payload, "service:fastpass-module"); // PUB-05
            await _sender.SendMessageAsync(message);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex,
                "Failed to publish settlement event. InstructionId={InstructionId} EventType={EventType}",
                instruction.InstructionId, eventType);
        }
    }

    private async Task PublishSettlementErrorAsync(
        SettlementInstruction instruction, string reason, string eventType)
    {
        try
        {
            var payload = new
            {
                correlationId = instruction.CorrelationId,
                severity = "HIGH",
                topic = "korenet-settlement-errors",
                source = "fastpass-module",
                timestamp = DateTimeOffset.UtcNow,
                error = new
                {
                    code = eventType,
                    message = reason,
                    category = "SETTLEMENT_FAILURE"
                },
                context = new
                {
                    instruction.InstructionId,
                    instruction.DebtorSovereignId,
                    instruction.CreditSovereignId,
                    instruction.Amount,
                    instruction.Currency
                }
            };
            // Error events go to the settlement-errors topic
            var message = new ServiceBusMessage(JsonSerializer.Serialize(payload))
            {
                CorrelationId = instruction.CorrelationId.ToString(),
                Subject = "SETTLEMENT_FAILED"
            };
            EventEnvelopeStamping.Apply(message, payload, "service:fastpass-module"); // PUB-05
            await _sender.SendMessageAsync(message);
        }
        catch (Exception ex)
        {
            _logger.LogCritical(ex,
                "CRITICAL: Failed to publish settlement error to Service Bus. InstructionId={InstructionId}",
                instruction.InstructionId);
        }
    }
}
