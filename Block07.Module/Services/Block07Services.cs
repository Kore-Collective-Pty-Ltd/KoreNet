using Block07.Module.Models;
using System.Collections.Concurrent;
using System.Security.Cryptography;
using System.Text;

namespace Block07.Module.Services;

public interface IExtinguishmentLedgerService
{
    Task<ExtinguishmentRecord> ExtinguishAsync(ExtinguishmentRequest request, CancellationToken ct);
    Task<ExtinguishmentRecord?> GetRecordAsync(string recordId, CancellationToken ct);
    Task<IReadOnlyList<ExtinguishmentRecord>> GetByObligationAsync(string obligationId, CancellationToken ct);
}

public interface IBlock07AuditService
{
    Task<Block07AuditSummary> GenerateAuditSummaryAsync(CancellationToken ct);
    Task<IReadOnlyList<ExtinguishmentRecord>> GetAllRecordsAsync(CancellationToken ct);
}

public sealed class ExtinguishmentLedgerService : IExtinguishmentLedgerService
{
    private readonly ILogger<ExtinguishmentLedgerService> _logger;
    private readonly ConcurrentDictionary<string, ExtinguishmentRecord> _ledger = new();

    public ExtinguishmentLedgerService(ILogger<ExtinguishmentLedgerService> logger) => _logger = logger;

    public Task<ExtinguishmentRecord> ExtinguishAsync(ExtinguishmentRequest request, CancellationToken ct)
    {
        var correlationId = Guid.NewGuid().ToString("N");
        var recordId = $"BLK07-{DateTimeOffset.UtcNow:yyyyMMddHHmmssff}-{Guid.NewGuid():N8}".ToUpperInvariant();

        // Compute immutable audit hash — sha256 of all material fields
        var hashInput = $"{recordId}|{request.ObligationId}|{request.ObligationHolder}|{request.ObligationDebtor}|{request.AmountToExtinguish:F8}|{request.Currency}|{request.ExtinguishmentMethod}|{DateTimeOffset.UtcNow:O}";
        var auditHash = Convert.ToHexString(SHA256.HashData(Encoding.UTF8.GetBytes(hashInput)));

        var postgresRef = $"block07_extinguishments/{recordId}";

        var record = new ExtinguishmentRecord
        {
            RecordId = recordId,
            RequestId = request.RequestId,
            ObligationId = request.ObligationId,
            ObligationHolder = request.ObligationHolder,
            ObligationDebtor = request.ObligationDebtor,
            ExtinguishedAmount = request.AmountToExtinguish,
            Currency = request.Currency,
            ExtinguishmentMethod = request.ExtinguishmentMethod,
            SettlementProofRef = request.SettlementProofRef,
            TreatyRef = request.TreatyRef,
            AuditHash = auditHash,
            CorrelationId = correlationId,
            ExtinguishedAt = DateTimeOffset.UtcNow,
            PostgresRef = postgresRef
        };

        if (!_ledger.TryAdd(recordId, record))
            throw new InvalidOperationException($"BLOCK07-LEDGER-001: Duplicate recordId collision — {recordId}");

        _logger.LogInformation("{\"event\":\"block07.extinguishment.recorded\",\"correlationId\":\"{CorrelationId}\",\"recordId\":\"{RecordId}\",\"obligationId\":\"{ObligationId}\",\"amount\":{Amount},\"currency\":\"{Currency}\",\"method\":\"{Method}\",\"auditHash\":\"{AuditHash}\",\"severity\":\"INFO\",\"timestamp\":\"{Timestamp}\"}",
            correlationId, recordId, request.ObligationId, request.AmountToExtinguish, request.Currency, request.ExtinguishmentMethod, auditHash, DateTimeOffset.UtcNow);

        return Task.FromResult(record);
    }

    public Task<ExtinguishmentRecord?> GetRecordAsync(string recordId, CancellationToken ct) =>
        Task.FromResult(_ledger.TryGetValue(recordId, out var r) ? r : null);

    public Task<IReadOnlyList<ExtinguishmentRecord>> GetByObligationAsync(string obligationId, CancellationToken ct) =>
        Task.FromResult<IReadOnlyList<ExtinguishmentRecord>>(
            _ledger.Values.Where(r => string.IsNullOrEmpty(obligationId) || r.ObligationId == obligationId).ToList());

    public IReadOnlyList<ExtinguishmentRecord> GetAll() => _ledger.Values.ToList();
}

public sealed class Block07AuditService : IBlock07AuditService
{
    private readonly ExtinguishmentLedgerService _ledger;

    public Block07AuditService(IExtinguishmentLedgerService ledger) =>
        _ledger = (ExtinguishmentLedgerService)ledger;

    public Task<Block07AuditSummary> GenerateAuditSummaryAsync(CancellationToken ct)
    {
        var all = _ledger.GetAll();
        var summary = new Block07AuditSummary
        {
            TotalRecords = all.Count,
            TotalExtinguishedUsd = all.Sum(r => r.ExtinguishedAmount),
            OldestRecord = all.Any() ? all.Min(r => r.ExtinguishedAt) : DateTimeOffset.MinValue,
            LatestRecord = all.Any() ? all.Max(r => r.ExtinguishedAt) : DateTimeOffset.MinValue,
            CorrelationId = Guid.NewGuid().ToString("N"),
            GeneratedAt = DateTimeOffset.UtcNow
        };
        return Task.FromResult(summary);
    }

    public Task<IReadOnlyList<ExtinguishmentRecord>> GetAllRecordsAsync(CancellationToken ct) =>
        Task.FromResult<IReadOnlyList<ExtinguishmentRecord>>(_ledger.GetAll());
}
