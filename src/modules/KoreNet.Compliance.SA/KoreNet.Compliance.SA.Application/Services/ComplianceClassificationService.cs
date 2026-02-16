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
}
