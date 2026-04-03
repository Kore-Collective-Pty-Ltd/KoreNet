using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using Common.Fabric.Audit;
using Common.Fabric.Logging;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;

namespace KoreVirtualCardManager.Module.Services;

public class VirtualCardService : IVirtualCardService
{
    private static readonly JsonSerializerOptions CamelCaseOptions = new() { PropertyNamingPolicy = JsonNamingPolicy.CamelCase };
    private readonly ILogger<VirtualCardService> _logger;
    private readonly IAuditTrail _auditTrail;
    private readonly IStructuredLogger _structuredLogger;
    private readonly IHttpClientFactory _httpClientFactory;
    private readonly string _fabricApiEndpoint;
    private readonly string? _lickHmacKey;

    public VirtualCardService(
        ILogger<VirtualCardService> logger,
        IAuditTrail auditTrail,
        IStructuredLogger structuredLogger,
        IHttpClientFactory httpClientFactory,
        IConfiguration configuration)
    {
        _logger = logger;
        _auditTrail = auditTrail;
        _structuredLogger = structuredLogger;
        _httpClientFactory = httpClientFactory;
        _fabricApiEndpoint = configuration["Fabric:DataApiEndpoint"]
            ?? Environment.GetEnvironmentVariable("FABRIC_DATA_API_ENDPOINT")
            ?? "https://api.korenet.cloud/api/v1/fabric";
        _lickHmacKey = configuration["Fabric:LickHmacKey"]
            ?? Environment.GetEnvironmentVariable("KORE_LICK_HMAC_KEY");
    }

    private string GenerateLickSignature(string body, string timestamp)
    {
        if (string.IsNullOrEmpty(_lickHmacKey))
            throw new InvalidOperationException("KORE_LICK_HMAC_KEY not configured for card provider API access");
        var canonical = body + "\n" + timestamp;
        using var hmac = new HMACSHA256(Encoding.UTF8.GetBytes(_lickHmacKey));
        var hash = hmac.ComputeHash(Encoding.UTF8.GetBytes(canonical));
        return BitConverter.ToString(hash).Replace("-", "").ToLowerInvariant();
    }

    private async Task<JsonElement> FabricPostAsync(string endpoint, object payload)
    {
        var client = _httpClientFactory.CreateClient();
        client.Timeout = TimeSpan.FromSeconds(30);
        var body = JsonSerializer.Serialize(payload, CamelCaseOptions);
        var timestamp = DateTimeOffset.UtcNow.ToUnixTimeMilliseconds().ToString();
        var signature = GenerateLickSignature(body, timestamp);
        using var request = new HttpRequestMessage(HttpMethod.Post, $"{_fabricApiEndpoint}/{endpoint}")
        { Content = new StringContent(body, Encoding.UTF8, "application/json") };
        request.Headers.Add("x-lick-ts", timestamp);
        request.Headers.Add("x-lick-sig", signature);
        request.Headers.Add("x-sentinel-trace", Guid.NewGuid().ToString());
        using var response = await client.SendAsync(request);
        var content = await response.Content.ReadAsStringAsync();
        if (!response.IsSuccessStatusCode)
        {
            _logger.LogError("Card provider API call failed: {Endpoint} - {StatusCode} - {Error}", endpoint, response.StatusCode, content);
            throw new InvalidOperationException($"Card provider API call to {endpoint} failed: {response.StatusCode} - {content}");
        }
        return JsonSerializer.Deserialize<JsonElement>(content);
    }

    private async Task<JsonElement> FabricGetAsync(string endpoint)
    {
        var client = _httpClientFactory.CreateClient();
        client.Timeout = TimeSpan.FromSeconds(30);
        var timestamp = DateTimeOffset.UtcNow.ToUnixTimeMilliseconds().ToString();
        var signature = GenerateLickSignature("", timestamp);
        using var request = new HttpRequestMessage(HttpMethod.Get, $"{_fabricApiEndpoint}/{endpoint}");
        request.Headers.Add("x-lick-ts", timestamp);
        request.Headers.Add("x-lick-sig", signature);
        request.Headers.Add("x-sentinel-trace", Guid.NewGuid().ToString());
        using var response = await client.SendAsync(request);
        var content = await response.Content.ReadAsStringAsync();
        if (!response.IsSuccessStatusCode)
        {
            _logger.LogError("Card provider API GET failed: {Endpoint} - {StatusCode} - {Error}", endpoint, response.StatusCode, content);
            throw new InvalidOperationException($"Card provider API GET {endpoint} failed: {response.StatusCode} - {content}");
        }
        return JsonSerializer.Deserialize<JsonElement>(content);
    }

    public Task<HealthCheckResult> GetHealthAsync()
        => Task.FromResult(new HealthCheckResult(true, "77.7.7", DateTime.UtcNow, 0, 0));

    public async Task<VirtualCard> CreateCardAsync(CreateCardRequest request)
    {
        _logger.LogInformation("Creating card for user {UserId}: {CardName}", request.UserId, request.CardName);
        var result = await FabricPostAsync("cards/create", new { request.UserId, request.CardName, cardType = request.CardType, request.Currency, spendingLimit = request.Limits?.TransactionLimit ?? 0m });
        var cardId = result.GetProperty("cardId").GetString()!;
        await _auditTrail.LogAsync("CardCreated", $"Card {cardId} created for user {request.UserId}");
        return DeserializeCard(result);
    }

    public async Task<VirtualCard> GetCardAsync(string cardId)
    {
        _logger.LogInformation("Getting card: {CardId}", cardId);
        var result = await FabricGetAsync($"cards/{cardId}");
        return DeserializeCard(result);
    }

    public async Task<IEnumerable<VirtualCard>> ListCardsAsync(CardQuery query)
    {
        _logger.LogInformation("Listing cards for user: {UserId}", query.UserId);
        var result = await FabricPostAsync("cards/list", new { query.UserId, query.Status, query.CardType, query.Limit, query.Offset });
        var cards = new List<VirtualCard>();
        if (result.TryGetProperty("cards", out var arr) && arr.ValueKind == JsonValueKind.Array)
            foreach (var c in arr.EnumerateArray()) cards.Add(DeserializeCard(c));
        return cards;
    }

    public async Task<bool> UpdateCardAsync(string cardId, CardUpdate update)
    {
        _logger.LogInformation("Updating card: {CardId}", cardId);
        await FabricPostAsync($"cards/{cardId}/update", new { update.CardName, update.SpendingLimit, update.Currency });
        await _auditTrail.LogAsync("CardUpdated", $"Card {cardId} updated");
        return true;
    }

    public async Task<bool> ActivateCardAsync(string cardId)
    {
        _logger.LogInformation("Activating card: {CardId}", cardId);
        await FabricPostAsync($"cards/{cardId}/activate", new { cardId });
        await _auditTrail.LogAsync("CardActivated", $"Card {cardId} activated");
        return true;
    }

    public async Task<bool> DeactivateCardAsync(string cardId)
    {
        _logger.LogInformation("Deactivating card: {CardId}", cardId);
        await FabricPostAsync($"cards/{cardId}/deactivate", new { cardId });
        await _auditTrail.LogAsync("CardDeactivated", $"Card {cardId} deactivated");
        return true;
    }

    public async Task<bool> FreezeCardAsync(string cardId, string reason)
    {
        _logger.LogInformation("Freezing card: {CardId}, Reason: {Reason}", cardId, reason);
        await FabricPostAsync($"cards/{cardId}/freeze", new { cardId, reason });
        await _auditTrail.LogAsync("CardFrozen", $"Card {cardId} frozen: {reason}");
        return true;
    }

    public async Task<bool> UnfreezeCardAsync(string cardId)
    {
        _logger.LogInformation("Unfreezing card: {CardId}", cardId);
        await FabricPostAsync($"cards/{cardId}/unfreeze", new { cardId });
        await _auditTrail.LogAsync("CardUnfrozen", $"Card {cardId} unfrozen");
        return true;
    }

    public async Task<bool> CancelCardAsync(string cardId, string reason)
    {
        _logger.LogInformation("Cancelling card: {CardId}, Reason: {Reason}", cardId, reason);
        await FabricPostAsync($"cards/{cardId}/cancel", new { cardId, reason });
        await _auditTrail.LogAsync("CardCancelled", $"Card {cardId} cancelled: {reason}");
        return true;
    }

    public async Task<CardDetails> GetCardDetailsAsync(string cardId)
    {
        _logger.LogInformation("Getting card details: {CardId}", cardId);
        var result = await FabricGetAsync($"cards/{cardId}/details");
        return new CardDetails(
            cardId,
            result.GetProperty("cardNumber").GetString()!,
            result.GetProperty("expirationMonth").GetInt32(),
            result.GetProperty("expirationYear").GetInt32(),
            result.GetProperty("cvv").GetString()!,
            result.GetProperty("cardholderName").GetString()!,
            result.TryGetProperty("billingAddress", out var ba) ? ba.GetString() : null);
    }

    public async Task<bool> RegenerateCardNumberAsync(string cardId)
    {
        _logger.LogInformation("Regenerating card number: {CardId}", cardId);
        await FabricPostAsync($"cards/{cardId}/regenerate", new { cardId });
        await _auditTrail.LogAsync("CardNumberRegenerated", $"Card {cardId} number regenerated");
        return true;
    }

    public async Task<bool> UpdateExpirationAsync(string cardId, DateTime newExpiration)
    {
        _logger.LogInformation("Updating expiration: {CardId} to {Expiration}", cardId, newExpiration);
        await FabricPostAsync($"cards/{cardId}/expiration", new { cardId, newExpiration = newExpiration.ToString("O") });
        await _auditTrail.LogAsync("CardExpirationUpdated", $"Card {cardId} expiration updated to {newExpiration:yyyy-MM}");
        return true;
    }

    public async Task<bool> UpdateCVVAsync(string cardId)
    {
        _logger.LogInformation("Updating CVV: {CardId}", cardId);
        await FabricPostAsync($"cards/{cardId}/cvv/regenerate", new { cardId });
        await _auditTrail.LogAsync("CardCVVUpdated", $"Card {cardId} CVV regenerated");
        return true;
    }

    public async Task<SpendingLimits> GetSpendingLimitsAsync(string cardId)
    {
        _logger.LogInformation("Getting spending limits: {CardId}", cardId);
        var result = await FabricGetAsync($"cards/{cardId}/spending-limits");
        return new SpendingLimits(
            result.TryGetProperty("dailyLimit", out var dl) ? dl.GetDecimal() : (decimal?)0m,
            null,
            result.TryGetProperty("monthlyLimit", out var ml) ? ml.GetDecimal() : (decimal?)0m,
            result.TryGetProperty("transactionLimit", out var tl) ? tl.GetDecimal() : (decimal?)0m,
            null);
    }

    public async Task<bool> SetSpendingLimitsAsync(string cardId, SpendingLimits limits)
    {
        _logger.LogInformation("Setting spending limits: {CardId}", cardId);
        await FabricPostAsync($"cards/{cardId}/spending-limits", new { limits.DailyLimit, limits.MonthlyLimit, limits.TransactionLimit });
        await _auditTrail.LogAsync("SpendingLimitsSet", $"Card {cardId} spending limits updated");
        return true;
    }

    public async Task<bool> SetMerchantRestrictionsAsync(string cardId, MerchantRestrictions restrictions)
    {
        _logger.LogInformation("Setting merchant restrictions: {CardId}", cardId);
        await FabricPostAsync($"cards/{cardId}/merchant-restrictions", new { restrictions.AllowedCategories, restrictions.BlockedCategories, restrictions.AllowedMerchants, restrictions.BlockedMerchants });
        await _auditTrail.LogAsync("MerchantRestrictionsSet", $"Card {cardId} merchant restrictions updated");
        return true;
    }

    public async Task<MerchantRestrictions> GetMerchantRestrictionsAsync(string cardId)
    {
        _logger.LogInformation("Getting merchant restrictions: {CardId}", cardId);
        var result = await FabricGetAsync($"cards/{cardId}/merchant-restrictions");
        return new MerchantRestrictions(
            result.TryGetProperty("allowedCategories", out var ac) ? DeserializeStringArray(ac) : Array.Empty<string>(),
            result.TryGetProperty("blockedCategories", out var bc) ? DeserializeStringArray(bc) : Array.Empty<string>(),
            result.TryGetProperty("allowedMerchants", out var am) ? DeserializeStringArray(am) : Array.Empty<string>(),
            result.TryGetProperty("blockedMerchants", out var bm) ? DeserializeStringArray(bm) : Array.Empty<string>());
    }

    public async Task<bool> SetGeographicRestrictionsAsync(string cardId, GeographicRestrictions restrictions)
    {
        _logger.LogInformation("Setting geographic restrictions: {CardId}", cardId);
        await FabricPostAsync($"cards/{cardId}/geographic-restrictions", new { restrictions.AllowedCountries, restrictions.BlockedCountries, restrictions.AllowedRegions });
        await _auditTrail.LogAsync("GeographicRestrictionsSet", $"Card {cardId} geographic restrictions updated");
        return true;
    }

    public async Task<GeographicRestrictions> GetGeographicRestrictionsAsync(string cardId)
    {
        _logger.LogInformation("Getting geographic restrictions: {CardId}", cardId);
        var result = await FabricGetAsync($"cards/{cardId}/geographic-restrictions");
        return new GeographicRestrictions(
            result.TryGetProperty("allowedCountries", out var ac) ? DeserializeStringArray(ac) : Array.Empty<string>(),
            result.TryGetProperty("blockedCountries", out var bc) ? DeserializeStringArray(bc) : Array.Empty<string>(),
            result.TryGetProperty("allowedRegions", out var ar) ? DeserializeStringArray(ar) : Array.Empty<string>());
    }

    public async Task<CardTransaction> GetTransactionAsync(string transactionId)
    {
        _logger.LogInformation("Getting transaction: {TransactionId}", transactionId);
        var result = await FabricGetAsync($"cards/transactions/{transactionId}");
        return DeserializeTransaction(result);
    }

    public async Task<IEnumerable<CardTransaction>> GetCardTransactionsAsync(string cardId, TransactionQuery query)
    {
        _logger.LogInformation("Getting card transactions: {CardId}", cardId);
        var result = await FabricPostAsync($"cards/{cardId}/transactions", new { query.From, query.To, query.Status, query.Limit, query.Offset });
        var txns = new List<CardTransaction>();
        if (result.TryGetProperty("transactions", out var arr) && arr.ValueKind == JsonValueKind.Array)
            foreach (var t in arr.EnumerateArray()) txns.Add(DeserializeTransaction(t));
        return txns;
    }

    public async Task<TransactionAuthorization> AuthorizeTransactionAsync(AuthorizationRequest request)
    {
        _logger.LogInformation("Authorizing transaction: CardId={CardId}, Amount={Amount} {Currency}", request.CardId, request.Amount, request.Currency);
        var result = await FabricPostAsync("cards/transactions/authorize", new { request.CardId, request.Amount, request.Currency, request.MerchantId, request.MerchantName, request.MerchantCategory, request.Description });
        await _auditTrail.LogAsync("TransactionAuthorized", $"Card {request.CardId} auth for {request.Amount} {request.Currency}");
        return new TransactionAuthorization(
            result.GetProperty("authorizationId").GetString()!,
            request.CardId,
            request.Amount,
            result.TryGetProperty("approved", out var ap) && ap.GetBoolean(),
            result.TryGetProperty("declineReason", out var dr) ? dr.GetString() : null,
            DateTime.UtcNow);
    }

    public async Task<bool> CaptureTransactionAsync(string authorizationId, decimal amount)
    {
        _logger.LogInformation("Capturing transaction: {AuthorizationId} for {Amount}", authorizationId, amount);
        await FabricPostAsync("cards/transactions/capture", new { authorizationId, amount });
        await _auditTrail.LogAsync("TransactionCaptured", $"Authorization {authorizationId} captured for {amount}");
        return true;
    }

    public async Task<bool> VoidTransactionAsync(string transactionId, string reason)
    {
        _logger.LogInformation("Voiding transaction: {TransactionId}, Reason: {Reason}", transactionId, reason);
        await FabricPostAsync("cards/transactions/void", new { transactionId, reason });
        await _auditTrail.LogAsync("TransactionVoided", $"Transaction {transactionId} voided: {reason}");
        return true;
    }

    public async Task<RefundResult> RefundTransactionAsync(string transactionId, RefundRequest request)
    {
        _logger.LogInformation("Refunding transaction: {TransactionId} for {Amount}", transactionId, request.Amount);
        var result = await FabricPostAsync("cards/transactions/refund", new { transactionId, request.Amount, request.Reason });
        await _auditTrail.LogAsync("TransactionRefunded", $"Transaction {transactionId} refunded: {request.Amount}");
        return new RefundResult(
            result.GetProperty("refundId").GetString()!,
            transactionId,
            request.Amount,
            RefundStatus.Processed,
            DateTime.UtcNow);
    }

    public async Task<CardBalance> GetBalanceAsync(string cardId)
    {
        _logger.LogInformation("Getting balance: {CardId}", cardId);
        var result = await FabricGetAsync($"cards/{cardId}/balance");
        return new CardBalance(
            cardId,
            result.GetProperty("available").GetDecimal(),
            result.TryGetProperty("pending", out var p) ? p.GetDecimal() : 0m,
            result.TryGetProperty("total", out var t) ? t.GetDecimal() : 0m,
            result.TryGetProperty("currency", out var c) ? c.GetString()! : "USD",
            DateTime.UtcNow);
    }

    public async Task<bool> LoadFundsAsync(string cardId, LoadFundsRequest request)
    {
        _logger.LogInformation("Loading funds: {CardId} with {Amount} {Currency}", cardId, request.Amount, request.Currency);
        await FabricPostAsync($"cards/{cardId}/load", new { request.Amount, request.Currency, request.SourceAccountId, request.Reference });
        await _auditTrail.LogAsync("FundsLoaded", $"Card {cardId} loaded with {request.Amount} {request.Currency}");
        return true;
    }

    public async Task<bool> UnloadFundsAsync(string cardId, UnloadFundsRequest request)
    {
        _logger.LogInformation("Unloading funds: {CardId} for {Amount} {Currency}", cardId, request.Amount, request.Currency);
        await FabricPostAsync($"cards/{cardId}/unload", new { request.Amount, request.Currency, request.DestinationAccountId, request.Reference });
        await _auditTrail.LogAsync("FundsUnloaded", $"Card {cardId} unloaded {request.Amount} {request.Currency}");
        return true;
    }

    public async Task<IEnumerable<FundingTransaction>> GetFundingHistoryAsync(string cardId, FundingQuery query)
    {
        _logger.LogInformation("Getting funding history: {CardId}", cardId);
        var result = await FabricPostAsync($"cards/{cardId}/funding-history", new { query.From, query.To, query.Type, query.Limit });
        var txns = new List<FundingTransaction>();
        if (result.TryGetProperty("transactions", out var arr) && arr.ValueKind == JsonValueKind.Array)
            foreach (var t in arr.EnumerateArray())
                txns.Add(new FundingTransaction(
                    t.GetProperty("transactionId").GetString()!, t.GetProperty("type").GetString()!,
                    t.GetProperty("amount").GetDecimal(), t.GetProperty("currency").GetString()!,
                    t.GetProperty("status").GetString()!, t.GetProperty("timestamp").GetDateTime()));
        return txns;
    }

    public async Task<bool> ConfigureAlertsAsync(string cardId, AlertConfiguration config)
    {
        _logger.LogInformation("Configuring alerts: {CardId}", cardId);
        await FabricPostAsync($"cards/{cardId}/alerts/configure", new { config.TransactionAlerts, config.BalanceAlerts, config.FraudAlerts, config.ThresholdAmount });
        return true;
    }

    public async Task<AlertConfiguration> GetAlertConfigurationAsync(string cardId)
    {
        _logger.LogInformation("Getting alert configuration: {CardId}", cardId);
        var result = await FabricGetAsync($"cards/{cardId}/alerts/config");
        return new AlertConfiguration(
            result.TryGetProperty("transactionAlerts", out var ta) && ta.GetBoolean(),
            result.TryGetProperty("balanceAlerts", out var ba) && ba.GetBoolean(),
            result.TryGetProperty("fraudAlerts", out var fa) && fa.GetBoolean(),
            result.TryGetProperty("thresholdAmount", out var th) ? th.GetDecimal() : 0m);
    }

    public async Task<IEnumerable<CardAlert>> GetCardAlertsAsync(string cardId, AlertQuery query)
    {
        _logger.LogInformation("Getting card alerts: {CardId}", cardId);
        var result = await FabricPostAsync($"cards/{cardId}/alerts", new { query.From, query.To, query.Type, query.Acknowledged });
        var alerts = new List<CardAlert>();
        if (result.TryGetProperty("alerts", out var arr) && arr.ValueKind == JsonValueKind.Array)
            foreach (var a in arr.EnumerateArray())
                alerts.Add(new CardAlert(a.GetProperty("alertId").GetString()!, a.GetProperty("type").GetString()!,
                    a.GetProperty("message").GetString()!, a.GetProperty("timestamp").GetDateTime(),
                    a.TryGetProperty("acknowledged", out var ack) && ack.GetBoolean()));
        return alerts;
    }

    public async Task<bool> AcknowledgeAlertAsync(string alertId)
    {
        _logger.LogInformation("Acknowledging alert: {AlertId}", alertId);
        await FabricPostAsync("cards/alerts/acknowledge", new { alertId });
        return true;
    }

    public async Task<FraudAnalysis> AnalyzeTransactionAsync(string transactionId)
    {
        _logger.LogInformation("Analyzing transaction for fraud: {TransactionId}", transactionId);
        var result = await FabricPostAsync("cards/fraud/analyze", new { transactionId });
        return new FraudAnalysis(
            transactionId,
            result.GetProperty("riskScore").GetDecimal(),
            result.TryGetProperty("riskLevel", out var rl) ? rl.GetString()! : "Unknown",
            result.TryGetProperty("flagged", out var fl) && fl.GetBoolean(),
            result.TryGetProperty("reasons", out var rs) && rs.ValueKind == JsonValueKind.Array
                ? rs.EnumerateArray().Select(r => r.GetString()!).ToArray() : Array.Empty<string>());
    }

    public async Task<IEnumerable<FraudAlert>> GetFraudAlertsAsync(string cardId)
    {
        _logger.LogInformation("Getting fraud alerts: {CardId}", cardId);
        var result = await FabricGetAsync($"cards/{cardId}/fraud/alerts");
        var alerts = new List<FraudAlert>();
        if (result.TryGetProperty("alerts", out var arr) && arr.ValueKind == JsonValueKind.Array)
            foreach (var a in arr.EnumerateArray())
                alerts.Add(new FraudAlert(a.GetProperty("alertId").GetString()!, a.GetProperty("transactionId").GetString()!,
                    a.GetProperty("riskScore").GetDecimal(), a.GetProperty("reason").GetString()!,
                    a.GetProperty("status").GetString()!, a.GetProperty("timestamp").GetDateTime()));
        return alerts;
    }

    public async Task<bool> ReportFraudAsync(string cardId, FraudReport report)
    {
        _logger.LogInformation("Reporting fraud: {CardId}", cardId);
        await FabricPostAsync($"cards/{cardId}/fraud/report", new { report.TransactionId, report.Description, report.Category });
        await _auditTrail.LogAsync("FraudReported", $"Fraud reported for card {cardId}: {report.Category}");
        return true;
    }

    public async Task<bool> ResolveFraudAlertAsync(string alertId, FraudResolution resolution)
    {
        _logger.LogInformation("Resolving fraud alert: {AlertId}", alertId);
        await FabricPostAsync("cards/fraud/resolve", new { alertId, resolution.Decision, resolution.Notes });
        await _auditTrail.LogAsync("FraudAlertResolved", $"Fraud alert {alertId} resolved: {resolution.Decision}");
        return true;
    }

    public async Task<CardStatement> GenerateStatementAsync(string cardId, DateTime from, DateTime to)
    {
        _logger.LogInformation("Generating statement: {CardId} from {From} to {To}", cardId, from, to);
        var result = await FabricPostAsync($"cards/{cardId}/statement", new { from = from.ToString("O"), to = to.ToString("O") });
        return new CardStatement(
            result.GetProperty("statementId").GetString()!,
            cardId, from, to,
            result.GetProperty("openingBalance").GetDecimal(),
            result.GetProperty("closingBalance").GetDecimal(),
            result.TryGetProperty("totalDebits", out var td) ? td.GetDecimal() : 0m,
            result.TryGetProperty("totalCredits", out var tc) ? tc.GetDecimal() : 0m,
            result.TryGetProperty("transactionCount", out var txc) ? txc.GetInt32() : 0);
    }

    public async Task<SpendingReport> GenerateSpendingReportAsync(string cardId, DateTime from, DateTime to)
    {
        _logger.LogInformation("Generating spending report: {CardId} from {From} to {To}", cardId, from, to);
        var result = await FabricPostAsync($"cards/{cardId}/spending-report", new { from = from.ToString("O"), to = to.ToString("O") });
        return new SpendingReport(
            cardId, from, to,
            result.GetProperty("totalSpent").GetDecimal(),
            result.TryGetProperty("currency", out var cur) ? cur.GetString()! : "USD",
            result.TryGetProperty("transactionCount", out var txc) ? txc.GetInt32() : 0,
            result.TryGetProperty("topCategory", out var cat) ? cat.GetString() : null);
    }

    private static VirtualCard DeserializeCard(JsonElement el) => new(
        el.GetProperty("cardId").GetString()!,
        el.TryGetProperty("userId", out var uid) ? uid.GetString()! : "",
        el.TryGetProperty("cardName", out var cn) ? cn.GetString()! : "",
        el.TryGetProperty("cardType", out var ct) ? ct.GetString()! : "Virtual",
        el.TryGetProperty("status", out var st) ? st.GetString()! : "Active",
        el.TryGetProperty("currency", out var cur) ? cur.GetString()! : "USD",
        el.TryGetProperty("spendingLimit", out var sl) ? sl.GetDecimal() : 0m,
        el.TryGetProperty("createdAt", out var ca) ? ca.GetDateTime() : DateTime.UtcNow,
        el.TryGetProperty("lastUsed", out var lu) ? lu.GetDateTime() : (DateTime?)null);

    private static CardTransaction DeserializeTransaction(JsonElement el) => new(
        el.GetProperty("transactionId").GetString()!,
        el.TryGetProperty("cardId", out var cid) ? cid.GetString()! : "",
        el.TryGetProperty("type", out var t) ? t.GetString()! : "Purchase",
        el.GetProperty("amount").GetDecimal(),
        el.TryGetProperty("currency", out var cur) ? cur.GetString()! : "USD",
        el.TryGetProperty("merchantName", out var mn) ? mn.GetString() : null,
        el.TryGetProperty("status", out var st) ? st.GetString()! : "Completed",
        el.TryGetProperty("timestamp", out var ts) ? ts.GetDateTime() : DateTime.UtcNow);

    private static string[] DeserializeStringArray(JsonElement el)
        => el.ValueKind == JsonValueKind.Array ? el.EnumerateArray().Select(e => e.GetString()!).ToArray() : Array.Empty<string>();
}
