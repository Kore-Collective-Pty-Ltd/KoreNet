<<<<<<< HEAD
using System.Text.Json;
using KoreIdBankSettlement.Module.Config;
using KoreIdBankSettlement.Module.Models;
using Npgsql;

namespace KoreIdBankSettlement.Module.Services;

public sealed class ForcedSettlementAttemptStore(ModuleConfig config) : IForcedSettlementAttemptStore
{
    public async Task StartAsync(ForceBankSettlementRequest request, CancellationToken ct)
    {
        const string sql = """
            INSERT INTO koreid_control.forced_settlement_attempts
                (correlation_id, idempotency_key, kore_id, requested_by, bank_name,
                 bank_request_reference, settlement_rail, operator_notes, sovereign_override,
                 status, requested_at_utc, created_at_utc)
            VALUES
                (@correlation_id, @idempotency_key, @kore_id, @requested_by, @bank_name,
                 @bank_request_reference, @settlement_rail, @operator_notes, @sovereign_override,
                 'STARTED', @requested_at_utc, NOW() AT TIME ZONE 'utc')
            ON CONFLICT (correlation_id) DO NOTHING;
            """;

        await using var connection = new NpgsqlConnection(config.AttemptLogConnectionString);
        await connection.OpenAsync(ct);
        await using var command = new NpgsqlCommand(sql, connection);
        command.Parameters.AddWithValue("correlation_id", request.CorrelationId);
        command.Parameters.AddWithValue("idempotency_key", request.IdempotencyKey);
        command.Parameters.AddWithValue("kore_id", request.KoreId);
        command.Parameters.AddWithValue("requested_by", request.RequestedBy);
        command.Parameters.AddWithValue("bank_name", request.BankName);
        command.Parameters.AddWithValue("bank_request_reference", request.BankRequestReference);
        command.Parameters.AddWithValue("settlement_rail", request.SettlementRail);
        command.Parameters.AddWithValue("operator_notes", request.OperatorNotes);
        command.Parameters.AddWithValue("sovereign_override", request.SovereignOverride);
        command.Parameters.AddWithValue("requested_at_utc", DateTimeOffset.Parse(request.RequestedAtUtc!));
        await command.ExecuteNonQueryAsync(ct);
    }

    public async Task CompleteAsync(
        ForceBankSettlementRequest request, string status, object result, CancellationToken ct)
    {
        const string sql = """
            UPDATE koreid_control.forced_settlement_attempts
            SET status = @status,
                result_json = CAST(@result_json AS jsonb),
                completed_at_utc = NOW() AT TIME ZONE 'utc'
            WHERE correlation_id = @correlation_id;
            """;

        await using var connection = new NpgsqlConnection(config.AttemptLogConnectionString);
        await connection.OpenAsync(ct);
        await using var command = new NpgsqlCommand(sql, connection);
        command.Parameters.AddWithValue("status", status);
        command.Parameters.AddWithValue("result_json", JsonSerializer.Serialize(result));
        command.Parameters.AddWithValue("correlation_id", request.CorrelationId);
        var affected = await command.ExecuteNonQueryAsync(ct);
        if (affected != 1)
            throw new InvalidOperationException($"Forced settlement attempt {request.CorrelationId} was not found for completion.");
    }
=======
using System.Text.Json;
using KoreIdBankSettlement.Module.Config;
using KoreIdBankSettlement.Module.Models;
using Npgsql;

namespace KoreIdBankSettlement.Module.Services;

public sealed class ForcedSettlementAttemptStore(ModuleConfig config) : IForcedSettlementAttemptStore
{
    public async Task StartAsync(ForceBankSettlementRequest request, CancellationToken ct)
    {
        const string sql = """
            INSERT INTO koreid_control.forced_settlement_attempts
                (correlation_id, idempotency_key, kore_id, requested_by, bank_name,
                 bank_request_reference, settlement_rail, operator_notes, sovereign_override,
                 status, requested_at_utc, created_at_utc)
            VALUES
                (@correlation_id, @idempotency_key, @kore_id, @requested_by, @bank_name,
                 @bank_request_reference, @settlement_rail, @operator_notes, @sovereign_override,
                 'STARTED', @requested_at_utc, NOW() AT TIME ZONE 'utc')
            ON CONFLICT (correlation_id) DO NOTHING;
            """;

        await using var connection = new NpgsqlConnection(config.AttemptLogConnectionString);
        await connection.OpenAsync(ct);
        await using var command = new NpgsqlCommand(sql, connection);
        command.Parameters.AddWithValue("correlation_id", request.CorrelationId);
        command.Parameters.AddWithValue("idempotency_key", request.IdempotencyKey);
        command.Parameters.AddWithValue("kore_id", request.KoreId);
        command.Parameters.AddWithValue("requested_by", request.RequestedBy);
        command.Parameters.AddWithValue("bank_name", request.BankName);
        command.Parameters.AddWithValue("bank_request_reference", request.BankRequestReference);
        command.Parameters.AddWithValue("settlement_rail", request.SettlementRail);
        command.Parameters.AddWithValue("operator_notes", request.OperatorNotes);
        command.Parameters.AddWithValue("sovereign_override", request.SovereignOverride);
        command.Parameters.AddWithValue("requested_at_utc", DateTimeOffset.Parse(request.RequestedAtUtc!));
        await command.ExecuteNonQueryAsync(ct);
    }

    public async Task CompleteAsync(
        ForceBankSettlementRequest request, string status, object result, CancellationToken ct)
    {
        const string sql = """
            UPDATE koreid_control.forced_settlement_attempts
            SET status = @status,
                result_json = CAST(@result_json AS jsonb),
                completed_at_utc = NOW() AT TIME ZONE 'utc'
            WHERE correlation_id = @correlation_id;
            """;

        await using var connection = new NpgsqlConnection(config.AttemptLogConnectionString);
        await connection.OpenAsync(ct);
        await using var command = new NpgsqlCommand(sql, connection);
        command.Parameters.AddWithValue("status", status);
        command.Parameters.AddWithValue("result_json", JsonSerializer.Serialize(result));
        command.Parameters.AddWithValue("correlation_id", request.CorrelationId);
        var affected = await command.ExecuteNonQueryAsync(ct);
        if (affected != 1)
            throw new InvalidOperationException($"Forced settlement attempt {request.CorrelationId} was not found for completion.");
    }
>>>>>>> origin/main
}