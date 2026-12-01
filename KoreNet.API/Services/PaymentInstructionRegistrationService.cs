using System.Data;
using System.Data.Common;
using global::Common.Fabric.Audit;
using KoreNet.API.Models;
using KoreNet.Common.Persistence;
using Microsoft.Data.SqlClient;

namespace KoreNet.API.Services;

public interface IPaymentInstructionRegistrationService
{
    Task<PaymentInstructionRegistrationResult> RegisterAsync(
        RegisterPaymentInstructionRequest request,
        string? operatorIdentity,
        CancellationToken cancellationToken = default);
}

/// <summary>
/// Registration-only writer for payments.payment_instructions. It mirrors the
/// UniversalSettlementRailProvider row shape but intentionally has no bus,
/// rail-provider, or dispatch dependency.
/// </summary>
public sealed class PaymentInstructionRegistrationService : IPaymentInstructionRegistrationService
{
    private const string CreatedBy = "PaymentInstructionRegistrationAPI";
    private const string RegistrationSourceSystem = "PAYMENT_INSTRUCTION_REGISTRATION";

    private readonly IConfiguration _configuration;
    private readonly ILogger<PaymentInstructionRegistrationService> _logger;
    private readonly IAuditTrail _auditTrail;

    public PaymentInstructionRegistrationService(
        IConfiguration configuration,
        ILogger<PaymentInstructionRegistrationService> logger,
        IAuditTrail auditTrail)
    {
        _configuration = configuration;
        _logger = logger;
        _auditTrail = auditTrail;
    }

    public async Task<PaymentInstructionRegistrationResult> RegisterAsync(
        RegisterPaymentInstructionRequest request,
        string? operatorIdentity,
        CancellationToken cancellationToken = default)
    {
        var connectionString = PaymentConnectionString();
        if (string.IsNullOrWhiteSpace(connectionString))
        {
            return Failure("DB_NOT_CONFIGURED", "No SQL Server payment connection string is configured.");
        }

        var uetr = TrimToNull(request.Uetr)?.ToLowerInvariant();
        var koreId = TrimToNull(request.KoreId);
        var registrationKey = uetr ?? koreId!;
        var keyedBy = uetr is not null ? "uetr" : "koreId";
        var idempotencyKey = TrimToNull(request.IdempotencyKey) ?? registrationKey;
        var reconciliationSource = TrimToNull(request.ReconciliationSource)!;
        var originService = TrimToNull(request.OriginService);
        var instructionId = TrimToNull(request.InstructionId)!;
        var correlationId = TrimToNull(request.CorrelationId) ?? registrationKey;
        var endToEndId = TrimToNull(request.EndToEndId) ?? instructionId;
        var status = TrimToNull(request.Status)?.ToUpperInvariant() ?? "DISPATCHED";
        var instructionType = TrimToNull(request.InstructionType)?.ToUpperInvariant() ?? "CREDIT_TRANSFER";
        var tier = TrimToNull(request.Tier)?.ToUpperInvariant() ?? "UNCLASSIFIED";
        var chargeBearer = TrimToNull(request.ChargeBearer)?.ToUpperInvariant() ?? "SHA";
        var currency = TrimToNull(request.Currency)?.ToUpperInvariant()!;
        var externalReference = $"reconciliation-source:{reconciliationSource}";
        // Provider references and dispatch evidence are distinct facts: never promote
        // an evidence URI/hash into provider_reference when the rail did not supply one.
        var providerReference = TrimToNull(request.ProviderReference);

        await using var conn = KoreDb.CreateResolved(connectionString, _configuration, "FabricSqlDb");
        await conn.OpenAsync(cancellationToken);
        // Serializable is deliberate: UETR is the business idempotency key even in
        // databases where the unique index has not yet been added. This is a
        // low-volume reconciliation path, so the stronger phantom protection is
        // preferable to a duplicate instruction row.
        await using var tx = await conn.BeginTransactionAsync(IsolationLevel.Serializable, cancellationToken);

        var existing = await FindInstructionAsync(conn, tx, uetr, koreId, cancellationToken);
        if (existing is not null)
        {
            await tx.CommitAsync(cancellationToken);
            var auditRecorded = await TryAuditAsync(
                "PAYMENT_INSTRUCTION_REGISTRATION_REPLAYED",
                request,
                operatorIdentity,
                registrationKey,
                keyedBy,
                alreadyExisted: true,
                cancellationToken);

            _logger.LogInformation(
                "PAYMENT-INSTRUCTION-REGISTRATION-REPLAY key={RegistrationKey} keyedBy={KeyedBy} status={Status} reconciliationSource={ReconciliationSource}",
                registrationKey, keyedBy, existing.GetValueOrDefault("status"), reconciliationSource);

            return new PaymentInstructionRegistrationResult
            {
                Succeeded = true,
                AlreadyExisted = true,
                AuditRecorded = auditRecorded,
                RegistrationKey = registrationKey,
                KeyedBy = keyedBy,
                ReconciliationSource = reconciliationSource,
                OriginService = originService,
                Instruction = existing,
                BusPublishTriggered = false,
                DispatchTriggered = false,
            };
        }

        // A custom idempotency key is useful provenance, but it must never cause an
        // unrelated instruction to be returned as though it were this UETR/KoreID.
        // Under the serializable transaction this precheck is stable; the unique-
        // constraint catch below is the race backstop.
        var conflictingKeyRow = await FindInstructionByIdempotencyKeyAsync(conn, tx, idempotencyKey, cancellationToken);
        if (conflictingKeyRow is not null)
        {
            throw new PaymentInstructionIdempotencyConflictException(idempotencyKey);
        }

        try
        {
            await using var ins = conn.CreateCommand();
            ins.Transaction = tx;
            ins.CommandTimeout = 15;
            ins.CommandText = """
INSERT INTO payments.payment_instructions
    (idempotency_key, instruction_type, status, tier, amount, currency,
     charge_bearer, debtor_account, creditor_account, creditor_name, creditor_bic,
     clearing_rail, kore_id, uetr, correlation_id, end_to_end_id, instruction_id,
     created_by, source_system, external_reference, bank_reference, provider_reference, remittance_information)
VALUES
    (@key, @instructionType, @status, @tier, @amount, @currency,
     @chargeBearer, @debtor, @creditorAcct, @creditorName, @creditorBic,
     @clearingRail, @koreId, @uetr, @correlationId, @e2e, @instructionId,
     @createdBy, @sourceSystem, @externalReference, @bankReference, @providerReference, @remittanceInformation)
""";
            ins.AddParam("key", idempotencyKey);
            ins.AddParam("instructionType", instructionType);
            ins.AddParam("status", status);
            ins.AddParam("tier", tier);
            ins.AddParam("amount", request.Amount);
            ins.AddParam("currency", currency);
            ins.AddParam("chargeBearer", chargeBearer);
            ins.AddParam("debtor", TrimToNull(request.DebtorAccount)!);
            ins.AddParam("creditorAcct", TrimToNull(request.CreditorAccount)!);
            ins.AddParam("creditorName", TrimToNull(request.CreditorName)!);
            ins.AddParam("creditorBic", TrimToNull(request.CreditorBic)!);
            ins.AddParam("clearingRail", TrimToNull(request.ClearingRail)!);
            ins.AddParam("koreId", (object?)koreId ?? DBNull.Value);
            ins.AddParam("uetr", (object?)uetr ?? DBNull.Value);
            ins.AddParam("correlationId", correlationId);
            ins.AddParam("e2e", endToEndId);
            ins.AddParam("instructionId", instructionId);
            ins.AddParam("createdBy", CreatedBy);
            ins.AddParam("sourceSystem", RegistrationSourceSystem);
            ins.AddParam("externalReference", externalReference);
            ins.AddParam("bankReference", (object?)TrimToNull(request.DispatchEvidenceRef) ?? DBNull.Value);
            ins.AddParam("providerReference", (object?)providerReference ?? DBNull.Value);
            ins.AddParam("remittanceInformation", (object?)TrimToNull(request.RemittanceInformation) ?? DBNull.Value);
            await ins.ExecuteNonQueryAsync(cancellationToken);
        }
        catch (SqlException ex) when (ex.Number is 2601 or 2627)
        {
            // Idempotency race: another registration or the original mint won.
            // Re-read the durable row rather than inserting a second instruction.
            existing = await FindInstructionAsync(conn, tx, uetr, koreId, cancellationToken);
            if (existing is null)
            {
                throw new PaymentInstructionIdempotencyConflictException(idempotencyKey);
            }

            await tx.CommitAsync(cancellationToken);
            var raceAuditRecorded = await TryAuditAsync(
                "PAYMENT_INSTRUCTION_REGISTRATION_REPLAYED",
                request,
                operatorIdentity,
                registrationKey,
                keyedBy,
                alreadyExisted: true,
                cancellationToken);

            return new PaymentInstructionRegistrationResult
            {
                Succeeded = true,
                AlreadyExisted = true,
                AuditRecorded = raceAuditRecorded,
                RegistrationKey = registrationKey,
                KeyedBy = keyedBy,
                ReconciliationSource = reconciliationSource,
                OriginService = originService,
                Instruction = existing,
                BusPublishTriggered = false,
                DispatchTriggered = false,
            };
        }

        var inserted = await FindInstructionAsync(conn, tx, uetr, koreId, cancellationToken)
            ?? await FindInstructionByIdempotencyKeyAsync(conn, tx, idempotencyKey, cancellationToken);
        await tx.CommitAsync(cancellationToken);

        var insertedAuditRecorded = await TryAuditAsync(
            "PAYMENT_INSTRUCTION_REGISTERED",
            request,
            operatorIdentity,
            registrationKey,
            keyedBy,
            alreadyExisted: false,
            cancellationToken);

        _logger.LogInformation(
            "PAYMENT-INSTRUCTION-REGISTERED key={RegistrationKey} keyedBy={KeyedBy} instructionId={InstructionId} status={Status} rail={Rail} reconciliationSource={ReconciliationSource}",
            registrationKey, keyedBy, instructionId, status, request.ClearingRail, reconciliationSource);

        return new PaymentInstructionRegistrationResult
        {
            Succeeded = true,
            AlreadyExisted = false,
            AuditRecorded = insertedAuditRecorded,
            RegistrationKey = registrationKey,
            KeyedBy = keyedBy,
            ReconciliationSource = reconciliationSource,
            OriginService = originService,
            Instruction = inserted,
            BusPublishTriggered = false,
            DispatchTriggered = false,
        };
    }

    private string? PaymentConnectionString()
        => KoreDb.ResolveConnectionString(_configuration, "FabricSqlDb")
           ?? _configuration.GetConnectionString("DefaultConnection");

    private static async Task<Dictionary<string, object?>?> FindInstructionAsync(
        DbConnection conn,
        DbTransaction tx,
        string? uetr,
        string? koreId,
        CancellationToken cancellationToken)
    {
        await using var cmd = conn.CreateCommand();
        cmd.Transaction = tx;
        cmd.CommandTimeout = 15;
        cmd.CommandText = """
SELECT TOP 1 instruction_pk, instruction_id, idempotency_key, instruction_type, status, tier, amount, currency,
       settlement_amount, settlement_currency, charge_bearer, debtor_account, debtor_name, debtor_bic,
       creditor_account, creditor_name, creditor_bic,
       clearing_rail, kore_id, uetr, correlation_id, end_to_end_id,
       created_by, source_system, external_reference, bank_reference, provider_reference,
       remittance_information, value_date, created_at
FROM payments.payment_instructions WITH (UPDLOCK, HOLDLOCK)
WHERE (@uetr IS NOT NULL AND uetr = @uetr)
   OR (@koreId IS NOT NULL AND kore_id = @koreId)
ORDER BY CASE WHEN @uetr IS NOT NULL AND uetr = @uetr THEN 0 ELSE 1 END, created_at
""";
        cmd.AddParam("uetr", (object?)uetr ?? DBNull.Value);
        cmd.AddParam("koreId", (object?)koreId ?? DBNull.Value);
        return await ReadSingleRowAsync(cmd, cancellationToken);
    }

    private static async Task<Dictionary<string, object?>?> FindInstructionByIdempotencyKeyAsync(
        DbConnection conn,
        DbTransaction tx,
        string idempotencyKey,
        CancellationToken cancellationToken)
    {
        await using var cmd = conn.CreateCommand();
        cmd.Transaction = tx;
        cmd.CommandTimeout = 15;
        cmd.CommandText = """
SELECT TOP 1 instruction_pk, instruction_id, idempotency_key, instruction_type, status, tier, amount, currency,
       settlement_amount, settlement_currency, charge_bearer, debtor_account, debtor_name, debtor_bic,
       creditor_account, creditor_name, creditor_bic,
       clearing_rail, kore_id, uetr, correlation_id, end_to_end_id,
       created_by, source_system, external_reference, bank_reference, provider_reference,
       remittance_information, value_date, created_at
FROM payments.payment_instructions WITH (UPDLOCK, HOLDLOCK)
WHERE idempotency_key = @key
ORDER BY created_at
""";
        cmd.AddParam("key", idempotencyKey);
        return await ReadSingleRowAsync(cmd, cancellationToken);
    }

    private static async Task<Dictionary<string, object?>?> ReadSingleRowAsync(
        DbCommand cmd,
        CancellationToken cancellationToken)
    {
        await using var reader = await cmd.ExecuteReaderAsync(cancellationToken);
        if (!await reader.ReadAsync(cancellationToken))
        {
            return null;
        }

        var row = new Dictionary<string, object?>(StringComparer.OrdinalIgnoreCase);
        for (var i = 0; i < reader.FieldCount; i++)
        {
            row[reader.GetName(i)] = await reader.IsDBNullAsync(i, cancellationToken)
                ? null
                : reader.GetValue(i);
        }
        return row;
    }

    private async Task<bool> TryAuditAsync(
        string action,
        RegisterPaymentInstructionRequest request,
        string? operatorIdentity,
        string registrationKey,
        string keyedBy,
        bool alreadyExisted,
        CancellationToken cancellationToken)
    {
        try
        {
            await _auditTrail.LogAsync(action, new
            {
                registrationKey,
                keyedBy,
                alreadyExisted,
                uetr = TrimToNull(request.Uetr),
                koreId = TrimToNull(request.KoreId),
                instructionId = TrimToNull(request.InstructionId),
                requestedStatus = TrimToNull(request.Status)?.ToUpperInvariant(),
                amount = request.Amount,
                currency = TrimToNull(request.Currency)?.ToUpperInvariant(),
                clearingRail = TrimToNull(request.ClearingRail),
                reconciliationSource = TrimToNull(request.ReconciliationSource),
                originService = TrimToNull(request.OriginService),
                dispatchEvidenceRef = TrimToNull(request.DispatchEvidenceRef),
                recordedBy = TrimToNull(request.RecordedBy) ?? operatorIdentity ?? "unknown",
                registrationOnly = true,
                busPublishTriggered = false,
                dispatchTriggered = false,
                timestampUtc = DateTime.UtcNow,
            });
            return true;
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex,
                "Payment instruction registration audit write failed for key={RegistrationKey}; database registration state is returned honestly.",
                registrationKey);
            return false;
        }
    }

    private static PaymentInstructionRegistrationResult Failure(string code, string message) => new()
    {
        Succeeded = false,
        ErrorCode = code,
        ErrorMessage = message,
        BusPublishTriggered = false,
        DispatchTriggered = false,
    };

    private static string? TrimToNull(string? value)
        => string.IsNullOrWhiteSpace(value) ? null : value.Trim();
}
