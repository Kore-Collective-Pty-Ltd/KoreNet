using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using KoreWorkflow.Fabric.Actions;
using KoreWorkflow.Fabric.Data;
using Microsoft.EntityFrameworkCore;

namespace KoreWorkflow.Fabric.Services;

/// <summary>Append-only, hash-chained audit trail plus transactional outbox event for every fabric mutation.</summary>
public sealed class AuditLog(FabricDbContext db, TimeProvider clock, FabricEventOptions events)
{
    public const string ChainLockResource = "kwf-audit-chain";

    /// <summary>Stages an audit entry and its outbox event; the caller commits both with its own SaveChanges.</summary>
    public async Task RecordAsync(string tenantId, Guid? runId, string actor, string eventType, object detail, string correlationId, CancellationToken ct)
    {
        await db.Database.ExecuteSqlRawAsync(
            "EXEC sp_getapplock @Resource = {0}, @LockMode = 'Exclusive', @LockOwner = 'Transaction', @LockTimeout = 10000",
            [ChainLockResource], ct);

        var last = db.Audit.Local.OrderByDescending(a => a.Sequence).FirstOrDefault()
            ?? await db.Audit.AsNoTracking().OrderByDescending(a => a.Sequence).FirstOrDefaultAsync(ct);
        var detailJson = JsonSerializer.Serialize(detail, FabricJson.Options);
        var entry = new AuditEntry
        {
            Sequence = (last?.Sequence ?? 0) + 1,
            TenantId = tenantId,
            RunId = runId,
            Actor = actor,
            EventType = eventType,
            DetailJson = detailJson,
            CorrelationId = correlationId,
            OccurredAt = clock.GetUtcNow(),
            PreviousHash = last?.Hash ?? new string('0', 64),
        };
        entry.Hash = ComputeHash(entry);
        db.Audit.Add(entry);

        db.Outbox.Add(new OutboxMessage
        {
            MessageId = Guid.NewGuid(),
            Topic = eventType.EndsWith(".failed", StringComparison.Ordinal) || eventType.EndsWith(".dead-lettered", StringComparison.Ordinal)
                ? events.ErrorTopic
                : events.EventTopic,
            EventType = eventType,
            CorrelationId = correlationId,
            CreatedAt = entry.OccurredAt,
            PayloadJson = JsonSerializer.Serialize(new
            {
                eventType,
                tenantId,
                runId,
                actor,
                correlationId,
                occurredAt = entry.OccurredAt,
                auditSequence = entry.Sequence,
                auditHash = entry.Hash,
                detail = JsonDocument.Parse(detailJson).RootElement,
                source = "korenet-workflow-fabric",
            }, FabricJson.Options),
        });
    }

    public static string ComputeHash(AuditEntry e)
    {
        var canonical = string.Join('|', e.Sequence, e.TenantId, e.RunId?.ToString("D") ?? "", e.Actor, e.EventType,
            e.DetailJson, e.CorrelationId, e.OccurredAt.ToUniversalTime().ToString("O"), e.PreviousHash);
        return Convert.ToHexStringLower(SHA256.HashData(Encoding.UTF8.GetBytes(canonical)));
    }

    public async Task<(bool Valid, long Checked, long? BrokenAt)> VerifyChainAsync(CancellationToken ct)
    {
        var previous = new string('0', 64);
        long count = 0;
        await foreach (var e in db.Audit.AsNoTracking().OrderBy(a => a.Sequence).AsAsyncEnumerable().WithCancellation(ct))
        {
            count++;
            if (e.PreviousHash != previous || ComputeHash(e) != e.Hash)
            {
                return (false, count, e.Sequence);
            }
            previous = e.Hash;
        }
        return (true, count, null);
    }
}

public sealed class FabricEventOptions
{
    public string EventTopic { get; set; } = "korenet-workflow-events";
    public string ErrorTopic { get; set; } = "korenet-errors";
    public string? ServiceBusConnectionString { get; set; }
    public string? ServiceBusNamespace { get; set; }

    public bool Configured => !string.IsNullOrWhiteSpace(ServiceBusConnectionString) || !string.IsNullOrWhiteSpace(ServiceBusNamespace);
}
