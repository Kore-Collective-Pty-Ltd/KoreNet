using Common.Fabric.Audit;
using Common.Fabric.Logging;
using Common.Fabric.Security;
using KoreNet.Common.Security;
using System.Net.Http.Headers;
using System.Text.Json;
using Grpc.Net.Client;
using System.Net.Http.Json;
using System.Security.Cryptography;
using System.Text;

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
    private readonly ServiceTokenIssuer _serviceTokenIssuer;
    private readonly BankSidePresettlementService? _bankSide;

    public AtomicSettlementService(ILogger<AtomicSettlementService> logger, IAuditTrail auditTrail, IStructuredLogger structuredLogger,
        IConfiguration configuration, IHttpClientFactory httpClientFactory,
        BankSidePresettlementService? bankSide = null)
    {
        _logger = logger; _auditTrail = auditTrail; _structuredLogger = structuredLogger;
        _configuration = configuration; _httpClient = httpClientFactory.CreateClient("AtomicSettlementService");
        _serviceTokenIssuer = new ServiceTokenIssuer(configuration, "atomic-settlement-canonical", Array.Empty<string>());
        _bankSide = bankSide;
        _fabricApiEndpoint = configuration["FabricData:ApiEndpoint"] ?? Environment.GetEnvironmentVariable("FABRIC_DATA_API_ENDPOINT") ?? "https://fabric.korenet.cloud/api/v1";
        _koreChainEndpoint = configuration["KoreChain:ApiEndpoint"] ?? Environment.GetEnvironmentVariable("KORECHAIN_API_ENDPOINT") ?? "https://api.korenet.cloud/api/v1/korechain";
        var grpcEndpoint = configuration["FabricData:GrpcEndpoint"] ?? Environment.GetEnvironmentVariable("FABRIC_DATA_GRPC_ENDPOINT") ?? "https://fabric.korenet.cloud:443";
        _grpcChannel = GrpcChannel.ForAddress(grpcEndpoint, new GrpcChannelOptions { HttpHandler = new SocketsHttpHandler { EnableMultipleHttp2Connections = true }, DisposeHttpClient = true, MaxReceiveMessageSize = 50 * 1024 * 1024 });
    }

    public async Task<SettlementResult> InitiateAtomicSwapAsync(AtomicSwapRequest request, CancellationToken ct = default)
    {
        _logger.LogInformation("AtomicSwap: {SrcChain}->{DstChain}: {SrcAmt} {SrcCur} <-> {DstAmt} {DstCur}", request.SourceChain, request.DestinationChain, request.SourceAmount, request.SourceCurrency, request.DestinationAmount, request.DestinationCurrency);
        var swapId = GenerateKoreId("ASWP"); var secretBytes = new byte[32]; using (var rng = RandomNumberGenerator.Create()) rng.GetBytes(secretBytes);
        var secret = Convert.ToHexString(secretBytes).ToLowerInvariant();
        var secretHash = ComputeSha256Hash(secret);
        var payload = new { operation = "initiate_atomic_swap", swap_id = swapId, source_chain = request.SourceChain, destination_chain = request.DestinationChain, initiator_address = request.InitiatorAddress, participant_address = request.ParticipantAddress, source_amount = request.SourceAmount, source_currency = request.SourceCurrency, destination_amount = request.DestinationAmount, destination_currency = request.DestinationCurrency, secret_hash = secretHash, timelock_hours = request.TimelockHours, lick_signature = request.LickSignature };
        var response = await PostSignedAsync($"{_koreChainEndpoint}/atomicswap/initiate", payload, ct);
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
        await PostSignedAsync($"{_fabricApiEndpoint}/entities", persistPayload, ct);
        await _auditTrail.LogAsync("AtomicSwap.Initiated", new { swapId, request.SourceChain, request.DestinationChain, secretHash, txHash });
        return new SettlementResult(true, swapId, "Initiated", secretHash, txHash, DateTime.UtcNow, null);
    }

    public async Task<SettlementResult> CompleteAtomicSwapAsync(string swapId, string secret, string lickSignature, CancellationToken ct = default)
    {
        // Idempotency: a retried complete for the same swap must not re-execute.
        if (!ExecutionGuard.TryBegin($"atomicswap-complete:{swapId}", out var prior))
        {
            _logger.LogWarning("AtomicSwap.Complete duplicate blocked for {SwapId} (status {Status})", swapId, prior.Status);
            return new SettlementResult(true, swapId, prior.Status == "Completed" ? "Completed" : "CompletionPending", null, null, DateTime.UtcNow, null);
        }

        var payload = new { operation = "complete_atomic_swap", swap_id = swapId, secret, lick_signature = lickSignature };
        var response = await PostSignedAsync($"{_koreChainEndpoint}/atomicswap/complete", payload, ct);
        response.EnsureSuccessStatusCode();
        var result = await response.Content.ReadFromJsonAsync<Dictionary<string, object>>(cancellationToken: ct);

        // FAIL-CLOSED: a 2xx is a transport ack only. Completion requires evidence —
        // a completion transaction hash or an explicit terminal status from KoreChain.
        var txHash = result?.GetValueOrDefault("transaction_hash")?.ToString();
        var railStatus = result?.GetValueOrDefault("status")?.ToString();
        var confirmed = !string.IsNullOrWhiteSpace(txHash) || IsTerminalStatus(railStatus);
        if (!confirmed)
        {
            _logger.LogError("AtomicSwap.Complete for {SwapId} returned no completion evidence; failing closed", swapId);
            await PutSignedAsync($"{_fabricApiEndpoint}/entities/atomic_swap/{swapId}", new { updates = new { status = "CompletionUnconfirmed" } }, ct);
            await _auditTrail.LogAsync("AtomicSwap.CompleteUnconfirmed", new { swapId, Reason = "blocked: completion-evidence — KoreChain response carried neither a transaction hash nor a terminal status" });
            return new SettlementResult(false, swapId, "CompletionUnconfirmed", null, null, DateTime.UtcNow,
                "blocked: completion-evidence — KoreChain did not evidence swap completion; the swap is not claimed complete.");
        }

        await PutSignedAsync($"{_fabricApiEndpoint}/entities/atomic_swap/{swapId}", new { updates = new { status = "Completed" } }, ct);
        await _auditTrail.LogAsync("AtomicSwap.Completed", new { swapId, txHash, railStatus });
        ExecutionGuard.MarkCompleted($"atomicswap-complete:{swapId}");
        return new SettlementResult(true, swapId, "Completed", null, txHash, DateTime.UtcNow, null);
    }

    public async Task<SettlementResult> RefundAtomicSwapAsync(string swapId, string lickSignature, CancellationToken ct = default)
    {
        // Idempotency: a retried refund for the same swap must not re-execute.
        if (!ExecutionGuard.TryBegin($"atomicswap-refund:{swapId}", out var prior))
        {
            _logger.LogWarning("AtomicSwap.Refund duplicate blocked for {SwapId} (status {Status})", swapId, prior.Status);
            return new SettlementResult(true, swapId, prior.Status == "Completed" ? "Refunded" : "RefundPending", null, null, DateTime.UtcNow, null);
        }

        var payload = new { operation = "refund_atomic_swap", swap_id = swapId, lick_signature = lickSignature };
        var response = await PostSignedAsync($"{_koreChainEndpoint}/atomicswap/refund", payload, ct);
        response.EnsureSuccessStatusCode();
        var result = await response.Content.ReadFromJsonAsync<Dictionary<string, object>>(cancellationToken: ct);

        // FAIL-CLOSED: refund is claimed only on evidence (refund hash or terminal status).
        var txHash = result?.GetValueOrDefault("transaction_hash")?.ToString();
        var railStatus = result?.GetValueOrDefault("status")?.ToString();
        var confirmed = !string.IsNullOrWhiteSpace(txHash) || IsTerminalStatus(railStatus);
        if (!confirmed)
        {
            _logger.LogError("AtomicSwap.Refund for {SwapId} returned no refund evidence; failing closed", swapId);
            await PutSignedAsync($"{_fabricApiEndpoint}/entities/atomic_swap/{swapId}", new { updates = new { status = "RefundUnconfirmed" } }, ct);
            await _auditTrail.LogAsync("AtomicSwap.RefundUnconfirmed", new { swapId, Reason = "blocked: refund-evidence — KoreChain response carried neither a transaction hash nor a terminal status" });
            return new SettlementResult(false, swapId, "RefundUnconfirmed", null, null, DateTime.UtcNow,
                "blocked: refund-evidence — KoreChain did not evidence the refund; it is not claimed.");
        }

        await PutSignedAsync($"{_fabricApiEndpoint}/entities/atomic_swap/{swapId}", new { updates = new { status = "Refunded" } }, ct);
        await _auditTrail.LogAsync("AtomicSwap.Refunded", new { swapId, txHash, railStatus });
        ExecutionGuard.MarkCompleted($"atomicswap-refund:{swapId}");
        return new SettlementResult(true, swapId, "Refunded", null, txHash, DateTime.UtcNow, null);
    }

    public async Task<SettlementResult> InitiateAtomicSettlementAsync(AtomicSettlementRequest request, CancellationToken ct = default)
    {
        _logger.LogInformation("AtomicSettlement: Multi-leg settlement {SrcChain}->{DstChain} with {LegCount} legs", request.SourceChain, request.DestinationChain, request.Legs.Count);
        var settlementId = GenerateKoreId("ASTL"); var legsPayload = request.Legs.Select(l => new { from = l.FromAddress, to = l.ToAddress, amount = l.Amount, currency = l.Currency, chain = l.Chain }).ToList();

        // Bank-side settlement contract: every settlement is presettled from
        // the infinity facility onto the bank's own ledger BEFORE the on-chain
        // leg initiates. A presettlement failure is fail-closed — the atomic
        // settlement does not proceed unpresettled. If initiation then fails,
        // the presettlement is released (best-effort; DLT presettlements are
        // never auto-reversed).
        var presettled = false;
        if (_bankSide is not null)
        {
            var totalAmount = request.Legs.Sum(l => l.Amount);
            var currency = request.Legs.FirstOrDefault()?.Currency ?? string.Empty;
            await _bankSide.PresettleAsync(
                settlementId, settlementId, $"atomic-settlement-{settlementId}",
                totalAmount, currency, null, null, ct);
            presettled = true;
            await _auditTrail.LogAsync("AtomicSettlementPresettled", new
            {
                settlementId,
                sourceChain = request.SourceChain,
                destinationChain = request.DestinationChain,
                legCount = request.Legs.Count,
                timestamp = DateTime.UtcNow
            });
        }

        var payload = new { operation = "initiate_atomic_settlement", settlement_id = settlementId, source_chain = request.SourceChain, destination_chain = request.DestinationChain, legs = legsPayload, lick_signature = request.LickSignature };
        var response = await PostSignedAsync($"{_koreChainEndpoint}/settlement/initiate", payload, ct);
        if (!response.IsSuccessStatusCode && presettled && _bankSide is not null)
        {
            try
            {
                await _bankSide.ReleasePresettlementAsync(
                    settlementId, settlementId, $"atomic-settlement-{settlementId}",
                    request.Legs.Sum(l => l.Amount),
                    request.Legs.FirstOrDefault()?.Currency ?? string.Empty, null, ct);
            }
            catch (Exception releaseEx)
            {
                _logger.LogWarning(releaseEx, "presettlement release failed for {SettlementId} — treasury must reconcile manually", settlementId);
            }
        }
        response.EnsureSuccessStatusCode();
        var result = await response.Content.ReadFromJsonAsync<Dictionary<string, object>>(cancellationToken: ct);
        // FAIL-CLOSED: never synthesize a transaction hash. If KoreChain did not return one, the
        // on-chain settlement initiation cannot be confirmed.
        var txHash = result?.GetValueOrDefault("transaction_hash")?.ToString();
        if (string.IsNullOrWhiteSpace(txHash))
        {
            _logger.LogError("AtomicSettlement.Initiated for {SettlementId} returned no transaction_hash from KoreChain; failing closed", settlementId);
            if (presettled && _bankSide is not null)
            {
                try
                {
                    await _bankSide.ReleasePresettlementAsync(
                        settlementId, settlementId, $"atomic-settlement-{settlementId}",
                        request.Legs.Sum(l => l.Amount),
                        request.Legs.FirstOrDefault()?.Currency ?? string.Empty, null, ct);
                }
                catch (Exception releaseEx)
                {
                    _logger.LogWarning(releaseEx, "presettlement release failed for {SettlementId} — treasury must reconcile manually", settlementId);
                }
            }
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
        await PostSignedAsync($"{_fabricApiEndpoint}/entities", persistPayload, ct);
        await _auditTrail.LogAsync("AtomicSettlement.Initiated", new { settlementId, request.SourceChain, request.DestinationChain, legCount = request.Legs.Count });
        return new SettlementResult(true, settlementId, "Initiated", null, txHash, DateTime.UtcNow, null);
    }

    public async Task<SettlementResult> FinalizeSettlementAsync(string settlementId, string lickSignature, CancellationToken ct = default)
    {
        // Idempotency: a retried finalize for the same settlement must not re-execute.
        if (!ExecutionGuard.TryBegin($"atomicsettlement-finalize:{settlementId}", out var prior))
        {
            _logger.LogWarning("AtomicSettlement.Finalize duplicate blocked for {SettlementId} (status {Status})", settlementId, prior.Status);
            return new SettlementResult(true, settlementId, prior.Status == "Completed" ? "Finalized" : "FinalizePending", null, null, DateTime.UtcNow, null);
        }

        var payload = new { operation = "finalize_settlement", settlement_id = settlementId, lick_signature = lickSignature };
        var response = await PostSignedAsync($"{_koreChainEndpoint}/settlement/finalize", payload, ct);
        response.EnsureSuccessStatusCode();
        var result = await response.Content.ReadFromJsonAsync<Dictionary<string, object>>(cancellationToken: ct);

        // FAIL-CLOSED: "Finalized" requires evidence (finalization hash or terminal status).
        var txHash = result?.GetValueOrDefault("transaction_hash")?.ToString();
        var railStatus = result?.GetValueOrDefault("status")?.ToString();
        var confirmed = !string.IsNullOrWhiteSpace(txHash) || IsTerminalStatus(railStatus);
        if (!confirmed)
        {
            _logger.LogError("AtomicSettlement.Finalize for {SettlementId} returned no finalization evidence; failing closed", settlementId);
            await PutSignedAsync($"{_fabricApiEndpoint}/entities/atomic_settlement/{settlementId}", new { updates = new { status = "FinalizeUnconfirmed" } }, ct);
            await _auditTrail.LogAsync("AtomicSettlement.FinalizeUnconfirmed", new { settlementId, Reason = "blocked: finalization-evidence — KoreChain response carried neither a transaction hash nor a terminal status" });
            return new SettlementResult(false, settlementId, "FinalizeUnconfirmed", null, null, DateTime.UtcNow,
                "blocked: finalization-evidence — KoreChain did not evidence finalization; the settlement is not claimed final.");
        }

        await PutSignedAsync($"{_fabricApiEndpoint}/entities/atomic_settlement/{settlementId}", new { updates = new { status = "Finalized", finalized_at = DateTime.UtcNow.ToString("O") } }, ct);
        await _auditTrail.LogAsync("AtomicSettlement.Finalized", new { settlementId, txHash, railStatus });
        ExecutionGuard.MarkCompleted($"atomicsettlement-finalize:{settlementId}");
        return new SettlementResult(true, settlementId, "Finalized", null, txHash, DateTime.UtcNow, null);
    }

    public async Task<SwapInfo?> GetSwapAsync(string swapId, CancellationToken ct = default)
    {
        var response = await GetSignedAsync($"{_fabricApiEndpoint}/entities/atomic_swap/{swapId}", ct);
        if (!response.IsSuccessStatusCode) return null;
        var d = await response.Content.ReadFromJsonAsync<Dictionary<string, object>>(cancellationToken: ct);
        if (d == null) return null;
        return new SwapInfo(swapId, d.GetValueOrDefault("source_chain")?.ToString() ?? "", d.GetValueOrDefault("destination_chain")?.ToString() ?? "", d.GetValueOrDefault("initiator_address")?.ToString() ?? "", d.GetValueOrDefault("participant_address")?.ToString() ?? "", 0, "", 0, "", d.GetValueOrDefault("status")?.ToString() ?? "", d.GetValueOrDefault("secret_hash")?.ToString() ?? "", DateTime.UtcNow, DateTime.UtcNow.AddHours(24));
    }

    public async Task<List<SwapInfo>> GetActiveSwapsAsync(CancellationToken ct = default)
    {
        var response = await GetSignedAsync($"{_fabricApiEndpoint}/entities/atomic_swap?status=Initiated&limit=500", ct);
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

    // Process-wide idempotency guard: no second execution for the same payment identity.
    private static readonly Common.Fabric.SettlementTruth.ISettlementExecutionGuard ExecutionGuard =
        new Common.Fabric.SettlementTruth.InMemorySettlementExecutionGuard();

    private static bool IsTerminalStatus(string? status) =>
        !string.IsNullOrWhiteSpace(status)
        && (status.Equals("COMPLETED", StringComparison.OrdinalIgnoreCase)
            || status.Equals("SETTLED", StringComparison.OrdinalIgnoreCase)
            || status.Equals("FINALIZED", StringComparison.OrdinalIgnoreCase)
            || status.Equals("FINALISED", StringComparison.OrdinalIgnoreCase)
            || status.Equals("REFUNDED", StringComparison.OrdinalIgnoreCase));

    private string GenerateKoreId(string prefix) => $"{prefix}-{DateTime.UtcNow:yyyyMMddHHmmssffff}-{GenerateSecureHex(8)}";
    private static string GenerateSecureHex(int len) { var b = new byte[len / 2 + 1]; using var rng = RandomNumberGenerator.Create(); rng.GetBytes(b); return Convert.ToHexString(b)[..len].ToLowerInvariant(); }
    private static readonly JsonSerializerOptions SignedJsonOptions = new()
    {
        PropertyNamingPolicy = JsonNamingPolicy.CamelCase,
        WriteIndented = false,
    };

    private string ComputeLickSignature(string msg) { var s = _configuration["LICK:HmacSecret"] ?? Environment.GetEnvironmentVariable("KORE_LICK_HMAC_KEY") ?? throw new InvalidOperationException("LICK HMAC secret not configured. Set LICK:HmacSecret in configuration or KORE_LICK_HMAC_KEY environment variable."); using var h = new HMACSHA256(Encoding.UTF8.GetBytes(s)); return Convert.ToHexString(h.ComputeHash(Encoding.UTF8.GetBytes(msg))).ToLowerInvariant(); }
    private static string ComputeSha256Hash(string rawData) { var bytes = SHA256.HashData(Encoding.UTF8.GetBytes(rawData)); return Convert.ToHexString(bytes).ToLowerInvariant(); }

    // LICK validation canonicalizes the received body and verifies HMAC over
    // canonical + "\n" + timestamp. Signing only the timestamp (as the previous
    // shared-header implementation did) fails validation on every bodied POST.
    // Each request is therefore signed individually over its own canonical body.
    private HttpRequestMessage CreateSignedRequest(HttpMethod method, string url, object? payload)
    {
        var json = payload is null ? string.Empty : JsonSerializer.Serialize(payload, SignedJsonOptions);
        var canonical = LickHmac.Canonicalize(json);
        var ts = DateTimeOffset.UtcNow.ToUnixTimeSeconds().ToString();
        var sig = ComputeLickSignature(canonical + "\n" + ts);
        var request = new HttpRequestMessage(method, url);
        if (payload is not null)
            request.Content = new StringContent(json, Encoding.UTF8, "application/json");
        request.Headers.Add("x-lick-ts", ts);
        request.Headers.Add("x-lick-sig", sig);
        request.Headers.Add("x-sentinel-trace", $"ASWP-{DateTime.UtcNow:yyyyMMddHHmmssffff}");
        try
        {
            request.Headers.Authorization = new AuthenticationHeaderValue("Bearer", _serviceTokenIssuer.GetToken());
        }
        catch (InvalidOperationException ex)
        {
            _logger.LogWarning("Service token unavailable for canonical settlement call; proceeding LICK-only: {Reason}", ex.Message);
        }
        return request;
    }

    private Task<HttpResponseMessage> PostSignedAsync(string url, object payload, CancellationToken ct) =>
        _httpClient.SendAsync(CreateSignedRequest(HttpMethod.Post, url, payload), ct);

    private Task<HttpResponseMessage> PutSignedAsync(string url, object payload, CancellationToken ct) =>
        _httpClient.SendAsync(CreateSignedRequest(HttpMethod.Put, url, payload), ct);

    private Task<HttpResponseMessage> GetSignedAsync(string url, CancellationToken ct) =>
        _httpClient.SendAsync(CreateSignedRequest(HttpMethod.Get, url, null), ct);

    public void Dispose() => _grpcChannel?.Dispose();
}
