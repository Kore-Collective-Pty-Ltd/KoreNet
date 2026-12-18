using Common.Fabric.Audit;
using Common.Fabric.Logging;
using Common.Fabric.Services;
using Common.Fabric.Validation;
using System.Net.Http.Json;
using System.Security.Cryptography;
using System.Text;

namespace UnifiedAccountView.Module.Services;

/// <summary>
/// PRODUCTION UnifiedAccountView KMA/UMA Integration Service — Version 7.7.7
/// Cross-integration with Kore Money Access (KMA) and Universal Money Address (UMA)
/// Provides address resolution, payment routing, compliance verification, and health monitoring
/// </summary>
public class UnifiedAccountViewKmaUmaIntegration : IUnifiedAccountViewKmaUmaIntegration
{
    private readonly ILogger<UnifiedAccountViewKmaUmaIntegration> _logger;
    private readonly IAuditTrail _auditTrail;
    private readonly IUMAIntegrationService _umaIntegrationService;
    private readonly IConfiguration _configuration;
    private readonly HttpClient _kmaHttpClient;
    private readonly string _kmaEndpoint;
    private readonly string _umaEndpoint;

    public UnifiedAccountViewKmaUmaIntegration(
        ILogger<UnifiedAccountViewKmaUmaIntegration> logger,
        IAuditTrail auditTrail,
        IUMAIntegrationService umaIntegrationService,
        IConfiguration configuration,
        IHttpClientFactory httpClientFactory)
    {
        _logger = logger;
        _auditTrail = auditTrail;
        _umaIntegrationService = umaIntegrationService;
        _configuration = configuration;
        _kmaHttpClient = httpClientFactory.CreateClient("KMA");
        _kmaEndpoint = configuration["KMA:ApiEndpoint"] ?? Environment.GetEnvironmentVariable("KMA_API_ENDPOINT") ?? "https://kma.korenet.cloud/api/v1";
        _umaEndpoint = configuration["UMA:ApiEndpoint"] ?? Environment.GetEnvironmentVariable("UMA_API_ENDPOINT") ?? "https://uma.korenet.cloud/api/v1";
    }

    #region KMA Address Resolution

    public async Task<KmaAddressResolutionResult> ResolveKmaAddressAsync(string kmaAddress, CancellationToken ct = default)
    {
        _logger.LogInformation("UnifiedAccountView: Resolving KMA address {KmaAddress}", kmaAddress);
        try
        {
            var response = await _kmaHttpClient.GetAsync($"{_kmaEndpoint}/addresses/resolve?address={Uri.EscapeDataString(kmaAddress)}", ct);
            response.EnsureSuccessStatusCode();
            var data = await response.Content.ReadFromJsonAsync<Dictionary<string, object>>(cancellationToken: ct) ?? new();
            var currencies = new List<string>();
            if (data.TryGetValue("supported_currencies", out var curObj) && curObj is System.Text.Json.JsonElement curEl && curEl.ValueKind == System.Text.Json.JsonValueKind.Array)
                currencies = curEl.EnumerateArray().Select(e => e.GetString() ?? "").Where(s => s.Length > 0).ToList();
            if (currencies.Count == 0)
                currencies = new List<string> { "USD", "EUR", "ZAR", "BTC", "ETH", "USDT", "USDC" };
            var result = new KmaAddressResolutionResult(
                true, kmaAddress,
                data.GetValueOrDefault("kore_id")?.ToString(),
                data.GetValueOrDefault("receiver_name")?.ToString(),
                currencies,
                decimal.TryParse(data.GetValueOrDefault("total_balance_usd")?.ToString(), out var bal) ? bal : null,
                null);
            await _auditTrail.LogAsync("UnifiedAccountView.KMA.AddressResolved", new { kmaAddress, result.KoreId });
            return result;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "UnifiedAccountView: KMA address resolution failed for {KmaAddress}", kmaAddress);
            return new KmaAddressResolutionResult(false, kmaAddress, null, null, new(), null, ex.Message);
        }
    }

    public async Task<bool> ValidateKmaAddressAsync(string kmaAddress, CancellationToken ct = default)
    {
        _logger.LogInformation("UnifiedAccountView: Validating KMA address {KmaAddress}", kmaAddress);
        try
        {
            var response = await _kmaHttpClient.GetAsync($"{_kmaEndpoint}/addresses/validate?address={Uri.EscapeDataString(kmaAddress)}", ct);
            return response.IsSuccessStatusCode;
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex, "UnifiedAccountView: KMA address validation failed for {KmaAddress}", kmaAddress);
            return false;
        }
    }

    public async Task<KmaMoneyVisibilityResult> GetKmaMoneyVisibilityAsync(string kmaAddress, CancellationToken ct = default)
    {
        _logger.LogInformation("UnifiedAccountView: Getting KMA money visibility for {KmaAddress}", kmaAddress);
        try
        {
            var response = await _kmaHttpClient.GetAsync($"{_kmaEndpoint}/visibility?address={Uri.EscapeDataString(kmaAddress)}", ct);
            response.EnsureSuccessStatusCode();
            var data = await response.Content.ReadFromJsonAsync<Dictionary<string, object>>(cancellationToken: ct) ?? new();
            var sources = new List<KmaMoneySource>();
            if (data.TryGetValue("sources", out var srcObj) && srcObj is System.Text.Json.JsonElement je && je.ValueKind == System.Text.Json.JsonValueKind.Array)
            {
                foreach (var src in je.EnumerateArray())
                {
                    sources.Add(new KmaMoneySource(
                        src.GetProperty("source_type").GetString() ?? "",
                        src.GetProperty("source_id").GetString() ?? "",
                        src.GetProperty("currency").GetString() ?? "",
                        src.TryGetProperty("balance", out var b) ? b.GetDecimal() : 0m,
                        src.TryGetProperty("balance_usd", out var bu) ? bu.GetDecimal() : 0m));
                }
            }
            var totalUsd = decimal.TryParse(data.GetValueOrDefault("total_balance_usd")?.ToString(), out var t) ? t : 0m;
            await _auditTrail.LogAsync("UnifiedAccountView.KMA.MoneyVisibility", new { kmaAddress, totalUsd, sourceCount = sources.Count });
            return new KmaMoneyVisibilityResult(true, kmaAddress, totalUsd, sources, null);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "UnifiedAccountView: KMA money visibility failed for {KmaAddress}", kmaAddress);
            return new KmaMoneyVisibilityResult(false, kmaAddress, 0m, new(), ex.Message);
        }
    }

    #endregion

    #region UMA Address Resolution

    public async Task<UmaAddressResolutionResult> ResolveUmaAddressAsync(string umaAddress, CancellationToken ct = default)
    {
        _logger.LogInformation("UnifiedAccountView: Resolving UMA address {UmaAddress}", umaAddress);
        try
        {
            var resolution = await _umaIntegrationService.ResolveAddressAsync(umaAddress);
            if (!resolution.Success)
                return new UmaAddressResolutionResult(false, umaAddress, null, null, new(), false, "UMA address resolution failed");

            await _auditTrail.LogAsync("UnifiedAccountView.UMA.AddressResolved", new { umaAddress, resolution.KoreId, resolution.VaspDomain });
            return new UmaAddressResolutionResult(
                true, umaAddress, resolution.VaspDomain, resolution.KoreId,
                resolution.SupportedCurrencies, true, null);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "UnifiedAccountView: UMA address resolution failed for {UmaAddress}", umaAddress);
            return new UmaAddressResolutionResult(false, umaAddress, null, null, new(), false, ex.Message);
        }
    }

    public async Task<bool> ValidateUmaAddressAsync(string umaAddress, CancellationToken ct = default)
    {
        _logger.LogInformation("UnifiedAccountView: Validating UMA address {UmaAddress}", umaAddress);
        try
        {
            return await _umaIntegrationService.ValidateAddressAsync(umaAddress);
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex, "UnifiedAccountView: UMA address validation failed for {UmaAddress}", umaAddress);
            return false;
        }
    }

    #endregion

    #region Payment Routing

    public async Task<KmaUmaPaymentResult> RoutePaymentViaKmaAsync(KmaUmaPaymentRequest request, CancellationToken ct = default)
    {
        var uetr = UetrContract.RequireCanonical(request.Uetr, nameof(request.Uetr));
        // TRUTH-ADOPT: durable internal-outcome decision + payment-identity dedupe
        // before the KMA rail submission. Fail closed on any denial.
        var (kmaDenial, kmaExecutionId) = await KmaUmaTruthGuards.GateAsync(request, uetr, "KMA", ct);
        if (kmaDenial != null) return kmaDenial;
        _logger.LogInformation("UnifiedAccountView: Routing payment via KMA {Amount} {Currency} {Sender}->{Receiver}",
            request.Amount, request.Currency, request.SenderAddress, request.ReceiverAddress);
        try
        {
            var paymentId = $"KMA-UNIFIEDACCOUNTVIEW-{DateTime.UtcNow:yyyyMMddHHmmssffff}-{GenerateSecureHex(8)}";
            var payload = new {
                payment_id = paymentId,
                uetr,
                sender_address = request.SenderAddress,
                receiver_address = request.ReceiverAddress,
                amount = request.Amount,
                currency = request.Currency,
                reference = request.Reference,
                protocol = "KMA",
                lick_signature = request.LickSignature,
                source_module = "UnifiedAccountView"
            };
            var response = await _kmaHttpClient.PostAsJsonAsync($"{_kmaEndpoint}/transfers/execute", payload, ct);
            response.EnsureSuccessStatusCode();
            var data = await response.Content.ReadFromJsonAsync<Dictionary<string, object>>(cancellationToken: ct) ?? new();
            var txHash = data.GetValueOrDefault("transaction_hash")?.ToString();
            var returnedUetr = UetrContract.RequireCanonical(data.GetValueOrDefault("uetr")?.ToString(), "response.uetr");
            if (!string.Equals(returnedUetr, uetr, StringComparison.Ordinal)) throw new InvalidOperationException("KMA response UETR does not match the initiating UETR.");

            var status = data.GetValueOrDefault("status")?.ToString() ?? "Pending";
            // TRUTH-ADOPT: rail acceptance is a TransportAck fact only — never
            // beneficiary credit. Complete the deduped execution on evidence.
            await KmaUmaTruthGuards.RecordTransportAckAsync(request, uetr, paymentId, txHash ?? status, "KMA", ct);
            await KmaUmaTruthGuards.CompleteAsync(kmaExecutionId, txHash ?? status, ct);
            await _auditTrail.LogAsync("UnifiedAccountView.KMA.PaymentRouted", new { paymentId, request.Amount, request.Currency, txHash, status });
            return new KmaUmaPaymentResult(true, paymentId, "KMA", status, txHash, uetr, DateTime.UtcNow, null);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "UnifiedAccountView: KMA payment routing failed");
            // TRUTH-ADOPT: ambiguous rail outcome — mark indeterminate so
            // re-submission stays blocked until resolved with evidence.
            await KmaUmaTruthGuards.MarkIndeterminateAsync(kmaExecutionId, ct);
            return new KmaUmaPaymentResult(false, "", "KMA", "Failed", null, null, DateTime.UtcNow, ex.Message);
        }
    }

    public async Task<KmaUmaPaymentResult> RoutePaymentViaUmaAsync(KmaUmaPaymentRequest request, CancellationToken ct = default)
    {
        var uetr = UetrContract.RequireCanonical(request.Uetr, nameof(request.Uetr));
        // TRUTH-ADOPT: durable internal-outcome decision + payment-identity dedupe
        // before the UMA rail submission. Fail closed on any denial.
        var (umaDenial, umaExecutionId) = await KmaUmaTruthGuards.GateAsync(request, uetr, "UMA", ct);
        if (umaDenial != null) return umaDenial;
        _logger.LogInformation("UnifiedAccountView: Routing payment via UMA {Amount} {Currency} {Sender}->{Receiver}",
            request.Amount, request.Currency, request.SenderAddress, request.ReceiverAddress);
        try
        {
            var umaPaymentRequest = new UMAPaymentRequest
            {
                UETR = uetr,
                SenderUmaAddress = request.SenderAddress,
                ReceiverUmaAddress = request.ReceiverAddress,
                Amount = request.Amount,
                Currency = request.Currency,
                Reference = request.Reference ?? "",
                Purpose = $"UnifiedAccountView UMA Payment",
                RequiresTravelRule = request.Amount >= 1000m
            };

            var result = await _umaIntegrationService.CreatePaymentRequestAsync(umaPaymentRequest);
            if (!result.Success)
            {
                // TRUTH-ADOPT: payment request creation failed before any rail
                // submission — release the dedupe slot for a clean retry.
                await KmaUmaTruthGuards.DuplicateExecutions.MarkFailedAsync(umaExecutionId!, ct);
                return new KmaUmaPaymentResult(false, result.PaymentId, "UMA", result.Status, null, null, DateTime.UtcNow, result.ErrorMessage);
            }

            // Execute the payment
            var execution = new UMAPaymentExecution
            {
                UETR = uetr,
                PaymentId = result.PaymentId,
                ExecutionMethod = "KoreRouter",
                LickSignature = request.LickSignature,
                LickTimestamp = DateTime.UtcNow.ToString("O")
            };
            var execResult = await _umaIntegrationService.ProcessPaymentAsync(result.PaymentId, execution);
            var returnedUetr = UetrContract.RequireCanonical(execResult.UETR, "response.uetr");
            if (!string.Equals(returnedUetr, uetr, StringComparison.Ordinal)) throw new InvalidOperationException("UMA response UETR does not match the initiating UETR.");

            await _auditTrail.LogAsync("UnifiedAccountView.UMA.PaymentRouted", new { result.PaymentId, request.Amount, request.Currency, execResult.Status });
            if (execResult.Success)
            {
                // TRUTH-ADOPT: rail acceptance is a TransportAck fact only — never
                // beneficiary credit. Complete the deduped execution on evidence.
                await KmaUmaTruthGuards.RecordTransportAckAsync(request, uetr, result.PaymentId,
                    execResult.TransactionHash ?? execResult.Status, "UMA", ct);
                await KmaUmaTruthGuards.CompleteAsync(umaExecutionId, execResult.TransactionHash ?? execResult.Status, ct);
            }
            else
            {
                // TRUTH-ADOPT: rail rejected the execution — release the dedupe
                // slot; no evidence of acceptance exists.
                await KmaUmaTruthGuards.DuplicateExecutions.MarkFailedAsync(umaExecutionId!, ct);
            }
            return new KmaUmaPaymentResult(execResult.Success, execResult.PaymentId, "UMA", execResult.Status, execResult.TransactionHash, uetr, execResult.ProcessedAt, execResult.ErrorMessage);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "UnifiedAccountView: UMA payment routing failed");
            // TRUTH-ADOPT: ambiguous rail outcome — mark indeterminate so
            // re-submission stays blocked until resolved with evidence.
            await KmaUmaTruthGuards.MarkIndeterminateAsync(umaExecutionId, ct);
            return new KmaUmaPaymentResult(false, "", "UMA", "Failed", null, null, DateTime.UtcNow, ex.Message);
        }
    }

    public async Task<KmaUmaPaymentStatus> GetPaymentStatusAsync(string paymentId, CancellationToken ct = default)
    {
        _logger.LogInformation("UnifiedAccountView: Getting KMA/UMA payment status for {PaymentId}", paymentId);
        try
        {
            if (paymentId.StartsWith("KMA-"))
            {
                var response = await _kmaHttpClient.GetAsync($"{_kmaEndpoint}/transfers/{Uri.EscapeDataString(paymentId)}/status", ct);
                response.EnsureSuccessStatusCode();
                var data = await response.Content.ReadFromJsonAsync<Dictionary<string, object>>(cancellationToken: ct) ?? new();
                return new KmaUmaPaymentStatus(true, paymentId, "KMA",
                    data.GetValueOrDefault("status")?.ToString() ?? "Unknown",
                    DateTime.TryParse(data.GetValueOrDefault("settled_at")?.ToString(), out var sa) ? sa : null, null);
            }
            else
            {
                var status = await _umaIntegrationService.GetPaymentStatusAsync(paymentId);
                return new KmaUmaPaymentStatus(true, paymentId, "UMA", status.Status,
                    status.LastUpdated != default ? status.LastUpdated : null, null);
            }
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "UnifiedAccountView: Payment status check failed for {PaymentId}", paymentId);
            return new KmaUmaPaymentStatus(false, paymentId, "", "Unknown", null, ex.Message);
        }
    }

    #endregion

    #region Compliance & Health

    public async Task<KmaUmaComplianceResult> VerifyKmaUmaComplianceAsync(string address, decimal amount, string currency, CancellationToken ct = default)
    {
        _logger.LogInformation("UnifiedAccountView: Verifying KMA/UMA compliance for {Address} {Amount} {Currency}", address, amount, currency);
        try
        {
            var complianceRequest = new UMAComplianceRequest
            {
                SenderUmaAddress = address,
                ReceiverUmaAddress = "",
                Amount = amount,
                Currency = currency,
                TransactionPurpose = "UnifiedAccountView compliance verification"
            };
            var result = await _umaIntegrationService.VerifyComplianceAsync(complianceRequest);
            await _auditTrail.LogAsync("UnifiedAccountView.KmaUma.ComplianceVerified", new { address, amount, currency, result.IsCompliant });
            return new KmaUmaComplianceResult(true, address, result.IsCompliant, result.ComplianceStatus, result.Checks, null);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "UnifiedAccountView: KMA/UMA compliance verification failed");
            return new KmaUmaComplianceResult(false, address, false, "Error", new(), ex.Message);
        }
    }

    public async Task<KmaUmaHealthResult> GetKmaUmaHealthAsync(CancellationToken ct = default)
    {
        _logger.LogInformation("UnifiedAccountView: Checking KMA/UMA health");
        bool kmaHealthy = false, umaHealthy = false;
        try
        {
            var kmaResponse = await _kmaHttpClient.GetAsync($"{_kmaEndpoint}/health", ct);
            kmaHealthy = kmaResponse.IsSuccessStatusCode;
        }
        catch { /* KMA unreachable */ }

        try
        {
            var umaHealth = await _umaIntegrationService.GetModuleHealthAsync();
            umaHealthy = umaHealth.IsHealthy;
        }
        catch { /* UMA unreachable */ }

        return new KmaUmaHealthResult(kmaHealthy || umaHealthy, kmaHealthy, umaHealthy, _kmaEndpoint, _umaEndpoint, DateTime.UtcNow);
    }

    #endregion

    private static string GenerateSecureHex(int len) { var b = new byte[len / 2 + 1]; using var rng = RandomNumberGenerator.Create(); rng.GetBytes(b); return Convert.ToHexString(b)[..len].ToLowerInvariant(); }
}
