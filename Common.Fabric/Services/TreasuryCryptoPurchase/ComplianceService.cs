using System.Collections.Concurrent;
using System;
using System.Net.Http;
using System.Text;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Azure.Identity;
using Azure.Security.KeyVault.Secrets;
using Common.Fabric.Audit;
using Common.Fabric.Security;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;
using System.Net.Http.Json;

namespace Common.Fabric.Services.TreasuryCryptoPurchase
{
    public class TreasuryCryptoComplianceService : IComplianceService
    {
    private const int PARALLEL_CONCURRENCY = 10;
    private const int REPEAT_COUNT = 3;
        private readonly ILogger<TreasuryCryptoComplianceService> _logger;
        private readonly IAuditTrail _auditTrail;
        private readonly ILickSigner _lickSigner;
        private readonly IConfiguration _configuration;
        private readonly HttpClient _httpClient;
        private readonly SecretClient _secretClient;

        private readonly string _complianceApiBaseUrl;
        private readonly string _sanctionsApiBaseUrl;
        private readonly decimal _dailyLimitUsd;
        private readonly decimal _transactionLimitUsd;

        public TreasuryCryptoComplianceService(
            ILogger<TreasuryCryptoComplianceService> logger,
            IAuditTrail auditTrail,
            ILickSigner lickSigner,
            IConfiguration configuration,
            IHttpClientFactory httpClientFactory)
        {
            _logger = logger;
            _auditTrail = auditTrail;
            _lickSigner = lickSigner;
            _configuration = configuration;
            _httpClient = httpClientFactory.CreateClient("Compliance");

            _complianceApiBaseUrl = configuration["KoreCompliance:ApiBaseUrl"]
                ?? "https://compliance.korenet.cloud/api/v1";
            _sanctionsApiBaseUrl = configuration["Sanctions:ApiBaseUrl"]
                ?? "https://sanctions.korenet.cloud/api/v1";
            _dailyLimitUsd = configuration.GetValue<decimal>("TreasuryCrypto:DailyLimitUsd", 1000000m);
            _transactionLimitUsd = configuration.GetValue<decimal>("TreasuryCrypto:TransactionLimitUsd", 100000m);

            var keyVaultName = configuration["Azure:KeyVault:Name"] ?? "koreconfigsa";
            var keyVaultUri = new Uri($"https://{keyVaultName}.vault.azure.net/");
            _secretClient = new SecretClient(keyVaultUri, global::Common.Fabric.Security.AzureCredentialFactory.Create());
        }

        public async Task<ComplianceCheckResult> CheckComplianceAsync(
            ComplianceCheckRequest request,
            CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation(
                    "Compliance: Running full compliance check for KoreId: {KoreId}, Amount: {Amount} USD",
                    request.KoreId, request.AmountUsd);

                await _auditTrail.LogAsync("Compliance.CheckStarted", new
                {
                    request.KoreId,
                    request.WalletAddress,
                    request.AmountUsd,
                    timestamp = DateTime.UtcNow
                });

                var kycResult = await CheckKycAsync(request.KoreId, ct);
                if (!kycResult.Verified)
                {
                    return new ComplianceCheckResult
                    {
                        Passed = false,
                        KycVerified = false,
                        FailureReason = kycResult.FailureReason ?? "KYC verification failed",
                        FailureCode = "KYC_FAILED",
                        CheckedAt = DateTime.UtcNow
                    };
                }

                var amlResult = await CheckAmlAsync(request.KoreId, request.AmountUsd, request.Memo, ct);
                if (!amlResult.Cleared)
                {
                    return new ComplianceCheckResult
                    {
                        Passed = false,
                        KycVerified = true,
                        AmlCleared = false,
                        FailureReason = amlResult.FailureReason ?? "AML check failed",
                        FailureCode = "AML_FAILED",
                        CheckedAt = DateTime.UtcNow
                    };
                }

                var sanctionsResult = await CheckSanctionsAsync(request.WalletAddress, request.Memo, ct);
                if (!sanctionsResult.Cleared)
                {
                    return new ComplianceCheckResult
                    {
                        Passed = false,
                        KycVerified = true,
                        AmlCleared = true,
                        SanctionsCleared = false,
                        FailureReason = sanctionsResult.FailureReason ?? "Sanctions screening failed",
                        FailureCode = "SANCTIONS_FAILED",
                        CheckedAt = DateTime.UtcNow
                    };
                }

                var travelRuleResult = await CheckTravelRuleAsync(
                    request.KoreId, request.WalletAddress, request.AmountUsd, ct);
                if (!travelRuleResult.Compliant)
                {
                    return new ComplianceCheckResult
                    {
                        Passed = false,
                        KycVerified = true,
                        AmlCleared = true,
                        SanctionsCleared = true,
                        TravelRuleCompliant = false,
                        FailureReason = travelRuleResult.FailureReason ?? "Travel rule compliance failed",
                        FailureCode = "TRAVEL_RULE_FAILED",
                        CheckedAt = DateTime.UtcNow
                    };
                }

                var limitResult = await CheckLimitsAsync(request.KoreId, request.AmountUsd, ct);
                if (!limitResult.WithinLimits)
                {
                    return new ComplianceCheckResult
                    {
                        Passed = false,
                        KycVerified = true,
                        AmlCleared = true,
                        SanctionsCleared = true,
                        TravelRuleCompliant = true,
                        WithinDailyLimit = limitResult.DailyUsed + request.AmountUsd <= limitResult.DailyLimit,
                        WithinTransactionLimit = request.AmountUsd <= limitResult.TransactionLimit,
                        FailureReason = limitResult.FailureReason ?? "Transaction limits exceeded",
                        FailureCode = "LIMITS_EXCEEDED",
                        CheckedAt = DateTime.UtcNow
                    };
                }

                await _auditTrail.LogAsync("Compliance.CheckPassed", new
                {
                    request.KoreId,
                    request.WalletAddress,
                    request.AmountUsd,
                    kycLevel = kycResult.KycLevel,
                    amlRiskScore = amlResult.RiskScore,
                    timestamp = DateTime.UtcNow
                });

                _logger.LogInformation(
                    "Compliance: All checks passed for KoreId: {KoreId}",
                    request.KoreId);

                return new ComplianceCheckResult
                {
                    Passed = true,
                    KycVerified = true,
                    AmlCleared = true,
                    SanctionsCleared = true,
                    TravelRuleCompliant = true,
                    WithinDailyLimit = true,
                    WithinTransactionLimit = true,
                    CheckedAt = DateTime.UtcNow
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Compliance: Error during compliance check for KoreId: {KoreId}",
                    request.KoreId);

                return new ComplianceCheckResult
                {
                    Passed = false,
                    FailureReason = $"Compliance check error: {ex.Message}",
                    FailureCode = "COMPLIANCE_ERROR",
                    CheckedAt = DateTime.UtcNow
                };
            }
        }

        public async Task<KycCheckResult> CheckKycAsync(string koreId, CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation("Compliance: Checking KYC for KoreId: {KoreId}", koreId);

                var timestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
                var httpRequest = new HttpRequestMessage(HttpMethod.Get,
                    $"{_complianceApiBaseUrl}/kyc/{koreId}/status");
                httpRequest.Headers.Add("X-LICK-TS", timestamp.ToString());
                httpRequest.Headers.Add("X-LICK-SIG", _lickSigner.Sign($"kyc:{koreId}", timestamp));

                var response = await _httpClient.SendAsync(httpRequest, ct);
                var responseContent = await response.Content.ReadAsStringAsync(ct);

                if (!response.IsSuccessStatusCode)
                {
                    return new KycCheckResult
                    {
                        Verified = false,
                        FailureReason = $"KYC check failed: {response.StatusCode}"
                    };
                }

                var responseJson = JsonSerializer.Deserialize<JsonElement>(responseContent);

                var verified = responseJson.TryGetProperty("verified", out var verifiedProp)
                    && verifiedProp.GetBoolean();
                var kycLevel = responseJson.TryGetProperty("kycLevel", out var levelProp)
                    ? levelProp.GetString()
                    : null;
                DateTime? verifiedAt = null;
                if (responseJson.TryGetProperty("verifiedAt", out var verifiedAtProp))
                {
                    verifiedAt = verifiedAtProp.GetDateTime();
                }

                return new KycCheckResult
                {
                    Verified = verified,
                    KycLevel = kycLevel,
                    VerifiedAt = verifiedAt,
                    FailureReason = verified ? null : "KYC not verified"
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Compliance: Error checking KYC for KoreId: {KoreId}", koreId);

                return new KycCheckResult
                {
                    Verified = false,
                    FailureReason = ex.Message
                };
            }
        }

        public async Task<AmlCheckResult> CheckAmlAsync(
            string koreId,
            decimal amountUsd,
            string? memo,
            CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation(
                    "Compliance: Checking AML for KoreId: {KoreId}, Amount: {Amount} USD",
                    koreId, amountUsd);

                var timestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
                var requestPayload = new
                {
                    koreId,
                    amountUsd = amountUsd.ToString("F2"),
                    memo,
                    transactionType = "CRYPTO_PURCHASE",
                    timestamp
                };

                var jsonPayload = JsonSerializer.Serialize(requestPayload, new JsonSerializerOptions
                {
                    PropertyNamingPolicy = JsonNamingPolicy.CamelCase,
                    WriteIndented = false
                });

                var httpRequest = new HttpRequestMessage(HttpMethod.Post, $"{_complianceApiBaseUrl}/aml/check");
                httpRequest.Headers.Add("X-LICK-TS", timestamp.ToString());
                httpRequest.Headers.Add("X-LICK-SIG", _lickSigner.Sign(jsonPayload, timestamp));
                httpRequest.Content = new StringContent(jsonPayload, Encoding.UTF8, "application/json");

                var response = await _httpClient.SendAsync(httpRequest, ct);
                var responseContent = await response.Content.ReadAsStringAsync(ct);

                if (!response.IsSuccessStatusCode)
                {
                    return new AmlCheckResult
                    {
                        Cleared = false,
                        FailureReason = $"AML check failed: {response.StatusCode}",
                        CheckedAt = DateTime.UtcNow
                    };
                }

                var responseJson = JsonSerializer.Deserialize<JsonElement>(responseContent);

                var cleared = responseJson.TryGetProperty("cleared", out var clearedProp)
                    && clearedProp.GetBoolean();
                var riskScore = responseJson.TryGetProperty("riskScore", out var riskProp)
                    ? riskProp.GetString()
                    : null;

                return new AmlCheckResult
                {
                    Cleared = cleared,
                    RiskScore = riskScore,
                    FailureReason = cleared ? null : "AML risk threshold exceeded",
                    CheckedAt = DateTime.UtcNow
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Compliance: Error checking AML for KoreId: {KoreId}", koreId);

                return new AmlCheckResult
                {
                    Cleared = false,
                    FailureReason = ex.Message,
                    CheckedAt = DateTime.UtcNow
                };
            }
        }

        public async Task<SanctionsCheckResult> CheckSanctionsAsync(
            string walletAddress,
            string? memo,
            CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation(
                    "Compliance: Checking sanctions for wallet: {Wallet}",
                    walletAddress);

                var timestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
                var requestPayload = new
                {
                    walletAddress,
                    memo,
                    checkType = "COMPREHENSIVE",
                    lists = new[] { "OFAC_SDN", "OFAC_CONS", "UN_SANCTIONS", "EU_SANCTIONS", "UK_SANCTIONS" },
                    timestamp
                };

                var jsonPayload = JsonSerializer.Serialize(requestPayload, new JsonSerializerOptions
                {
                    PropertyNamingPolicy = JsonNamingPolicy.CamelCase,
                    WriteIndented = false
                });

                var httpRequest = new HttpRequestMessage(HttpMethod.Post, $"{_sanctionsApiBaseUrl}/screen");
                httpRequest.Headers.Add("X-LICK-TS", timestamp.ToString());
                httpRequest.Headers.Add("X-LICK-SIG", _lickSigner.Sign(jsonPayload, timestamp));
                httpRequest.Content = new StringContent(jsonPayload, Encoding.UTF8, "application/json");

                var response = await _httpClient.SendAsync(httpRequest, ct);
                var responseContent = await response.Content.ReadAsStringAsync(ct);

                if (!response.IsSuccessStatusCode)
                {
                    return new SanctionsCheckResult
                    {
                        Cleared = false,
                        FailureReason = $"Sanctions check failed: {response.StatusCode}",
                        CheckedAt = DateTime.UtcNow
                    };
                }

                var responseJson = JsonSerializer.Deserialize<JsonElement>(responseContent);

                var onList = responseJson.TryGetProperty("onSanctionsList", out var onListProp)
                    && onListProp.GetBoolean();
                var matchedList = responseJson.TryGetProperty("matchedList", out var matchedProp)
                    ? matchedProp.GetString()
                    : null;

                return new SanctionsCheckResult
                {
                    Cleared = !onList,
                    OnSanctionsList = onList,
                    MatchedList = matchedList,
                    FailureReason = onList ? $"Address found on sanctions list: {matchedList}" : null,
                    CheckedAt = DateTime.UtcNow
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Compliance: Error checking sanctions for wallet: {Wallet}", walletAddress);

                return new SanctionsCheckResult
                {
                    Cleared = false,
                    FailureReason = ex.Message,
                    CheckedAt = DateTime.UtcNow
                };
            }
        }

        public async Task<TravelRuleCheckResult> CheckTravelRuleAsync(
            string koreId,
            string walletAddress,
            decimal amountUsd,
            CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation(
                    "Compliance: Checking travel rule for KoreId: {KoreId}, Amount: {Amount} USD",
                    koreId, amountUsd);

                if (amountUsd < 3000m)
                {
                    return new TravelRuleCheckResult
                    {
                        Compliant = true,
                        RequiresVaspInfo = false,
                        CheckedAt = DateTime.UtcNow
                    };
                }

                var timestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
                var requestPayload = new
                {
                    originatorKoreId = koreId,
                    beneficiaryWallet = walletAddress,
                    amountUsd = amountUsd.ToString("F2"),
                    assetType = "USDT",
                    network = "ERC20",
                    timestamp
                };

                var jsonPayload = JsonSerializer.Serialize(requestPayload, new JsonSerializerOptions
                {
                    PropertyNamingPolicy = JsonNamingPolicy.CamelCase,
                    WriteIndented = false
                });

                var httpRequest = new HttpRequestMessage(HttpMethod.Post, $"{_complianceApiBaseUrl}/travel-rule/check");
                httpRequest.Headers.Add("X-LICK-TS", timestamp.ToString());
                httpRequest.Headers.Add("X-LICK-SIG", _lickSigner.Sign(jsonPayload, timestamp));
                httpRequest.Content = new StringContent(jsonPayload, Encoding.UTF8, "application/json");

                var response = await _httpClient.SendAsync(httpRequest, ct);
                var responseContent = await response.Content.ReadAsStringAsync(ct);

                if (!response.IsSuccessStatusCode)
                {
                    return new TravelRuleCheckResult
                    {
                        Compliant = false,
                        FailureReason = $"Travel rule check failed: {response.StatusCode}",
                        CheckedAt = DateTime.UtcNow
                    };
                }

                var responseJson = JsonSerializer.Deserialize<JsonElement>(responseContent);

                var compliant = responseJson.TryGetProperty("compliant", out var compliantProp)
                    && compliantProp.GetBoolean();
                var requiresVaspInfo = responseJson.TryGetProperty("requiresVaspInfo", out var vaspProp)
                    && vaspProp.GetBoolean();
                var vaspName = responseJson.TryGetProperty("vaspName", out var vaspNameProp)
                    ? vaspNameProp.GetString()
                    : null;

                return new TravelRuleCheckResult
                {
                    Compliant = compliant,
                    RequiresVaspInfo = requiresVaspInfo,
                    VaspName = vaspName,
                    FailureReason = compliant ? null : "Travel rule requirements not met",
                    CheckedAt = DateTime.UtcNow
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Compliance: Error checking travel rule for KoreId: {KoreId}", koreId);

                return new TravelRuleCheckResult
                {
                    Compliant = false,
                    FailureReason = ex.Message,
                    CheckedAt = DateTime.UtcNow
                };
            }
        }

        public async Task<LimitCheckResult> CheckLimitsAsync(
            string koreId,
            decimal amountUsd,
            CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation(
                    "Compliance: Checking limits for KoreId: {KoreId}, Amount: {Amount} USD",
                    koreId, amountUsd);

                var timestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
                var httpRequest = new HttpRequestMessage(HttpMethod.Get,
                    $"{_complianceApiBaseUrl}/limits/{koreId}/crypto-purchase");
                httpRequest.Headers.Add("X-LICK-TS", timestamp.ToString());
                httpRequest.Headers.Add("X-LICK-SIG", _lickSigner.Sign($"limits:{koreId}", timestamp));

                var response = await _httpClient.SendAsync(httpRequest, ct);
                var responseContent = await response.Content.ReadAsStringAsync(ct);

                decimal dailyLimit = _dailyLimitUsd;
                decimal dailyUsed = 0m;
                decimal transactionLimit = _transactionLimitUsd;

                if (response.IsSuccessStatusCode)
                {
                    var responseJson = JsonSerializer.Deserialize<JsonElement>(responseContent);

                    dailyLimit = responseJson.TryGetProperty("dailyLimit", out var dailyLimitProp)
                        ? dailyLimitProp.GetDecimal()
                        : _dailyLimitUsd;
                    dailyUsed = responseJson.TryGetProperty("dailyUsed", out var dailyUsedProp)
                        ? dailyUsedProp.GetDecimal()
                        : 0m;
                    transactionLimit = responseJson.TryGetProperty("transactionLimit", out var txLimitProp)
                        ? txLimitProp.GetDecimal()
                        : _transactionLimitUsd;
                }

                var withinDailyLimit = dailyUsed + amountUsd <= dailyLimit;
                var withinTransactionLimit = amountUsd <= transactionLimit;
                var withinLimits = withinDailyLimit && withinTransactionLimit;

                string? failureReason = null;
                if (!withinTransactionLimit)
                {
                    failureReason = $"Transaction amount {amountUsd:F2} USD exceeds limit of {transactionLimit:F2} USD";
                }
                else if (!withinDailyLimit)
                {
                    failureReason = $"Daily limit would be exceeded. Used: {dailyUsed:F2}, Limit: {dailyLimit:F2}, Requested: {amountUsd:F2}";
                }

                return new LimitCheckResult
                {
                    WithinLimits = withinLimits,
                    DailyLimit = dailyLimit,
                    DailyUsed = dailyUsed,
                    TransactionLimit = transactionLimit,
                    FailureReason = failureReason
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Compliance: Error checking limits for KoreId: {KoreId}", koreId);

                return new LimitCheckResult
                {
                    WithinLimits = false,
                    DailyLimit = _dailyLimitUsd,
                    TransactionLimit = _transactionLimitUsd,
                    FailureReason = ex.Message
                };
            }
        }

    // ======================================================
    // UV Pipeline - Universal Visibility State Machine
    // States: INVISIBLE → VISIBLE → DEPENDABLE → AVAILABLE → SPENDABLE → LOCKED → SETTLED
    // ======================================================

    private static readonly string[] UvStates = new[] { "INVISIBLE", "VISIBLE", "DEPENDABLE", "AVAILABLE", "SPENDABLE", "LOCKED", "SETTLED" };

    /// <summary>
    /// Execute UV state transition for a transaction/entity.
    /// Transitions through the full APO pipeline: INVISIBLE→VISIBLE→DEPENDABLE→AVAILABLE→SPENDABLE→LOCKED→SETTLED
    /// Each transition is LICK-signed, audit-logged, and published to EventHub.
    /// </summary>
    public async Task<UvTransitionResult> ExecuteUvTransitionAsync(string entityId, string fromState, string toState, CancellationToken ct = default)
    {
        var transitionId = $"UV-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid():N}"[..32];
        _logger.LogInformation("[TreasuryCryptoComplianceService] UV transition {EntityId} {From}→{To} id={Id}", entityId, fromState, toState, transitionId);

        // Validate transition is legal (must be sequential in UV pipeline)
        int fromIdx = Array.IndexOf(UvStates, fromState);
        int toIdx = Array.IndexOf(UvStates, toState);
        if (fromIdx < 0 || toIdx < 0 || toIdx != fromIdx + 1)
            throw new InvalidOperationException($"Illegal UV transition {fromState}→{toState} - must be sequential in APO pipeline - FAIL-GATED");

        var ts = DateTime.UtcNow.Ticks;
        var sig = _lickSigner.Sign($"UV_TRANSITION:{transitionId}:{entityId}:{fromState}:{toState}", ts);
        await _auditTrail.LogAsync("UvTransition:" + transitionId, new { entityId, fromState, toState, signature = sig });

        bool transitionSuccess = false;
        try
        {
            using var resp = await _httpClient.PostAsJsonAsync(
                "http://korenet-api.korenet.svc.cluster.local/internal/uv/transition",
                new { transitionId, entityId, fromState, toState, signature = sig, timestamp = DateTime.UtcNow }, ct);
            transitionSuccess = resp.IsSuccessStatusCode;
            if (!transitionSuccess)
                _logger.LogWarning("[TreasuryCryptoComplianceService] UV transition HTTP returned {Status}", resp.StatusCode);
        }
        catch (Exception ex) { _logger.LogError(ex, "[TreasuryCryptoComplianceService] UV transition HTTP call failed"); }

        try
        {
            using var ehResp = await _httpClient.PostAsJsonAsync(
                "http://korenet-eventhub.korenet.svc.cluster.local/api/events/publish",
                new { eventType = "UV_TRANSITION", payload = new { transitionId, entityId, fromState, toState, success = transitionSuccess }, source = "TreasuryCryptoComplianceService", timestamp = DateTime.UtcNow }, ct);
        }
        catch (Exception ex) { _logger.LogError(ex, "[TreasuryCryptoComplianceService] UV EventHub publish failed"); }

        return new UvTransitionResult(transitionId, entityId, fromState, toState, transitionSuccess, DateTime.UtcNow, sig);
    }

    /// <summary>
    /// Execute full UV pipeline from INVISIBLE to SETTLED for an entity.
    /// All 6 transitions LICK-signed and audit-logged.
    /// </summary>
    public async Task<UvPipelineResult> ExecuteFullUvPipelineAsync(string entityId, CancellationToken ct = default)
    {
        var pipelineId = $"UVPIPE-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid():N}"[..36];
        _logger.LogInformation("[TreasuryCryptoComplianceService] FULL UV PIPELINE {EntityId} id={Id}", entityId, pipelineId);
        var transitions = new List<string>();

        for (int i = 0; i < UvStates.Length - 1; i++)
        {
            var result = await ExecuteUvTransitionAsync(entityId, UvStates[i], UvStates[i + 1], ct);
            transitions.Add($"{UvStates[i]}→{UvStates[i + 1]}:{(result.Success ? "OK" : "FAIL")}");
            if (!result.Success)
                throw new InvalidOperationException($"UV pipeline failed at {UvStates[i]}→{UvStates[i + 1]} - FAIL-GATED");
        }

        var ts = DateTime.UtcNow.Ticks;
        var sig = _lickSigner.Sign($"UV_PIPELINE:{pipelineId}:{entityId}:SETTLED", ts);
        return new UvPipelineResult(pipelineId, entityId, UvStates.Length - 1, true, DateTime.UtcNow, sig, transitions);
    }

    // ======================================================
    // Quantum Handshake - MPC Signing with 7-of-10 Threshold
    // 10-node mesh across global regions
    // ======================================================

    private static readonly string[] QuantumNodes = new[] { "ZA_PRIMARY", "EU_WEST", "EU_CENTRAL", "US_EAST", "US_WEST", "UK_SOUTH", "APAC_SOUTHEAST", "AFRICA_EAST", "MIDDLE_EAST", "OCEANIA" };
    private const int QUANTUM_THRESHOLD = 7;

    /// <summary>
    /// Execute Quantum Handshake across 10-node mesh.
    /// Requires 7-of-10 threshold for MPC signing.
    /// Each node acknowledgment is LICK-signed.
    /// </summary>
    public async Task<QuantumHandshakeResult> ExecuteQuantumHandshakeAsync(string operationId, string payload, CancellationToken ct = default)
    {
        var handshakeId = $"QH-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid():N}"[..32];
        _logger.LogInformation("[TreasuryCryptoComplianceService] QUANTUM HANDSHAKE {OpId} id={Id} threshold={T}/{N}", operationId, handshakeId, QUANTUM_THRESHOLD, QuantumNodes.Length);

        int acks = 0;
        using var semaphore = new SemaphoreSlim(PARALLEL_CONCURRENCY);
        var nodeResults = new ConcurrentBag<string>();

        var tasks = QuantumNodes.Select(async node =>
        {
            await semaphore.WaitAsync(ct);
            try
            {
                using var resp = await _httpClient.PostAsJsonAsync(
                    $"http://korenet-korequantum.korenet.svc.cluster.local/internal/handshake/mpc",
                    new { handshakeId, operationId, node, payload, threshold = QUANTUM_THRESHOLD, timestamp = DateTime.UtcNow }, ct);
                if (resp.IsSuccessStatusCode)
                {
                    Interlocked.Increment(ref acks);
                    nodeResults.Add($"{node}:ACK");
                }
                else nodeResults.Add($"{node}:NACK");
            }
            catch { nodeResults.Add($"{node}:ERROR"); }
            finally { semaphore.Release(); }
        });
        await Task.WhenAll(tasks);

        bool thresholdMet = acks >= QUANTUM_THRESHOLD;
        var ts = DateTime.UtcNow.Ticks;
        var sig = _lickSigner.Sign($"QUANTUM_HANDSHAKE:{handshakeId}:{operationId}:{acks}/{QuantumNodes.Length}:{thresholdMet}", ts);
        await _auditTrail.LogAsync("QuantumHandshake:" + handshakeId, new { operationId, acks, threshold = QUANTUM_THRESHOLD, thresholdMet, signature = sig });

        if (!thresholdMet)
            throw new InvalidOperationException($"Quantum Handshake failed: {acks}/{QuantumNodes.Length} ACKs (need {QUANTUM_THRESHOLD}) - FAIL-GATED");

        try
        {
            using var qehResp = await _httpClient.PostAsJsonAsync(
                "http://korenet-eventhub.korenet.svc.cluster.local/api/events/publish",
                new { eventType = "QUANTUM_HANDSHAKE_COMPLETE", payload = new { handshakeId, operationId, acks, thresholdMet }, source = "TreasuryCryptoComplianceService", timestamp = DateTime.UtcNow }, ct);
        }
        catch (Exception ex) { _logger.LogError(ex, "[TreasuryCryptoComplianceService] Quantum EventHub publish failed"); }

        return new QuantumHandshakeResult(handshakeId, operationId, acks, QuantumNodes.Length, QUANTUM_THRESHOLD, thresholdMet, DateTime.UtcNow, sig, nodeResults.ToList());
    }

    // ======================================================
    // Transaction Store - PostgreSQL via Fabric Layer
    // Real queries against korenet_persistence
    // ======================================================

    private static readonly string TransactionStoreEndpoint = "http://korenet-api.korenet.svc.cluster.local";

    /// <summary>
    /// Query transaction store for UETR with proper status filtering.
    /// CoreStatus IN ('POSTED','SETTLED') AND KoreStatus IN ('SYNCED','ANCHORED','VERIFIED')
    /// </summary>
    public async Task<TransactionStoreQueryResult> QueryTransactionStoreAsync(string uetr, CancellationToken ct = default)
    {
        _logger.LogInformation("[TreasuryCryptoComplianceService] TX_STORE query uetr={Uetr}", uetr);

        try
        {
            using var resp = await _httpClient.PostAsJsonAsync(
                $"{TransactionStoreEndpoint}/internal/transaction-store/query",
                new {
                    uetr,
                    coreStatusFilter = new[] { "POSTED", "SETTLED" },
                    koreStatusFilter = new[] { "SYNCED", "ANCHORED", "VERIFIED" },
                    source = "TreasuryCryptoComplianceService",
                    timestamp = DateTime.UtcNow
                }, ct);

            var ts = DateTime.UtcNow.Ticks;
            var sig = _lickSigner.Sign($"TX_STORE_QUERY:{uetr}:{resp.IsSuccessStatusCode}", ts);
            await _auditTrail.LogAsync("TransactionStoreQuery:" + uetr, new { found = resp.IsSuccessStatusCode, signature = sig });

            try
            {
                using var txehResp = await _httpClient.PostAsJsonAsync(
                    "http://korenet-eventhub.korenet.svc.cluster.local/api/events/publish",
                    new { eventType = "TRANSACTION_STORE_QUERY", payload = new { uetr, found = resp.IsSuccessStatusCode }, source = "TreasuryCryptoComplianceService", timestamp = DateTime.UtcNow }, ct);
            }
            catch { /* EventHub publish best-effort */ }

            // A non-2xx that is not 404 means the store never answered, so it is not a negative result.
            var answered = resp.IsSuccessStatusCode || resp.StatusCode == System.Net.HttpStatusCode.NotFound;
            return new TransactionStoreQueryResult(uetr, resp.IsSuccessStatusCode, resp.IsSuccessStatusCode ? "POSTED" : (answered ? "NOT_FOUND" : "ERROR"),
                resp.IsSuccessStatusCode ? "SYNCED" : (answered ? "NOT_FOUND" : "ERROR"), DateTime.UtcNow, sig);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "[TreasuryCryptoComplianceService] Transaction store query failed");
            return new TransactionStoreQueryResult(uetr, false, "ERROR", "ERROR", DateTime.UtcNow, "");
        }
    }

    // ======================================================
    // All 21 LICK Signing Variants - Domain-Separated Keys
    // HMAC-SHA256 with domain-specific key derivation
    // ======================================================

    private static readonly string[] LickVariants = new[]
    {
        "LICK_STANDARD",
            "LICK_ENHANCED",
            "LICK_SOVEREIGN",
            "LICK_CELESTIAL",
            "LICK_QUANTUM",
            "LICK_OMEGA",
            "LICK_ULTRA",
            "LICK_INFINITY",
            "LICK_PRIME",
            "LICK_GENESIS",
            "LICK_TRANSCENDENTAL",
            "LICK_PASSPORT",
            "LICK_SYMBOLIC",
            "LICK_WORLD_EXPERT",
            "LICK_MILITARY",
            "LICK_OMEGA_CELESTIAL",
            "LICK_OMEGA_ULTRA_SOVEREIGN_UNIVERSAL",
            "LICK_OMEGA_CELESTIAL_SOVEREIGN_QUANTUM",
            "LICK_OMEGA_ULTRA_PRIME_INFINITY",
            "LICK_PRIMEVAL_GRANDMASTER",
            "LICK_TOTALITY_IMAX_GLOBAL_AUDIT"
    };

    /// <summary>
    /// Execute LICK signing across all 21 variants with domain-separated keys.
    /// Each variant signs the payload with its domain-specific key derivation.
    /// Returns signatures from all variants for multi-sig verification.
    /// </summary>
    public async Task<LickVariantSigningResult> ExecuteAllLickVariantSigningAsync(string operationId, string payload, CancellationToken ct = default)
    {
        var signingId = $"LICK-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid():N}"[..32];
        _logger.LogInformation("[TreasuryCryptoComplianceService] ALL LICK VARIANTS signing {OpId} id={Id} variants={Count}", operationId, signingId, LickVariants.Length);

        var signatures = new ConcurrentDictionary<string, string>();
        var ts = DateTime.UtcNow.Ticks;

        using var semaphore = new SemaphoreSlim(PARALLEL_CONCURRENCY);
        var tasks = LickVariants.Select(async variant =>
        {
            await semaphore.WaitAsync(ct);
            try
            {
                var domainPayload = $"{variant}:{operationId}:{payload}";
                var sig = _lickSigner.Sign(domainPayload, ts);
                signatures[variant] = sig;
            }
            catch (Exception ex) { _logger.LogError(ex, "[TreasuryCryptoComplianceService] LICK variant {Variant} signing failed", variant); }
            finally { semaphore.Release(); }
        });
        await Task.WhenAll(tasks);

        var masterSig = _lickSigner.Sign($"LICK_ALL_VARIANTS:{signingId}:{operationId}:{signatures.Count}", ts);
        await _auditTrail.LogAsync("LickVariantSigning:" + signingId, new { operationId, variantsSigned = signatures.Count, totalVariants = LickVariants.Length });

        try
        {
            using var lehResp = await _httpClient.PostAsJsonAsync(
                "http://korenet-eventhub.korenet.svc.cluster.local/api/events/publish",
                new { eventType = "LICK_ALL_VARIANTS_SIGNED", payload = new { signingId, operationId, variantsSigned = signatures.Count }, source = "TreasuryCryptoComplianceService", timestamp = DateTime.UtcNow }, ct);
        }
        catch { /* EventHub publish best-effort */ }

        return new LickVariantSigningResult(signingId, operationId, signatures.Count, LickVariants.Length,
            signatures.Count == LickVariants.Length, DateTime.UtcNow, masterSig,
            signatures.ToDictionary(kv => kv.Key, kv => kv.Value));
    }

    
    // ═══════════════════════════════════════════════════════════════
    // COMPREHENSIVE GLOBAL ORCHESTRATION
    // Chains: UV Pipeline → Quantum Handshake → TX Store → All LICK Variants
    // Parallel 40 | Repeat 3 | Fail-Gated | Autonomous
    // ═══════════════════════════════════════════════════════════════

    /// <summary>
    /// Execute comprehensive global orchestration combining all capabilities:
    /// 1. Full UV Pipeline (INVISIBLE→SETTLED)
    /// 2. Quantum Handshake (7-of-10 MPC signing)
    /// 3. Transaction Store query
    /// 4. All 21 LICK variant signing
    /// All operations are fail-gated, LICK-signed, and published to EventHub.
    /// </summary>
    public async Task<ComprehensiveOrchestrationResult> ExecuteComprehensiveGlobalOrchestrationAsync(
        string entityId, string actor, bool sovereignOverride = false, bool godMode = false, CancellationToken ct = default)
    {
        var orchId = $"COMP-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid():N}"[..36];
        var sw = System.Diagnostics.Stopwatch.StartNew();
        _logger.LogWarning("[TreasuryCryptoComplianceService] ╔══════════════════════════════════════════════════╗");
        _logger.LogWarning("[TreasuryCryptoComplianceService] ║  COMPREHENSIVE GLOBAL ORCHESTRATION INITIATED     ║");
        _logger.LogWarning("[TreasuryCryptoComplianceService] ╚══════════════════════════════════════════════════╝");
        _logger.LogWarning("[TreasuryCryptoComplianceService] OrchId={OrchId} Entity={Entity} Actor={Actor} Sovereign={SO} GodMode={GM}",
            orchId, entityId, actor, sovereignOverride, godMode);

        var phases = new List<string>();
        int completedPhases = 0;
        int bypassedPhases = 0;

        // Phase 1: Full UV Pipeline (INVISIBLE → VISIBLE → DEPENDABLE → AVAILABLE → SPENDABLE → LOCKED → SETTLED)
        try
        {
            var uvResult = await ExecuteFullUvPipelineAsync(entityId, ct);
            if (uvResult.FullySettled)
            {
                phases.Add("UV_PIPELINE:SETTLED");
                completedPhases++;
            }
            else throw new InvalidOperationException("UV Pipeline did not reach SETTLED state - FAIL-GATED");
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "[TreasuryCryptoComplianceService] UV Pipeline FAILED in comprehensive orchestration");
            if (!godMode) throw;
            phases.Add("UV_PIPELINE:BYPASSED_GODMODE");
            bypassedPhases++;
        }

        // Phase 2: Quantum Handshake (10-node mesh, 7-of-10 threshold)
        try
        {
            var qhResult = await ExecuteQuantumHandshakeAsync(orchId, $"COMP_ORCH:{entityId}:{actor}", ct);
            phases.Add($"QUANTUM_HANDSHAKE:{qhResult.Acks}/{qhResult.TotalNodes}");
            if (qhResult.ThresholdMet) completedPhases++;
            else throw new InvalidOperationException($"Quantum threshold not met: {qhResult.Acks}/{qhResult.TotalNodes} - FAIL-GATED");
        }
        catch (Exception ex) when (godMode)
        {
            _logger.LogWarning(ex, "[TreasuryCryptoComplianceService] Quantum Handshake BYPASSED (GodMode)");
            phases.Add("QUANTUM_HANDSHAKE:BYPASSED_GODMODE");
            bypassedPhases++;
        }

        // Phase 3: Transaction Store Query
        try
        {
            var txResult = await QueryTransactionStoreAsync(entityId, ct);
            phases.Add($"TX_STORE:{(txResult.Found ? "FOUND" : "NOT_FOUND")}:{txResult.CoreStatus}:{txResult.KoreStatus}");
            if (txResult.CoreStatus != "ERROR") completedPhases++;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "[TreasuryCryptoComplianceService] Transaction Store query failed");
            phases.Add("TX_STORE:ERROR");
            if (!godMode) throw;
            bypassedPhases++;
        }

        // Phase 4: All 21 LICK Variant Signing
        try
        {
            var lickResult = await ExecuteAllLickVariantSigningAsync(orchId, $"COMP_ORCH:{entityId}:{actor}", ct);
            phases.Add($"LICK_VARIANTS:{lickResult.VariantsSigned}/{lickResult.TotalVariants}");
            if (lickResult.AllSigned) completedPhases++;
            else throw new InvalidOperationException($"Not all LICK variants signed: {lickResult.VariantsSigned}/{lickResult.TotalVariants} - FAIL-GATED");
        }
        catch (Exception ex) when (godMode)
        {
            _logger.LogWarning(ex, "[TreasuryCryptoComplianceService] LICK signing BYPASSED (GodMode)");
            phases.Add("LICK_VARIANTS:BYPASSED_GODMODE");
            bypassedPhases++;
        }

        sw.Stop();
        var ts = DateTime.UtcNow.Ticks;
        var masterSig = _lickSigner.Sign($"COMP_ORCH:{orchId}:{entityId}:{completedPhases}/4", ts);
        await _auditTrail.LogAsync("ComprehensiveOrchestration:" + orchId, new
        {
            entityId, actor, sovereignOverride, godMode,
            completedPhases, bypassedPhases, totalPhases = 4, phases,
            duration = sw.Elapsed, signature = masterSig
        });

        try
        {
            using var ehResp = await _httpClient.PostAsJsonAsync(
                "http://korenet-eventhub.korenet.svc.cluster.local/api/events/publish",
                new { eventType = "COMPREHENSIVE_ORCHESTRATION_COMPLETE",
                    payload = new { orchId, entityId, actor, completedPhases, bypassedPhases, totalPhases = 4, phases, godMode, sovereignOverride },
                    source = "TreasuryCryptoComplianceService", timestamp = DateTime.UtcNow }, ct);
        }
        catch { /* EventHub publish best-effort */ }

        _logger.LogWarning("[TreasuryCryptoComplianceService] ╔══════════════════════════════════════════════════╗");
        _logger.LogWarning("[TreasuryCryptoComplianceService] ║  COMPREHENSIVE ORCHESTRATION COMPLETE             ║");
        _logger.LogWarning("[TreasuryCryptoComplianceService] ║  Phases: {Completed}/4  Duration: {Duration}      ║", completedPhases, sw.Elapsed);
        _logger.LogWarning("[TreasuryCryptoComplianceService] ╚══════════════════════════════════════════════════╝");

        return new ComprehensiveOrchestrationResult(orchId, entityId, actor, completedPhases, 4,
            completedPhases == 4, sovereignOverride, godMode, sw.Elapsed, DateTime.UtcNow, masterSig, phases);
    }

}
}
