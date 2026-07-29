<<<<<<< HEAD
using System.Text.Json;
using KoreIdBankSettlement.Module.Config;
using KoreIdBankSettlement.Module.Models;
using Npgsql;

namespace KoreIdBankSettlement.Module.Services;

/// <summary>
/// Populates the deployed Payment Confirmation Reconciler (PCR) for a dispatched
/// settlement and returns the reconciler's ACTUAL result.
///
/// <para>Two real steps, both fail-closed and non-fabricating:</para>
/// <list type="number">
///   <item>
///     (Gated, default OFF) Insert the dispatched-but-unconfirmed pending row into the PCR
///     pending source using an OPERATOR-SUPPLIED parameterized INSERT — we never guess the
///     settlement_transactions schema. Only runs when AllowPendingRowInsert is configured.
///   </item>
///   <item>
///     POST the UETR to the real PCR <c>/reconcile/historical</c> and surface its honest
///     CONFIRMED / PENDING / NOT_FOUND / UNCONFIRMED status. No result is invented.
///   </item>
/// </list>
/// </summary>
public sealed class PaymentConfirmationReconciler(DownstreamHttpClient http, ModuleConfig config, ILogger<PaymentConfirmationReconciler> logger)
    : IPaymentConfirmationReconciler
{
    public async Task<ReconciliationResult> ReconcileAsync(
        ForceBankSettlementRequest request, AccountResult account, SettlementResult settlement, CancellationToken ct)
    {
        var uetr = account.Uetr ?? settlement.SettlementReference;
        if (string.IsNullOrWhiteSpace(uetr))
        {
            return new ReconciliationResult
            {
                Status = "NO_UETR",
                ExceptionReason = "No UETR or settlement reference available from the settlement system to reconcile.",
            };
        }

        var result = new ReconciliationResult();

        // Step 1 (gated): insert the pending row so PCR's continuous loop also sees it.
        if (config.AllowPendingRowInsert)
        {
            result.PendingRowInserted = await InsertPendingRowAsync(request, account, settlement, uetr, ct);
        }

        // Step 2: request a real historical reconcile for this UETR.
        var res = await http.PostAsync(
            config.PaymentReconcilerBaseUrl,
            "/api/v1/confirmations/reconcile/historical",
            new { uetrs = new[] { uetr }, correlationId = request.CorrelationId },
            request.CorrelationId, ct);

        // The PCR returns per-UETR results; extract this UETR's real status. Never assume CONFIRMED.
        var (status, confirmationRef, matchResult, matchedAmount, matchedCurrency, exception) = ExtractUetrOutcome(res.Body, uetr);

        result.Status = status ?? (res.IsSuccess ? "UNKNOWN" : "FAILED");
        result.PaymentConfirmationStatus = status;
        result.ConfirmationReference = confirmationRef;
        result.ConfirmationTimestampUtc = res.GetString("timestampUtc", "reconciledAtUtc");
        result.MatchResult = matchResult;
        result.MatchedAmount = matchedAmount;
        result.MatchedCurrency = matchedCurrency;
        result.ExceptionReason = exception;
        result.RawResponse = res.RawObject();
        return result;
    }

    private async Task<bool> InsertPendingRowAsync(
        ForceBankSettlementRequest request, AccountResult account, SettlementResult settlement, string uetr, CancellationToken ct)
    {
        // Config.Load guarantees both are non-null when AllowPendingRowInsert is true.
        var connString = config.PcrPendingSourceConnectionString!;
        var sql = config.PcrPendingInsertSql!;
        try
        {
            await using var conn = new NpgsqlConnection(connString);
            await conn.OpenAsync(ct);
            await using var cmd = new NpgsqlCommand(sql, conn);
            cmd.Parameters.AddWithValue("uetr", uetr);
            cmd.Parameters.AddWithValue("settlement_reference", (object?)settlement.SettlementReference ?? DBNull.Value);
            cmd.Parameters.AddWithValue("bank_swift", (object?)request.BankName ?? DBNull.Value);
            cmd.Parameters.AddWithValue("kore_id", request.KoreId);
            cmd.Parameters.AddWithValue("amount", (object?)settlement.Amount ?? DBNull.Value);
            cmd.Parameters.AddWithValue("currency", (object?)settlement.Currency ?? DBNull.Value);
            cmd.Parameters.AddWithValue("correlation_id", request.CorrelationId);
            var affected = await cmd.ExecuteNonQueryAsync(ct);
            logger.LogInformation("{CorrelationId} PCR pending row insert affected={Affected} uetr={Uetr}",
                request.CorrelationId, affected, uetr);
            return affected > 0;
        }
        catch (Exception ex)
        {
            // Fail-closed on the insert: do NOT abort the reconcile call, but never pretend it succeeded.
            logger.LogError(ex, "{CorrelationId} PCR pending row insert failed for uetr={Uetr}", request.CorrelationId, uetr);
            return false;
        }
    }

    /// <summary>
    /// Pulls this UETR's real outcome from the PCR response. Supports both a results[] array
    /// and a map keyed by UETR. Returns nulls when the reconciler did not report this UETR —
    /// callers must not treat that as CONFIRMED.
    /// </summary>
    private static (string? status, string? confirmationRef, string? matchResult, string? matchedAmount, string? matchedCurrency, string? exception)
        ExtractUetrOutcome(JsonElement body, string uetr)
    {
        if (body.ValueKind != JsonValueKind.Object)
            return (null, null, null, null, null, null);

        JsonElement entry = default;
        var found = false;

        if (body.TryGetProperty("outcomes", out var results) && results.ValueKind == JsonValueKind.Array)
        {
            foreach (var item in results.EnumerateArray())
            {
                if (item.ValueKind != JsonValueKind.Object) continue;
                var itemUetr = item.TryGetProperty("uetr", out var u) && u.ValueKind == JsonValueKind.String ? u.GetString() : null;
                if (string.Equals(itemUetr, uetr, StringComparison.OrdinalIgnoreCase))
                {
                    entry = item;
                    found = true;
                    break;
                }
            }
        }

        if (!found && body.TryGetProperty(uetr, out var keyed) && keyed.ValueKind == JsonValueKind.Object)
        {
            entry = keyed;
            found = true;
        }

        if (!found)
            return (null, null, null, null, null, null);

        string? S(params string[] names)
        {
            foreach (var n in names)
                if (entry.TryGetProperty(n, out var el) && el.ValueKind == JsonValueKind.String)
                    return el.GetString();
            return null;
        }

        return (
            S("status", "confirmationStatus", "reconciliationStatus"),
            S("bankReference", "reference", "confirmationReference", "settlementReference"),
            S("matchResult", "match"),
            S("matchedAmount", "amount"),
            S("matchedCurrency", "currency"),
            S("exceptionReason", "reason", "error"));
    }
}
=======
using System.Text.Json;
using KoreIdBankSettlement.Module.Config;
using KoreIdBankSettlement.Module.Models;
using Npgsql;

namespace KoreIdBankSettlement.Module.Services;

/// <summary>
/// Populates the deployed Payment Confirmation Reconciler (PCR) for a dispatched
/// settlement and returns the reconciler's ACTUAL result.
///
/// <para>Two real steps, both fail-closed and non-fabricating:</para>
/// <list type="number">
///   <item>
///     (Gated, default OFF) Insert the dispatched-but-unconfirmed pending row into the PCR
///     pending source using an OPERATOR-SUPPLIED parameterized INSERT — we never guess the
///     settlement_transactions schema. Only runs when AllowPendingRowInsert is configured.
///   </item>
///   <item>
///     POST the UETR to the real PCR <c>/reconcile/historical</c> and surface its honest
///     CONFIRMED / PENDING / NOT_FOUND / UNCONFIRMED status. No result is invented.
///   </item>
/// </list>
/// </summary>
public sealed class PaymentConfirmationReconciler(DownstreamHttpClient http, ModuleConfig config, ILogger<PaymentConfirmationReconciler> logger)
    : IPaymentConfirmationReconciler
{
    public async Task<ReconciliationResult> ReconcileAsync(
        ForceBankSettlementRequest request, AccountResult account, SettlementResult settlement, CancellationToken ct)
    {
        var uetr = account.Uetr ?? settlement.SettlementReference;
        if (string.IsNullOrWhiteSpace(uetr))
        {
            return new ReconciliationResult
            {
                Status = "NO_UETR",
                ExceptionReason = "No UETR or settlement reference available from the settlement system to reconcile.",
            };
        }

        var result = new ReconciliationResult();

        // Step 1 (gated): insert the pending row so PCR's continuous loop also sees it.
        if (config.AllowPendingRowInsert)
        {
            result.PendingRowInserted = await InsertPendingRowAsync(request, account, settlement, uetr, ct);
        }

        // Step 2: request a real historical reconcile for this UETR.
        var res = await http.PostAsync(
            config.PaymentReconcilerBaseUrl,
            "/api/v1/confirmations/reconcile/historical",
            new { uetrs = new[] { uetr }, correlationId = request.CorrelationId },
            request.CorrelationId, ct);

        // The PCR returns per-UETR results; extract this UETR's real status. Never assume CONFIRMED.
        var (status, confirmationRef, matchResult, matchedAmount, matchedCurrency, exception) = ExtractUetrOutcome(res.Body, uetr);

        result.Status = status ?? (res.IsSuccess ? "UNKNOWN" : "FAILED");
        result.PaymentConfirmationStatus = status;
        result.ConfirmationReference = confirmationRef;
        result.ConfirmationTimestampUtc = res.GetString("timestampUtc", "reconciledAtUtc");
        result.MatchResult = matchResult;
        result.MatchedAmount = matchedAmount;
        result.MatchedCurrency = matchedCurrency;
        result.ExceptionReason = exception;
        result.RawResponse = res.RawObject();
        return result;
    }

    private async Task<bool> InsertPendingRowAsync(
        ForceBankSettlementRequest request, AccountResult account, SettlementResult settlement, string uetr, CancellationToken ct)
    {
        // Config.Load guarantees both are non-null when AllowPendingRowInsert is true.
        var connString = config.PcrPendingSourceConnectionString!;
        var sql = config.PcrPendingInsertSql!;
        try
        {
            await using var conn = new NpgsqlConnection(connString);
            await conn.OpenAsync(ct);
            await using var cmd = new NpgsqlCommand(sql, conn);
            cmd.Parameters.AddWithValue("uetr", uetr);
            cmd.Parameters.AddWithValue("settlement_reference", (object?)settlement.SettlementReference ?? DBNull.Value);
            cmd.Parameters.AddWithValue("bank_swift", (object?)request.BankName ?? DBNull.Value);
            cmd.Parameters.AddWithValue("kore_id", request.KoreId);
            cmd.Parameters.AddWithValue("amount", (object?)settlement.Amount ?? DBNull.Value);
            cmd.Parameters.AddWithValue("currency", (object?)settlement.Currency ?? DBNull.Value);
            cmd.Parameters.AddWithValue("correlation_id", request.CorrelationId);
            var affected = await cmd.ExecuteNonQueryAsync(ct);
            logger.LogInformation("{CorrelationId} PCR pending row insert affected={Affected} uetr={Uetr}",
                request.CorrelationId, affected, uetr);
            return affected > 0;
        }
        catch (Exception ex)
        {
            // Fail-closed on the insert: do NOT abort the reconcile call, but never pretend it succeeded.
            logger.LogError(ex, "{CorrelationId} PCR pending row insert failed for uetr={Uetr}", request.CorrelationId, uetr);
            return false;
        }
    }

    /// <summary>
    /// Pulls this UETR's real outcome from the PCR response. Supports both a results[] array
    /// and a map keyed by UETR. Returns nulls when the reconciler did not report this UETR —
    /// callers must not treat that as CONFIRMED.
    /// </summary>
    private static (string? status, string? confirmationRef, string? matchResult, string? matchedAmount, string? matchedCurrency, string? exception)
        ExtractUetrOutcome(JsonElement body, string uetr)
    {
        if (body.ValueKind != JsonValueKind.Object)
            return (null, null, null, null, null, null);

        JsonElement entry = default;
        var found = false;

        if (body.TryGetProperty("outcomes", out var results) && results.ValueKind == JsonValueKind.Array)
        {
            foreach (var item in results.EnumerateArray())
            {
                if (item.ValueKind != JsonValueKind.Object) continue;
                var itemUetr = item.TryGetProperty("uetr", out var u) && u.ValueKind == JsonValueKind.String ? u.GetString() : null;
                if (string.Equals(itemUetr, uetr, StringComparison.OrdinalIgnoreCase))
                {
                    entry = item;
                    found = true;
                    break;
                }
            }
        }

        if (!found && body.TryGetProperty(uetr, out var keyed) && keyed.ValueKind == JsonValueKind.Object)
        {
            entry = keyed;
            found = true;
        }

        if (!found)
            return (null, null, null, null, null, null);

        string? S(params string[] names)
        {
            foreach (var n in names)
                if (entry.TryGetProperty(n, out var el) && el.ValueKind == JsonValueKind.String)
                    return el.GetString();
            return null;
        }

        return (
            S("status", "confirmationStatus", "reconciliationStatus"),
            S("bankReference", "reference", "confirmationReference", "settlementReference"),
            S("matchResult", "match"),
            S("matchedAmount", "amount"),
            S("matchedCurrency", "currency"),
            S("exceptionReason", "reason", "error"));
    }
}
>>>>>>> origin/main
