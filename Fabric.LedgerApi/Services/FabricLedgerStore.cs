using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using Common.Fabric.Messaging;
using Fabric.Data.Data;
using Fabric.Data.Entities;
using Fabric.LedgerApi.Models;
using KoreNet.Common.Interfaces;
using Microsoft.EntityFrameworkCore;

namespace Fabric.LedgerApi.Services;

public sealed class FabricLedgerStore(
    FabricDbContext db,
    IMessageBus messageBus,
    IErrorEventBus errorEventBus,
    ILogger<FabricLedgerStore> logger)
{
    public async Task<object> RecordProcessAsync(
        FabricLedgerProcessRequest request,
        LedgerWriteContext writeContext,
        CancellationToken ct)
    {
        try
        {
            if (string.IsNullOrWhiteSpace(request.Operation))
            {
                throw new LedgerRequestException("operation is required");
            }

            var payloadHash = HashPayload(request);
            var auditId = DeterministicGuid($"fabric-ledger-process:{writeContext.IdempotencyKey}");
            var existing = await db.AuditEvents.AsNoTracking().SingleOrDefaultAsync(x => x.Id == auditId, ct);
            if (existing is not null)
            {
                EnsureAuditReplayMatches(existing.DetailsJson, payloadHash);
                return new
                {
                    operation = request.Operation,
                    executionMode = "SHADOW",
                    status = "SHADOW_RECORDED",
                    correlationId = writeContext.CorrelationId,
                    timestampUtc = existing.Timestamp,
                    replayed = true,
                };
            }

            var now = DateTime.UtcNow;
            db.AuditEvents.Add(new AuditEventEntity
            {
                Id = auditId,
                EventType = "fabric.ledger.shadow.process",
                EntityId = writeContext.IdempotencyKey,
                EntityType = "ShadowLedgerOperation",
                Action = request.Operation,
                UserId = "fabric-ledger-api",
                DetailsJson = JsonSerializer.Serialize(new
                {
                    payloadHash,
                    correlationId = writeContext.CorrelationId,
                    request.Operation,
                    request.Parameters,
                    executionMode = "SHADOW",
                }),
                Timestamp = now,
                CreatedAt = now,
            });
            await db.SaveChangesAsync(ct);
            await PublishAsync("fabric.ledger.shadow.process.recorded", writeContext, new { request.Operation }, ct);

            return new
            {
                operation = request.Operation,
                executionMode = "SHADOW",
                status = "SHADOW_RECORDED",
                correlationId = writeContext.CorrelationId,
                timestampUtc = now,
                replayed = false,
            };
        }
        catch (Exception ex) when (ex is not LedgerRequestException and not LedgerIdempotencyConflictException)
        {
            await errorEventBus.PublishErrorAsync(ex, "Fabric.LedgerApi", "RecordProcess", ct);
            throw;
        }
    }

    public async Task<FabricLedgerEntryResponse> CreateEntryAsync(
        FabricLedgerEntryRequest request,
        LedgerWriteContext writeContext,
        CancellationToken ct)
    {
        ValidateEntry(request);
        var payloadHash = HashPayload(request);
        var existing = await db.FabricLedgerEntries.AsNoTracking()
            .SingleOrDefaultAsync(x => x.IdempotencyKey == writeContext.IdempotencyKey, ct);
        if (existing is not null)
        {
            EnsureReplayMatches(existing.PayloadHash, payloadHash);
            return ToResponse(existing, true);
        }

        try
        {
            var entity = new FabricLedgerEntryEntity
            {
                Id = Guid.NewGuid(),
                EntryId = request.EntryId.Trim(),
                EntryType = request.EntryType.Trim(),
                AccountId = request.AccountId.Trim(),
                Amount = request.Amount,
                Currency = request.Currency.Trim().ToUpperInvariant(),
                DebitAccount = request.DebitAccount.Trim(),
                CreditAccount = request.CreditAccount.Trim(),
                Reference = request.Reference.Trim(),
                Description = request.Description?.Trim(),
                LedgerHash = request.LedgerHash.Trim().ToLowerInvariant(),
                IdempotencyKey = writeContext.IdempotencyKey,
                PayloadHash = payloadHash,
                CorrelationId = writeContext.CorrelationId,
                ExecutionMode = "SHADOW",
                MetadataJson = JsonSerializer.Serialize(request.Metadata ?? []),
                CreatedAt = request.CreatedAt.HasValue
                    ? NormalizeUtc(request.CreatedAt.Value)
                    : DateTime.UtcNow,
            };
            db.FabricLedgerEntries.Add(entity);
            await db.SaveChangesAsync(ct);
            await PublishAsync(
                "fabric.ledger.shadow.entry.recorded",
                writeContext,
                new { entity.EntryId, entity.AccountId, entity.Currency, movementExecuted = false },
                ct);
            return ToResponse(entity, false);
        }
        catch (Exception ex) when (ex is not LedgerRequestException and not LedgerIdempotencyConflictException)
        {
            logger.LogError(ex, "Failed to record shadow ledger entry {EntryId}", request.EntryId);
            await errorEventBus.PublishErrorAsync(ex, "Fabric.LedgerApi", "CreateEntry", ct);
            throw;
        }
    }

    public Task<FabricLedgerEntryEntity?> GetEntryAsync(string entryId, CancellationToken ct) =>
        db.FabricLedgerEntries.AsNoTracking().SingleOrDefaultAsync(x => x.EntryId == entryId, ct);

    public async Task<IReadOnlyList<FabricLedgerEntryEntity>> QueryEntriesAsync(
        string? accountId,
        string? entryType,
        DateTime? startDate,
        DateTime? endDate,
        int pageSize,
        CancellationToken ct)
    {
        var query = db.FabricLedgerEntries.AsNoTracking().AsQueryable();
        if (!string.IsNullOrWhiteSpace(accountId)) query = query.Where(x => x.AccountId == accountId);
        if (!string.IsNullOrWhiteSpace(entryType)) query = query.Where(x => x.EntryType == entryType);
        if (startDate.HasValue) query = query.Where(x => x.CreatedAt >= NormalizeUtc(startDate.Value));
        if (endDate.HasValue) query = query.Where(x => x.CreatedAt <= NormalizeUtc(endDate.Value));
        return await query.OrderByDescending(x => x.CreatedAt).Take(Math.Clamp(pageSize, 1, 200)).ToListAsync(ct);
    }

    public async Task<FabricLedgerTransactionResponse> LogTransactionAsync(
        FabricLedgerTransactionRequest request,
        LedgerWriteContext writeContext,
        CancellationToken ct)
    {
        ValidateTransaction(request);
        var payloadHash = HashPayload(request);
        var existing = await db.FabricLedgerTransactions.AsNoTracking()
            .SingleOrDefaultAsync(x => x.IdempotencyKey == writeContext.IdempotencyKey, ct);
        if (existing is not null)
        {
            EnsureReplayMatches(existing.PayloadHash, payloadHash);
            return ToResponse(existing, true);
        }

        try
        {
            var entity = new FabricLedgerTransactionEntity
            {
                Id = Guid.NewGuid(),
                LogId = request.LogId.Trim(),
                TransactionId = request.TransactionId.Trim(),
                TransactionType = request.TransactionType.Trim(),
                SourceAccount = request.SourceAccount.Trim(),
                DestinationAccount = request.DestinationAccount.Trim(),
                Amount = request.Amount,
                Currency = request.Currency.Trim().ToUpperInvariant(),
                Status = request.Status.Trim(),
                TransactionHash = request.TxHash.Trim().ToLowerInvariant(),
                IdempotencyKey = writeContext.IdempotencyKey,
                PayloadHash = payloadHash,
                CorrelationId = writeContext.CorrelationId,
                ExecutionMode = "SHADOW",
                MetadataJson = JsonSerializer.Serialize(request.Metadata ?? []),
                CreatedAt = request.CreatedAt.HasValue
                    ? NormalizeUtc(request.CreatedAt.Value)
                    : DateTime.UtcNow,
            };
            db.FabricLedgerTransactions.Add(entity);
            await db.SaveChangesAsync(ct);
            await PublishAsync(
                "fabric.ledger.shadow.transaction.recorded",
                writeContext,
                new { entity.LogId, entity.TransactionId, entity.Currency, movementExecuted = false },
                ct);
            return ToResponse(entity, false);
        }
        catch (Exception ex) when (ex is not LedgerRequestException and not LedgerIdempotencyConflictException)
        {
            logger.LogError(ex, "Failed to record shadow ledger transaction {TransactionId}", request.TransactionId);
            await errorEventBus.PublishErrorAsync(ex, "Fabric.LedgerApi", "LogTransaction", ct);
            throw;
        }
    }

    public async Task<IReadOnlyList<FabricLedgerTransactionEntity>> GetTransactionLogsAsync(
        string transactionId,
        CancellationToken ct) =>
        await db.FabricLedgerTransactions.AsNoTracking()
            .Where(x => x.TransactionId == transactionId)
            .OrderBy(x => x.CreatedAt)
            .ToListAsync(ct);

    public async Task<FabricLedgerSyncResponse> SyncAsync(
        FabricLedgerSyncRequest request,
        LedgerWriteContext writeContext,
        CancellationToken ct)
    {
        Require(request.TargetSystem, "targetSystem");
        if (request.BatchSize is < 1 or > 1000)
        {
            throw new LedgerRequestException("batchSize must be between 1 and 1000");
        }

        var payloadHash = HashPayload(request);
        var auditId = DeterministicGuid($"fabric-ledger-sync:{writeContext.IdempotencyKey}");
        var existing = await db.AuditEvents.AsNoTracking().SingleOrDefaultAsync(x => x.Id == auditId, ct);
        if (existing is not null)
        {
            EnsureAuditReplayMatches(existing.DetailsJson, payloadHash);
            return ReadAuditResponse<FabricLedgerSyncResponse>(existing.DetailsJson) with { Replayed = true };
        }

        try
        {
            var entries = await db.FabricLedgerEntries.AsNoTracking()
                .OrderBy(x => x.CreatedAt)
                .ThenBy(x => x.EntryId)
                .Take(request.BatchSize + 1)
                .ToListAsync(ct);
            var selected = entries.Take(request.BatchSize).ToList();
            var syncMaterial = string.Join('|', selected.Select(x => $"{x.EntryId}:{x.LedgerHash}"));
            var syncHash = ComputeHash(
                $"{request.TargetSystem.Trim()}|{request.LastSyncHash?.Trim()}|{syncMaterial}");
            var now = DateTime.UtcNow;
            var result = new FabricLedgerSyncResponse(
                selected.Count,
                syncHash,
                entries.Count > request.BatchSize,
                request.TargetSystem.Trim(),
                now,
                "SHADOW",
                false);

            db.AuditEvents.Add(new AuditEventEntity
            {
                Id = auditId,
                EventType = "fabric.ledger.shadow.sync",
                EntityId = writeContext.IdempotencyKey,
                EntityType = "ShadowLedgerSync",
                Action = "SYNC_SNAPSHOT",
                UserId = "fabric-ledger-api",
                DetailsJson = JsonSerializer.Serialize(new
                {
                    payloadHash,
                    correlationId = writeContext.CorrelationId,
                    response = result,
                }),
                Timestamp = now,
                CreatedAt = now,
            });
            await db.SaveChangesAsync(ct);
            await PublishAsync(
                "fabric.ledger.shadow.sync.recorded",
                writeContext,
                new { result.TargetSystem, result.EntriesSynced, result.SyncHash, movementExecuted = false },
                ct);
            return result;
        }
        catch (Exception ex) when (ex is not LedgerRequestException and not LedgerIdempotencyConflictException)
        {
            logger.LogError(ex, "Failed to create shadow ledger sync for {TargetSystem}", request.TargetSystem);
            await errorEventBus.PublishErrorAsync(ex, "Fabric.LedgerApi", "Sync", ct);
            throw;
        }
    }

    public async Task<FabricLedgerAuditResponse> CreateAuditEntryAsync(
        FabricLedgerAuditRequest request,
        LedgerWriteContext writeContext,
        CancellationToken ct)
    {
        ValidateAudit(request);
        var payloadHash = HashPayload(request);
        var existing = await db.FabricLedgerAuditEntries.AsNoTracking()
            .SingleOrDefaultAsync(x => x.IdempotencyKey == writeContext.IdempotencyKey, ct);
        if (existing is not null)
        {
            EnsureReplayMatches(existing.PayloadHash, payloadHash);
            return ToResponse(existing, true);
        }

        try
        {
            var entity = new FabricLedgerAuditEntryEntity
            {
                Id = Guid.NewGuid(),
                AuditId = request.AuditId.Trim(),
                Action = request.Action.Trim(),
                ActorId = request.ActorId.Trim(),
                ResourceType = request.ResourceType.Trim(),
                ResourceId = request.ResourceId.Trim(),
                OldValue = request.OldValue,
                NewValue = request.NewValue,
                IpAddress = request.IpAddress?.Trim(),
                AuditHash = request.AuditHash.Trim().ToLowerInvariant(),
                IdempotencyKey = writeContext.IdempotencyKey,
                PayloadHash = payloadHash,
                CorrelationId = writeContext.CorrelationId,
                ExecutionMode = "SHADOW",
                ContextJson = JsonSerializer.Serialize(request.Context ?? []),
                CreatedAt = request.CreatedAt.HasValue
                    ? NormalizeUtc(request.CreatedAt.Value)
                    : DateTime.UtcNow,
            };
            db.FabricLedgerAuditEntries.Add(entity);
            await db.SaveChangesAsync(ct);
            await PublishAsync(
                "fabric.ledger.shadow.audit.recorded",
                writeContext,
                new { entity.AuditId, entity.ResourceType, entity.ResourceId, movementExecuted = false },
                ct);
            return ToResponse(entity, false);
        }
        catch (Exception ex) when (ex is not LedgerRequestException and not LedgerIdempotencyConflictException)
        {
            logger.LogError(ex, "Failed to record shadow ledger audit {AuditId}", request.AuditId);
            await errorEventBus.PublishErrorAsync(ex, "Fabric.LedgerApi", "CreateAuditEntry", ct);
            throw;
        }
    }

    public async Task<IReadOnlyList<FabricLedgerAuditEntryEntity>> QueryAuditEntriesAsync(
        string? resourceType,
        string? resourceId,
        string? actorId,
        DateTime? startDate,
        DateTime? endDate,
        int pageSize,
        CancellationToken ct)
    {
        var query = db.FabricLedgerAuditEntries.AsNoTracking().AsQueryable();
        if (!string.IsNullOrWhiteSpace(resourceType)) query = query.Where(x => x.ResourceType == resourceType);
        if (!string.IsNullOrWhiteSpace(resourceId)) query = query.Where(x => x.ResourceId == resourceId);
        if (!string.IsNullOrWhiteSpace(actorId)) query = query.Where(x => x.ActorId == actorId);
        if (startDate.HasValue) query = query.Where(x => x.CreatedAt >= NormalizeUtc(startDate.Value));
        if (endDate.HasValue) query = query.Where(x => x.CreatedAt <= NormalizeUtc(endDate.Value));
        return await query.OrderByDescending(x => x.CreatedAt).Take(Math.Clamp(pageSize, 1, 200)).ToListAsync(ct);
    }

    public async Task<FabricLedgerReconciliationResponse> ReconcileAsync(
        FabricLedgerReconciliationRequest request,
        LedgerWriteContext writeContext,
        CancellationToken ct)
    {
        ValidateReconciliation(request);
        var payloadHash = HashPayload(request);
        var existing = await db.FabricLedgerReconciliations.AsNoTracking()
            .SingleOrDefaultAsync(x => x.IdempotencyKey == writeContext.IdempotencyKey, ct);
        if (existing is not null)
        {
            EnsureReplayMatches(existing.PayloadHash, payloadHash);
            return ToResponse(existing, true);
        }

        try
        {
            var start = NormalizeUtc(request.StartDate);
            var end = NormalizeUtc(request.EndDate);
            var source = await db.FabricLedgerEntries.AsNoTracking()
                .Where(x => x.AccountId == request.SourceLedger && x.CreatedAt >= start && x.CreatedAt <= end)
                .ToListAsync(ct);
            var target = await db.FabricLedgerEntries.AsNoTracking()
                .Where(x => x.AccountId == request.TargetLedger && x.CreatedAt >= start && x.CreatedAt <= end)
                .ToListAsync(ct);

            static string MatchKey(FabricLedgerEntryEntity entry) =>
                $"{entry.Reference}|{entry.Amount:F10}|{entry.Currency}";

            var sourceCounts = source.GroupBy(MatchKey).ToDictionary(group => group.Key, group => group.Count());
            var targetCounts = target.GroupBy(MatchKey).ToDictionary(group => group.Key, group => group.Count());
            var keys = sourceCounts.Keys.Union(targetCounts.Keys, StringComparer.Ordinal).OrderBy(key => key).ToList();
            var matched = 0;
            var unmatched = 0;
            var discrepancies = new List<string>();
            foreach (var key in keys)
            {
                sourceCounts.TryGetValue(key, out var sourceCount);
                targetCounts.TryGetValue(key, out var targetCount);
                matched += Math.Min(sourceCount, targetCount);
                var difference = sourceCount - targetCount;
                unmatched += Math.Abs(difference);
                if (difference != 0)
                {
                    discrepancies.Add($"{(difference > 0 ? "SOURCE_ONLY" : "TARGET_ONLY")}:{Math.Abs(difference)}:{key}");
                }
            }

            var now = DateTime.UtcNow;
            var entity = new FabricLedgerReconciliationEntity
            {
                Id = Guid.NewGuid(),
                ReconciliationId = request.ReconciliationId.Trim(),
                SourceLedger = request.SourceLedger.Trim(),
                TargetLedger = request.TargetLedger.Trim(),
                WindowStart = start,
                WindowEnd = end,
                MatchedEntries = matched,
                UnmatchedEntries = unmatched,
                DiscrepanciesJson = JsonSerializer.Serialize(discrepancies),
                Status = "COMPLETED",
                ProgressPercent = 100,
                IdempotencyKey = writeContext.IdempotencyKey,
                PayloadHash = payloadHash,
                CorrelationId = writeContext.CorrelationId,
                ExecutionMode = "SHADOW",
                StartedAt = now,
                CompletedAt = now,
            };
            db.FabricLedgerReconciliations.Add(entity);
            await db.SaveChangesAsync(ct);
            await PublishAsync(
                "fabric.ledger.shadow.reconciliation.completed",
                writeContext,
                new { entity.ReconciliationId, matched, unmatched, movementExecuted = false },
                ct);
            return ToResponse(entity, false);
        }
        catch (Exception ex) when (ex is not LedgerRequestException and not LedgerIdempotencyConflictException)
        {
            logger.LogError(ex, "Failed to reconcile shadow ledgers {Source} and {Target}", request.SourceLedger, request.TargetLedger);
            await errorEventBus.PublishErrorAsync(ex, "Fabric.LedgerApi", "Reconcile", ct);
            throw;
        }
    }

    public Task<FabricLedgerReconciliationEntity?> GetReconciliationAsync(
        string reconciliationId,
        CancellationToken ct) =>
        db.FabricLedgerReconciliations.AsNoTracking()
            .SingleOrDefaultAsync(x => x.ReconciliationId == reconciliationId, ct);

    public async Task<FabricLedgerBoardResponse> GetBoardAsync(CancellationToken ct)
    {
        var entryCount = await db.FabricLedgerEntries.AsNoTracking().CountAsync(ct);
        var accountCount = await db.FabricLedgerEntries.AsNoTracking()
            .Select(entry => entry.AccountId)
            .Distinct()
            .CountAsync(ct);
        var transactionCount = await db.FabricLedgerTransactions.AsNoTracking().CountAsync(ct);
        var auditEntryCount = await db.FabricLedgerAuditEntries.AsNoTracking().CountAsync(ct);
        var reconciliationCount = await db.FabricLedgerReconciliations.AsNoTracking().CountAsync(ct);
        var completedReconciliationCount = await db.FabricLedgerReconciliations.AsNoTracking()
            .CountAsync(item => item.Status == "COMPLETED", ct);
        var unmatchedEntryCount = await db.FabricLedgerReconciliations.AsNoTracking()
            .SumAsync(item => (int?)item.UnmatchedEntries, ct) ?? 0;
        var latestEntryAt = await db.FabricLedgerEntries.AsNoTracking()
            .MaxAsync(item => (DateTime?)item.CreatedAt, ct);
        var latestTransactionAt = await db.FabricLedgerTransactions.AsNoTracking()
            .MaxAsync(item => (DateTime?)item.CreatedAt, ct);
        var latestAuditAt = await db.FabricLedgerAuditEntries.AsNoTracking()
            .MaxAsync(item => (DateTime?)item.CreatedAt, ct);
        var latestReconciliationAt = await db.FabricLedgerReconciliations.AsNoTracking()
            .MaxAsync(item => item.CompletedAt, ct);

        return new FabricLedgerBoardResponse(
            unmatchedEntryCount == 0 ? "READY" : "ATTENTION",
            "SHADOW",
            entryCount,
            accountCount,
            transactionCount,
            auditEntryCount,
            reconciliationCount,
            completedReconciliationCount,
            unmatchedEntryCount,
            latestEntryAt,
            latestTransactionAt,
            latestAuditAt,
            latestReconciliationAt,
            "NOT_CONFIGURED",
            0,
            false,
            DateTime.UtcNow);
    }

    public async Task<FabricInstitutionTopologyBoardResponse> GetInstitutionTopologiesAsync(
        CancellationToken ct)
    {
        var entities = await db.FabricInstitutionTopologies.AsNoTracking()
            .OrderBy(item => item.InstitutionKey)
            .ToListAsync(ct);
        var institutions = entities.Select(item => new FabricInstitutionTopologyResponse(
            item.InstitutionKey,
            item.DisplayName,
            item.Bic,
            item.IdentityStatus,
            item.TopologyRegistrationStatus,
            item.ExternalTrustStatus,
            item.CredentialStatus,
            item.FabricLedgerStatus,
            item.ReadinessBlocker,
            item.TransactionExecutionEnabled,
            item.ExecutionMode,
            item.EvidenceSource)).ToList();
        var externalValidationRequiredCount = institutions.Count(item => item.ExternalTrustStatus != "VERIFIED");
        var identityConflictCount = institutions.Count(item => item.IdentityStatus == "SOURCE_CONFLICT");

        return new FabricInstitutionTopologyBoardResponse(
            externalValidationRequiredCount == 0 ? "VERIFIED" : "EXTERNAL_VALIDATION_REQUIRED",
            institutions.Count == FabricInstitutionTopologyCatalog.RequiredInstitutionCount
                && institutions.All(item => item.FabricLedgerStatus == "SHADOW_READY")
                ? "SHADOW_READY"
                : "NOT_READY",
            institutions.Count,
            externalValidationRequiredCount,
            identityConflictCount,
            false,
            DateTime.UtcNow,
            institutions);
    }

    private async Task PublishAsync(
        string eventType,
        LedgerWriteContext writeContext,
        object data,
        CancellationToken ct)
    {
        try
        {
            await messageBus.PublishAsync("shadow-ledger-events", new
            {
                eventType,
                correlationId = writeContext.CorrelationId,
                causationId = writeContext.IdempotencyKey,
                timestampUtc = DateTime.UtcNow,
                source = "fabric-ledger-api",
                executionMode = "SHADOW",
                data,
            });
        }
        catch (Exception ex)
        {
            await errorEventBus.PublishErrorAsync(ex, "Fabric.LedgerApi", "PublishShadowLedgerEvent", ct);
            throw;
        }
    }

    private static void ValidateEntry(FabricLedgerEntryRequest request)
    {
        Require(request.EntryId, "entryId");
        Require(request.EntryType, "entryType");
        Require(request.AccountId, "accountId");
        Require(request.Currency, "currency");
        Require(request.DebitAccount, "debitAccount");
        Require(request.CreditAccount, "creditAccount");
        Require(request.Reference, "reference");
        if (request.Currency.Trim().Length != 3) throw new LedgerRequestException("currency must be a 3-letter code");
        if (request.LedgerHash.Trim().Length != 64) throw new LedgerRequestException("ledgerHash must be a SHA-256 hex value");
    }

    private static void ValidateTransaction(FabricLedgerTransactionRequest request)
    {
        Require(request.LogId, "logId");
        Require(request.TransactionId, "transactionId");
        Require(request.TransactionType, "transactionType");
        Require(request.SourceAccount, "sourceAccount");
        Require(request.DestinationAccount, "destinationAccount");
        Require(request.Currency, "currency");
        Require(request.Status, "status");
        if (request.Currency.Trim().Length != 3) throw new LedgerRequestException("currency must be a 3-letter code");
        if (request.TxHash.Trim().Length != 64) throw new LedgerRequestException("txHash must be a SHA-256 hex value");
    }

    private static void ValidateAudit(FabricLedgerAuditRequest request)
    {
        Require(request.AuditId, "auditId");
        Require(request.Action, "action");
        Require(request.ActorId, "actorId");
        Require(request.ResourceType, "resourceType");
        Require(request.ResourceId, "resourceId");
        if (request.AuditHash.Trim().Length != 64) throw new LedgerRequestException("auditHash must be a SHA-256 hex value");
    }

    private static void ValidateReconciliation(FabricLedgerReconciliationRequest request)
    {
        Require(request.ReconciliationId, "reconciliationId");
        Require(request.SourceLedger, "sourceLedger");
        Require(request.TargetLedger, "targetLedger");
        if (request.SourceLedger.Equals(request.TargetLedger, StringComparison.OrdinalIgnoreCase))
            throw new LedgerRequestException("sourceLedger and targetLedger must be different accounts");
        if (NormalizeUtc(request.StartDate) > NormalizeUtc(request.EndDate))
            throw new LedgerRequestException("startDate must be before or equal to endDate");
    }

    private static void Require(string? value, string name)
    {
        if (string.IsNullOrWhiteSpace(value)) throw new LedgerRequestException($"{name} is required");
    }

    private static string HashPayload<T>(T value) =>
        Convert.ToHexString(SHA256.HashData(JsonSerializer.SerializeToUtf8Bytes(value))).ToLowerInvariant();

    private static string ComputeHash(string value) =>
        Convert.ToHexString(SHA256.HashData(Encoding.UTF8.GetBytes(value))).ToLowerInvariant();

    private static Guid DeterministicGuid(string value)
    {
        var hash = SHA256.HashData(Encoding.UTF8.GetBytes(value));
        return new Guid(hash.AsSpan(0, 16));
    }

    private static void EnsureAuditReplayMatches(string? detailsJson, string payloadHash)
    {
        if (string.IsNullOrWhiteSpace(detailsJson)) throw new LedgerIdempotencyConflictException("stored replay evidence is incomplete");
        using var document = JsonDocument.Parse(detailsJson);
        var stored = document.RootElement.TryGetProperty("payloadHash", out var property)
            ? property.GetString()
            : detailsJson;
        EnsureReplayMatches(stored, payloadHash);
    }

    private static void EnsureReplayMatches(string? storedHash, string payloadHash)
    {
        if (!string.Equals(storedHash, payloadHash, StringComparison.Ordinal))
        {
            throw new LedgerIdempotencyConflictException(
                "idempotency key was already used with a different payload");
        }
    }

    private static T ReadAuditResponse<T>(string? detailsJson)
    {
        if (string.IsNullOrWhiteSpace(detailsJson))
            throw new LedgerIdempotencyConflictException("stored replay evidence is incomplete");
        using var document = JsonDocument.Parse(detailsJson);
        if (!document.RootElement.TryGetProperty("response", out var response))
            throw new LedgerIdempotencyConflictException("stored replay response is incomplete");
        return JsonSerializer.Deserialize<T>(response.GetRawText())
            ?? throw new LedgerIdempotencyConflictException("stored replay response is invalid");
    }

    private static DateTime NormalizeUtc(DateTime value) => value.Kind switch
    {
        DateTimeKind.Utc => value,
        DateTimeKind.Local => value.ToUniversalTime(),
        _ => DateTime.SpecifyKind(value, DateTimeKind.Utc),
    };

    private static FabricLedgerEntryResponse ToResponse(FabricLedgerEntryEntity entity, bool replayed) =>
        new(entity.EntryId, entity.EntryType, entity.AccountId, entity.Amount, entity.Currency,
            entity.DebitAccount, entity.CreditAccount, entity.Reference, entity.Description ?? string.Empty,
            entity.LedgerHash, entity.CreatedAt, entity.ExecutionMode, replayed);

    private static FabricLedgerTransactionResponse ToResponse(FabricLedgerTransactionEntity entity, bool replayed) =>
        new(entity.LogId, entity.TransactionId, entity.TransactionType, entity.Status,
            entity.TransactionHash, entity.CreatedAt, entity.ExecutionMode, replayed);

    private static FabricLedgerAuditResponse ToResponse(FabricLedgerAuditEntryEntity entity, bool replayed) =>
        new(entity.AuditId, entity.Action, entity.ActorId, entity.ResourceType, entity.ResourceId,
            entity.OldValue, entity.NewValue, entity.IpAddress, entity.AuditHash,
            entity.CreatedAt, entity.ExecutionMode, replayed);

    private static FabricLedgerReconciliationResponse ToResponse(
        FabricLedgerReconciliationEntity entity,
        bool replayed) =>
        new(entity.ReconciliationId, entity.Status, entity.ProgressPercent,
            entity.MatchedEntries, entity.UnmatchedEntries,
            JsonSerializer.Deserialize<List<string>>(entity.DiscrepanciesJson) ?? [],
            entity.StartedAt, entity.CompletedAt, entity.ExecutionMode, replayed);
}