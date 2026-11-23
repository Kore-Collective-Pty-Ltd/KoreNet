using Block07.Module.Models;
using Common.Fabric.Clients;
using Fabric.Data.Data;
using Fabric.Data.Data.Models;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging;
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
    private readonly IDbContextFactory<FabricDbContext> _dbFactory;
    private readonly IFabricClient _fabricClient;

    public ExtinguishmentLedgerService(
        ILogger<ExtinguishmentLedgerService> logger,
        IDbContextFactory<FabricDbContext> dbFactory,
        IFabricClient fabricClient)
    {
        _logger = logger;
        _dbFactory = dbFactory;
        _fabricClient = fabricClient;
    }

    public async Task<ExtinguishmentRecord> ExtinguishAsync(ExtinguishmentRequest request, CancellationToken ct)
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

        await using (var db = await _dbFactory.CreateDbContextAsync(ct))
        {
            if (await db.Extinguishments.AnyAsync(r => r.RecordId == recordId, ct))
                throw new InvalidOperationException($"BLOCK07-LEDGER-001: Duplicate recordId collision — {recordId}");
            db.Extinguishments.Add(record);
            await db.SaveChangesAsync(ct);
        }

        // Anchor the extinguishment audit hash through the Fabric layer (system-of-record
        // immutability) — the module never reaches into another service directly. Best-effort:
        // the persisted record above is the durable truth and already carries its own SHA-256
        // audit hash, so an anchor outage must not roll back a completed extinguishment; it is
        // logged for later reconciliation.
        try
        {
            var anchor = await _fabricClient.AnchorToBlockchainAsync(recordId, "KORECHAIN", auditHash, "BLOCK07_EXTINGUISHMENT", correlationId, ct);
            if (!anchor.Success)
                _logger.LogWarning("block07.extinguishment.anchor.failed correlationId={CorrelationId} recordId={RecordId} reason={Reason}", correlationId, recordId, anchor.ErrorMessage);
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex, "block07.extinguishment.anchor.error correlationId={CorrelationId} recordId={RecordId}", correlationId, recordId);
        }

        _logger.LogInformation("block07.extinguishment.recorded correlationId={CorrelationId} recordId={RecordId} obligationId={ObligationId} amount={Amount} currency={Currency} method={Method} auditHash={AuditHash} timestamp={Timestamp}",
            correlationId, recordId, request.ObligationId, request.AmountToExtinguish, request.Currency, request.ExtinguishmentMethod, auditHash, DateTimeOffset.UtcNow);

        return record;
    }

    public async Task<ExtinguishmentRecord?> GetRecordAsync(string recordId, CancellationToken ct)
    {
        await using var db = await _dbFactory.CreateDbContextAsync(ct);
        return await db.Extinguishments.AsNoTracking().FirstOrDefaultAsync(r => r.RecordId == recordId, ct);
    }

    public async Task<IReadOnlyList<ExtinguishmentRecord>> GetByObligationAsync(string obligationId, CancellationToken ct)
    {
        await using var db = await _dbFactory.CreateDbContextAsync(ct);
        var query = db.Extinguishments.AsNoTracking().AsQueryable();
        if (!string.IsNullOrEmpty(obligationId))
            query = query.Where(r => r.ObligationId == obligationId);
        return await query.ToListAsync(ct);
    }

    public IReadOnlyList<ExtinguishmentRecord> GetAll()
    {
        using var db = _dbFactory.CreateDbContext();
        return db.Extinguishments.AsNoTracking().ToList();
    }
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
