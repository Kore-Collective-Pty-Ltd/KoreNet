using Common.Fabric.Audit;
using Common.Fabric.Logging;
using Common.Fabric.Validation;
using Grpc.Net.Client;
using System.Net.Http.Json;
using System.Security.Cryptography;
using System.Text;

namespace Rails.Module.Services;

/// <summary>
/// PRODUCTION Rails Service — Version 7.7.7
/// Payment rails orchestration: SARB RTGS, PASA, SWIFT gpi, cross-border corridors
/// </summary>
public class RailsService : IRailsService, IDisposable
{
    private readonly ILogger<RailsService> _logger;
    private readonly IAuditTrail _auditTrail;
    private readonly IStructuredLogger _structuredLogger;
    private readonly IConfiguration _configuration;
    private readonly HttpClient _httpClient;
    private readonly string _fabricApiEndpoint;
    private readonly string _koreChainEndpoint;
    private readonly string _railExecEndpoint;
    private readonly GrpcChannel? _grpcChannel;

    public RailsService(ILogger<RailsService> logger, IAuditTrail auditTrail, IStructuredLogger structuredLogger,
        IConfiguration configuration, IHttpClientFactory httpClientFactory)
    {
        _logger = logger; _auditTrail = auditTrail; _structuredLogger = structuredLogger;
        _configuration = configuration; _httpClient = httpClientFactory.CreateClient("RailsService");
        _fabricApiEndpoint = configuration["FabricData:ApiEndpoint"] ?? Environment.GetEnvironmentVariable("FABRIC_DATA_API_ENDPOINT") ?? "https://fabric.korenet.cloud/api/v1";
        _koreChainEndpoint = configuration["KoreChain:ApiEndpoint"] ?? Environment.GetEnvironmentVariable("KORECHAIN_API_ENDPOINT") ?? "https://api.korenet.cloud/api/v1/korechain";
        // Real rail-execution surface: korenet-infrastructure-fastapi's
        // RailDispatcher (POST /api/v1/rails/{rtgs|pasa|swift}, camelCase
        // SwiftPaymentRequest contract). korechain-api only exposes anchor/
        // audit routes — it has no payment-exec surface.
        _railExecEndpoint = configuration["RailExec:ApiEndpoint"] ?? Environment.GetEnvironmentVariable("RAIL_EXEC_API_ENDPOINT") ?? "http://korenet-infrastructure-fastapi.default.svc.cluster.local:8000/api/v1";
        var grpcEndpoint = configuration["FabricData:GrpcEndpoint"] ?? Environment.GetEnvironmentVariable("FABRIC_DATA_GRPC_ENDPOINT") ?? "https://fabric.korenet.cloud:443";
        _grpcChannel = TryCreateGrpcChannel(grpcEndpoint, logger);
    }

    /// <summary>
    /// Builds the Fabric gRPC channel defensively. FABRIC_DATA_GRPC_ENDPOINT is set in-cluster
    /// as bare "host:port", which <see cref="GrpcChannel.ForAddress(string)"/> rejects because it
    /// has no scheme — so normalise to plaintext http:// first. The channel is optional, so a bad
    /// address must never fault this constructor and take down every consumer of IRailsService.
    /// </summary>
    private static GrpcChannel? TryCreateGrpcChannel(string endpoint, ILogger<RailsService> logger)
    {
        try
        {
            var address = endpoint.Contains("://", StringComparison.Ordinal) ? endpoint : $"http://{endpoint}";
            return GrpcChannel.ForAddress(address, new GrpcChannelOptions { HttpHandler = new SocketsHttpHandler { EnableMultipleHttp2Connections = true, PooledConnectionIdleTimeout = TimeSpan.FromMinutes(5) }, MaxReceiveMessageSize = 50 * 1024 * 1024 });
        }
        catch (Exception ex)
        {
            logger.LogWarning(ex, "Rails: could not create Fabric gRPC channel for {Endpoint}; continuing without it", endpoint);
            return null;
        }
    }

    public async Task<RailResult> InitiateRtgsPaymentAsync(RtgsPaymentRequest request, CancellationToken ct = default)
    {
        _logger.LogInformation("Rails: RTGS payment {Amount} {Currency} {SrcBic}->{DstBic}", request.Amount, request.Currency, request.SourceBankBic, request.DestinationBankBic);
        var paymentId = GenerateKoreId("RTGS");
        var uetr = UetrContract.RequireCanonical(request.Uetr, nameof(request.Uetr));
        var execPayload = new { uetr, sourceBankBic = request.SourceBankBic, destinationBankBic = request.DestinationBankBic, sourceAccountId = request.SourceAccountId, destinationAccountId = request.DestinationAccountId, amount = request.Amount, currency = request.Currency, reference = request.Reference, lickSignature = request.LickSignature };
        var execResponse = await PostRailExecAsync("/rails/rtgs", execPayload, ct);
        execResponse.EnsureSuccessStatusCode();
        var execResult = await execResponse.Content.ReadFromJsonAsync<Dictionary<string, object>>(cancellationToken: ct);
        var txHash = (execResult?.GetValueOrDefault("transaction_hash") ?? execResult?.GetValueOrDefault("paymentId") ?? execResult?.GetValueOrDefault("bankAck"))?.ToString();
        var status = execResult?.GetValueOrDefault("status")?.ToString() ?? "Pending";
        var persistPayload = new { entity_type = "rail_payment", entity_id = paymentId, data = new { payment_id = paymentId, rail_type = "RTGS", source_bank_bic = request.SourceBankBic, destination_bank_bic = request.DestinationBankBic, source_account_id = request.SourceAccountId, destination_account_id = request.DestinationAccountId, amount = request.Amount, currency = request.Currency, reference = request.Reference, uetr, status, tx_hash = txHash, created_at = DateTime.UtcNow.ToString("O") } };
        await _httpClient.PostAsJsonAsync($"{_fabricApiEndpoint}/entities", persistPayload, ct);
        await _auditTrail.LogAsync("Rails.RTGS.Initiated", new { paymentId, request.Amount, request.Currency, uetr, txHash, status });
        return new RailResult(true, paymentId, "RTGS", status, txHash, uetr, request.Amount, request.Currency, DateTime.UtcNow, null);
    }

    public async Task<RailResult> InitiatePasaPaymentAsync(PasaPaymentRequest request, CancellationToken ct = default)
    {
        _logger.LogInformation("Rails: PASA payment {Amount} {Currency} stream={Stream}", request.Amount, request.Currency, request.PaymentStream);
        var paymentId = GenerateKoreId("PASA");
        var uetr = UetrContract.RequireCanonical(request.Uetr, nameof(request.Uetr));
        var execPayload = new { uetr, sourceBankBic = request.SourceBankBic, destinationBankBic = request.DestinationBankBic, sourceAccountId = request.SourceAccountId, destinationAccountId = request.DestinationAccountId, amount = request.Amount, currency = request.Currency, reference = request.Reference, paymentStream = request.PaymentStream, lickSignature = request.LickSignature };
        var execResponse = await PostRailExecAsync("/rails/pasa", execPayload, ct);
        execResponse.EnsureSuccessStatusCode();
        var execResult = await execResponse.Content.ReadFromJsonAsync<Dictionary<string, object>>(cancellationToken: ct);
        var txHash = (execResult?.GetValueOrDefault("transaction_hash") ?? execResult?.GetValueOrDefault("paymentId") ?? execResult?.GetValueOrDefault("bankAck"))?.ToString();
        var status = execResult?.GetValueOrDefault("status")?.ToString() ?? "Pending";
        var persistPayload = new { entity_type = "rail_payment", entity_id = paymentId, data = new { payment_id = paymentId, rail_type = "PASA", source_bank_bic = request.SourceBankBic, destination_bank_bic = request.DestinationBankBic, amount = request.Amount, currency = request.Currency, reference = request.Reference, payment_stream = request.PaymentStream, uetr, status, tx_hash = txHash, created_at = DateTime.UtcNow.ToString("O") } };
        await _httpClient.PostAsJsonAsync($"{_fabricApiEndpoint}/entities", persistPayload, ct);
        await _auditTrail.LogAsync("Rails.PASA.Initiated", new { paymentId, request.Amount, request.Currency, request.PaymentStream, uetr, status });
        return new RailResult(true, paymentId, "PASA", status, txHash, uetr, request.Amount, request.Currency, DateTime.UtcNow, null);
    }

    public async Task<RailResult> InitiateSwiftPaymentAsync(SwiftPaymentRequest request, CancellationToken ct = default)
    {
        _logger.LogInformation("Rails: SWIFT {MessageType} payment {Amount} {Currency} {SrcBic}->{DstBic}", request.MessageType, request.Amount, request.Currency, request.SourceBankBic, request.DestinationBankBic);
        var paymentId = GenerateKoreId("SWF");
        var uetr = UetrContract.RequireCanonical(request.Uetr, nameof(request.Uetr));
        var execPayload = new { uetr, sourceBankBic = request.SourceBankBic, destinationBankBic = request.DestinationBankBic, sourceAccountId = request.SourceAccountId, destinationAccountId = request.DestinationAccountId, amount = request.Amount, currency = request.Currency, reference = request.Reference, messageType = request.MessageType, intermediaryBic = request.IntermediaryBic, lickSignature = request.LickSignature };
        var execResponse = await PostRailExecAsync("/rails/swift", execPayload, ct);
        execResponse.EnsureSuccessStatusCode();
        var execResult = await execResponse.Content.ReadFromJsonAsync<Dictionary<string, object>>(cancellationToken: ct);
        var txHash = (execResult?.GetValueOrDefault("transaction_hash") ?? execResult?.GetValueOrDefault("paymentId") ?? execResult?.GetValueOrDefault("bankAck"))?.ToString();
        var status = execResult?.GetValueOrDefault("status")?.ToString() ?? "Pending";
        var persistPayload = new { entity_type = "rail_payment", entity_id = paymentId, data = new { payment_id = paymentId, rail_type = "SWIFT", message_type = request.MessageType, source_bank_bic = request.SourceBankBic, destination_bank_bic = request.DestinationBankBic, amount = request.Amount, currency = request.Currency, reference = request.Reference, intermediary_bic = request.IntermediaryBic, uetr, status, tx_hash = txHash, created_at = DateTime.UtcNow.ToString("O") } };
        await _httpClient.PostAsJsonAsync($"{_fabricApiEndpoint}/entities", persistPayload, ct);
        await _auditTrail.LogAsync("Rails.SWIFT.Initiated", new { paymentId, request.MessageType, request.Amount, request.Currency, uetr, status });
        return new RailResult(true, paymentId, "SWIFT", status, txHash, uetr, request.Amount, request.Currency, DateTime.UtcNow, null);
    }

    public async Task<RailResult> InitiateCrossBorderPaymentAsync(CrossBorderPaymentRequest request, CancellationToken ct = default)
    {
        _logger.LogInformation("Rails: Cross-border {SrcCountry}->{DstCountry} {Amount} {SrcCur}->{DstCur}", request.SourceCountry, request.DestinationCountry, request.Amount, request.SourceCurrency, request.DestinationCurrency);
        var paymentId = GenerateKoreId("XBRD");
        var uetr = UetrContract.RequireCanonical(request.Uetr, nameof(request.Uetr));
        var corridor = await GetCorridorAsync(request.SourceCountry, request.DestinationCountry, ct);
        var preferredRail = corridor.Success ? corridor.PreferredRail : "SWIFT";
        var execPayload = new { operation = "cross_border_payment", payment_id = paymentId, source_country = request.SourceCountry, destination_country = request.DestinationCountry, source_bank_bic = request.SourceBankBic, destination_bank_bic = request.DestinationBankBic, amount = request.Amount, source_currency = request.SourceCurrency, destination_currency = request.DestinationCurrency, reference = request.Reference, rail = preferredRail, uetr, lick_signature = request.LickSignature };
        var execResponse = await _httpClient.PostAsJsonAsync($"{_koreChainEndpoint}/rails/cross-border", execPayload, ct);
        execResponse.EnsureSuccessStatusCode();
        var execResult = await execResponse.Content.ReadFromJsonAsync<Dictionary<string, object>>(cancellationToken: ct);
        var txHash = execResult?.GetValueOrDefault("transaction_hash")?.ToString();
        var status = execResult?.GetValueOrDefault("status")?.ToString() ?? "Pending";
        var persistPayload = new { entity_type = "rail_payment", entity_id = paymentId, data = new { payment_id = paymentId, rail_type = "CrossBorder", preferred_rail = preferredRail, source_country = request.SourceCountry, destination_country = request.DestinationCountry, source_bank_bic = request.SourceBankBic, destination_bank_bic = request.DestinationBankBic, amount = request.Amount, source_currency = request.SourceCurrency, destination_currency = request.DestinationCurrency, uetr, status, tx_hash = txHash, created_at = DateTime.UtcNow.ToString("O") } };
        await _httpClient.PostAsJsonAsync($"{_fabricApiEndpoint}/entities", persistPayload, ct);
        await _auditTrail.LogAsync("Rails.CrossBorder.Initiated", new { paymentId, request.SourceCountry, request.DestinationCountry, request.Amount, preferredRail, uetr, status });
        return new RailResult(true, paymentId, "CrossBorder", status, txHash, uetr, request.Amount, request.SourceCurrency, DateTime.UtcNow, null);
    }

    public async Task<RailResult> GetPaymentStatusAsync(string paymentId, CancellationToken ct = default)
    {
        var response = await _httpClient.GetAsync($"{_fabricApiEndpoint}/entities/rail_payment/{paymentId}", ct);
        if (!response.IsSuccessStatusCode) return new RailResult(false, paymentId, "", "NotFound", null, null, 0, "", DateTime.UtcNow, "Payment not found");
        var d = await response.Content.ReadFromJsonAsync<Dictionary<string, object>>(cancellationToken: ct);
        var uetr = UetrContract.RequireCanonical(d?.GetValueOrDefault("uetr")?.ToString(), "response.uetr");
        return new RailResult(true, paymentId, d?.GetValueOrDefault("rail_type")?.ToString() ?? "", d?.GetValueOrDefault("status")?.ToString() ?? "", d?.GetValueOrDefault("tx_hash")?.ToString(), uetr, decimal.TryParse(d?.GetValueOrDefault("amount")?.ToString(), out var a) ? a : 0, d?.GetValueOrDefault("currency")?.ToString() ?? "", DateTime.UtcNow, null);
    }

    public async Task<List<RailEntity>> QueryPaymentsAsync(RailQuery query, CancellationToken ct = default)
    {
        var qp = new List<string> { $"limit={query.Limit}" };
        if (!string.IsNullOrEmpty(query.RailType)) qp.Add($"rail_type={query.RailType}");
        if (!string.IsNullOrEmpty(query.Status)) qp.Add($"status={query.Status}");
        if (!string.IsNullOrEmpty(query.SourceBankBic)) qp.Add($"source_bank_bic={query.SourceBankBic}");
        if (!string.IsNullOrEmpty(query.DestinationBankBic)) qp.Add($"destination_bank_bic={query.DestinationBankBic}");
        var response = await _httpClient.GetAsync($"{_fabricApiEndpoint}/entities/rail_payment?{string.Join("&", qp)}", ct);
        response.EnsureSuccessStatusCode();
        var results = await response.Content.ReadFromJsonAsync<List<Dictionary<string, object>>>(cancellationToken: ct) ?? new();
        return results.Select(d => new RailEntity(d.GetValueOrDefault("payment_id")?.ToString() ?? "", d.GetValueOrDefault("rail_type")?.ToString() ?? "", d.GetValueOrDefault("source_bank_bic")?.ToString() ?? "", d.GetValueOrDefault("destination_bank_bic")?.ToString() ?? "", decimal.TryParse(d.GetValueOrDefault("amount")?.ToString(), out var amt) ? amt : 0, d.GetValueOrDefault("currency")?.ToString() ?? "", d.GetValueOrDefault("status")?.ToString() ?? "", d.GetValueOrDefault("uetr")?.ToString(), DateTime.UtcNow)).ToList();
    }

    public async Task<CorridorResult> GetCorridorAsync(string sourceCountry, string destinationCountry, CancellationToken ct = default)
    {
        var response = await _httpClient.GetAsync($"{_fabricApiEndpoint}/entities/payment_corridor?source_country={sourceCountry}&destination_country={destinationCountry}&limit=1", ct);
        if (!response.IsSuccessStatusCode) return new CorridorResult(true, sourceCountry, destinationCountry, new List<string> { "SWIFT" }, "SWIFT", null, null);
        var results = await response.Content.ReadFromJsonAsync<List<Dictionary<string, object>>>(cancellationToken: ct) ?? new();
        if (results.Count == 0) return new CorridorResult(true, sourceCountry, destinationCountry, new List<string> { "SWIFT" }, "SWIFT", null, null);
        var d = results[0];
        return new CorridorResult(true, sourceCountry, destinationCountry, new List<string> { "RTGS", "PASA", "SWIFT" }, d.GetValueOrDefault("preferred_rail")?.ToString() ?? "SWIFT", null, null);
    }

    public async Task<List<CorridorEntity>> GetAllCorridorsAsync(CancellationToken ct = default)
    {
        var response = await _httpClient.GetAsync($"{_fabricApiEndpoint}/entities/payment_corridor?limit=500", ct);
        response.EnsureSuccessStatusCode();
        var results = await response.Content.ReadFromJsonAsync<List<Dictionary<string, object>>>(cancellationToken: ct) ?? new();
        return results.Select(d => new CorridorEntity(d.GetValueOrDefault("corridor_id")?.ToString() ?? "", d.GetValueOrDefault("source_country")?.ToString() ?? "", d.GetValueOrDefault("destination_country")?.ToString() ?? "", new List<string> { "RTGS", "PASA", "SWIFT" }, d.GetValueOrDefault("preferred_rail")?.ToString() ?? "SWIFT", d.GetValueOrDefault("status")?.ToString() ?? "")).ToList();
    }

    public async Task<RailResult> SettlePaymentAsync(string paymentId, string lickSignature, CancellationToken ct = default)
    {
        _logger.LogInformation("Rails: Settling payment {PaymentId}", paymentId);
        var settlePayload = new { operation = "settle_payment", payment_id = paymentId, lick_signature = lickSignature };
        var response = await _httpClient.PostAsJsonAsync($"{_koreChainEndpoint}/rails/settle", settlePayload, ct);
        response.EnsureSuccessStatusCode();
        await _httpClient.PutAsJsonAsync($"{_fabricApiEndpoint}/entities/rail_payment/{paymentId}", new { updates = new { status = "Settled", settled_at = DateTime.UtcNow.ToString("O") } }, ct);
        await _auditTrail.LogAsync("Rails.Payment.Settled", new { paymentId });
        return new RailResult(true, paymentId, "", "Settled", null, null, 0, "", DateTime.UtcNow, null);
    }

    public async Task<RailResult> ReversePaymentAsync(string paymentId, string reason, string lickSignature, CancellationToken ct = default)
    {
        _logger.LogInformation("Rails: Reversing payment {PaymentId} reason={Reason}", paymentId, reason);
        var reversePayload = new { operation = "reverse_payment", payment_id = paymentId, reason, lick_signature = lickSignature };
        var response = await _httpClient.PostAsJsonAsync($"{_koreChainEndpoint}/rails/reverse", reversePayload, ct);
        response.EnsureSuccessStatusCode();
        await _httpClient.PutAsJsonAsync($"{_fabricApiEndpoint}/entities/rail_payment/{paymentId}", new { updates = new { status = "Reversed", reversal_reason = reason, reversed_at = DateTime.UtcNow.ToString("O") } }, ct);
        await _auditTrail.LogAsync("Rails.Payment.Reversed", new { paymentId, reason });
        return new RailResult(true, paymentId, "", "Reversed", null, null, 0, "", DateTime.UtcNow, null);
    }

    public async Task<RailHealthResult> GetRailHealthAsync(string railType, CancellationToken ct = default)
    {
        var response = await _httpClient.GetAsync($"{_koreChainEndpoint}/rails/health/{railType}", ct);
        if (!response.IsSuccessStatusCode) return new RailHealthResult(false, railType, "Unavailable", -1, DateTime.UtcNow, "Rail health check failed");
        var d = await response.Content.ReadFromJsonAsync<Dictionary<string, object>>(cancellationToken: ct);
        var state = d?.GetValueOrDefault("status")?.ToString() ?? "Operational";
        var latency = int.TryParse(d?.GetValueOrDefault("latency_ms")?.ToString(), out var lat) ? lat : 0;
        return new RailHealthResult(true, railType, state, latency, DateTime.UtcNow, null);
    }

    public async Task<bool> GetHealthAsync()
    {
        try
        {
            var response = await _httpClient.GetAsync($"{_koreChainEndpoint}/rails/health");
            return response.IsSuccessStatusCode;
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex, "Rails: health probe against KoreChain failed");
            return false;
        }
    }

    private string GenerateKoreId(string prefix) => $"{prefix}-{DateTime.UtcNow:yyyyMMddHHmmssffff}-{GenerateSecureHex(8)}";
    private static string GenerateSecureHex(int len) { var b = new byte[len / 2 + 1]; using var rng = RandomNumberGenerator.Create(); rng.GetBytes(b); return Convert.ToHexString(b)[..len].ToLowerInvariant(); }

    /// <summary>
    /// POST to the rail-exec surface (korenet-infrastructure-fastapi). That
    /// service authenticates via inbound LICK HMAC headers
    /// (x-lick-sig / x-lick-ts over canonical_body + "\n" + unix_ts), which
    /// grants the ops permission set incl. payment:create.
    /// </summary>
    private async Task<HttpResponseMessage> PostRailExecAsync(string path, object payload, CancellationToken ct)
    {
        var bodyJson = System.Text.Json.JsonSerializer.Serialize(payload);
        var request = new HttpRequestMessage(HttpMethod.Post, $"{_railExecEndpoint}{path}")
        {
            Content = new StringContent(bodyJson, Encoding.UTF8, "application/json")
        };
        var lickKey = Environment.GetEnvironmentVariable("LICK__HmacKey")
            ?? Environment.GetEnvironmentVariable("UNIVERSAL_LICK_HMAC_KEY")
            ?? Environment.GetEnvironmentVariable("KORE_LICK_HMAC_KEY")
            ?? Environment.GetEnvironmentVariable("LICK_HMAC_KEY");
        if (!string.IsNullOrEmpty(lickKey))
        {
            byte[] keyBytes;
            try { keyBytes = Convert.FromBase64String(lickKey); }
            catch (FormatException) { keyBytes = Encoding.UTF8.GetBytes(lickKey); }
            var ts = DateTimeOffset.UtcNow.ToUnixTimeSeconds().ToString();
            var canonical = Common.Fabric.Security.LickHmac.Canonicalize(bodyJson);
            var sig = Common.Fabric.Security.LickHmac.ComputeHexHmac(canonical, ts, keyBytes);
            request.Headers.TryAddWithoutValidation("x-lick-sig", sig);
            request.Headers.TryAddWithoutValidation("x-lick-ts", ts);
            request.Headers.TryAddWithoutValidation("x-lick-variant", "LICK-SOVEREIGN");
        }
        return await _httpClient.SendAsync(request, ct);
    }
    private string ComputeLickSignature(string msg) { var s = _configuration["LICK:HmacSecret"] ?? Environment.GetEnvironmentVariable("KORE_LICK_HMAC_KEY") ?? throw new InvalidOperationException("LICK HMAC secret not configured. Set LICK:HmacSecret in configuration or KORE_LICK_HMAC_KEY environment variable."); using var h = new HMACSHA256(Encoding.UTF8.GetBytes(s)); return Convert.ToHexString(h.ComputeHash(Encoding.UTF8.GetBytes(msg))).ToLowerInvariant(); }
    public void Dispose() => _grpcChannel?.Dispose();
}
