// EfSatoshiSettlementStore.cs
// Version 7.7.7 - S.A.T.O.S.H.I. Settlement Engine
// EF Core implementation of ISatoshiSettlementStore using FabricDbContext.

using System;
using System.Collections.Generic;
using System.Linq;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Fabric.Data.Data;
using Fabric.Data.Entities;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging;
using SATOSHI.Settlement.Core.Domain;
using SATOSHI.Settlement.Core.Enums;
using SATOSHI.Settlement.Core.Services;

namespace KoreNation.Genesis.Module.Services;

/// <summary>
/// EF Core-backed implementation of <see cref="ISatoshiSettlementStore"/>.
/// Persists S.A.T.O.S.H.I. settlement transactions, events, and idempotency cache
/// to the Fabric database.
/// Version 7.7.7 — No mocks, no stubs, no simulations.
/// </summary>
public sealed class EfSatoshiSettlementStore : ISatoshiSettlementStore
{
    private readonly FabricDbContext _db;
    private readonly ILogger<EfSatoshiSettlementStore> _logger;

    public EfSatoshiSettlementStore(FabricDbContext db, ILogger<EfSatoshiSettlementStore> logger)
    {
        _db = db ?? throw new ArgumentNullException(nameof(db));
        _logger = logger ?? throw new ArgumentNullException(nameof(logger));
    }

    public async Task<SatoshiSettlementTransaction?> GetByTransactionIdAsync(string transactionId, CancellationToken ct = default)
    {
        var entity = await _db.SatoshiSettlementTransactions
            .AsNoTracking()
            .FirstOrDefaultAsync(t => t.TransactionId == transactionId, ct);

        if (entity == null) return null;

        var events = await _db.SatoshiSettlementEvents
            .AsNoTracking()
            .Where(e => e.TransactionId == transactionId)
            .OrderBy(e => e.EventAtUtc)
            .ToListAsync(ct);

        return MapFromEntity(entity, events);
    }

    public async Task<SatoshiSettlementTransaction?> GetByIdempotencyKeyAsync(string idempotencyKey, CancellationToken ct = default)
    {
        var entity = await _db.SatoshiSettlementTransactions
            .AsNoTracking()
            .FirstOrDefaultAsync(t => t.IdempotencyKey == idempotencyKey, ct);

        if (entity == null) return null;

        var events = await _db.SatoshiSettlementEvents
            .AsNoTracking()
            .Where(e => e.TransactionId == entity.TransactionId)
            .OrderBy(e => e.EventAtUtc)
            .ToListAsync(ct);

        return MapFromEntity(entity, events);
    }

    public async Task UpsertAsync(SatoshiSettlementTransaction transaction, CancellationToken ct = default)
    {
        var existing = await _db.SatoshiSettlementTransactions
            .FirstOrDefaultAsync(t => t.TransactionId == transaction.TransactionId, ct);

        if (existing == null)
        {
            _db.SatoshiSettlementTransactions.Add(MapToEntity(transaction));
        }
        else
        {
            // Update mutable state fields only
            existing.CurrentState = transaction.CurrentState.ToString();
            existing.KoreChainSealTxId = transaction.KoreChainSealTxId;
            existing.FinalizedAtUtc = transaction.FinalizedAtUtc;
            existing.UpdatedAtUtc = DateTimeOffset.UtcNow;
        }

        // Upsert events — insert only new events (EventId is deterministic, skip duplicates)
        var existingEventIds = await _db.SatoshiSettlementEvents
            .Where(e => e.TransactionId == transaction.TransactionId)
            .Select(e => e.EventId)
            .ToHashSetAsync(ct);

        foreach (var evt in transaction.History)
        {
            if (!existingEventIds.Contains(evt.EventId))
            {
                _db.SatoshiSettlementEvents.Add(MapEventToEntity(evt));
            }
        }

        await _db.SaveChangesAsync(ct);
    }

    public async Task<IReadOnlyList<SatoshiSettlementTransaction>> ListByKoreIdAsync(string koreId, CancellationToken ct = default)
    {
        var entities = await _db.SatoshiSettlementTransactions
            .AsNoTracking()
            .Where(t => t.DebtorKoreId == koreId || t.CreditorKoreId == koreId || t.InstructingKoreId == koreId)
            .ToListAsync(ct);

        var result = new List<SatoshiSettlementTransaction>(entities.Count);
        foreach (var entity in entities)
        {
            var events = await _db.SatoshiSettlementEvents
                .AsNoTracking()
                .Where(e => e.TransactionId == entity.TransactionId)
                .OrderBy(e => e.EventAtUtc)
                .ToListAsync(ct);

            result.Add(MapFromEntity(entity, events));
        }

        return result.AsReadOnly();
    }

    public async Task<string?> GetCachedResultAsync(string cacheKey, CancellationToken ct = default)
    {
        var entry = await _db.SatoshiIdempotencyCache
            .AsNoTracking()
            .FirstOrDefaultAsync(c => c.CacheKey == cacheKey, ct);
        return entry?.ResultJson;
    }

    public async Task SetCachedResultAsync(string cacheKey, string resultJson, CancellationToken ct = default)
    {
        var existing = await _db.SatoshiIdempotencyCache
            .FirstOrDefaultAsync(c => c.CacheKey == cacheKey, ct);

        if (existing == null)
        {
            _db.SatoshiIdempotencyCache.Add(new SatoshiIdempotencyCacheEntity
            {
                CacheKey = cacheKey,
                ResultJson = resultJson,
                CreatedAtUtc = DateTimeOffset.UtcNow
            });
        }
        // If already cached, idempotency means we don't overwrite

        await _db.SaveChangesAsync(ct);
    }

    // ── Mapping helpers ───────────────────────────────────────────────────────

    private static SatoshiSettlementTransactionEntity MapToEntity(SatoshiSettlementTransaction tx) =>
        new()
        {
            TransactionId = tx.TransactionId,
            IdempotencyKey = tx.IdempotencyKey,
            CorrelationId = tx.CorrelationId,
            Uetr = tx.Uetr,
            Amount = tx.Amount,
            Currency = tx.Currency,
            ValueDate = tx.ValueDate,
            InstructingKoreId = tx.InstructingKoreId,
            DebtorKoreId = tx.DebtorKoreId,
            CreditorKoreId = tx.CreditorKoreId,
            IntermediaryKoreIdsJson = JsonSerializer.Serialize(tx.IntermediaryKoreIds),
            TransactionType = tx.TransactionType.ToString(),
            CurrentState = tx.CurrentState.ToString(),
            KoreChainSealTxId = tx.KoreChainSealTxId,
            LedgerEntryRef = tx.LedgerEntryRef,
            SwiftMxRef = tx.SwiftMxRef,
            CreatedAtUtc = tx.CreatedAtUtc,
            FinalizedAtUtc = tx.FinalizedAtUtc,
            UpdatedAtUtc = DateTimeOffset.UtcNow
        };

    private static SatoshiSettlementEventEntity MapEventToEntity(SatoshiSettlementEvent evt) =>
        new()
        {
            EventId = evt.EventId,
            TransactionId = evt.TransactionId,
            CorrelationId = evt.CorrelationId,
            PreviousState = evt.PreviousState.ToString(),
            NextState = evt.NextState.ToString(),
            Reason = evt.Reason.ToString(),
            Description = evt.Description,
            AuthorizedByKoreId = evt.AuthorizedByKoreId,
            EventAtUtc = evt.EventAtUtc,
            KoreChainTxId = evt.KoreChainTxId,
            IsAnchored = evt.IsAnchored,
            MetadataJson = JsonSerializer.Serialize(evt.Metadata)
        };

    private static SatoshiSettlementTransaction MapFromEntity(
        SatoshiSettlementTransactionEntity entity,
        List<SatoshiSettlementEventEntity> eventEntities)
    {
        var intermediaryKoreIds = string.IsNullOrEmpty(entity.IntermediaryKoreIdsJson)
            ? Array.Empty<string>()
            : JsonSerializer.Deserialize<string[]>(entity.IntermediaryKoreIdsJson) ?? Array.Empty<string>();

        var events = eventEntities.Select(e => new SatoshiSettlementEvent
        {
            EventId = e.EventId,
            TransactionId = e.TransactionId,
            CorrelationId = e.CorrelationId,
            PreviousState = Enum.Parse<SatoshiTransactionState>(e.PreviousState),
            NextState = Enum.Parse<SatoshiTransactionState>(e.NextState),
            Reason = Enum.Parse<SatoshiTransitionReason>(e.Reason),
            Description = e.Description,
            AuthorizedByKoreId = e.AuthorizedByKoreId,
            EventAtUtc = e.EventAtUtc,
            KoreChainTxId = e.KoreChainTxId,
            IsAnchored = e.IsAnchored,
            Metadata = string.IsNullOrEmpty(e.MetadataJson)
                ? new Dictionary<string, string>()
                : JsonSerializer.Deserialize<Dictionary<string, string>>(e.MetadataJson) ?? new Dictionary<string, string>()
        });

        return SatoshiSettlementTransaction.Restore(
            transactionId: entity.TransactionId,
            idempotencyKey: entity.IdempotencyKey,
            correlationId: entity.CorrelationId,
            uetr: entity.Uetr,
            amount: entity.Amount,
            currency: entity.Currency,
            valueDate: entity.ValueDate,
            instructingKoreId: entity.InstructingKoreId,
            debtorKoreId: entity.DebtorKoreId,
            creditorKoreId: entity.CreditorKoreId,
            transactionType: Enum.Parse<SatoshiTransactionType>(entity.TransactionType),
            intermediaryKoreIds: intermediaryKoreIds,
            currentState: Enum.Parse<SatoshiTransactionState>(entity.CurrentState),
            koreChainSealTxId: entity.KoreChainSealTxId,
            ledgerEntryRef: entity.LedgerEntryRef,
            swiftMxRef: entity.SwiftMxRef,
            createdAtUtc: entity.CreatedAtUtc,
            finalizedAtUtc: entity.FinalizedAtUtc,
            history: events);
    }
}
