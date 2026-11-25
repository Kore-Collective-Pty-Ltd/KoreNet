using System.Text.Json;
using KoreIdBankSettlement.Module.Config;
using KoreIdBankSettlement.Module.Models;
using Microsoft.Data.SqlClient;

namespace KoreIdBankSettlement.Module.Services;

/// <summary>
/// Azure SQL Server implementation of <see cref="IForcedSettlementAttemptStore"/>.
/// Persists forced settlement attempts to koreid_control.forced_settlement_attempts
/// on the managed Azure SQL estate (was PostgreSQL/koreid_control on korenetprog).
/// Idempotent insert preserves the former ON CONFLICT (correlation_id) DO NOTHING
/// semantics via a unique-violation swallow.
/// </summary>
public sealed class ForcedSettlementAttemptStore(ModuleConfig config) : IForcedSettlementAttemptStore
{
    public async Task StartAsync(ForceBankSettlementRequest request, CancellationToken ct)
    {
        const string sql = """
            BEGIN TRY
                INSERT INTO koreid_control.forced_settlement_attempts
                    (correlation_id, idempotency_key, kore_id, requested_by, bank_name,
                     bank_request_reference, settlement_rail, operator_notes, sovereign_override,
                     status, requested_at_utc, created_at_utc)
                VALUES
                    (@correlation_id, @idempotency_key, @kore_id, @requested_by, @bank_name,
                     @bank_request_reference, @settlement_rail, @operator_notes, @sovereign_override,
                     'STARTED', @requested_at_utc, SYSUTCDATETIME());
            END TRY
            BEGIN CATCH
                IF ERROR_NUMBER() NOT IN (2601, 2627) THROW;
            END CATCH;
            """;

        await using var connection = new SqlConnection(config.AttemptLogConnectionString);
        await connection.OpenAsync(ct);
        await using var command = new SqlCommand(sql, connection);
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
                result_json = @result_json,
                completed_at_utc = SYSUTCDATETIME()
            WHERE correlation_id = @correlation_id;
            """;

        await using var connection = new SqlConnection(config.AttemptLogConnectionString);
        await connection.OpenAsync(ct);
        await using var command = new SqlCommand(sql, connection);
        command.Parameters.AddWithValue("status", status);
        command.Parameters.AddWithValue("result_json", JsonSerializer.Serialize(result));
        command.Parameters.AddWithValue("correlation_id", request.CorrelationId);
        var affected = await command.ExecuteNonQueryAsync(ct);
        if (affected != 1)
            throw new InvalidOperationException($"Forced settlement attempt {request.CorrelationId} was not found for completion.");
    }
}
