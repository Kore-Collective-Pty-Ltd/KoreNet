using UBI.Module.Models;
using Common.Fabric.SettlementTruth;
using System.Collections.Concurrent;

namespace UBI.Module.Services;

public interface IUbiRecipientService
{
    Task<UbiRecipient> EnrolAsync(UbiRecipient recipient, CancellationToken ct);
    Task<UbiRecipient?> GetRecipientAsync(string recipientId, CancellationToken ct);
    Task<UbiRecipient> VerifyRecipientAsync(string recipientId, CancellationToken ct);
    Task<IReadOnlyList<UbiRecipient>> GetByNationAsync(string nationCode, CancellationToken ct);
}

public interface IUbiDistributionService
{
    Task<DistributionCycle> CreateCycleAsync(DistributionCycle cycle, CancellationToken ct);
    Task<IReadOnlyList<UbiDisbursement>> ExecuteCycleAsync(string cycleId, CancellationToken ct);
    Task<DistributionCycle?> GetCycleAsync(string cycleId, CancellationToken ct);
}

public interface IUbiContractService
{
    Task<UbiContract> RegisterContractAsync(UbiContract contract, CancellationToken ct);
    Task<UbiContract?> GetContractAsync(string contractId, CancellationToken ct);
    Task<IReadOnlyList<UbiContract>> GetByNationAsync(string nationCode, CancellationToken ct);
}

public sealed class UbiRecipientService : IUbiRecipientService
{
    private readonly ILogger<UbiRecipientService> _logger;
    private readonly ConcurrentDictionary<string, UbiRecipient> _recipients = new();

    public UbiRecipientService(ILogger<UbiRecipientService> logger) => _logger = logger;

    public Task<UbiRecipient> EnrolAsync(UbiRecipient recipient, CancellationToken ct)
    {
        var stamped = recipient with { EnrolledAt = DateTimeOffset.UtcNow, Status = "PENDING_VERIFICATION" };
        _recipients[recipient.RecipientId] = stamped;
        _logger.LogInformation("ubi.recipient.enrolled recipientId={RecipientId} nation={Nation} timestamp={Timestamp}",
            recipient.RecipientId, recipient.NationCode, DateTimeOffset.UtcNow);
        return Task.FromResult(stamped);
    }

    public Task<UbiRecipient?> GetRecipientAsync(string recipientId, CancellationToken ct) =>
        Task.FromResult(_recipients.TryGetValue(recipientId, out var r) ? r : null);

    public Task<UbiRecipient> VerifyRecipientAsync(string recipientId, CancellationToken ct)
    {
        if (!_recipients.TryGetValue(recipientId, out var existing))
            throw new KeyNotFoundException($"UBI-RCPT-001: Recipient {recipientId} not found.");

        var verified = existing with { Status = "VERIFIED", VerifiedAt = DateTimeOffset.UtcNow };
        _recipients[recipientId] = verified;
        return Task.FromResult(verified);
    }

    public Task<IReadOnlyList<UbiRecipient>> GetByNationAsync(string nationCode, CancellationToken ct) =>
        Task.FromResult<IReadOnlyList<UbiRecipient>>(
            _recipients.Values.Where(r => r.NationCode == nationCode).ToList());
}

public sealed class UbiDistributionService : IUbiDistributionService
{
    private readonly ILogger<UbiDistributionService> _logger;
    private readonly IUbiRecipientService _recipients;
    private readonly ConcurrentDictionary<string, DistributionCycle> _cycles = new();
    private readonly ConcurrentBag<UbiDisbursement> _disbursements = new();

    public UbiDistributionService(ILogger<UbiDistributionService> logger, IUbiRecipientService recipients)
    {
        _logger = logger;
        _recipients = recipients;
    }

    public Task<DistributionCycle> CreateCycleAsync(DistributionCycle cycle, CancellationToken ct)
    {
        _cycles[cycle.CycleId] = cycle;
        return Task.FromResult(cycle);
    }

    public async Task<IReadOnlyList<UbiDisbursement>> ExecuteCycleAsync(string cycleId, CancellationToken ct)
    {
        if (!_cycles.TryGetValue(cycleId, out var cycle))
            throw new KeyNotFoundException($"UBI-DIST-001: Cycle {cycleId} not found.");

        // TRUTH CONTROL: cycle-level payment-identity dedupe — a distribution
        // cycle can never execute twice across retries, concurrent callers,
        // delayed callbacks or failover. On a denied replay the
        // already-recorded disbursements are returned (idempotent
        // read-back), never re-created.
        var cycleHash = UbiTruthGuards.InstructionHash(
            $"ubi-cycle|{cycle.CycleId}|{cycle.NationCode}|{cycle.CycleType}|" +
            $"{cycle.AmountPerRecipient}|{cycle.Currency}");
        var cycleExecutionId = $"UBI-CYCLE-{cycleId}";
        var cycleGate = await UbiTruthGuards.DuplicateExecutions.TryBeginAsync(
            new PaymentExecutionIdentity(cycleId, cycleHash), cycleExecutionId, "UBI-MODULE", ct);
        if (!cycleGate.Granted)
        {
            _logger.LogWarning(
                "UBI cycle {CycleId} execution blocked by duplicate-execution guard: {Code} — {Detail}",
                cycleId, cycleGate.Code, cycleGate.Detail);
            return _disbursements.Where(d => d.CycleId == cycleId).ToList();
        }

        try
        {
            var eligibleRecipients = await _recipients.GetByNationAsync(cycle.NationCode, ct);
            var verified = eligibleRecipients.Where(r => r.Status == "VERIFIED").ToList();

            var disbursements = new List<UbiDisbursement>();
            var correlationId = Guid.NewGuid().ToString("N");

            // TRUTH CONTROL: the cycle is a multi-leg atomic operation — one
            // irreversible leg per recipient disbursement, persisted
            // individually so a partial or indeterminate outcome is always
            // reconstructable for recovery coordination.
            var atomicOperationId = $"UBI-OP-{cycleId}";
            if (verified.Count > 0)
            {
                await UbiTruthGuards.AtomicityGuard.RegisterOperationAsync(new AtomicOperationPlan(
                    atomicOperationId,
                    cycleId,
                    verified.Select(r => new AtomicLegPlan($"LEG-{r.RecipientId}", r.RecipientId, Irreversible: true)).ToList()),
                    ct);
            }

            var disbursedCount = 0;
            foreach (var recipient in verified)
            {
                var legId = $"LEG-{recipient.RecipientId}";
                var paymentRef = $"UBI-PAY-{correlationId}-{recipient.RecipientId}";

                await UbiTruthGuards.AtomicityGuard.RecordLegStateAsync(
                    atomicOperationId, legId, AtomicLegState.Prepared, paymentRef, ct);
                await UbiTruthGuards.AtomicityGuard.RecordLegStateAsync(
                    atomicOperationId, legId, AtomicLegState.Submitted, paymentRef, ct);

                // TRUTH CONTROL: "DISBURSED" is a terminal status claim — it
                // requires a durable internal-outcome decision. Absent,
                // conflicting or ambiguous authority fails closed: the
                // disbursement stays PENDING and the leg remains Submitted.
                var disbursementId = $"UBI-DISB-{Guid.NewGuid():N8}";
                var verdict = await UbiTruthGuards.AuthorizeDisbursedStatusAsync(
                    paymentRef, cycleId, ct);
                var disbursed = verdict.Allowed;
                if (!disbursed)
                {
                    _logger.LogWarning(
                        "UBI disbursement {PaymentRef} denied terminal status by settlement-truth guard: {Code} — {Detail}",
                        paymentRef, verdict.Code, verdict.Detail);
                }

                var disbursement = new UbiDisbursement
                {
                    DisbursementId = disbursementId,
                    CycleId = cycleId,
                    RecipientId = recipient.RecipientId,
                    Amount = cycle.AmountPerRecipient,
                    Currency = cycle.Currency,
                    PaymentRef = paymentRef,
                    Status = disbursed ? "DISBURSED" : "PENDING",
                    CorrelationId = correlationId,
                    DisbursedAt = disbursed ? DateTimeOffset.UtcNow : default
                };
                _disbursements.Add(disbursement);
                disbursements.Add(disbursement);

                if (disbursed && verified.Count > 0)
                {
                    // The committed leg's evidence anchor is the persisted
                    // disbursement record plus the decision record id.
                    var legEvidence = $"{disbursementId}|{verdict.DecisionId}";
                    await UbiTruthGuards.AtomicityGuard.RecordLegStateAsync(
                        atomicOperationId, legId, AtomicLegState.Acknowledged, legEvidence, ct);
                    await UbiTruthGuards.AtomicityGuard.RecordLegStateAsync(
                        atomicOperationId, legId, AtomicLegState.Committed, legEvidence, ct);
                    disbursedCount++;
                }
            }

            // TRUTH CONTROL: a cycle may only report COMPLETED when every
            // disbursement leg is committed on a recorded decision. Partial
            // outcomes are exposed as PARTIALLY_DISBURSED, never silently
            // settled.
            var allCommitted = disbursements.Count > 0 && disbursedCount == disbursements.Count;
            var cycleStatus = allCommitted ? "COMPLETED" : (disbursedCount > 0 ? "PARTIALLY_DISBURSED" : "PENDING");
            var total = disbursements.Where(d => d.Status == "DISBURSED").Sum(d => d.Amount);
            _cycles[cycleId] = cycle with
            {
                TotalRecipients = disbursements.Count,
                TotalDistributed = total,
                Status = cycleStatus,
                CompletedAt = allCommitted ? DateTimeOffset.UtcNow : null
            };

            _logger.LogInformation("ubi.cycle.executed correlationId={CorrelationId} cycleId={CycleId} recipients={Recipients} disbursed={Disbursed} total={Total} currency={Currency} status={Status} timestamp={Timestamp}",
                correlationId, cycleId, disbursements.Count, disbursedCount, total, cycle.Currency, cycleStatus, DateTimeOffset.UtcNow);

            await UbiTruthGuards.DuplicateExecutions.MarkCompletedAsync(
                cycleExecutionId, atomicOperationId, ct);

            return disbursements;
        }
        catch (Exception)
        {
            await UbiTruthGuards.DuplicateExecutions.MarkIndeterminateAsync(
                cycleExecutionId, CancellationToken.None);
            throw;
        }
    }

    public Task<DistributionCycle?> GetCycleAsync(string cycleId, CancellationToken ct) =>
        Task.FromResult(_cycles.TryGetValue(cycleId, out var c) ? c : null);
}

public sealed class UbiContractService : IUbiContractService
{
    private readonly ILogger<UbiContractService> _logger;
    private readonly ConcurrentDictionary<string, UbiContract> _contracts = new();

    public UbiContractService(ILogger<UbiContractService> logger) => _logger = logger;

    public Task<UbiContract> RegisterContractAsync(UbiContract contract, CancellationToken ct)
    {
        var stamped = contract with { CreatedAt = DateTimeOffset.UtcNow, Status = "ACTIVE",
            ChainRef = $"CHAIN:UBI:{contract.ContractId}:{Guid.NewGuid():N8}" };
        _contracts[contract.ContractId] = stamped;
        _logger.LogInformation("ubi.contract.registered contractId={ContractId} nation={Nation} type={Type} timestamp={Timestamp}",
            contract.ContractId, contract.NationCode, contract.ContractType, DateTimeOffset.UtcNow);
        return Task.FromResult(stamped);
    }

    public Task<UbiContract?> GetContractAsync(string contractId, CancellationToken ct) =>
        Task.FromResult(_contracts.TryGetValue(contractId, out var c) ? c : null);

    public Task<IReadOnlyList<UbiContract>> GetByNationAsync(string nationCode, CancellationToken ct) =>
        Task.FromResult<IReadOnlyList<UbiContract>>(
            _contracts.Values.Where(c => c.NationCode == nationCode).ToList());
}
