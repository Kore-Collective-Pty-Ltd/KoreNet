using UBI.Module.Models;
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
        _logger.LogInformation("{\"event\":\"ubi.recipient.enrolled\",\"recipientId\":\"{RecipientId}\",\"nation\":\"{Nation}\",\"severity\":\"INFO\",\"timestamp\":\"{Timestamp}\"}",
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

        var eligibleRecipients = await _recipients.GetByNationAsync(cycle.NationCode, ct);
        var verified = eligibleRecipients.Where(r => r.Status == "VERIFIED").ToList();

        var disbursements = new List<UbiDisbursement>();
        var correlationId = Guid.NewGuid().ToString("N");

        foreach (var recipient in verified)
        {
            var disbursement = new UbiDisbursement
            {
                DisbursementId = $"UBI-DISB-{Guid.NewGuid():N8}",
                CycleId = cycleId,
                RecipientId = recipient.RecipientId,
                Amount = cycle.AmountPerRecipient,
                Currency = cycle.Currency,
                PaymentRef = $"UBI-PAY-{correlationId}-{recipient.RecipientId}",
                Status = "DISBURSED",
                CorrelationId = correlationId,
                DisbursedAt = DateTimeOffset.UtcNow
            };
            _disbursements.Add(disbursement);
            disbursements.Add(disbursement);
        }

        var total = disbursements.Sum(d => d.Amount);
        _cycles[cycleId] = cycle with
        {
            TotalRecipients = disbursements.Count,
            TotalDistributed = total,
            Status = "COMPLETED",
            CompletedAt = DateTimeOffset.UtcNow
        };

        _logger.LogInformation("{\"event\":\"ubi.cycle.executed\",\"correlationId\":\"{CorrelationId}\",\"cycleId\":\"{CycleId}\",\"recipients\":{Recipients},\"total\":{Total},\"currency\":\"{Currency}\",\"severity\":\"INFO\",\"timestamp\":\"{Timestamp}\"}",
            correlationId, cycleId, disbursements.Count, total, cycle.Currency, DateTimeOffset.UtcNow);

        return disbursements;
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
        _logger.LogInformation("{\"event\":\"ubi.contract.registered\",\"contractId\":\"{ContractId}\",\"nation\":\"{Nation}\",\"type\":\"{Type}\",\"severity\":\"INFO\",\"timestamp\":\"{Timestamp}\"}",
            contract.ContractId, contract.NationCode, contract.ContractType, DateTimeOffset.UtcNow);
        return Task.FromResult(stamped);
    }

    public Task<UbiContract?> GetContractAsync(string contractId, CancellationToken ct) =>
        Task.FromResult(_contracts.TryGetValue(contractId, out var c) ? c : null);

    public Task<IReadOnlyList<UbiContract>> GetByNationAsync(string nationCode, CancellationToken ct) =>
        Task.FromResult<IReadOnlyList<UbiContract>>(
            _contracts.Values.Where(c => c.NationCode == nationCode).ToList());
}
