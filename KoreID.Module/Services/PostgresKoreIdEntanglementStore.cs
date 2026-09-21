using System.Text.Json;
using Common.Fabric.Messaging;
using Microsoft.Extensions.Configuration;
using Npgsql;
using NpgsqlTypes;

namespace KoreID.Module.Services;

public sealed partial class PostgresKoreIdEntanglementStore : IKoreIdEntanglementStore
{
    private readonly string _connectionString;
    private readonly Guid _tenantId;
    private readonly string _senderKoreId;

    public PostgresKoreIdEntanglementStore(IConfiguration configuration)
    {
        _connectionString = configuration.GetConnectionString("KoreId")
            ?? configuration["KORENET_PG_CONNECTION_STRING"]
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
        await using var connection = new NpgsqlConnection(_connectionString);
        await connection.OpenAsync(ct);
        await using var transaction = await connection.BeginTransactionAsync(ct);
        await using var command = connection.CreateCommand();
        command.Transaction = transaction;
        command.CommandText = """
            INSERT INTO koreid.entanglements (tenant_id, pairing_id, record)
            VALUES (@tenant, @pairing, @record)
            """;
        BindRecord(command, record);
        await command.ExecuteNonQueryAsync(ct);
        await AppendAuditAsync(connection, transaction, record, "KoreIdEntanglement.Created", ct);
        await transaction.CommitAsync(ct);
    }

    public async Task CheckReadyAsync(CancellationToken ct = default)
    {
        await using var connection = new NpgsqlConnection(_connectionString);
        await connection.OpenAsync(ct);
        await using var command = connection.CreateCommand();
        command.CommandText = """
            SELECT EXISTS (
                SELECT 1 FROM pg_trigger WHERE tgrelid = 'koreid.entanglements'::regclass
                AND tgname = 'koreid_entanglement_mutation_guard' AND tgenabled = 'O'
            ) AND EXISTS (
                SELECT 1 FROM pg_trigger WHERE tgrelid = 'koreid.entanglement_audit'::regclass
                AND tgname = 'koreid_entanglement_audit_guard' AND tgenabled = 'O'
            ) AND has_table_privilege(current_user, 'koreid.entanglements', 'SELECT')
              AND has_table_privilege(current_user, 'koreid.entanglements', 'INSERT')
              AND has_table_privilege(current_user, 'koreid.entanglements', 'UPDATE')
              AND has_table_privilege(current_user, 'koreid.entanglement_audit', 'INSERT')
              AND has_table_privilege(current_user, 'koreid.entanglement_audit', 'SELECT')
              AND has_table_privilege(current_user, 'koreid.entanglement_outbox', 'SELECT')
              AND has_table_privilege(current_user, 'koreid.entanglement_outbox', 'INSERT')
              AND has_table_privilege(current_user, 'koreid.entanglement_outbox', 'UPDATE')
            """;
        if (await command.ExecuteScalarAsync(ct) is not true)
            throw new InvalidOperationException("KoreID durable relationship storage is not ready.");
    }

    public async Task<KoreIdEntanglementRecord?> GetAsync(string pairingId, CancellationToken ct = default)
    {
        await using var connection = new NpgsqlConnection(_connectionString);
        await connection.OpenAsync(ct);
        await using var command = connection.CreateCommand();
        command.CommandText = """
            SELECT record::text FROM koreid.entanglements
            WHERE tenant_id = @tenant AND pairing_id = @pairing
            """;
        BindIdentity(command, pairingId);
        var json = await command.ExecuteScalarAsync(ct) as string;
        return json is null ? null : Deserialize(json);
    }

    public async Task<(KoreIdEntanglementRecord? Record, bool Changed)> RevokeAsync(
        string pairingId, string reason, CancellationToken ct = default)
    {
        if (string.IsNullOrWhiteSpace(reason)) throw new ArgumentException("reason is required", nameof(reason));
        await using var connection = new NpgsqlConnection(_connectionString);
        await connection.OpenAsync(ct);
        await using var transaction = await connection.BeginTransactionAsync(ct);
        await using var command = connection.CreateCommand();
        command.Transaction = transaction;
        command.CommandText = """
            SELECT record::text FROM koreid.entanglements
            WHERE tenant_id = @tenant AND pairing_id = @pairing FOR UPDATE
            """;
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
        command.Parameters.AddWithValue("record", NpgsqlDbType.Jsonb, JsonSerializer.Serialize(revoked));
        await command.ExecuteNonQueryAsync(ct);
        await AppendAuditAsync(connection, transaction, revoked, "KoreIdEntanglement.Revoked", ct);
        await transaction.CommitAsync(ct);
        return (revoked, true);
    }

    private void BindIdentity(NpgsqlCommand command, string pairingId)
    {
        command.Parameters.AddWithValue("tenant", _tenantId);
        command.Parameters.AddWithValue("pairing", pairingId);
    }

    private void BindRecord(NpgsqlCommand command, KoreIdEntanglementRecord record)
    {
        BindIdentity(command, record.PairingId);
        command.Parameters.AddWithValue("record", NpgsqlDbType.Jsonb, JsonSerializer.Serialize(record));
    }

    private async Task AppendAuditAsync(NpgsqlConnection connection, NpgsqlTransaction transaction,
        KoreIdEntanglementRecord record, string eventType, CancellationToken ct)
    {
        await using var command = connection.CreateCommand();
        command.Transaction = transaction;
        command.CommandText = """
            INSERT INTO koreid.entanglement_audit
                (tenant_id, pairing_id, event_type, occurred_at_utc, evidence)
            VALUES (@tenant, @pairing, @event, @occurred, @evidence)
            """;
        BindIdentity(command, record.PairingId);
        command.Parameters.AddWithValue("event", eventType);
        command.Parameters.AddWithValue("occurred", record.RevokedAtUtc ?? record.CreatedAtUtc);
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
        command.Parameters.AddWithValue("evidence", NpgsqlDbType.Jsonb, JsonSerializer.Serialize(envelope));
        await command.ExecuteNonQueryAsync(ct);
        command.Parameters.AddWithValue("eventId", envelope.KoreId);
        command.CommandText = """
            INSERT INTO koreid.entanglement_outbox
                (tenant_id, pairing_id, event_type, event_id, created_at_utc)
            VALUES (@tenant, @pairing, @event, @eventId, @occurred)
            """;
        await command.ExecuteNonQueryAsync(ct);
    }

    private static KoreIdEntanglementRecord Deserialize(string json) =>
        JsonSerializer.Deserialize<KoreIdEntanglementRecord>(json)
        ?? throw new InvalidOperationException("KoreID pairing record is invalid.");
}