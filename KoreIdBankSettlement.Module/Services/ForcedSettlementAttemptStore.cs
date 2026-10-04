using System.Text.Json;
using KoreIdBankSettlement.Module.Config;
using KoreIdBankSettlement.Module.Models;
using Npgsql;
using System.Data.Common;
using KoreNet.Common.Persistence;

namespace KoreIdBankSettlement.Module.Services;

public sealed class ForcedSettlementAttemptStore(ModuleConfig config) : IForcedSettlementAttemptStore
{
    public async Task StartAsync(ForceBankSettlementRequest request, CancellationToken ct)
    {
        var sql = KoreDb.IsSqlServer(KoreDb.Provider())
            ? """
            INSERT INTO koreid_control.forced_settlement_attempts
                (correlation_id, idempotency_key, kore_id, requested_by, bank_name,
                 bank_request_reference, settlement_rail, operator_notes, sovereign_override,
                 status, requested_at_utc, created_at_utc)
            SELECT @correlation_id, @idempotency_key, @kore_id, @requested_by, @bank_name,
                 @bank_request_reference, @settlement_rail, @operator_notes, @sovereign_override,
                 'STARTED', @requested_at_utc, SYSUTCDATETIME()
            WHERE NOT EXISTS (SELECT 1 FROM koreid_control.forced_settlement_attempts
                              WHERE correlation_id = @correlation_id);
            """
            : """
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

        await using var connection = KoreDb.CreateResolved(config.AttemptLogConnectionString);
        await connection.OpenAsync(ct);
        await using var command = connection.Command(sql);
        command.AddParam("correlation_id", request.CorrelationId);
        command.AddParam("idempotency_key", request.IdempotencyKey);
        command.AddParam("kore_id", request.KoreId);
        command.AddParam("requested_by", request.RequestedBy);
        command.AddParam("bank_name", request.BankName);
        command.AddParam("bank_request_reference", request.BankRequestReference);
        command.AddParam("settlement_rail", request.SettlementRail);
        command.AddParam("operator_notes", request.OperatorNotes);
        command.AddParam("sovereign_override", request.SovereignOverride);
        command.AddParam("requested_at_utc", DateTimeOffset.Parse(request.RequestedAtUtc!));
        await command.ExecuteNonQueryAsync(ct);
    }

    public async Task CompleteAsync(
        ForceBankSettlementRequest request, string status, object result, CancellationToken ct)
    {
        var sql = KoreDb.IsSqlServer(KoreDb.Provider())
            ? """
            UPDATE koreid_control.forced_settlement_attempts
            SET status = @status,
                result_json = @result_json,
                completed_at_utc = SYSUTCDATETIME()
            WHERE correlation_id = @correlation_id;
            """
            : """
            UPDATE koreid_control.forced_settlement_attempts
            SET status = @status,
                result_json = CAST(@result_json AS jsonb),
                completed_at_utc = NOW() AT TIME ZONE 'utc'
            WHERE correlation_id = @correlation_id;
            """;

        await using var connection = KoreDb.CreateResolved(config.AttemptLogConnectionString);
        await connection.OpenAsync(ct);
        await using var command = connection.Command(sql);
        command.AddParam("status", status);
        command.AddParam("result_json", JsonSerializer.Serialize(result));
        command.AddParam("correlation_id", request.CorrelationId);
        var affected = await command.ExecuteNonQueryAsync(ct);
        if (affected != 1)
            throw new InvalidOperationException($"Forced settlement attempt {request.CorrelationId} was not found for completion.");
    }
}