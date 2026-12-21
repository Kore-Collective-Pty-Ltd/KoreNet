using System.Text.Json;
using Common.Fabric.Messaging;
using Microsoft.Extensions.Configuration;
using System.Data.Common;
using KoreNet.Common.Persistence;

namespace KoreID.Module.Services;

public sealed partial class SqlKoreIdEntanglementStore : IKoreIdEntanglementStore
{
    private readonly IConfiguration _configuration;
    private readonly string _provider;
    private readonly string _connectionString;
    private readonly Guid _tenantId;
    private readonly string _senderKoreId;

    public SqlKoreIdEntanglementStore(IConfiguration configuration)
    {
        _configuration = configuration;
        _provider = KoreDb.Provider(configuration);
        _connectionString = configuration.GetConnectionString("KoreId")
            ?? configuration.GetConnectionString("FabricSqlDb")
            ?? configuration["KORENET_SQL_CONNECTION_STRING"]
            ?? configuration["AZURE_SQL_CONNECTION_STRING"]
            ?? throw new InvalidOperationException("KoreID durable storage requires a configured database.");
        if (string.IsNullOrWhiteSpace(_connectionString))
            throw new InvalidOperationException("KoreID durable storage requires a configured database.");
        var tenant = configuration["KoreId:TenantId"] ?? configuration["AZURE_TENANT_ID"];
        if (!Guid.TryParse(tenant, out _tenantId) || _tenantId == Guid.Empty)
            throw new InvalidOperationException("KoreID durable storage requires a valid tenant ID.");
        _senderKoreId = configuration["KoreId:ServiceKoreId"] ?? string.Empty;
        if (string.IsNullOrWhiteSpace(_senderKoreId))
            throw new InvalidOperationException("KoreID durable storage requires the publishing service KoreID.");
    }

    public async Task CreateAsync(KoreIdEntanglementRecord record, CancellationToken ct = default)
    {
        await using var connection = KoreDb.CreateResolved(_connectionString, _configuration, "KoreId");
        await connection.OpenAsync(ct);
        await using var transaction = await connection.BeginTransactionAsync(ct);
        await using var command = connection.CreateCommand();
        command.Transaction = transaction;
        command.CommandText = KoreDb.Sql("""
            INSERT INTO koreid.entanglements (tenant_id, pairing_id, record)
            VALUES (@tenant, @pairing, @record)
            """, _provider);
        BindRecord(command, record);
        await command.ExecuteNonQueryAsync(ct);
        await AppendAuditAsync(connection, transaction, record, "KoreIdEntanglement.Created", ct);
        await transaction.CommitAsync(ct);
    }

    public async Task CheckReadyAsync(CancellationToken ct = default)
    {
        await using var connection = KoreDb.CreateResolved(_connectionString, _configuration, "KoreId");
        await connection.OpenAsync(ct);
        await using var command = connection.CreateCommand();
        if (KoreDb.IsSqlServer(_provider))
        {
            command.CommandText = """
                SELECT CASE WHEN
                    EXISTS (SELECT 1 FROM sys.triggers WHERE parent_id = OBJECT_ID('koreid.entanglements')
                        AND name = 'koreid_entanglement_mutation_guard' AND is_disabled = 0)
                    AND EXISTS (SELECT 1 FROM sys.triggers WHERE parent_id = OBJECT_ID('koreid.entanglement_audit')
                        AND name = 'koreid_entanglement_audit_guard' AND is_disabled = 0)
                    AND HAS_PERMS_BY_NAME('koreid.entanglements', 'OBJECT', 'SELECT') = 1
                    AND HAS_PERMS_BY_NAME('koreid.entanglements', 'OBJECT', 'INSERT') = 1
                    AND HAS_PERMS_BY_NAME('koreid.entanglements', 'OBJECT', 'UPDATE') = 1
                    AND HAS_PERMS_BY_NAME('koreid.entanglement_audit', 'OBJECT', 'INSERT') = 1
                    AND HAS_PERMS_BY_NAME('koreid.entanglement_audit', 'OBJECT', 'SELECT') = 1
                    AND HAS_PERMS_BY_NAME('koreid.entanglement_outbox', 'OBJECT', 'SELECT') = 1
                    AND HAS_PERMS_BY_NAME('koreid.entanglement_outbox', 'OBJECT', 'INSERT') = 1
                    AND HAS_PERMS_BY_NAME('koreid.entanglement_outbox', 'OBJECT', 'UPDATE') = 1
                THEN 1 ELSE 0 END
                """;
            if (Convert.ToInt32(await command.ExecuteScalarAsync(ct)) != 1)
                throw new InvalidOperationException("KoreID durable relationship storage is not ready.");
        }
        else
        {
            throw new InvalidOperationException(
                $"Unsupported persistence provider '{_provider}'; Azure SQL (sqlserver) is required.");
        }
    }

    public async Task<KoreIdEntanglementRecord?> GetAsync(string pairingId, CancellationToken ct = default)
    {
        await using var connection = KoreDb.CreateResolved(_connectionString, _configuration, "KoreId");
        await connection.OpenAsync(ct);
        await using var command = connection.CreateCommand();
        command.CommandText = KoreDb.Sql("""
            SELECT CAST(record AS nvarchar(max)) FROM koreid.entanglements
            WHERE tenant_id = @tenant AND pairing_id = @pairing
            """, _provider);
        BindIdentity(command, pairingId);
        var json = await command.ExecuteScalarAsync(ct) as string;
        return json is null ? null : Deserialize(json);
    }

    public async Task<(KoreIdEntanglementRecord? Record, bool Changed)> RevokeAsync(
        string pairingId, string reason, CancellationToken ct = default)
    {
        if (string.IsNullOrWhiteSpace(reason)) throw new ArgumentException("reason is required", nameof(reason));
        await using var connection = KoreDb.CreateResolved(_connectionString, _configuration, "KoreId");
        await connection.OpenAsync(ct);
        await using var transaction = await connection.BeginTransactionAsync(ct);
        await using var command = connection.CreateCommand();
        command.Transaction = transaction;
        command.CommandText = KoreDb.IsSqlServer(_provider)
            ? """
            SELECT CAST(record AS nvarchar(max)) FROM koreid.entanglements WITH (UPDLOCK)
            WHERE tenant_id = @tenant AND pairing_id = @pairing
            """
            : throw new InvalidOperationException(
                $"Unsupported persistence provider '{_provider}'; Azure SQL (sqlserver) is required.");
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
        command.CommandText = KoreDb.Sql("""
            UPDATE koreid.entanglements SET record = @record
            WHERE tenant_id = @tenant AND pairing_id = @pairing
            """, _provider);
        command.AddParam("record", JsonSerializer.Serialize(revoked));
        await command.ExecuteNonQueryAsync(ct);
        await AppendAuditAsync(connection, transaction, revoked, "KoreIdEntanglement.Revoked", ct);
        await transaction.CommitAsync(ct);
        return (revoked, true);
    }

    private void BindIdentity(DbCommand command, string pairingId)
    {
        command.AddParam("tenant", _tenantId);
        command.AddParam("pairing", pairingId);
    }

    private void BindRecord(DbCommand command, KoreIdEntanglementRecord record)
    {
        BindIdentity(command, record.PairingId);
        command.AddParam("record", JsonSerializer.Serialize(record));
    }

    private async Task AppendAuditAsync(DbConnection connection, DbTransaction transaction,
        KoreIdEntanglementRecord record, string eventType, CancellationToken ct)
    {
        await using var command = connection.CreateCommand();
        command.Transaction = transaction;
        command.CommandText = KoreDb.Sql("""
            INSERT INTO koreid.entanglement_audit
                (tenant_id, pairing_id, event_type, occurred_at_utc, evidence)
            VALUES (@tenant, @pairing, @event, @occurred, @evidence)
            """, _provider);
        BindIdentity(command, record.PairingId);
        command.AddParam("event", eventType);
        command.AddParam("occurred", record.RevokedAtUtc ?? record.CreatedAtUtc);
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
        command.AddParam("eventId", envelope.KoreId);
        command.CommandText = KoreDb.Sql("""
            INSERT INTO koreid.entanglement_outbox
                (tenant_id, pairing_id, event_type, event_id, created_at_utc)
            VALUES (@tenant, @pairing, @event, @eventId, @occurred)
            """, _provider);
        await command.ExecuteNonQueryAsync(ct);
    }

    private static KoreIdEntanglementRecord Deserialize(string json) =>
        JsonSerializer.Deserialize<KoreIdEntanglementRecord>(json)
        ?? throw new InvalidOperationException("KoreID pairing record is invalid.");
}
