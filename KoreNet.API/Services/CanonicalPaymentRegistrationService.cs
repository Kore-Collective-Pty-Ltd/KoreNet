using System.Data;
using System.Data.Common;
using System.Text.Json;
using global::Common.Fabric.Audit;
using KoreNet.API.Models;
using KoreNet.Common.Persistence;
using Microsoft.Data.SqlClient;

namespace KoreNet.API.Services;

public interface ICanonicalPaymentRegistrationService
{
    Task<CanonicalPaymentRegistrationResult> RegisterAsync(
        RegisterCanonicalPaymentRequest request,
        string? operatorIdentity,
        CancellationToken cancellationToken = default);
}

/// <summary>
/// Registration-only writer for railsync.canonical_payment. It hard-codes
/// INSTRUCTION_RECORDED and all posting/economic-finality flags to false.
/// It has no bus, posting, settlement, or dispatch dependency.
/// </summary>
public sealed class CanonicalPaymentRegistrationService : ICanonicalPaymentRegistrationService
{
    private readonly IConfiguration _configuration;
    private readonly ILogger<CanonicalPaymentRegistrationService> _logger;
    private readonly IAuditTrail _auditTrail;

    public CanonicalPaymentRegistrationService(
        IConfiguration configuration,
        ILogger<CanonicalPaymentRegistrationService> logger,
        IAuditTrail auditTrail)
    {
        _configuration = configuration;
        _logger = logger;
        _auditTrail = auditTrail;
    }

    public async Task<CanonicalPaymentRegistrationResult> RegisterAsync(
        RegisterCanonicalPaymentRequest request,
        string? operatorIdentity,
        CancellationToken cancellationToken = default)
    {
        var connectionString = PaymentConnectionString();
        if (string.IsNullOrWhiteSpace(connectionString))
        {
            return Failure("DB_NOT_CONFIGURED", "No SQL Server payment connection string is configured.");
        }

        var uetr = TrimToNull(request.Uetr)!.ToLowerInvariant();
        var koreId = TrimToNull(request.KoreId)!;
        var reconciliationSource = TrimToNull(request.ReconciliationSource)!;
        var originService = TrimToNull(request.OriginService);
        var direction = TrimToNull(request.Direction)!.ToLowerInvariant();
        var currency = TrimToNull(request.Currency)!.ToUpperInvariant();
        var expectedNetAmount = request.ExpectedNetAmount
            ?? throw new InvalidOperationException("expectedNetAmount is required; it is never inferred from the gross amount.");
        // Sending/receiving account are operational posting accounts and can differ
        // from the payer/payee account identifiers. They are never inferred.
        var sendingAccount = TrimToNull(request.SendingAccount);
        var receivingAccount = TrimToNull(request.ReceivingAccount);
        var classification = TrimToNull(request.Classification) ?? "EXTERNAL_DISPATCH_REGISTRATION";
        var valueDate = ResolveValueDate(request.ValueDateExpected);
        var riskFlags = FormatRiskFlags(request.RiskFlags);
        var metadataJson = BuildMetadataJson(request, operatorIdentity, reconciliationSource, originService);

        await using var conn = KoreDb.CreateResolved(connectionString, _configuration, "FabricSqlDb");
        await conn.OpenAsync(cancellationToken);
        // Serializable is deliberate: UETR is the business idempotency key even in
        // databases where the unique index has not yet been added. This low-volume
        // reconciliation path must not mint duplicate canonical rows under concurrency.
        await using var tx = await conn.BeginTransactionAsync(IsolationLevel.Serializable, cancellationToken);

        var existing = await FindCanonicalPaymentAsync(conn, tx, uetr, cancellationToken);
        if (existing is not null)
        {
            await tx.CommitAsync(cancellationToken);
            var auditRecorded = await TryAuditAsync(
                "CANONICAL_PAYMENT_REGISTRATION_REPLAYED",
                request,
                operatorIdentity,
                alreadyExisted: true,
                cancellationToken);

            _logger.LogInformation(
                "CANONICAL-PAYMENT-REGISTRATION-REPLAY uetr={Uetr} finality={Finality} reconciliationSource={ReconciliationSource}",
                uetr, existing.GetValueOrDefault("finality_state"), reconciliationSource);

            return Success(uetr, reconciliationSource, originService, existing, alreadyExisted: true, auditRecorded);
        }

        try
        {
            await using var ins = conn.CreateCommand();
            ins.Transaction = tx;
            ins.CommandTimeout = 15;
            ins.CommandText = """
INSERT INTO railsync.canonical_payment
  (id, kore_id, uetr, direction, corridor,
   expected_gross_amount, expected_net_amount, currency,
   payer_identifier, payer_name, payer_account, payer_bic,
   payee_identifier, payee_name, payee_account, payee_bic,
   sending_account, receiving_account,
   created_at, value_date_expected,
   classification, risk_flags,
   finality_state, economic_finality, rail_sync_state,
   source_rail, nostro_account_id,
   nostro_posted, gl_posted, subledger_posted,
   reconciliation_status, updated_at, metadata_json)
VALUES
  (NEWID(), @koreId, @uetr, @direction, @corridor,
   @grossAmount, @netAmount, @currency,
   @payerIdentifier, @payerName, @payerAccount, @payerBic,
   @payeeIdentifier, @payeeName, @payeeAccount, @payeeBic,
   @sendingAccount, @receivingAccount,
   SYSUTCDATETIME(), @valueDate,
   @classification, @riskFlags,
   'INSTRUCTION_RECORDED', 0, 'NOT_SYNCED',
   @sourceRail, @nostroAccountId,
   0, 0, 0,
   'PENDING_EVIDENCE', SYSUTCDATETIME(), @metadataJson)
""";
            ins.AddParam("koreId", koreId);
            ins.AddParam("uetr", uetr);
            ins.AddParam("direction", direction);
            ins.AddParam("corridor", TrimToNull(request.Corridor)!);
            ins.AddParam("grossAmount", request.ExpectedGrossAmount);
            ins.AddParam("netAmount", expectedNetAmount);
            ins.AddParam("currency", currency);
            ins.AddParam("payerIdentifier", (object?)TrimToNull(request.PayerIdentifier) ?? DBNull.Value);
            ins.AddParam("payerName", TrimToNull(request.PayerName)!);
            ins.AddParam("payerAccount", TrimToNull(request.PayerAccount)!);
            ins.AddParam("payerBic", (object?)TrimToNull(request.PayerBic) ?? DBNull.Value);
            ins.AddParam("payeeIdentifier", (object?)TrimToNull(request.PayeeIdentifier) ?? DBNull.Value);
            ins.AddParam("payeeName", TrimToNull(request.PayeeName)!);
            ins.AddParam("payeeAccount", TrimToNull(request.PayeeAccount)!);
            ins.AddParam("payeeBic", (object?)TrimToNull(request.PayeeBic) ?? DBNull.Value);
            ins.AddParam("sendingAccount", (object?)sendingAccount ?? DBNull.Value);
            ins.AddParam("receivingAccount", (object?)receivingAccount ?? DBNull.Value);
            var valueDateParam = ins.AddParam("valueDate", (object?)valueDate?.Date ?? DBNull.Value);
            valueDateParam.DbType = DbType.Date;
            ins.AddParam("classification", classification);
            ins.AddParam("riskFlags", riskFlags);
            ins.AddParam("sourceRail", TrimToNull(request.SourceRail)!);
            ins.AddParam("nostroAccountId", (object?)TrimToNull(request.NostroAccountId) ?? DBNull.Value);
            ins.AddParam("metadataJson", metadataJson);
            await ins.ExecuteNonQueryAsync(cancellationToken);
        }
        catch (SqlException ex) when (ex.Number is 2601 or 2627)
        {
            existing = await FindCanonicalPaymentAsync(conn, tx, uetr, cancellationToken);
            if (existing is null)
            {
                throw;
            }

            await tx.CommitAsync(cancellationToken);
            var raceAuditRecorded = await TryAuditAsync(
                "CANONICAL_PAYMENT_REGISTRATION_REPLAYED",
                request,
                operatorIdentity,
                alreadyExisted: true,
                cancellationToken);
            return Success(uetr, reconciliationSource, originService, existing, alreadyExisted: true, raceAuditRecorded);
        }

        var inserted = await FindCanonicalPaymentAsync(conn, tx, uetr, cancellationToken);
        await tx.CommitAsync(cancellationToken);

        var insertedAuditRecorded = await TryAuditAsync(
            "CANONICAL_PAYMENT_REGISTERED",
            request,
            operatorIdentity,
            alreadyExisted: false,
            cancellationToken);

        _logger.LogInformation(
            "CANONICAL-PAYMENT-REGISTERED uetr={Uetr} koreId={KoreId} rail={Rail} amount={Amount} currency={Currency} finality=INSTRUCTION_RECORDED postings=false reconciliationSource={ReconciliationSource}",
            uetr, koreId, request.SourceRail, request.ExpectedGrossAmount, currency, reconciliationSource);

        return Success(uetr, reconciliationSource, originService, inserted, alreadyExisted: false, insertedAuditRecorded);
    }

    private string? PaymentConnectionString()
        => KoreDb.ResolveConnectionString(_configuration, "FabricSqlDb")
           ?? _configuration.GetConnectionString("DefaultConnection");

    private static async Task<Dictionary<string, object?>?> FindCanonicalPaymentAsync(
        DbConnection conn,
        DbTransaction tx,
        string uetr,
        CancellationToken cancellationToken)
    {
        await using var cmd = conn.CreateCommand();
        cmd.Transaction = tx;
        cmd.CommandTimeout = 15;
        cmd.CommandText = """
SELECT TOP 1 id, kore_id, uetr, direction, corridor,
       expected_gross_amount, expected_net_amount, currency,
       payer_identifier, payer_name, payer_account, payer_bic,
       payee_identifier, payee_name, payee_account, payee_bic,
       sending_account, receiving_account,
       created_at, value_date_expected, classification, risk_flags,
       finality_state, economic_finality, rail_sync_state,
       source_rail, nostro_account_id,
       nostro_posted, gl_posted, subledger_posted,
       reconciliation_status, updated_at, metadata_json
FROM railsync.canonical_payment WITH (UPDLOCK, HOLDLOCK)
WHERE uetr = @uetr
""";
        cmd.AddParam("uetr", uetr);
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

    private static string BuildMetadataJson(
        RegisterCanonicalPaymentRequest request,
        string? operatorIdentity,
        string reconciliationSource,
        string? originService)
    {
        var metadata = new Dictionary<string, object?>(StringComparer.OrdinalIgnoreCase);
        if (request.Metadata is not null)
        {
            foreach (var item in request.Metadata)
            {
                metadata[item.Key] = item.Value;
            }
        }

        // Server-owned provenance wins over any caller-supplied "registration" key.
        metadata["registration"] = new
        {
            registrationKind = "CANONICAL_PAYMENT_INSTRUCTION_REGISTRATION",
            instructionRegistrationClaim = "ALREADY_DISPATCHED",
            reconciliationSource,
            originService,
            dispatchEvidenceRef = TrimToNull(request.DispatchEvidenceRef),
            dispatchedAtUtc = request.DispatchedAtUtc,
            recordedBy = TrimToNull(request.RecordedBy) ?? operatorIdentity ?? "unknown",
            recordedAtUtc = DateTime.UtcNow,
            finalityStateAtRegistration = "INSTRUCTION_RECORDED",
            nostroPosted = false,
            glPosted = false,
            subledgerPosted = false,
            economicFinality = false,
            dispatchTriggeredByRegistration = false,
        };
        return JsonSerializer.Serialize(metadata);
    }

    private static DateTime? ResolveValueDate(string? valueDate)
    {
        if (string.IsNullOrWhiteSpace(valueDate))
        {
            // Unknown remains unknown. Registration is after the fact, so using the
            // registration date would fabricate the original value-date expectation.
            return null;
        }

        return DateOnly.ParseExact(valueDate.Trim(), "yyyy-MM-dd").ToDateTime(TimeOnly.MinValue);
    }

    private static string FormatRiskFlags(List<string>? riskFlags)
    {
        if (riskFlags is null || riskFlags.Count == 0)
        {
            return "{}";
        }

        var normalized = riskFlags
            .Where(flag => !string.IsNullOrWhiteSpace(flag))
            .Select(flag => flag.Trim().ToUpperInvariant())
            .Distinct(StringComparer.OrdinalIgnoreCase)
            .ToArray();
        return normalized.Length == 0 ? "{}" : "{" + string.Join(',', normalized) + "}";
    }

    private async Task<bool> TryAuditAsync(
        string action,
        RegisterCanonicalPaymentRequest request,
        string? operatorIdentity,
        bool alreadyExisted,
        CancellationToken cancellationToken)
    {
        try
        {
            await _auditTrail.LogAsync(action, new
            {
                uetr = TrimToNull(request.Uetr),
                koreId = TrimToNull(request.KoreId),
                alreadyExisted,
                amount = request.ExpectedGrossAmount,
                currency = TrimToNull(request.Currency)?.ToUpperInvariant(),
                sourceRail = TrimToNull(request.SourceRail),
                reconciliationSource = TrimToNull(request.ReconciliationSource),
                originService = TrimToNull(request.OriginService),
                dispatchEvidenceRef = TrimToNull(request.DispatchEvidenceRef),
                dispatchedAtUtc = request.DispatchedAtUtc,
                recordedBy = TrimToNull(request.RecordedBy) ?? operatorIdentity ?? "unknown",
                registrationOnly = true,
                writePolicyFinalityState = "INSTRUCTION_RECORDED",
                writePolicyNostroPosted = false,
                writePolicyGlPosted = false,
                writePolicySubledgerPosted = false,
                writePolicyEconomicFinality = false,
                dispatchTriggered = false,
                timestampUtc = DateTime.UtcNow,
            });
            return true;
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex,
                "Canonical payment registration audit write failed for uetr={Uetr}; database registration state is returned honestly.",
                request.Uetr);
            return false;
        }
    }

    private static CanonicalPaymentRegistrationResult Success(
        string uetr,
        string reconciliationSource,
        string? originService,
        Dictionary<string, object?>? payment,
        bool alreadyExisted,
        bool auditRecorded) => new()
    {
        Succeeded = true,
        AlreadyExisted = alreadyExisted,
        AuditRecorded = auditRecorded,
        Uetr = uetr,
        ReconciliationSource = reconciliationSource,
        OriginService = originService,
        Payment = payment,
        DispatchTriggered = false,
    };

    private static CanonicalPaymentRegistrationResult Failure(string code, string message) => new()
    {
        Succeeded = false,
        ErrorCode = code,
        ErrorMessage = message,
        DispatchTriggered = false,
    };

    private static string? TrimToNull(string? value)
        => string.IsNullOrWhiteSpace(value) ? null : value.Trim();
}
