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

namespace Common.Fabric.Services.TreasuryCryptoPurchase
{
    public class TreasuryCryptoComplianceService : IComplianceService
    {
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
            _secretClient = new SecretClient(keyVaultUri, new DefaultAzureCredential());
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
    }
}
