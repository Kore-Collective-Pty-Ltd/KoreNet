using System.Text.Json;
using Common.Fabric.Messaging;
using KoreNet.Common.Persistence;
using Microsoft.Extensions.Configuration;

namespace KoreID.Module.Services;

/// <summary>
/// Azure SQL-backed KoreID entanglement store. Parity port of
/// PostgresKoreIdEntanglementStore: same koreid.* tables, same guard triggers
/// (already provisioned in KoreNetProd), same audit+outbox semantics.
/// </summary>
public sealed partial class SqlKoreIdEntanglementStore : IKoreIdEntanglementStore
{
    private readonly string _connectionString;
    private readonly Guid _tenantId;
    private readonly string _senderKoreId;

    public SqlKoreIdEntanglementStore(IConfiguration configuration)
    {
        _connectionString = KoreDb.ResolveConnectionString(configuration, "FabricSqlDb")
            ?? throw new InvalidOperationException("KoreID durable storage requires a configured database.");
        var tenant = configuration["KoreId:TenantId"] ?? configuration["AZURE_TENANT_ID"];
        if (!Guid.TryParse(tenant, out _tenantId) || _tenantId == Guid.Empty)
            throw new InvalidOperationException("KoreID durable storage requires a valid tenant ID.");
        _senderKoreId = configuration["KoreId:ServiceKoreId"] ?? string.Empty;
        if (string.IsNullOrWhiteSpace(_senderKoreId))
            throw new InvalidOperationException("KoreID durable storage requires the publishing service KoreID.");
    }

    public async Task CreateAsync(KoreIdEntanglementRecord record, CancellationToken ct = default)
    {
        await using var connection = KoreDb.CreateResolved(_connectionString);
        await connection.OpenAsync(ct);
        await using var transaction = await connection.BeginTransactionAsync(ct);
        await using var command = connection.Command("""
            INSERT INTO koreid.entanglements (tenant_id, pairing_id, record)
            VALUES (@tenant, @pairing, @record)
            """, transaction);
        BindRecord(command, record);
        await command.ExecuteNonQueryAsync(ct);
        await AppendAuditAsync(connection, transaction, record, "KoreIdEntanglement.Created", ct);
        await transaction.CommitAsync(ct);
    }

    public async Task CheckReadyAsync(CancellationToken ct = default)
    {
        await using var connection = KoreDb.CreateResolved(_connectionString);
        await connection.OpenAsync(ct);
        await using var command = connection.Command("""
            SELECT
              (SELECT COUNT(*) FROM sys.tables t
                 JOIN sys.schemas s ON t.schema_id = s.schema_id
                WHERE s.name = 'koreid'
                  AND t.name IN ('entanglements','entanglement_audit','entanglement_outbox'))
            +
              (SELECT COUNT(*) FROM sys.triggers tr
                 JOIN sys.tables t ON tr.parent_id = t.object_id
                 JOIN sys.schemas s ON t.schema_id = s.schema_id
                WHERE s.name = 'koreid' AND tr.is_disabled = 0
                  AND tr.name IN ('koreid_entanglement_mutation_guard','koreid_entanglement_audit_guard'))
            """, null);
        if (Convert.ToInt32(await command.ExecuteScalarAsync(ct)) != 5)
            throw new InvalidOperationException("KoreID durable relationship storage is not ready.");
    }

    public async Task<KoreIdEntanglementRecord?> GetAsync(string pairingId, CancellationToken ct = default)
    {
        await using var connection = KoreDb.CreateResolved(_connectionString);
        await connection.OpenAsync(ct);
        await using var command = connection.Command("""
            SELECT record FROM koreid.entanglements
            WHERE tenant_id = @tenant AND pairing_id = @pairing
            """, null);
        BindIdentity(command, pairingId);
        var json = await command.ExecuteScalarAsync(ct) as string;
        return json is null ? null : Deserialize(json);
    }

    public async Task<(KoreIdEntanglementRecord? Record, bool Changed)> RevokeAsync(
        string pairingId, string reason, CancellationToken ct = default)
    {
        if (string.IsNullOrWhiteSpace(reason)) throw new ArgumentException("reason is required", nameof(reason));
        await using var connection = KoreDb.CreateResolved(_connectionString);
        await connection.OpenAsync(ct);
        await using var transaction = await connection.BeginTransactionAsync(ct);
        await using var command = connection.Command("""
            SELECT record FROM koreid.entanglements WITH (UPDLOCK)
            WHERE tenant_id = @tenant AND pairing_id = @pairing
            """, transaction);
        BindIdentity(command, pairingId);
        var json = await command.ExecuteScalarAsync(ct) as string;
        if (json is null) return (null, false);
        var existing = Deserialize(json);
        if (existing.Revoked) return (existing, false);
        var revoked = existing with
        {
            Revoked = true,
            RevokedAtUtc = DateTimeOffset.UtcNow,
            RevokedReason = reason,
        };
        command.CommandText = """
            UPDATE koreid.entanglements SET record = @record
            WHERE tenant_id = @tenant AND pairing_id = @pairing
            """;
        command.AddParam("record", JsonSerializer.Serialize(revoked));
        await command.ExecuteNonQueryAsync(ct);
        await AppendAuditAsync(connection, transaction, revoked, "KoreIdEntanglement.Revoked", ct);
        await transaction.CommitAsync(ct);
        return (revoked, true);
    }

    private void BindIdentity(System.Data.Common.DbCommand command, string pairingId)
    {
        command.AddParam("tenant", _tenantId);
        command.AddParam("pairing", pairingId);
    }

    private void BindRecord(System.Data.Common.DbCommand command, KoreIdEntanglementRecord record)
    {
        BindIdentity(command, record.PairingId);
        command.AddParam("record", JsonSerializer.Serialize(record));
    }

    private async Task AppendAuditAsync(System.Data.Common.DbConnection connection,
        System.Data.Common.DbTransaction transaction,
        KoreIdEntanglementRecord record, string eventType, CancellationToken ct)
    {
        var occurredUtc = (record.RevokedAtUtc ?? record.CreatedAtUtc).UtcDateTime;
        await using var command = connection.Command("""
            INSERT INTO koreid.entanglement_audit
                (tenant_id, pairing_id, event_type, occurred_at_utc, evidence)
            VALUES (@tenant, @pairing, @event, @occurred, @evidence)
            """, transaction);
        BindIdentity(command, record.PairingId);
        command.AddParam("event", eventType);
        command.AddParam("occurred", occurredUtc);
        var envelope = KoreIdEventEnvelope<object>.Create(_senderKoreId, eventType, record.PairingId, new
        {
            tenantId = _tenantId,
            record.KoreIdA,
            record.KoreIdB,
            record.Purpose,
            record.Revoked,
            record.RevokedReason,
        }, causationId: record.PairingId, severity: "LOW") with
        {
            OccurredAtUtc = record.RevokedAtUtc ?? record.CreatedAtUtc,
        };
        command.AddParam("evidence", JsonSerializer.Serialize(envelope));
        await command.ExecuteNonQueryAsync(ct);
        command.CommandText = """
            INSERT INTO koreid.entanglement_outbox
                (tenant_id, pairing_id, event_type, event_id, created_at_utc)
            VALUES (@tenant, @pairing, @event, @eventId, @occurred)
            """;
        command.AddParam("eventId", envelope.KoreId);
        await command.ExecuteNonQueryAsync(ct);
    }

    private static KoreIdEntanglementRecord Deserialize(string json) =>
        JsonSerializer.Deserialize<KoreIdEntanglementRecord>(json)
        ?? throw new InvalidOperationException("KoreID pairing record is invalid.");
}
