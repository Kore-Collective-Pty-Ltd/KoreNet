using System.Text.Json;
using KoreNet.Compliance.SA.Core.Entities;
using KoreNet.Compliance.SA.Core.Enums;
using KoreNet.Compliance.SA.Core.Interfaces;
using Microsoft.Extensions.Logging;

namespace KoreNet.Compliance.SA.Application.Services;

public interface IComplianceClassificationService
{
    Task<ComplianceFlag> ClassifyHoldAsync(Guid tenantId, Guid transactionId, string accountHash,
        ComplianceFlagType flagType, ComplianceSource source, string? lawfulBasis, string? owner,
        int? slaMinutes, string evidenceJson, string actor, CancellationToken ct = default);
    Task<IReadOnlyList<ComplianceFlag>> SearchHoldsAsync(ComplianceFlagType? flagType, ComplianceFlagStatus? status, int limit, CancellationToken ct = default);
    Task<ComplianceFlag?> GetHoldAsync(Guid id, CancellationToken ct = default);
    Task<ComplianceFlag?> GetActiveHoldByTransactionAsync(Guid transactionId, CancellationToken ct = default);
    Task<ComplianceBasis?> GetBasisAsync(Guid flagId, CancellationToken ct = default);
    Task<ComplianceFlag> ChangeHoldStatusAsync(Guid flagId, ComplianceFlagStatus status, string actor, CancellationToken ct = default);
}

public sealed class ComplianceClassificationService : IComplianceClassificationService
{
    private readonly IComplianceFlagRepository _flagRepo;
    private readonly IComplianceBasisRepository _basisRepo;
    private readonly ILogger<ComplianceClassificationService> _logger;

    public ComplianceClassificationService(IComplianceFlagRepository flagRepo, IComplianceBasisRepository basisRepo, ILogger<ComplianceClassificationService> logger)
    {
        _flagRepo = flagRepo;
        _basisRepo = basisRepo;
        _logger = logger;
    }

    public async Task<ComplianceFlag> ClassifyHoldAsync(Guid tenantId, Guid transactionId, string accountHash,
        ComplianceFlagType flagType, ComplianceSource source, string? lawfulBasis, string? owner,
        int? slaMinutes, string evidenceJson, string actor, CancellationToken ct = default)
    {
        var flag = ComplianceFlag.Create(tenantId, transactionId, accountHash, flagType, source, actor);
        await _flagRepo.AddAsync(flag, ct);

        if (!string.IsNullOrEmpty(lawfulBasis) && !string.IsNullOrEmpty(owner) && slaMinutes.HasValue)
        {
            var basis = ComplianceBasis.Create(tenantId, flag.Id, lawfulBasis, owner, slaMinutes.Value, evidenceJson, actor);
            await _basisRepo.AddAsync(basis, ct);
        }

        _logger.LogInformation("Compliance hold classified for txn {TxnId}: {FlagType}", transactionId, flagType);
        return flag;
    }

    public async Task<IReadOnlyList<ComplianceFlag>> SearchHoldsAsync(ComplianceFlagType? flagType, ComplianceFlagStatus? status, int limit, CancellationToken ct = default)
        => await _flagRepo.SearchAsync(flagType, status, limit, ct);

    public async Task<ComplianceFlag?> GetHoldAsync(Guid id, CancellationToken ct = default)
        => await _flagRepo.GetByIdAsync(id, ct);

    public async Task<ComplianceFlag?> GetActiveHoldByTransactionAsync(Guid transactionId, CancellationToken ct = default)
        => await _flagRepo.GetActiveByTransactionIdAsync(transactionId, ct);

    public async Task<ComplianceBasis?> GetBasisAsync(Guid flagId, CancellationToken ct = default)
        => await _basisRepo.GetByFlagIdAsync(flagId, ct);

    public async Task<ComplianceFlag> ChangeHoldStatusAsync(Guid flagId, ComplianceFlagStatus status, string actor, CancellationToken ct = default)
    {
        var flag = await _flagRepo.GetByIdAsync(flagId, ct)
            ?? throw new InvalidOperationException($"Compliance hold {flagId} was not found.");

        switch (status)
        {
            case ComplianceFlagStatus.PendingReview:
                flag.PendReview(actor);
                break;
            case ComplianceFlagStatus.Cleared:
                flag.Clear(actor);
                break;
            case ComplianceFlagStatus.Escalated:
                flag.Escalate(actor);
                break;
            case ComplianceFlagStatus.Active:
            case ComplianceFlagStatus.Expired:
                throw new ArgumentException($"Status transition to {status} is not supported.", nameof(status));
            default:
                throw new ArgumentOutOfRangeException(nameof(status), status, "Unsupported compliance hold status.");
        }

        await _flagRepo.UpdateAsync(flag, ct);
        _logger.LogInformation("Compliance hold {FlagId} moved to {Status} by {Actor}", flagId, status, actor);
        return flag;
    }
}
