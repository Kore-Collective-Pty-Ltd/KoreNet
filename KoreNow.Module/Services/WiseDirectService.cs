using System;
using System.Linq;
using System.Net.Http;
using System.Text;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Common.Fabric.Audit;
using Common.Fabric.Security;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;

namespace KoreNow.Module.Services;

public interface IWiseDirectService
{
    Task<WiseBalancesResult> GetBalancesAsync(CancellationToken ct = default);
    Task<WiseTransferStatusResult> GetTransferStatusAsync(string transferId, CancellationToken ct = default);
    Task<WiseFundResult> FundTransferAsync(string transferId, string? correlationId, string? idempotencyKey, CancellationToken ct = default);
}

/// <summary>
/// Direct Wise API execution surface for KoreNow settlement delivery.
/// Fail-closed: missing credentials, unfundable transfer states, or insufficient
/// balance produce explicit failures — never fabricated success.
/// </summary>
public sealed class WiseDirectService : IWiseDirectService
{
    private readonly HttpClient _httpClient;
    private readonly ILogger<WiseDirectService> _logger;
    private readonly ILickSigner _lickSigner;
    private readonly IAuditTrail _auditTrail;
    private readonly string _apiToken;
    private readonly string _profileId;
    private readonly string _baseUrl;

    private static readonly string[] FundableStatuses = { "incoming_payment_waiting", "waiting_payment" };
    private static readonly string[] CompletedStatuses = { "processing", "funds_converted", "outgoing_payment_sent", "delivered" };
    private static readonly string[] FailedStatuses = { "bounced_back", "funds_refunded", "cancelled" };

    public WiseDirectService(
        IHttpClientFactory httpClientFactory,
        ILogger<WiseDirectService> logger,
        IConfiguration configuration,
        ILickSigner lickSigner,
        IAuditTrail auditTrail)
    {
        _httpClient = httpClientFactory.CreateClient("WiseDirect");
        _logger = logger;
        _lickSigner = lickSigner;
        _auditTrail = auditTrail;

        _apiToken = configuration["WiseBusiness:ApiToken"] ?? configuration["WISE_API"] ?? "";
        _profileId = configuration["WiseBusiness:ProfileId"] ?? configuration["WISE_PROFILEID"] ?? "";
        _baseUrl = configuration["WiseBusiness:BaseUrl"] ?? "https://api.transferwise.com";

        if (!string.IsNullOrEmpty(_apiToken))
            _httpClient.DefaultRequestHeaders.Add("Authorization", $"Bearer {_apiToken}");
        _httpClient.DefaultRequestHeaders.Add("User-Agent", "korenow-settlement/7.7.7");
        _httpClient.Timeout = TimeSpan.FromSeconds(30);
    }

    private InvalidOperationException CredentialsMissing() =>
        new("Wise credentials not configured (WiseBusiness:ApiToken / WiseBusiness:ProfileId)");

    public async Task<WiseBalancesResult> GetBalancesAsync(CancellationToken ct = default)
    {
        if (string.IsNullOrEmpty(_apiToken) || string.IsNullOrEmpty(_profileId))
            throw CredentialsMissing();

        var response = await _httpClient.GetAsync($"{_baseUrl}/v4/profiles/{_profileId}/balances?types=STANDARD", ct);
        var body = await response.Content.ReadAsStringAsync(ct);
        if (!response.IsSuccessStatusCode)
            return new WiseBalancesResult(false, Array.Empty<WiseBalance>(), $"Wise balances call failed: {(int)response.StatusCode}");

        var balances = JsonDocument.Parse(body).RootElement.EnumerateArray()
            .Select(b => new WiseBalance(
                Currency: b.GetProperty("currency").GetString() ?? "",
                Amount: ReadAmountValue(b, "amount") ?? ReadAmountValue(b, "balanceAmount") ?? 0m,
                ReserveAmount: ReadAmountValue(b, "reservedAmount") ?? 0m))
            .ToArray();

        return new WiseBalancesResult(true, balances, null);
    }

    private static decimal? ReadAmountValue(JsonElement parent, string property)
    {
        if (!parent.TryGetProperty(property, out var node) || node.ValueKind != JsonValueKind.Object)
            return null;
        return node.TryGetProperty("value", out var v) && v.ValueKind == JsonValueKind.Number
            ? v.GetDecimal()
            : null;
    }

    public async Task<WiseTransferStatusResult> GetTransferStatusAsync(string transferId, CancellationToken ct = default)
    {
        if (string.IsNullOrEmpty(_apiToken) || string.IsNullOrEmpty(_profileId))
            throw CredentialsMissing();

        var response = await _httpClient.GetAsync($"{_baseUrl}/v1/transfers/{transferId}", ct);
        var body = await response.Content.ReadAsStringAsync(ct);
        if (!response.IsSuccessStatusCode)
            return new WiseTransferStatusResult(false, null, $"Wise transfer lookup failed: {(int)response.StatusCode} - {body}");

        var t = JsonDocument.Parse(body).RootElement;
        var detail = new WiseTransferDetail(
            TransferId: t.GetProperty("id").GetRawText(),
            Status: t.GetProperty("status").GetString() ?? "unknown",
            SourceValue: t.TryGetProperty("sourceValue", out var sv) ? sv.GetDecimal() : 0m,
            SourceCurrency: t.TryGetProperty("sourceCurrency", out var sc) ? sc.GetString() ?? "" : "",
            TargetValue: t.TryGetProperty("targetValue", out var tv) ? tv.GetDecimal() : 0m,
            TargetCurrency: t.TryGetProperty("targetCurrency", out var tc) ? tc.GetString() ?? "" : "");

        return new WiseTransferStatusResult(true, detail, null);
    }

    public async Task<WiseFundResult> FundTransferAsync(string transferId, string? correlationId, string? idempotencyKey, CancellationToken ct = default)
    {
        correlationId ??= $"korenow-fund-{DateTimeOffset.UtcNow.ToUnixTimeSeconds()}";
        idempotencyKey ??= correlationId;

        if (string.IsNullOrEmpty(_apiToken) || string.IsNullOrEmpty(_profileId))
            throw CredentialsMissing();

        await _auditTrail.LogAsync("KoreNow.WiseFundRequested", new { transferId, correlationId });

        // Preflight 1: transfer must exist and be in a fundable state
        var status = await GetTransferStatusAsync(transferId, ct);
        if (!status.Success || status.Transfer is null)
        {
            await _auditTrail.LogAsync("KoreNow.WiseFundRejected", new { transferId, correlationId, reason = "transfer_lookup_failed", detail = status.Error });
            return new WiseFundResult(false, null, null, $"Transfer lookup failed: {status.Error}");
        }

        var t = status.Transfer;
        if (FailedStatuses.Contains(t.Status))
        {
            await _auditTrail.LogAsync("KoreNow.WiseFundRejected", new { transferId, correlationId, reason = "failed_terminal_state", status = t.Status });
            return new WiseFundResult(false, t.Status, null, $"Transfer is in failed terminal state '{t.Status}'");
        }
        if (CompletedStatuses.Contains(t.Status))
        {
            // Already funded/moved — idempotent no-op, return current state
            await _auditTrail.LogAsync("KoreNow.WiseFundAlreadyTerminal", new { transferId, correlationId, status = t.Status });
            return new WiseFundResult(true, t.Status, "ALREADY_FUNDED", null);
        }
        if (!FundableStatuses.Contains(t.Status))
        {
            await _auditTrail.LogAsync("KoreNow.WiseFundRejected", new { transferId, correlationId, reason = "unfundable_state", status = t.Status });
            return new WiseFundResult(false, t.Status, null, $"Transfer status '{t.Status}' is not fundable");
        }

        // Preflight 2: balance must cover sourceValue in sourceCurrency
        var balances = await GetBalancesAsync(ct);
        if (!balances.Success)
        {
            await _auditTrail.LogAsync("KoreNow.WiseFundRejected", new { transferId, correlationId, reason = "balance_lookup_failed", detail = balances.Error });
            return new WiseFundResult(false, t.Status, null, $"Balance lookup failed: {balances.Error}");
        }
        var balance = balances.Balances.FirstOrDefault(b => string.Equals(b.Currency, t.SourceCurrency, StringComparison.OrdinalIgnoreCase));
        var available = (balance?.Amount ?? 0m) - (balance?.ReserveAmount ?? 0m);
        if (available < t.SourceValue)
        {
            await _auditTrail.LogAsync("KoreNow.WiseFundRejected", new
            {
                transferId, correlationId,
                reason = "insufficient_balance",
                required = t.SourceValue, currency = t.SourceCurrency, available
            });
            return new WiseFundResult(false, t.Status, null,
                $"Insufficient {t.SourceCurrency} balance: required {t.SourceValue:0.00}, available {available:0.00}");
        }

        // Execute: POST /v3/profiles/{id}/transfers/{transferId}/payments {type:BALANCE}
        var timestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
        var payload = JsonSerializer.Serialize(new { type = "BALANCE" });
        var request = new HttpRequestMessage(HttpMethod.Post, $"{_baseUrl}/v3/profiles/{_profileId}/transfers/{transferId}/payments")
        {
            Content = new StringContent(payload, Encoding.UTF8, "application/json")
        };
        request.Headers.Add("X-LICK-TS", timestamp.ToString());
        request.Headers.Add("X-LICK-SIG", _lickSigner.Sign(payload, timestamp));
        request.Headers.Add("X-Sentinel-Trace", $"TRACE-{DateTime.UtcNow:yyyyMMddHHmmssffff}");
        request.Headers.Add("X-KRPT-Route", "korenow-wise-funding");
        request.Headers.Add("Idempotency-Key", idempotencyKey);
        if (!string.IsNullOrEmpty(correlationId))
            request.Headers.Add("X-Correlation-Id", correlationId);

        var fundResponse = await _httpClient.SendAsync(request, ct);
        var fundBody = await fundResponse.Content.ReadAsStringAsync(ct);
        if (!fundResponse.IsSuccessStatusCode)
        {
            await _auditTrail.LogAsync("KoreNow.WiseFundFailed", new { transferId, correlationId, statusCode = (int)fundResponse.StatusCode });
            return new WiseFundResult(false, t.Status, null, $"Wise funding call failed: {(int)fundResponse.StatusCode} - {fundBody}");
        }

        await _auditTrail.LogAsync("KoreNow.WiseFunded", new { transferId, correlationId, response = fundBody });
        _logger.LogInformation("Wise transfer {TransferId} funded via BALANCE, correlation {CorrelationId}", transferId, correlationId);

        return new WiseFundResult(true, "processing", "FUNDED", null);
    }
}

public sealed record WiseBalance(string Currency, decimal Amount, decimal ReserveAmount);
public sealed record WiseBalancesResult(bool Success, WiseBalance[] Balances, string? Error);
public sealed record WiseTransferDetail(string TransferId, string Status, decimal SourceValue, string SourceCurrency, decimal TargetValue, string TargetCurrency);
public sealed record WiseTransferStatusResult(bool Success, WiseTransferDetail? Transfer, string? Error);
public sealed record WiseFundResult(bool Success, string? Status, string? Outcome, string? Error);
