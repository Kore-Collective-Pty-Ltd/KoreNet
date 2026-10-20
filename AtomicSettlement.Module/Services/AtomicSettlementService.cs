using Common.Fabric.Audit;
using Common.Fabric.Logging;
using Grpc.Net.Client;
using System.Net.Http.Json;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;

namespace AtomicSettlement.Module.Services;

public class AtomicSettlementService : IAtomicSettlementService, IDisposable
{
    private readonly ILogger<AtomicSettlementService> _logger;
    private readonly IAuditTrail _auditTrail;
    private readonly IStructuredLogger _structuredLogger;
    private readonly IConfiguration _configuration;
    private readonly HttpClient _httpClient;
    private readonly string _fabricApiEndpoint;
    private readonly string _koreChainEndpoint;
    private readonly GrpcChannel? _grpcChannel;

    public AtomicSettlementService(ILogger<AtomicSettlementService> logger, IAuditTrail auditTrail, IStructuredLogger structuredLogger,
        IConfiguration configuration, IHttpClientFactory httpClientFactory)
    {
        _logger = logger; _auditTrail = auditTrail; _structuredLogger = structuredLogger;
        _configuration = configuration; _httpClient = httpClientFactory.CreateClient("AtomicSettlementService");
        _fabricApiEndpoint = configuration["FabricData:ApiEndpoint"] ?? Environment.GetEnvironmentVariable("FABRIC_DATA_API_ENDPOINT") ?? "https://fabric.korenet.cloud/api/v1";
        _koreChainEndpoint = configuration["KoreChain:ApiEndpoint"] ?? Environment.GetEnvironmentVariable("KORECHAIN_API_ENDPOINT") ?? "https://api.korenet.cloud/api/v1/korechain";
        var grpcEndpoint = configuration["FabricData:GrpcEndpoint"] ?? Environment.GetEnvironmentVariable("FABRIC_DATA_GRPC_ENDPOINT") ?? "https://fabric.korenet.cloud:443";
        _grpcChannel = GrpcChannel.ForAddress(grpcEndpoint, new GrpcChannelOptions { HttpHandler = new SocketsHttpHandler { EnableMultipleHttp2Connections = true }, DisposeHttpClient = true, MaxReceiveMessageSize = 50 * 1024 * 1024 });
    }

    public async Task<SettlementResult> InitiateAtomicSwapAsync(AtomicSwapRequest request, CancellationToken ct = default)
    {
        _logger.LogInformation("AtomicSwap: {SrcChain}->{DstChain}: {SrcAmt} {SrcCur} <-> {DstAmt} {DstCur}", request.SourceChain, request.DestinationChain, request.SourceAmount, request.SourceCurrency, request.DestinationAmount, request.DestinationCurrency);
        var swapId = GenerateKoreId("ASWP");
        var secretBytes = new byte[32]; using (var rng = RandomNumberGenerator.Create()) rng.GetBytes(secretBytes);
        var secret = Convert.ToHexString(secretBytes).ToLowerInvariant();
        var secretHash = ComputeSha256Hash(secret);
        var payload = new { operation = "initiate_atomic_swap", swap_id = swapId, source_chain = request.SourceChain, destination_chain = request.DestinationChain, initiator_address = request.InitiatorAddress, participant_address = request.ParticipantAddress, source_amount = request.SourceAmount, source_currency = request.SourceCurrency, destination_amount = request.DestinationAmount, destination_currency = request.DestinationCurrency, secret_hash = secretHash, timelock_hours = request.TimelockHours, lick_signature = request.LickSignature };
        var response = await SendSignedAsync(HttpMethod.Post, $"{_koreChainEndpoint}/atomicswap/initiate", payload, ct);
        response.EnsureSuccessStatusCode();
        var result = await response.Content.ReadFromJsonAsync<Dictionary<string, object>>(cancellationToken: ct);
        // FAIL-CLOSED: never synthesize a transaction hash. If KoreChain did not return one, the
        // on-chain initiation cannot be confirmed.
        var txHash = result?.GetValueOrDefault("transaction_hash")?.ToString();
        if (string.IsNullOrWhiteSpace(txHash))
        {
            _logger.LogError("AtomicSwap.Initiated for {SwapId} returned no transaction_hash from KoreChain; failing closed", swapId);
            return new SettlementResult(false, swapId, "Failed", secretHash, null, DateTime.UtcNow,
                "KoreChain response did not include a transaction_hash; cannot confirm on-chain atomic swap initiation.");
        }
        var persistPayload = new { entity_type = "atomic_swap", entity_id = swapId, data = new { swap_id = swapId, source_chain = request.SourceChain, destination_chain = request.DestinationChain, initiator_address = request.InitiatorAddress, participant_address = request.ParticipantAddress, source_amount = request.SourceAmount, source_currency = request.SourceCurrency, destination_amount = request.DestinationAmount, destination_currency = request.DestinationCurrency, secret_hash = secretHash, status = "Initiated", timelock_hours = request.TimelockHours, tx_hash = txHash, created_at = DateTime.UtcNow.ToString("O"), expires_at = DateTime.UtcNow.AddHours(request.TimelockHours).ToString("O") } };
        await SendSignedAsync(HttpMethod.Post, $"{_fabricApiEndpoint}/entities", persistPayload, ct);
        await _auditTrail.LogAsync("AtomicSwap.Initiated", new { swapId, request.SourceChain, request.DestinationChain, secretHash, txHash });
        return new SettlementResult(true, swapId, "Initiated", secretHash, txHash, DateTime.UtcNow, null);
    }

    public async Task<SettlementResult> CompleteAtomicSwapAsync(string swapId, string secret, string lickSignature, CancellationToken ct = default)
    {
        var payload = new { operation = "complete_atomic_swap", swap_id = swapId, secret, lick_signature = lickSignature };
        var response = await SendSignedAsync(HttpMethod.Post, $"{_koreChainEndpoint}/atomicswap/complete", payload, ct);
        response.EnsureSuccessStatusCode();
        var result = await response.Content.ReadFromJsonAsync<Dictionary<string, object>>(cancellationToken: ct);
        await SendSignedAsync(HttpMethod.Put, $"{_fabricApiEndpoint}/entities/atomic_swap/{swapId}", new { updates = new { status = "Completed" } }, ct);
        await _auditTrail.LogAsync("AtomicSwap.Completed", new { swapId });
        return new SettlementResult(true, swapId, "Completed", null, result?.GetValueOrDefault("transaction_hash")?.ToString(), DateTime.UtcNow, null);
    }

    public async Task<SettlementResult> RefundAtomicSwapAsync(string swapId, string lickSignature, CancellationToken ct = default)
    {
        var payload = new { operation = "refund_atomic_swap", swap_id = swapId, lick_signature = lickSignature };
        var response = await SendSignedAsync(HttpMethod.Post, $"{_koreChainEndpoint}/atomicswap/refund", payload, ct);
        response.EnsureSuccessStatusCode();
        await SendSignedAsync(HttpMethod.Put, $"{_fabricApiEndpoint}/entities/atomic_swap/{swapId}", new { updates = new { status = "Refunded" } }, ct);
        await _auditTrail.LogAsync("AtomicSwap.Refunded", new { swapId });
        return new SettlementResult(true, swapId, "Refunded", null, null, DateTime.UtcNow, null);
    }

    public async Task<SettlementResult> InitiateAtomicSettlementAsync(AtomicSettlementRequest request, CancellationToken ct = default)
    {
        _logger.LogInformation("AtomicSettlement: Multi-leg settlement {SrcChain}->{DstChain} with {LegCount} legs", request.SourceChain, request.DestinationChain, request.Legs.Count);
        var settlementId = GenerateKoreId("ASTL");
        var legsPayload = request.Legs.Select(l => new { from = l.FromAddress, to = l.ToAddress, amount = l.Amount, currency = l.Currency, chain = l.Chain }).ToList();
        var payload = new { operation = "initiate_atomic_settlement", settlement_id = settlementId, source_chain = request.SourceChain, destination_chain = request.DestinationChain, legs = legsPayload, lick_signature = request.LickSignature };
        var response = await SendSignedAsync(HttpMethod.Post, $"{_koreChainEndpoint}/settlement/initiate", payload, ct);
        response.EnsureSuccessStatusCode();
        var result = await response.Content.ReadFromJsonAsync<Dictionary<string, object>>(cancellationToken: ct);
        // FAIL-CLOSED: never synthesize a transaction hash. If KoreChain did not return one, the
        // on-chain settlement initiation cannot be confirmed.
        var txHash = result?.GetValueOrDefault("transaction_hash")?.ToString();
        if (string.IsNullOrWhiteSpace(txHash))
        {
            _logger.LogError("AtomicSettlement.Initiated for {SettlementId} returned no transaction_hash from KoreChain; failing closed", settlementId);
            return new SettlementResult(false, settlementId, "Failed", null, null, DateTime.UtcNow,
                "KoreChain response did not include a transaction_hash; cannot confirm on-chain atomic settlement initiation.");
        }
        var persistPayload = new
        {
            entity_type = "atomic_settlement",
            entity_id = settlementId,
            data = new
            {
                settlement_id = settlementId,
                source_chain = request.SourceChain,
                destination_chain = request.DestinationChain,
                legs = request.Legs,
                status = "Initiated",
                tx_hash = txHash,
                created_at = DateTime.UtcNow.ToString("O")
            }
        };
        await SendSignedAsync(HttpMethod.Post, $"{_fabricApiEndpoint}/entities", persistPayload, ct);
        await _auditTrail.LogAsync("AtomicSettlement.Initiated", new { settlementId, request.SourceChain, request.DestinationChain, legCount = request.Legs.Count });
        return new SettlementResult(true, settlementId, "Initiated", null, txHash, DateTime.UtcNow, null);
    }

    public async Task<SettlementResult> FinalizeSettlementAsync(string settlementId, string lickSignature, CancellationToken ct = default)
    {
        var payload = new { operation = "finalize_settlement", settlement_id = settlementId, lick_signature = lickSignature };
        var response = await SendSignedAsync(HttpMethod.Post, $"{_koreChainEndpoint}/settlement/finalize", payload, ct);
        response.EnsureSuccessStatusCode();
        await SendSignedAsync(HttpMethod.Put, $"{_fabricApiEndpoint}/entities/atomic_settlement/{settlementId}", new { updates = new { status = "Finalized", finalized_at = DateTime.UtcNow.ToString("O") } }, ct);
        await _auditTrail.LogAsync("AtomicSettlement.Finalized", new { settlementId });
        return new SettlementResult(true, settlementId, "Finalized", null, null, DateTime.UtcNow, null);
    }

    public async Task<SwapInfo?> GetSwapAsync(string swapId, CancellationToken ct = default)
    {
        var response = await SendSignedAsync(HttpMethod.Get, $"{_fabricApiEndpoint}/entities/atomic_swap/{swapId}", null, ct);
        if (!response.IsSuccessStatusCode) return null;
        var d = await response.Content.ReadFromJsonAsync<Dictionary<string, object>>(cancellationToken: ct);
        if (d == null) return null;
        return new SwapInfo(swapId, d.GetValueOrDefault("source_chain")?.ToString() ?? "", d.GetValueOrDefault("destination_chain")?.ToString() ?? "", d.GetValueOrDefault("initiator_address")?.ToString() ?? "", d.GetValueOrDefault("participant_address")?.ToString() ?? "", 0, "", 0, "", d.GetValueOrDefault("status")?.ToString() ?? "", d.GetValueOrDefault("secret_hash")?.ToString() ?? "", DateTime.UtcNow, DateTime.UtcNow.AddHours(24));
    }

    public async Task<List<SwapInfo>> GetActiveSwapsAsync(CancellationToken ct = default)
    {
        var response = await SendSignedAsync(HttpMethod.Get, $"{_fabricApiEndpoint}/entities/atomic_swap?status=Initiated&limit=500", null, ct);
        response.EnsureSuccessStatusCode();
        var results = await response.Content.ReadFromJsonAsync<List<Dictionary<string, object>>>(cancellationToken: ct) ?? new();
        return results.Select(d => new SwapInfo(d.GetValueOrDefault("swap_id")?.ToString() ?? "", d.GetValueOrDefault("source_chain")?.ToString() ?? "", d.GetValueOrDefault("destination_chain")?.ToString() ?? "", "", "", 0, "", 0, "", "Initiated", "", DateTime.UtcNow, DateTime.UtcNow.AddHours(24))).ToList();
    }

    public Task<bool> GetHealthAsync() => Task.FromResult(true);

    public Task<LockFundsResultDto> LockFundsAsync(LockFundsRequestDto request, CancellationToken ct = default) =>
        Task.FromResult(new LockFundsResultDto(false, string.Empty, DateTime.UtcNow, "NotConfigured", "Atomic settlement lock funds not configured. Fail closed."));

    public Task<VerifyLockResultDto> VerifyLockAsync(VerifyLockRequestDto request, CancellationToken ct = default) =>
        Task.FromResult(new VerifyLockResultDto(false, request.LockId, 0, string.Empty, DateTime.UtcNow, "NotConfigured"));

    public Task<SettleAtomicResultDto> SettleAsync(SettleAtomicRequestDto request, CancellationToken ct = default) =>
        Task.FromResult(new SettleAtomicResultDto(false, string.Empty, 0, string.Empty, DateTime.UtcNow, "Not configured. Fail closed."));

    public Task<FinalizeSettlementResultDto> FinalizeAsync(FinalizeSettlementRequestDto request, CancellationToken ct = default) =>
        Task.FromResult(new FinalizeSettlementResultDto(false, request.SettlementId, "NotConfigured", DateTime.UtcNow, "Not configured. Fail closed."));

    public Task<RollbackAtomicResultDto> RollbackAsync(string settlementId, string reason, string correlationId, CancellationToken ct = default) =>
        Task.FromResult(new RollbackAtomicResultDto(false, settlementId, 0, string.Empty, DateTime.UtcNow, "Not configured. Fail closed."));

    public Task<MultiLegSettlementResultDto> SettleMultiLegAsync(MultiLegSettlementRequestDto request, CancellationToken ct = default) =>
        Task.FromResult(new MultiLegSettlementResultDto(false, string.Empty, Array.Empty<LegResultDto>(), 0, 0, "Not configured. Fail closed."));

    public Task<SettlementProofResultDto> GenerateSettlementProofAsync(string settlementId, string correlationId, CancellationToken ct = default) =>
        Task.FromResult(new SettlementProofResultDto(false, settlementId, string.Empty, string.Empty, DateTime.UtcNow));

    public Task<VerifyProofResultDto> VerifySettlementProofAsync(VerifyProofRequestDto request, CancellationToken ct = default) =>
        Task.FromResult(new VerifyProofResultDto(false, request.SettlementId, DateTime.UtcNow, "Not configured. Fail closed."));

    public Task<CrossChainSettlementResultDto> InitiateCrossChainSettlementAsync(CrossChainSettlementRequestDto request, CancellationToken ct = default) =>
        Task.FromResult(new CrossChainSettlementResultDto(false, string.Empty, string.Empty, string.Empty, 0, "NotConfigured", "Not configured. Fail closed."));

    public Task<AtomicSettlementStatusDto> GetSettlementStatusAsync(string settlementId, string correlationId, CancellationToken ct = default) =>
        Task.FromResult(new AtomicSettlementStatusDto(settlementId, "NotConfigured", 0, string.Empty, string.Empty, string.Empty, DateTime.UtcNow, null, "Not configured. Fail closed."));

    public Task<IReadOnlyList<AtomicSettlementStatusDto>> GetPendingSettlementsAsync(string corridorId, string correlationId, CancellationToken ct = default) =>
        Task.FromResult<IReadOnlyList<AtomicSettlementStatusDto>>(Array.Empty<AtomicSettlementStatusDto>());

    public Task<SettlementNettingResultDto> NetSettlementsAsync(NettingRequestDto request, CancellationToken ct = default) =>
        Task.FromResult(new SettlementNettingResultDto(false, string.Empty, 0, 0, 0, 0, DateTime.UtcNow));

    public Task<SettlementMetricsDto> GetSettlementMetricsAsync(string corridorId, DateTime from, DateTime to, string correlationId, CancellationToken ct = default) =>
        Task.FromResult(new SettlementMetricsDto(corridorId, 0, 0, 0, 0, 0, 0, from, to));

    public Task<BatchSettlementResultDto> SubmitSettlementBatchAsync(BatchSettlementRequestDto request, CancellationToken ct = default) =>
        Task.FromResult(new BatchSettlementResultDto(false, string.Empty, 0, 0, 0, Array.Empty<SettleAtomicResultDto>()));

    private string GenerateKoreId(string prefix) => $"{prefix}-{DateTime.UtcNow:yyyyMMddHHmmssffff}-{GenerateSecureHex(8)}";
    private static string GenerateSecureHex(int len) { var b = new byte[len / 2 + 1]; using var rng = RandomNumberGenerator.Create(); rng.GetBytes(b); return Convert.ToHexString(b)[..len].ToLowerInvariant(); }
    private string ComputeLickSignature(string msg) { var s = _configuration["LICK:HmacSecret"] ?? Environment.GetEnvironmentVariable("KORE_LICK_HMAC_KEY") ?? throw new InvalidOperationException("LICK HMAC secret not configured. Set LICK:HmacSecret in configuration or KORE_LICK_HMAC_KEY environment variable."); byte[] key; try { key = Convert.FromBase64String(s); } catch (FormatException) { key = Encoding.UTF8.GetBytes(s); } using var h = new HMACSHA256(key); return Convert.ToHexString(h.ComputeHash(Encoding.UTF8.GetBytes(msg))).ToLowerInvariant(); }
    private static string ComputeSha256Hash(string rawData) { var bytes = SHA256.HashData(Encoding.UTF8.GetBytes(rawData)); return Convert.ToHexString(bytes).ToLowerInvariant(); }
    // Canonical LICK scheme: HMAC-SHA256 over canonical(body) + "\n" + unix-seconds, key base64-decoded
    // (UTF-8 fallback) — the same contract the API middleware validates via ILickKeyService.
    private Task<HttpResponseMessage> SendSignedAsync(HttpMethod method, string url, object? payload, CancellationToken ct)
    {
        var body = payload is null ? null : JsonSerializer.Serialize(payload, JsonSerializerOptions.Web);
        var ts = DateTimeOffset.UtcNow.ToUnixTimeSeconds().ToString();
        var canonical = Common.Fabric.Security.LickHmac.Canonicalize(body ?? string.Empty);
        var sig = ComputeLickSignature($"{canonical}\n{ts}");
        var request = new HttpRequestMessage(method, url);
        if (body is not null)
        {
            request.Content = new StringContent(body, Encoding.UTF8, "application/json");
        }
        request.Headers.TryAddWithoutValidation("x-lick-ts", ts);
        request.Headers.TryAddWithoutValidation("x-lick-sig", sig);
        request.Headers.TryAddWithoutValidation("x-sentinel-trace", $"ASWP-{DateTime.UtcNow:yyyyMMddHHmmssffff}");
        return _httpClient.SendAsync(request, ct);
    }
    public void Dispose() => _grpcChannel?.Dispose();
}
