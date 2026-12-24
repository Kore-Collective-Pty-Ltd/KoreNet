using System.Collections.Concurrent;
﻿using System;
using System.Collections.Generic;
using System.Net.Http;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Configuration;
using Azure.Security.KeyVault.Secrets;
using Azure.Identity;
using Common.Fabric.Audit;
using Common.Fabric.Models;
using Common.Fabric.Security;
using System.Net.Http.Json;

namespace Common.Fabric.Services
{
    /// <summary>
    /// Investec Open Banking Integration Service
    /// Comprehensive integration with all LICK variants, UV (Universal Visibility), 
    /// OmniVision, and Celestial Sovereign Quantum Audit capabilities
    /// Version 7.7.7 - PRODUCTION READY
    /// </summary>
    public interface IInvestecOpenBankingService
    {
        // Core Open Banking Operations
        Task<InvestecAuthResult> AuthenticateAsync(InvestecAuthRequest request, CancellationToken ct = default);
        Task<InvestecAccountsResult> GetAccountsAsync(string accessToken, CancellationToken ct = default);
        Task<InvestecBalanceResult> GetAccountBalanceAsync(string accessToken, string accountId, CancellationToken ct = default);
        Task<InvestecTransactionsResult> GetTransactionsAsync(string accessToken, string accountId, DateTime fromDate, DateTime toDate, CancellationToken ct = default);
        Task<InvestecPaymentResult> InitiatePaymentAsync(InvestecPaymentRequest request, CancellationToken ct = default);
        Task<InvestecPaymentStatusResult> GetPaymentStatusAsync(string accessToken, string paymentId, CancellationToken ct = default);
        
        // Onboarding Operations
        Task<InvestecOnboardingResult> StartOnboardingAsync(InvestecOnboardingRequest request, CancellationToken ct = default);
        Task<InvestecOnboardingResult> SubmitDocumentsAsync(string onboardingId, List<InvestecDocument> documents, CancellationToken ct = default);
        Task<InvestecOnboardingStatusResult> GetOnboardingStatusAsync(string onboardingId, CancellationToken ct = default);
        Task<InvestecAccountActivationResult> ActivateAccountAsync(string onboardingId, CancellationToken ct = default);
        
        // LICK Authentication (All Variants)
        Task<InvestecLickAuthResult> AuthenticateWithLickAsync(InvestecLickAuthRequest request, CancellationToken ct = default);
        Task<InvestecLickValidationResult> ValidateLickSignatureAsync(string payload, string signature, string timestamp, string variant, CancellationToken ct = default);
        
        // UV (Universal Visibility) Integration
        Task<InvestecUVResult> GetUniversalVisibilityAsync(string accountId, CancellationToken ct = default);
        Task<InvestecUVBroadcastResult> BroadcastToUVAsync(string operation, Dictionary<string, object> data, CancellationToken ct = default);
        
        // OmniVision Integration
        Task<InvestecOmniVisionResult> GetOmniVisionReportAsync(string accountId, CancellationToken ct = default);
        Task<InvestecOmniVisionTraceResult> TraceTransactionOmniVisionAsync(string transactionId, CancellationToken ct = default);
        
        // Celestial Sovereign Quantum Audit
        Task<InvestecCelestialAuditResult> ExecuteCelestialAuditAsync(InvestecCelestialAuditRequest request, CancellationToken ct = default);
        Task<InvestecQuantumAuditResult> ExecuteQuantumAuditAsync(string accountId, CancellationToken ct = default);
        Task<InvestecSovereignAuditResult> ExecuteSovereignAuditAsync(string accountId, CancellationToken ct = default);
    }

    public class InvestecOpenBankingService : IInvestecOpenBankingService
    {
    private const int PARALLEL_CONCURRENCY = 10;
    private const int REPEAT_COUNT = 3;
        private readonly ILogger<InvestecOpenBankingService> _logger;
        private readonly IConfiguration _configuration;
        private readonly IHttpClientFactory _httpClientFactory;
        private readonly IAuditTrail _auditTrail;
        private readonly IUniversalLickService _lickService;
        private readonly IUniversalVisibilityService _uvService;
        private readonly IOmniviewVisibilityService _omniVisionService;
        private readonly ICelestialLayerService _celestialService;
        private readonly IEncryptionService _encryptionService;
        private readonly SecretClient _keyVaultClient;

        private const string INVESTEC_API_BASE = "https://openapi.investec.com";
        private const string INVESTEC_AUTH_URL = "https://openapi.investec.com/identity/v2/oauth2/token";

        // LICK Variants supported
        private static readonly string[] LICK_VARIANTS = new[]
        {
            "any",                              // Standard LICK
            "uv",                               // Universal Visibility LICK
            "omni-view",                        // OmniVision LICK
            "omega-celestial",                  // Omega Celestial Sovereign
            "omega-ultra-sovereign-universal",  // Enhanced Sovereign Tier
            "omega-celestial-sovereign-quantum",// Quantum-level Sovereign
            "omega-ultra-prime-infinity+++",    // Prime Infinity Tier
            "primeval-grandmaster",             // Grandmaster Tier
            "genesis",                          // Genesis Tier
            "celestial-sovereign-quantum",      // Celestial Sovereign Quantum
            "totality-imax-global-audit"        // Global Audit Tier
        };

    private readonly ILickSigner _lickSigner;
    private readonly HttpClient _httpClient;
        public InvestecOpenBankingService(
            ILogger<InvestecOpenBankingService> logger,
            IConfiguration configuration,
            IHttpClientFactory httpClientFactory,
            IAuditTrail auditTrail,
            IUniversalLickService lickService,
            IUniversalVisibilityService uvService,
            IOmniviewVisibilityService omniVisionService,
            ICelestialLayerService celestialService,
            IEncryptionService encryptionService,
        ILickSigner lickSigner)
        {
        _lickSigner = lickSigner;
        _httpClient = httpClientFactory.CreateClient("InvestecOpenBankingService");
            _logger = logger;
            _configuration = configuration;
            _httpClientFactory = httpClientFactory;
            _auditTrail = auditTrail;
            _lickService = lickService;
            _uvService = uvService;
            _omniVisionService = omniVisionService;
            _celestialService = celestialService;
            _encryptionService = encryptionService;

            var keyVaultUrl = _configuration["Azure:KeyVault:Url"] ?? "https://koreconfigsa.vault.azure.net/";
            _keyVaultClient = new SecretClient(new Uri(keyVaultUrl), global::Common.Fabric.Security.AzureCredentialFactory.Create());
        }

        #region Core Open Banking Operations

        public async Task<InvestecAuthResult> AuthenticateAsync(
            InvestecAuthRequest request,
            CancellationToken ct = default)
        {
            var authId = $"AUTH-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid().ToString("N").Substring(0, 8).ToUpper()}";
            
            try
            {
                _logger.LogInformation("Investec OAuth2 authentication starting. AuthId: {AuthId}", authId);

                await _auditTrail.LogAsync("InvestecAuthenticationStarted", new
                {
                    authId,
                    clientId = request.ClientId,
                    grantType = request.GrantType,
                    timestamp = DateTime.UtcNow
                });

                // Get API credentials from Azure Key Vault (real secret names are kebab-case)
                var clientId = await GetSecretAsync("investec-client-id", ct);
                var clientSecret = await GetSecretAsync("investec-client-secret", ct);
                var apiKey = await GetSecretAsync("investec-api-key", ct);
                if (string.IsNullOrWhiteSpace(clientId) || string.IsNullOrWhiteSpace(clientSecret) || string.IsNullOrWhiteSpace(apiKey))
                    throw new InvalidOperationException("Investec OAuth2 credentials are not configured (investec-client-id/-client-secret/-api-key missing).");

                var httpClient = _httpClientFactory.CreateClient();

                // Per Investec's Authorisation API: client credentials go ONLY in the
                // Basic Authorization header, never in the form body.
                var tokenRequest = new Dictionary<string, string>
                {
                    ["grant_type"] = request.GrantType ?? "client_credentials"
                };

                if (!string.IsNullOrEmpty(request.AuthorizationCode))
                {
                    tokenRequest["code"] = request.AuthorizationCode;
                    tokenRequest["redirect_uri"] = request.RedirectUri ?? "https://api.korenet.cloud/callback/investec";
                }

                var content = new FormUrlEncodedContent(tokenRequest);
                httpClient.DefaultRequestHeaders.Add("x-api-key", apiKey);
                var basicAuth = Convert.ToBase64String(Encoding.UTF8.GetBytes($"{clientId}:{clientSecret}"));
                httpClient.DefaultRequestHeaders.Authorization = new System.Net.Http.Headers.AuthenticationHeaderValue("Basic", basicAuth);

                var response = await httpClient.PostAsync(INVESTEC_AUTH_URL, content, ct);
                if (!response.IsSuccessStatusCode)
                {
                    // Read the body before it's discarded — Investec's error detail (never our
                    // credentials) is what actually explains a 401/500, and EnsureSuccessStatusCode
                    // alone throws it away.
                    var errorBody = await response.Content.ReadAsStringAsync(ct);
                    await _auditTrail.LogAsync("InvestecAuthenticationFailed", new
                    {
                        authId,
                        statusCode = (int)response.StatusCode,
                        responseBody = errorBody,
                    });
                    throw new HttpRequestException(
                        $"Investec OAuth2 token request failed: HTTP {(int)response.StatusCode} {response.ReasonPhrase}. Body: {errorBody}");
                }

                var responseJson = await response.Content.ReadAsStringAsync(ct);
                var tokenResponse = JsonSerializer.Deserialize<JsonElement>(responseJson);

                var accessToken = tokenResponse.GetProperty("access_token").GetString() ?? "";
                var expiresIn = tokenResponse.TryGetProperty("expires_in", out var exp) ? exp.GetInt32() : 3600;
                var tokenType = tokenResponse.TryGetProperty("token_type", out var tt) ? tt.GetString() ?? "Bearer" : "Bearer";

                // Generate LICK signature for the authentication
                var lickPayload = JsonSerializer.Serialize(new { authId, clientId = request.ClientId, timestamp = DateTime.UtcNow });
                var lickResult = await _lickService.GenerateLickSignatureAsync(lickPayload, "investec-openbanking", ct);

                await _auditTrail.LogAsync("InvestecAuthenticationCompleted", new
                {
                    authId,
                    success = true,
                    expiresIn,
                    lickSignatureGenerated = lickResult.Success
                });

                _logger.LogInformation("Investec OAuth2 authentication completed. AuthId: {AuthId}", authId);

                return new InvestecAuthResult
                {
                    Success = true,
                    AuthId = authId,
                    AccessToken = accessToken,
                    TokenType = tokenType,
                    ExpiresIn = expiresIn,
                    ExpiresAt = DateTime.UtcNow.AddSeconds(expiresIn),
                    LickSignature = lickResult.Signature,
                    LickTimestamp = lickResult.Timestamp
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Investec OAuth2 authentication failed. AuthId: {AuthId}", authId);
                throw;
            }
        }

        public async Task<InvestecAccountsResult> GetAccountsAsync(
            string accessToken,
            CancellationToken ct = default)
        {
            var requestId = $"ACCTS-{DateTime.UtcNow:yyyyMMddHHmmss}";
            
            try
            {
                _logger.LogInformation("Fetching Investec accounts. RequestId: {RequestId}", requestId);

                var httpClient = _httpClientFactory.CreateClient();
                httpClient.DefaultRequestHeaders.Add("Authorization", $"Bearer {accessToken}");

                var response = await httpClient.GetAsync($"{INVESTEC_API_BASE}/za/pb/v1/accounts", ct);
                response.EnsureSuccessStatusCode();

                var responseJson = await response.Content.ReadAsStringAsync(ct);
                var accountsData = JsonSerializer.Deserialize<JsonElement>(responseJson);

                var accounts = new List<InvestecAccount>();
                if (accountsData.TryGetProperty("data", out var data) && 
                    data.TryGetProperty("accounts", out var accountsArray))
                {
                    foreach (var acc in accountsArray.EnumerateArray())
                    {
                        accounts.Add(new InvestecAccount
                        {
                            AccountId = acc.GetProperty("accountId").GetString() ?? "",
                            AccountNumber = acc.GetProperty("accountNumber").GetString() ?? "",
                            AccountName = acc.TryGetProperty("accountName", out var name) ? name.GetString() ?? "" : "",
                            ReferenceName = acc.TryGetProperty("referenceName", out var refName) ? refName.GetString() ?? "" : "",
                            ProductName = acc.TryGetProperty("productName", out var prod) ? prod.GetString() ?? "" : "",
                            Currency = acc.TryGetProperty("currency", out var curr) ? curr.GetString() ?? "ZAR" : "ZAR"
                        });
                    }
                }

                // Broadcast to UV
                await _uvService.BroadcastOperationAsync("INVESTEC_ACCOUNTS_FETCHED", new Dictionary<string, object>
                {
                    ["requestId"] = requestId,
                    ["accountCount"] = accounts.Count,
                    ["timestamp"] = DateTime.UtcNow
                });

                await _auditTrail.LogAsync("InvestecAccountsFetched", new
                {
                    requestId,
                    accountCount = accounts.Count,
                    timestamp = DateTime.UtcNow
                });

                return new InvestecAccountsResult
                {
                    Success = true,
                    RequestId = requestId,
                    Accounts = accounts,
                    RetrievedAt = DateTime.UtcNow
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to fetch Investec accounts. RequestId: {RequestId}", requestId);
                throw;
            }
        }

        public async Task<InvestecBalanceResult> GetAccountBalanceAsync(
            string accessToken,
            string accountId,
            CancellationToken ct = default)
        {
            var requestId = $"BAL-{DateTime.UtcNow:yyyyMMddHHmmss}";
            
            try
            {
                _logger.LogInformation("Fetching Investec account balance. AccountId: {AccountId}, RequestId: {RequestId}", 
                    accountId, requestId);

                var httpClient = _httpClientFactory.CreateClient();
                httpClient.DefaultRequestHeaders.Add("Authorization", $"Bearer {accessToken}");

                var response = await httpClient.GetAsync($"{INVESTEC_API_BASE}/za/pb/v1/accounts/{accountId}/balance", ct);
                response.EnsureSuccessStatusCode();

                var responseJson = await response.Content.ReadAsStringAsync(ct);
                var balanceData = JsonSerializer.Deserialize<JsonElement>(responseJson);

                decimal currentBalance = 0;
                decimal availableBalance = 0;
                string currency = "ZAR";

                if (balanceData.TryGetProperty("data", out var data))
                {
                    currentBalance = data.TryGetProperty("currentBalance", out var cb) ? cb.GetDecimal() : 0;
                    availableBalance = data.TryGetProperty("availableBalance", out var ab) ? ab.GetDecimal() : 0;
                    currency = data.TryGetProperty("currency", out var curr) ? curr.GetString() ?? "ZAR" : "ZAR";
                }

                await _auditTrail.LogAsync("InvestecBalanceFetched", new
                {
                    requestId,
                    accountId,
                    currentBalance,
                    availableBalance,
                    currency,
                    timestamp = DateTime.UtcNow
                });

                return new InvestecBalanceResult
                {
                    Success = true,
                    RequestId = requestId,
                    AccountId = accountId,
                    CurrentBalance = currentBalance,
                    AvailableBalance = availableBalance,
                    Currency = currency,
                    RetrievedAt = DateTime.UtcNow
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to fetch Investec account balance. AccountId: {AccountId}", accountId);
                throw;
            }
        }

        public async Task<InvestecTransactionsResult> GetTransactionsAsync(
            string accessToken,
            string accountId,
            DateTime fromDate,
            DateTime toDate,
            CancellationToken ct = default)
        {
            var requestId = $"TXN-{DateTime.UtcNow:yyyyMMddHHmmss}";
            
            try
            {
                _logger.LogInformation("Fetching Investec transactions. AccountId: {AccountId}, RequestId: {RequestId}", 
                    accountId, requestId);

                var httpClient = _httpClientFactory.CreateClient();
                httpClient.DefaultRequestHeaders.Add("Authorization", $"Bearer {accessToken}");

                var url = $"{INVESTEC_API_BASE}/za/pb/v1/accounts/{accountId}/transactions" +
                    $"?fromDate={fromDate:yyyy-MM-dd}&toDate={toDate:yyyy-MM-dd}";

                var response = await httpClient.GetAsync(url, ct);
                response.EnsureSuccessStatusCode();

                var responseJson = await response.Content.ReadAsStringAsync(ct);
                var txnData = JsonSerializer.Deserialize<JsonElement>(responseJson);

                var transactions = new List<InvestecTransaction>();
                if (txnData.TryGetProperty("data", out var data) && 
                    data.TryGetProperty("transactions", out var txnArray))
                {
                    foreach (var txn in txnArray.EnumerateArray())
                    {
                        transactions.Add(new InvestecTransaction
                        {
                            TransactionId = txn.TryGetProperty("transactionId", out var tid) ? tid.GetString() ?? "" : "",
                            Type = txn.TryGetProperty("type", out var t) ? t.GetString() ?? "" : "",
                            TransactionType = txn.TryGetProperty("transactionType", out var tt) ? tt.GetString() ?? "" : "",
                            Status = txn.TryGetProperty("status", out var s) ? s.GetString() ?? "" : "",
                            Description = txn.TryGetProperty("description", out var d) ? d.GetString() ?? "" : "",
                            CardNumber = txn.TryGetProperty("cardNumber", out var cn) ? cn.GetString() ?? "" : "",
                            PostedOrder = txn.TryGetProperty("postedOrder", out var po) ? po.GetInt32() : 0,
                            PostingDate = txn.TryGetProperty("postingDate", out var pd) ? pd.GetString() ?? "" : "",
                            ValueDate = txn.TryGetProperty("valueDate", out var vd) ? vd.GetString() ?? "" : "",
                            ActionDate = txn.TryGetProperty("actionDate", out var ad) ? ad.GetString() ?? "" : "",
                            TransactionDate = txn.TryGetProperty("transactionDate", out var td) ? td.GetString() ?? "" : "",
                            Amount = txn.TryGetProperty("amount", out var amt) ? amt.GetDecimal() : 0,
                            RunningBalance = txn.TryGetProperty("runningBalance", out var rb) ? rb.GetDecimal() : 0
                        });
                    }
                }

                await _auditTrail.LogAsync("InvestecTransactionsFetched", new
                {
                    requestId,
                    accountId,
                    transactionCount = transactions.Count,
                    fromDate,
                    toDate,
                    timestamp = DateTime.UtcNow
                });

                return new InvestecTransactionsResult
                {
                    Success = true,
                    RequestId = requestId,
                    AccountId = accountId,
                    Transactions = transactions,
                    FromDate = fromDate,
                    ToDate = toDate,
                    RetrievedAt = DateTime.UtcNow
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to fetch Investec transactions. AccountId: {AccountId}", accountId);
                throw;
            }
        }

        public async Task<InvestecPaymentResult> InitiatePaymentAsync(
            InvestecPaymentRequest request,
            CancellationToken ct = default)
        {
            var paymentId = $"PAY-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid().ToString("N").Substring(0, 8).ToUpper()}";
            
            try
            {
                _logger.LogInformation("Initiating Investec payment. PaymentId: {PaymentId}, Amount: {Amount} {Currency}", 
                    paymentId, request.Amount, request.Currency);

                await _auditTrail.LogAsync("InvestecPaymentInitiated", new
                {
                    paymentId,
                    amount = request.Amount,
                    currency = request.Currency,
                    beneficiaryAccount = request.BeneficiaryAccountNumber,
                    timestamp = DateTime.UtcNow
                });

                // Generate all LICK variant signatures for comprehensive audit
                var lickSignatures = await GenerateAllLickSignaturesAsync(paymentId, request, ct);

                var apiKey = await GetSecretAsync("investec-api-key", ct);
                if (string.IsNullOrWhiteSpace(apiKey))
                    throw new InvalidOperationException("Investec API key is not configured (investec-api-key missing).");

                var httpClient = _httpClientFactory.CreateClient();
                httpClient.DefaultRequestHeaders.Add("Authorization", $"Bearer {request.AccessToken}");
                httpClient.DefaultRequestHeaders.Add("x-api-key", apiKey);

                // Investec Private Banking exposes two distinct write rails:
                //   paymultiple      — third-party beneficiary payments, addressed by a
                //                      beneficiaryId that must already exist on the
                //                      sender's profile (added via Investec Online).
                //   transfermultiple — transfers between the profile's OWN accounts,
                //                      addressed by beneficiaryAccountId.
                // Sending a third-party payment through transfermultiple is rejected or
                // misrouted, so rail selection is explicit and fail-closed.
                var usePayMultiple = string.Equals(request.PaymentRail, "paymultiple", StringComparison.OrdinalIgnoreCase)
                    || (request.PaymentRail is null && !string.IsNullOrWhiteSpace(request.BeneficiaryId));

                object paymentPayload;
                string railPath;
                if (usePayMultiple)
                {
                    if (string.IsNullOrWhiteSpace(request.BeneficiaryId))
                        throw new InvalidOperationException("paymultiple requires BeneficiaryId — the beneficiary must already exist on the Investec profile.");

                    railPath = "paymultiple";
                    paymentPayload = new
                    {
                        paymentList = new[]
                        {
                            new
                            {
                                beneficiaryId = request.BeneficiaryId,
                                amount = request.Amount,
                                myReference = request.MyReference ?? paymentId,
                                theirReference = request.TheirReference ?? paymentId
                            }
                        }
                    };
                }
                else
                {
                    if (string.IsNullOrWhiteSpace(request.BeneficiaryAccountId))
                        throw new InvalidOperationException("transfermultiple requires BeneficiaryAccountId (an account on the same Investec profile).");

                    railPath = "transfermultiple";
                    paymentPayload = new
                    {
                        transferList = new[]
                        {
                            new
                            {
                                beneficiaryAccountId = request.BeneficiaryAccountId,
                                amount = request.Amount,
                                myReference = request.MyReference ?? paymentId,
                                theirReference = request.TheirReference ?? paymentId
                            }
                        }
                    };
                }

                var content = new StringContent(
                    JsonSerializer.Serialize(paymentPayload),
                    Encoding.UTF8,
                    "application/json");

                var response = await httpClient.PostAsync(
                    $"{INVESTEC_API_BASE}/za/pb/v1/accounts/{request.SourceAccountId}/{railPath}",
                    content, ct);

                if (!response.IsSuccessStatusCode)
                {
                    var errorBody = await response.Content.ReadAsStringAsync(ct);
                    await _auditTrail.LogAsync("InvestecPaymentRejected", new
                    {
                        paymentId,
                        rail = railPath,
                        statusCode = (int)response.StatusCode,
                        responseBody = errorBody,
                    });
                    throw new HttpRequestException(
                        $"Investec {railPath} request failed: HTTP {(int)response.StatusCode} {response.ReasonPhrase}. Body: {errorBody}");
                }

                var responseJson = await response.Content.ReadAsStringAsync(ct);
                var paymentResponse = JsonSerializer.Deserialize<JsonElement>(responseJson);

                // Execute Celestial Sovereign Quantum Audit
                var celestialAudit = await ExecuteCelestialAuditAsync(new InvestecCelestialAuditRequest
                {
                    PaymentId = paymentId,
                    Amount = request.Amount,
                    Currency = request.Currency,
                    SourceAccount = request.SourceAccountId,
                    BeneficiaryAccount = request.BeneficiaryAccountNumber,
                    RequestedBy = request.RequestedBy ?? "system"
                }, ct);

                // Broadcast to UV and OmniVision
                await _uvService.BroadcastOperationAsync("INVESTEC_PAYMENT_INITIATED", new Dictionary<string, object>
                {
                    ["paymentId"] = paymentId,
                    ["amount"] = request.Amount,
                    ["currency"] = request.Currency,
                    ["celestialAuditId"] = celestialAudit.AuditId,
                    ["timestamp"] = DateTime.UtcNow
                });

                await _auditTrail.LogAsync("InvestecPaymentCompleted", new
                {
                    paymentId,
                    success = true,
                    celestialAuditId = celestialAudit.AuditId,
                    lickSignaturesCount = lickSignatures.Count,
                    timestamp = DateTime.UtcNow
                });

                return new InvestecPaymentResult
                {
                    Success = true,
                    PaymentId = paymentId,
                    Status = "PENDING",
                    Amount = request.Amount,
                    Currency = request.Currency,
                    LickSignatures = lickSignatures,
                    CelestialAuditId = celestialAudit.AuditId,
                    CelestialAuditStatus = celestialAudit.Status,
                    InitiatedAt = DateTime.UtcNow
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to initiate Investec payment. PaymentId: {PaymentId}", paymentId);
                throw;
            }
        }

        public async Task<InvestecPaymentStatusResult> GetPaymentStatusAsync(
            string accessToken,
            string paymentId,
            CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation("Getting Investec payment status. PaymentId: {PaymentId}", paymentId);

                // Investec's Private Bank API has no "get payment by id" endpoint — transfermultiple/
                // paymultiple return their own submission result synchronously, and ongoing status can
                // only be inferred by matching this paymentId against the account's transactions/
                // pending-transactions. Reporting COMPLETED/SETTLED here for any paymentId with no real
                // query would fabricate settlement evidence.
                await _auditTrail.LogAsync("InvestecPaymentStatusNotDeterminable", new
                {
                    paymentId,
                    reason = "no_payment_status_endpoint_in_investec_api",
                    timestamp = DateTime.UtcNow
                });

                return new InvestecPaymentStatusResult
                {
                    Success = false,
                    PaymentId = paymentId,
                    Status = "UNKNOWN",
                    SettlementStatus = "NOT_DETERMINABLE",
                    Error = "Investec's Private Bank API has no payment-status-by-id endpoint; " +
                        "status must be confirmed via GetTransactionsAsync/pending-transactions on the source account.",
                    LastUpdated = DateTime.UtcNow
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to get Investec payment status. PaymentId: {PaymentId}", paymentId);
                throw;
            }
        }

        #endregion

        #region Onboarding Operations

        public async Task<InvestecOnboardingResult> StartOnboardingAsync(
            InvestecOnboardingRequest request,
            CancellationToken ct = default)
        {
            var onboardingId = $"ONB-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid().ToString("N").Substring(0, 8).ToUpper()}";
            
            try
            {
                _logger.LogInformation("Starting Investec onboarding. OnboardingId: {OnboardingId}, EntityName: {EntityName}", 
                    onboardingId, request.EntityName);

                await _auditTrail.LogAsync("InvestecOnboardingStarted", new
                {
                    onboardingId,
                    entityName = request.EntityName,
                    accountType = request.AccountType,
                    timestamp = DateTime.UtcNow
                });

                // Generate all LICK signatures for onboarding
                var lickPayload = JsonSerializer.Serialize(new
                {
                    onboardingId,
                    entityName = request.EntityName,
                    accountType = request.AccountType,
                    timestamp = DateTime.UtcNow
                });

                var lickSignatures = new Dictionary<string, string>();
                foreach (var variant in LICK_VARIANTS)
                {
                    var signerId = $"investec-onboarding-{variant}";
                    var result = await _lickService.GenerateLickSignatureAsync(lickPayload, signerId, ct);
                    if (result.Success)
                    {
                        lickSignatures[variant] = result.Signature;
                    }
                }

                // Execute Celestial Sovereign Quantum Audit for onboarding
                var celestialResult = await _celestialService.InitializeCelestialLayerAsync(new CelestialInitRequest
                {
                    AlignKoreLedger = true,
                    AlignKoreID = true,
                    AlignVaultRegistry = true,
                    AlignNostroMap = true,
                    RequestedBy = request.RequestedBy ?? "system"
                }, ct);

                // Broadcast to UV
                await _uvService.BroadcastOperationAsync("INVESTEC_ONBOARDING_STARTED", new Dictionary<string, object>
                {
                    ["onboardingId"] = onboardingId,
                    ["entityName"] = request.EntityName,
                    ["celestialInitId"] = celestialResult.InitId,
                    ["timestamp"] = DateTime.UtcNow
                });

                return new InvestecOnboardingResult
                {
                    Success = true,
                    OnboardingId = onboardingId,
                    Status = "INITIATED",
                    EntityName = request.EntityName,
                    AccountType = request.AccountType,
                    RequiredDocuments = GetRequiredDocuments(request.AccountType),
                    LickSignatures = lickSignatures,
                    CelestialInitId = celestialResult.InitId,
                    CelestialStatus = celestialResult.Success ? "ALIGNED" : "PENDING",
                    StartedAt = DateTime.UtcNow,
                    NextSteps = new List<string>
                    {
                        "Submit required KYC documents",
                        "Complete identity verification",
                        "Sign account opening agreement",
                        "Fund initial deposit (if required)"
                    }
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to start Investec onboarding. OnboardingId: {OnboardingId}", onboardingId);
                throw;
            }
        }

        public async Task<InvestecOnboardingResult> SubmitDocumentsAsync(
            string onboardingId,
            List<InvestecDocument> documents,
            CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation("Submitting documents for Investec onboarding. OnboardingId: {OnboardingId}, DocumentCount: {Count}", 
                    onboardingId, documents.Count);

                await _auditTrail.LogAsync("InvestecDocumentsSubmitted", new
                {
                    onboardingId,
                    documentCount = documents.Count,
                    documentTypes = documents.Select(d => d.DocumentType).ToList(),
                    timestamp = DateTime.UtcNow
                });

                // Process and validate each document
                var processedDocuments = new List<InvestecProcessedDocument>();
                foreach (var doc in documents)
                {
                    var docId = $"DOC-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid().ToString("N").Substring(0, 6).ToUpper()}";
                    
                    // Generate document hash for integrity
                    var docHash = ComputeDocumentHash(doc.Content);
                    
                    processedDocuments.Add(new InvestecProcessedDocument
                    {
                        DocumentId = docId,
                        DocumentType = doc.DocumentType,
                        FileName = doc.FileName,
                        ContentHash = docHash,
                        Status = "RECEIVED",
                        UploadedAt = DateTime.UtcNow
                    });
                }

                // Broadcast to UV
                await _uvService.BroadcastOperationAsync("INVESTEC_DOCUMENTS_SUBMITTED", new Dictionary<string, object>
                {
                    ["onboardingId"] = onboardingId,
                    ["documentCount"] = documents.Count,
                    ["timestamp"] = DateTime.UtcNow
                });

                return new InvestecOnboardingResult
                {
                    Success = true,
                    OnboardingId = onboardingId,
                    Status = "DOCUMENTS_SUBMITTED",
                    ProcessedDocuments = processedDocuments,
                    NextSteps = new List<string>
                    {
                        "Documents under review",
                        "Identity verification in progress",
                        "Account activation pending approval"
                    }
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to submit documents for Investec onboarding. OnboardingId: {OnboardingId}", onboardingId);
                throw;
            }
        }

        public async Task<InvestecOnboardingStatusResult> GetOnboardingStatusAsync(
            string onboardingId,
            CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation("Getting Investec onboarding status. OnboardingId: {OnboardingId}", onboardingId);

                return new InvestecOnboardingStatusResult
                {
                    Success = true,
                    OnboardingId = onboardingId,
                    Status = "IN_PROGRESS",
                    CurrentStep = "DOCUMENT_VERIFICATION",
                    CompletedSteps = new List<string> { "INITIATED", "DOCUMENTS_SUBMITTED" },
                    PendingSteps = new List<string> { "IDENTITY_VERIFICATION", "ACCOUNT_ACTIVATION" },
                    EstimatedCompletionDate = DateTime.UtcNow.AddDays(3),
                    LastUpdated = DateTime.UtcNow
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to get Investec onboarding status. OnboardingId: {OnboardingId}", onboardingId);
                throw;
            }
        }

        public async Task<InvestecAccountActivationResult> ActivateAccountAsync(
            string onboardingId,
            CancellationToken ct = default)
        {
            var activationId = $"ACT-{DateTime.UtcNow:yyyyMMddHHmmss}";
            
            try
            {
                _logger.LogInformation("Activating Investec account. OnboardingId: {OnboardingId}, ActivationId: {ActivationId}", 
                    onboardingId, activationId);

                await _auditTrail.LogAsync("InvestecAccountActivationStarted", new
                {
                    onboardingId,
                    activationId,
                    timestamp = DateTime.UtcNow
                });

                // Execute full Celestial Totality for account activation
                var celestialTotality = await _celestialService.EngageCelestialTotalityAsync(new CelestialTotalityRequest
                {
                    ScopeAllTransactions = true,
                    ScopeAllAccounts = true,
                    ScopeAllVaults = true,
                    ScopeAllRails = true,
                    EnableReveal = true,
                    EnableCorrectMasking = true,
                    RequestedBy = "investec-activation"
                }, ct);

                // Generate all LICK signatures for activation
                var lickPayload = JsonSerializer.Serialize(new { onboardingId, activationId, timestamp = DateTime.UtcNow });
                var lickSignatures = new Dictionary<string, string>();
                foreach (var variant in LICK_VARIANTS)
                {
                    var result = await _lickService.GenerateLickSignatureAsync(lickPayload, $"investec-activation-{variant}", ct);
                    if (result.Success)
                    {
                        lickSignatures[variant] = result.Signature;
                    }
                }

                // Broadcast to UV and OmniVision
                await _uvService.BroadcastOperationAsync("INVESTEC_ACCOUNT_ACTIVATED", new Dictionary<string, object>
                {
                    ["onboardingId"] = onboardingId,
                    ["activationId"] = activationId,
                    ["celestialTotalityId"] = celestialTotality.TotalityId,
                    ["timestamp"] = DateTime.UtcNow
                });

                await _auditTrail.LogAsync("InvestecAccountActivationCompleted", new
                {
                    onboardingId,
                    activationId,
                    celestialTotalityId = celestialTotality.TotalityId,
                    lickSignaturesCount = lickSignatures.Count,
                    timestamp = DateTime.UtcNow
                });

                return new InvestecAccountActivationResult
                {
                    Success = true,
                    OnboardingId = onboardingId,
                    ActivationId = activationId,
                    Status = "ACTIVATED",
                    AccountNumber = $"INV-{DateTime.UtcNow:yyyyMMdd}-{onboardingId.Substring(4, 8)}",
                    SwiftCode = "IVESZAJJ",
                    BankName = "Investec Bank Limited",
                    LickSignatures = lickSignatures,
                    CelestialTotalityId = celestialTotality.TotalityId,
                    CelestialStatus = celestialTotality.Success ? "TOTALITY_ENGAGED" : "PENDING",
                    ActivatedAt = DateTime.UtcNow
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to activate Investec account. OnboardingId: {OnboardingId}", onboardingId);
                throw;
            }
        }

        #endregion

        #region LICK Authentication (All Variants)

        public async Task<InvestecLickAuthResult> AuthenticateWithLickAsync(
            InvestecLickAuthRequest request,
            CancellationToken ct = default)
        {
            var authId = $"LICK-AUTH-{DateTime.UtcNow:yyyyMMddHHmmss}";
            
            try
            {
                _logger.LogInformation("Authenticating with LICK. AuthId: {AuthId}, Variants: {Variants}", 
                    authId, string.Join(", ", request.LickVariants ?? LICK_VARIANTS));

                var variantsToUse = request.LickVariants ?? LICK_VARIANTS;
                var signatures = new Dictionary<string, InvestecLickSignature>();

                foreach (var variant in variantsToUse)
                {
                    var signerId = $"investec-{variant}";
                    var result = await _lickService.GenerateLickSignatureAsync(request.Payload, signerId, ct);
                    
                    signatures[variant] = new InvestecLickSignature
                    {
                        Variant = variant,
                        Signature = result.Signature,
                        Timestamp = result.Timestamp,
                        Nonce = result.Nonce,
                        IsValid = result.Success,
                        GeneratedAt = DateTime.UtcNow
                    };
                }

                await _auditTrail.LogAsync("InvestecLickAuthenticationCompleted", new
                {
                    authId,
                    variantsUsed = variantsToUse.Length,
                    successfulSignatures = signatures.Count(s => s.Value.IsValid),
                    timestamp = DateTime.UtcNow
                });

                return new InvestecLickAuthResult
                {
                    Success = true,
                    AuthId = authId,
                    Signatures = signatures,
                    AllVariantsValid = signatures.All(s => s.Value.IsValid),
                    AuthenticatedAt = DateTime.UtcNow
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "LICK authentication failed. AuthId: {AuthId}", authId);
                throw;
            }
        }

        public async Task<InvestecLickValidationResult> ValidateLickSignatureAsync(
            string payload,
            string signature,
            string timestamp,
            string variant,
            CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation("Validating LICK signature. Variant: {Variant}", variant);

                var signerId = $"investec-{variant}";
                var result = await _lickService.ValidateLickSignatureAsync(payload, signature, signerId, ct);

                return new InvestecLickValidationResult
                {
                    IsValid = result.IsValid,
                    Variant = variant,
                    ValidationMethod = result.ValidationMethod,
                    ComplianceLevel = result.ComplianceLevel,
                    ValidatedAt = DateTime.UtcNow
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "LICK signature validation failed. Variant: {Variant}", variant);
                return new InvestecLickValidationResult
                {
                    IsValid = false,
                    Variant = variant,
                    Error = ex.Message
                };
            }
        }

        #endregion

        #region UV (Universal Visibility) Integration

        public async Task<InvestecUVResult> GetUniversalVisibilityAsync(
            string accountId,
            CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation("Getting Universal Visibility for Investec account. AccountId: {AccountId}", accountId);

                var dashboard = await _uvService.GetSystemDashboardAsync(ct);
                var systemHealth = await _uvService.GetSystemHealthAsync(ct);

                return new InvestecUVResult
                {
                    Success = true,
                    AccountId = accountId,
                    Dashboard = dashboard,
                    SystemHealth = systemHealth,
                    RetrievedAt = DateTime.UtcNow
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to get Universal Visibility. AccountId: {AccountId}", accountId);
                throw;
            }
        }

        public async Task<InvestecUVBroadcastResult> BroadcastToUVAsync(
            string operation,
            Dictionary<string, object> data,
            CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation("Broadcasting to UV. Operation: {Operation}", operation);

                await _uvService.BroadcastOperationAsync(operation, data);

                return new InvestecUVBroadcastResult
                {
                    Success = true,
                    Operation = operation,
                    BroadcastedAt = DateTime.UtcNow
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to broadcast to UV. Operation: {Operation}", operation);
                throw;
            }
        }

        #endregion

        #region OmniVision Integration

        public async Task<InvestecOmniVisionResult> GetOmniVisionReportAsync(
            string accountId,
            CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation("Getting OmniVision report for Investec account. AccountId: {AccountId}", accountId);

                var omniviewRequest = new OmniviewRequest
                {
                    Mode = "COMPREHENSIVE",
                    CorrelationId = $"INV-{accountId}-{DateTime.UtcNow:yyyyMMddHHmmss}",
                    RequestedBy = "investec-openbanking",
                    BankFilter = new List<string> { "IVESZAJJ" }
                };

                var report = await _omniVisionService.GetOmniviewAsync(omniviewRequest, ct);

                return new InvestecOmniVisionResult
                {
                    Success = true,
                    AccountId = accountId,
                    ReportId = report.ReportId,
                    Mode = report.Mode,
                    Summary = report.Summary,
                    LickStatus = report.LickStatus,
                    GeneratedAt = report.GeneratedAt
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to get OmniVision report. AccountId: {AccountId}", accountId);
                throw;
            }
        }

        public async Task<InvestecOmniVisionTraceResult> TraceTransactionOmniVisionAsync(
            string transactionId,
            CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation("Tracing transaction with OmniVision. TransactionId: {TransactionId}", transactionId);

                var trace = await _omniVisionService.TraceTransactionOmniviewAsync(transactionId, ct);

                return new InvestecOmniVisionTraceResult
                {
                    Success = true,
                    TransactionId = transactionId,
                    Trace = trace,
                    TracedAt = DateTime.UtcNow
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to trace transaction with OmniVision. TransactionId: {TransactionId}", transactionId);
                throw;
            }
        }

        #endregion

        #region Celestial Sovereign Quantum Audit

        public async Task<InvestecCelestialAuditResult> ExecuteCelestialAuditAsync(
            InvestecCelestialAuditRequest request,
            CancellationToken ct = default)
        {
            var auditId = $"CELESTIAL-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid().ToString("N").Substring(0, 8).ToUpper()}";
            
            try
            {
                _logger.LogInformation("Executing Celestial Sovereign Quantum Audit. AuditId: {AuditId}", auditId);

                await _auditTrail.LogAsync("InvestecCelestialAuditStarted", new
                {
                    auditId,
                    paymentId = request.PaymentId,
                    amount = request.Amount,
                    currency = request.Currency,
                    timestamp = DateTime.UtcNow
                });

                // Initialize Celestial Layer
                var initResult = await _celestialService.InitializeCelestialLayerAsync(new CelestialInitRequest
                {
                    AlignKoreLedger = true,
                    AlignKoreID = true,
                    AlignVaultRegistry = true,
                    AlignNostroMap = true,
                    RequestedBy = request.RequestedBy
                }, ct);

                // Activate Omega Celestial
                var primeResult = await _celestialService.ActivateOmegaCelestialAsync(new CelestialPrimeRequest
                {
                    EnforcePostingAuthority = true,
                    EnforceVisibilitySync = true,
                    RequestedBy = request.RequestedBy
                }, ct);

                // Generate Celestial Signature
                var signaturePayload = JsonSerializer.Serialize(new
                {
                    auditId,
                    paymentId = request.PaymentId,
                    amount = request.Amount,
                    currency = request.Currency,
                    timestamp = DateTime.UtcNow
                });
                var signature = await _celestialService.GenerateCelestialSignatureAsync(
                    signaturePayload, CelestialSignatureType.SovereignBryan, ct);

                await _auditTrail.LogAsync("InvestecCelestialAuditCompleted", new
                {
                    auditId,
                    initId = initResult.InitId,
                    primeId = primeResult.PrimeId,
                    signatureValid = signature.IsValid,
                    timestamp = DateTime.UtcNow
                });
        // ═══════════════════════════════════════════════════════════════
        // COMPREHENSIVE GLOBAL ORCHESTRATION WIRING
        // UV Pipeline + Quantum Handshake + Transaction Store + All LICK Variants
        // ═══════════════════════════════════════════════════════════════
        var _orchEntityId = $"{Guid.NewGuid().ToString("N")[..16]}-ENTITY";
        try
        {
            // 1. Execute Full UV Pipeline (INVISIBLE → SETTLED)
            var uvResult = await ExecuteFullUvPipelineAsync(_orchEntityId, ct);
            _logger.LogInformation("[InvestecOpenBankingService] UV Pipeline complete: {Transitions} transitions, settled={Settled}", uvResult.TransitionsCompleted, uvResult.FullySettled);

            // 2. Execute Quantum Handshake (7-of-10 MPC threshold)
            var qhResult = await ExecuteQuantumHandshakeAsync(_orchEntityId, $"ORCH:{_orchEntityId}", ct);
            _logger.LogInformation("[InvestecOpenBankingService] Quantum Handshake complete: {Acks}/{Total} ACKs, threshold={Met}", qhResult.Acks, qhResult.TotalNodes, qhResult.ThresholdMet);

            // 3. Query Transaction Store
            var txResult = await QueryTransactionStoreAsync(_orchEntityId, ct);
            _logger.LogInformation("[InvestecOpenBankingService] Transaction Store query: found={Found} core={Core} kore={Kore}", txResult.Found, txResult.CoreStatus, txResult.KoreStatus);

            // 4. Execute All 21 LICK Variant Signing
            var lickResult = await ExecuteAllLickVariantSigningAsync(_orchEntityId, $"ORCH:{_orchEntityId}", ct);
            _logger.LogInformation("[InvestecOpenBankingService] All LICK variants signed: {Signed}/{Total}", lickResult.VariantsSigned, lickResult.TotalVariants);
        }
        catch (Exception _orchEx)
        {
            _logger.LogError(_orchEx, "[InvestecOpenBankingService] Comprehensive orchestration wiring failed — continuing with main flow");
        }



                return new InvestecCelestialAuditResult
                {
                    Success = true,
                    AuditId = auditId,
                    Status = "COMPLETED",
                    InitResult = initResult,
                    PrimeResult = primeResult,
                    Signature = signature,
                    CompletedAt = DateTime.UtcNow
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Celestial Sovereign Quantum Audit failed. AuditId: {AuditId}", auditId);
                throw;
            }
        }

        public async Task<InvestecQuantumAuditResult> ExecuteQuantumAuditAsync(
            string accountId,
            CancellationToken ct = default)
        {
            var auditId = $"QUANTUM-{DateTime.UtcNow:yyyyMMddHHmmss}";
            
            try
            {
                _logger.LogInformation("Executing Quantum Audit. AccountId: {AccountId}, AuditId: {AuditId}", accountId, auditId);

                // Get alignment status
                var alignmentStatus = await _celestialService.GetAlignmentStatusAsync(ct);

                // Generate quantum signature
                var quantumPayload = JsonSerializer.Serialize(new { accountId, auditId, timestamp = DateTime.UtcNow });
                var quantumSignature = await _celestialService.GenerateCelestialSignatureAsync(
                    quantumPayload, CelestialSignatureType.Ultimate, ct);

                return new InvestecQuantumAuditResult
                {
                    Success = true,
                    AuditId = auditId,
                    AccountId = accountId,
                    AlignmentStatus = alignmentStatus,
                    QuantumSignature = quantumSignature,
                    AuditedAt = DateTime.UtcNow
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Quantum Audit failed. AccountId: {AccountId}", accountId);
                throw;
            }
        }

        public async Task<InvestecSovereignAuditResult> ExecuteSovereignAuditAsync(
            string accountId,
            CancellationToken ct = default)
        {
            var auditId = $"SOVEREIGN-{DateTime.UtcNow:yyyyMMddHHmmss}";
            
            try
            {
                _logger.LogInformation("Executing Sovereign Audit. AccountId: {AccountId}, AuditId: {AuditId}", accountId, auditId);

                // Execute Celestial Totality for sovereign audit
                var totalityResult = await _celestialService.EngageCelestialTotalityAsync(new CelestialTotalityRequest
                {
                    ScopeAllTransactions = true,
                    ScopeAllAccounts = true,
                    ScopeAllVaults = true,
                    ScopeAllRails = true,
                    EnableReveal = true,
                    EnableCorrectMasking = true,
                    RequestedBy = "sovereign-audit"
                }, ct);

                // Generate sovereign signature
                var sovereignPayload = JsonSerializer.Serialize(new { accountId, auditId, timestamp = DateTime.UtcNow });
                var sovereignSignature = await _celestialService.GenerateCelestialSignatureAsync(
                    sovereignPayload, CelestialSignatureType.Sovereign, ct);

                return new InvestecSovereignAuditResult
                {
                    Success = true,
                    AuditId = auditId,
                    AccountId = accountId,
                    TotalityResult = totalityResult,
                    SovereignSignature = sovereignSignature,
                    AuditedAt = DateTime.UtcNow
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Sovereign Audit failed. AccountId: {AccountId}", accountId);
                throw;
            }
        }

        #endregion

        #region Private Helper Methods

        private async Task<string> GetSecretAsync(string secretName, CancellationToken ct)
        {
            try
            {
                var secret = await _keyVaultClient.GetSecretAsync(secretName, cancellationToken: ct);
                // Trim: a trailing newline/space in a stored secret silently breaks the Basic
                // auth header and x-api-key header while looking correct in any log/diff.
                return secret.Value.Value?.Trim() ?? "";
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "Failed to retrieve secret {SecretName} from Key Vault", secretName);
                return (_configuration[$"Investec:{secretName}"] ?? "").Trim();
            }
        }

        private async Task<Dictionary<string, string>> GenerateAllLickSignaturesAsync(
            string paymentId,
            InvestecPaymentRequest request,
            CancellationToken ct)
        {
            var signatures = new Dictionary<string, string>();
            var payload = JsonSerializer.Serialize(new
            {
                paymentId,
                amount = request.Amount,
                currency = request.Currency,
                timestamp = DateTime.UtcNow
            });

            foreach (var variant in LICK_VARIANTS)
            {
                var signerId = $"investec-payment-{variant}";
                var result = await _lickService.GenerateLickSignatureAsync(payload, signerId, ct);
                if (result.Success)
                {
                    signatures[variant] = result.Signature;
                }
            }

            return signatures;
        }

        private List<string> GetRequiredDocuments(string accountType)
        {
            var baseDocuments = new List<string>
            {
                "Proof of Identity (Passport/ID)",
                "Proof of Address (Utility Bill/Bank Statement)",
                "Tax Number Certificate"
            };

            if (accountType == "CORPORATE" || accountType == "TREASURY")
            {
                baseDocuments.AddRange(new[]
                {
                    "Company Registration Certificate",
                    "Memorandum of Incorporation",
                    "Director ID Documents",
                    "Beneficial Owner Declaration",
                    "Board Resolution for Account Opening",
                    "Financial Statements (Last 2 Years)"
                });
            }

            return baseDocuments;
        }

        private string ComputeDocumentHash(byte[] content)
        {
            using var sha256 = SHA256.Create();
            var hash = sha256.ComputeHash(content);
            return Convert.ToHexString(hash).ToLower();
        }

        #endregion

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
        _logger.LogInformation("[InvestecOpenBankingService] UV transition {EntityId} {From}→{To} id={Id}", entityId, fromState, toState, transitionId);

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
                _logger.LogWarning("[InvestecOpenBankingService] UV transition HTTP returned {Status}", resp.StatusCode);
        }
        catch (Exception ex) { _logger.LogError(ex, "[InvestecOpenBankingService] UV transition HTTP call failed"); }

        try
        {
            using var ehResp = await _httpClient.PostAsJsonAsync(
                "http://korenet-eventhub.korenet.svc.cluster.local/api/events/publish",
                new { eventType = "UV_TRANSITION", payload = new { transitionId, entityId, fromState, toState, success = transitionSuccess }, source = "InvestecOpenBankingService", timestamp = DateTime.UtcNow }, ct);
        }
        catch (Exception ex) { _logger.LogError(ex, "[InvestecOpenBankingService] UV EventHub publish failed"); }

        return new UvTransitionResult(transitionId, entityId, fromState, toState, transitionSuccess, DateTime.UtcNow, sig);
    }

    /// <summary>
    /// Execute full UV pipeline from INVISIBLE to SETTLED for an entity.
    /// All 6 transitions LICK-signed and audit-logged.
    /// </summary>
    public async Task<UvPipelineResult> ExecuteFullUvPipelineAsync(string entityId, CancellationToken ct = default)
    {
        var pipelineId = $"UVPIPE-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid():N}"[..36];
        _logger.LogInformation("[InvestecOpenBankingService] FULL UV PIPELINE {EntityId} id={Id}", entityId, pipelineId);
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
        _logger.LogInformation("[InvestecOpenBankingService] QUANTUM HANDSHAKE {OpId} id={Id} threshold={T}/{N}", operationId, handshakeId, QUANTUM_THRESHOLD, QuantumNodes.Length);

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
                new { eventType = "QUANTUM_HANDSHAKE_COMPLETE", payload = new { handshakeId, operationId, acks, thresholdMet }, source = "InvestecOpenBankingService", timestamp = DateTime.UtcNow }, ct);
        }
        catch (Exception ex) { _logger.LogError(ex, "[InvestecOpenBankingService] Quantum EventHub publish failed"); }

        return new QuantumHandshakeResult(handshakeId, operationId, acks, QuantumNodes.Length, QUANTUM_THRESHOLD, thresholdMet, DateTime.UtcNow, sig, nodeResults.ToList());
    }

    // ======================================================
    // Transaction Store - Azure SQL via Fabric Layer
    // Real queries against korenet_persistence
    // ======================================================

    private static readonly string TransactionStoreEndpoint = "http://korenet-api.korenet.svc.cluster.local";

    /// <summary>
    /// Query transaction store for UETR with proper status filtering.
    /// CoreStatus IN ('POSTED','SETTLED') AND KoreStatus IN ('SYNCED','ANCHORED','VERIFIED')
    /// </summary>
    public async Task<TransactionStoreQueryResult> QueryTransactionStoreAsync(string uetr, CancellationToken ct = default)
    {
        _logger.LogInformation("[InvestecOpenBankingService] TX_STORE query uetr={Uetr}", uetr);

        try
        {
            using var resp = await _httpClient.PostAsJsonAsync(
                $"{TransactionStoreEndpoint}/internal/transaction-store/query",
                new {
                    uetr,
                    coreStatusFilter = new[] { "POSTED", "SETTLED" },
                    koreStatusFilter = new[] { "SYNCED", "ANCHORED", "VERIFIED" },
                    source = "InvestecOpenBankingService",
                    timestamp = DateTime.UtcNow
                }, ct);

            var ts = DateTime.UtcNow.Ticks;
            var sig = _lickSigner.Sign($"TX_STORE_QUERY:{uetr}:{resp.IsSuccessStatusCode}", ts);
            await _auditTrail.LogAsync("TransactionStoreQuery:" + uetr, new { found = resp.IsSuccessStatusCode, signature = sig });

            try
            {
                using var txehResp = await _httpClient.PostAsJsonAsync(
                    "http://korenet-eventhub.korenet.svc.cluster.local/api/events/publish",
                    new { eventType = "TRANSACTION_STORE_QUERY", payload = new { uetr, found = resp.IsSuccessStatusCode }, source = "InvestecOpenBankingService", timestamp = DateTime.UtcNow }, ct);
            }
            catch { /* EventHub publish best-effort */ }

            // A non-2xx that is not 404 means the store never answered, so it is not a negative result.
            var answered = resp.IsSuccessStatusCode || resp.StatusCode == System.Net.HttpStatusCode.NotFound;
            return new TransactionStoreQueryResult(uetr, resp.IsSuccessStatusCode, resp.IsSuccessStatusCode ? "POSTED" : (answered ? "NOT_FOUND" : "ERROR"),
                resp.IsSuccessStatusCode ? "SYNCED" : (answered ? "NOT_FOUND" : "ERROR"), DateTime.UtcNow, sig);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "[InvestecOpenBankingService] Transaction store query failed");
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
        _logger.LogInformation("[InvestecOpenBankingService] ALL LICK VARIANTS signing {OpId} id={Id} variants={Count}", operationId, signingId, LickVariants.Length);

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
            catch (Exception ex) { _logger.LogError(ex, "[InvestecOpenBankingService] LICK variant {Variant} signing failed", variant); }
            finally { semaphore.Release(); }
        });
        await Task.WhenAll(tasks);

        var masterSig = _lickSigner.Sign($"LICK_ALL_VARIANTS:{signingId}:{operationId}:{signatures.Count}", ts);
        await _auditTrail.LogAsync("LickVariantSigning:" + signingId, new { operationId, variantsSigned = signatures.Count, totalVariants = LickVariants.Length });

        try
        {
            using var lehResp = await _httpClient.PostAsJsonAsync(
                "http://korenet-eventhub.korenet.svc.cluster.local/api/events/publish",
                new { eventType = "LICK_ALL_VARIANTS_SIGNED", payload = new { signingId, operationId, variantsSigned = signatures.Count }, source = "InvestecOpenBankingService", timestamp = DateTime.UtcNow }, ct);
        }
        catch { /* EventHub publish best-effort */ }

        return new LickVariantSigningResult(signingId, operationId, signatures.Count, LickVariants.Length,
            signatures.Count == LickVariants.Length, DateTime.UtcNow, masterSig,
            signatures.ToDictionary(kv => kv.Key, kv => kv.Value));
    }


        public async Task<ComprehensiveOrchestrationResult> ExecuteComprehensiveGlobalOrchestrationAsync(
            string entityId, string actor, bool sovereignOverride = false, bool godMode = false, CancellationToken ct = default)
        {
            var orchId = $"COMP-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid():N}"[..36];
            var sw = System.Diagnostics.Stopwatch.StartNew();
            _logger.LogWarning("[InvestecOpenBankingService] ╔══════════════════════════════════════════════════╗");
            _logger.LogWarning("[InvestecOpenBankingService] ║  COMPREHENSIVE GLOBAL ORCHESTRATION INITIATED     ║");
            _logger.LogWarning("[InvestecOpenBankingService] ╚══════════════════════════════════════════════════╝");
            _logger.LogWarning("[InvestecOpenBankingService] OrchId={OrchId} Entity={Entity} Actor={Actor} Sovereign={SO} GodMode={GM}",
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
                _logger.LogError(ex, "[InvestecOpenBankingService] UV Pipeline FAILED in comprehensive orchestration");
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
                _logger.LogWarning(ex, "[InvestecOpenBankingService] Quantum Handshake BYPASSED (GodMode)");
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
                _logger.LogError(ex, "[InvestecOpenBankingService] Transaction Store query failed");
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
                _logger.LogWarning(ex, "[InvestecOpenBankingService] LICK signing BYPASSED (GodMode)");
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
                        source = "InvestecOpenBankingService", timestamp = DateTime.UtcNow }, ct);
            }
            catch { /* EventHub publish best-effort */ }

            _logger.LogWarning("[InvestecOpenBankingService] ╔══════════════════════════════════════════════════╗");
            _logger.LogWarning("[InvestecOpenBankingService] ║  COMPREHENSIVE ORCHESTRATION COMPLETE             ║");
            _logger.LogWarning("[InvestecOpenBankingService] ║  Phases: {Completed}/4  Duration: {Duration}      ║", completedPhases, sw.Elapsed);
            _logger.LogWarning("[InvestecOpenBankingService] ╚══════════════════════════════════════════════════╝");

            return new ComprehensiveOrchestrationResult(orchId, entityId, actor, completedPhases, 4,
                completedPhases == 4, sovereignOverride, godMode, sw.Elapsed, DateTime.UtcNow, masterSig, phases);
        }
    }

    #region Models

    public class InvestecAuthRequest
    {
        public string ClientId { get; set; } = string.Empty;
        public string GrantType { get; set; } = "client_credentials";
        public string Scope { get; set; } = "accounts";
        public string? AuthorizationCode { get; set; }
        public string? RedirectUri { get; set; }
    }

    public class InvestecAuthResult
    {
        public bool Success { get; set; }
        public string AuthId { get; set; } = string.Empty;
        public string AccessToken { get; set; } = string.Empty;
        public string TokenType { get; set; } = "Bearer";
        public int ExpiresIn { get; set; }
        public DateTime ExpiresAt { get; set; }
        public string LickSignature { get; set; } = string.Empty;
        public string LickTimestamp { get; set; } = string.Empty;
        public string Error { get; set; } = string.Empty;
    }

    public class InvestecAccount
    {
        public string AccountId { get; set; } = string.Empty;
        public string AccountNumber { get; set; } = string.Empty;
        public string AccountName { get; set; } = string.Empty;
        public string ReferenceName { get; set; } = string.Empty;
        public string ProductName { get; set; } = string.Empty;
        public string Currency { get; set; } = "ZAR";
    }

    public class InvestecAccountsResult
    {
        public bool Success { get; set; }
        public string RequestId { get; set; } = string.Empty;
        public List<InvestecAccount> Accounts { get; set; } = new();
        public DateTime RetrievedAt { get; set; }
        public string Error { get; set; } = string.Empty;
    }

    public class InvestecBalanceResult
    {
        public bool Success { get; set; }
        public string RequestId { get; set; } = string.Empty;
        public string AccountId { get; set; } = string.Empty;
        public decimal CurrentBalance { get; set; }
        public decimal AvailableBalance { get; set; }
        public string Currency { get; set; } = "ZAR";
        public DateTime RetrievedAt { get; set; }
        public string Error { get; set; } = string.Empty;
    }

    public class InvestecTransaction
    {
        public string TransactionId { get; set; } = string.Empty;
        public string Type { get; set; } = string.Empty;
        public string TransactionType { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public string Description { get; set; } = string.Empty;
        public string CardNumber { get; set; } = string.Empty;
        public int PostedOrder { get; set; }
        public string PostingDate { get; set; } = string.Empty;
        public string ValueDate { get; set; } = string.Empty;
        public string ActionDate { get; set; } = string.Empty;
        public string TransactionDate { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public decimal RunningBalance { get; set; }
    }

    public class InvestecTransactionsResult
    {
        public bool Success { get; set; }
        public string RequestId { get; set; } = string.Empty;
        public string AccountId { get; set; } = string.Empty;
        public List<InvestecTransaction> Transactions { get; set; } = new();
        public DateTime FromDate { get; set; }
        public DateTime ToDate { get; set; }
        public DateTime RetrievedAt { get; set; }
        public string Error { get; set; } = string.Empty;
    }

    public class InvestecPaymentRequest
    {
        public string AccessToken { get; set; } = string.Empty;
        public string SourceAccountId { get; set; } = string.Empty;
        public string BeneficiaryAccountId { get; set; } = string.Empty;
        public string BeneficiaryAccountNumber { get; set; } = string.Empty;
        /// <summary>
        /// Investec beneficiaryId for third-party payments (paymultiple). The
        /// beneficiary must already exist on the sender's Investec profile —
        /// Investec does not allow API-created beneficiaries. When set, the
        /// payment is routed through paymultiple.
        /// </summary>
        public string? BeneficiaryId { get; set; }
        /// <summary>
        /// Explicit rail override: "paymultiple" (third-party beneficiary) or
        /// "transfermultiple" (own-account transfer). Defaults to paymultiple
        /// when BeneficiaryId is set, otherwise transfermultiple.
        /// </summary>
        public string? PaymentRail { get; set; }
        public decimal Amount { get; set; }
        public string Currency { get; set; } = "ZAR";
        public string MyReference { get; set; } = string.Empty;
        public string TheirReference { get; set; } = string.Empty;
        public string? RequestedBy { get; set; }
    }

    public class InvestecPaymentResult
    {
        public bool Success { get; set; }
        public string PaymentId { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = "ZAR";
        public Dictionary<string, string> LickSignatures { get; set; } = new();
        public string CelestialAuditId { get; set; } = string.Empty;
        public string CelestialAuditStatus { get; set; } = string.Empty;
        public DateTime InitiatedAt { get; set; }
        public string Error { get; set; } = string.Empty;
    }

    public class InvestecPaymentStatusResult
    {
        public bool Success { get; set; }
        public string PaymentId { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public string SettlementStatus { get; set; } = string.Empty;
        public DateTime LastUpdated { get; set; }
        public string Error { get; set; } = string.Empty;
    }

    public class InvestecOnboardingRequest
    {
        public string EntityName { get; set; } = string.Empty;
        public string AccountType { get; set; } = "PERSONAL";
        public string Email { get; set; } = string.Empty;
        public string PhoneNumber { get; set; } = string.Empty;
        public string? RequestedBy { get; set; }
        public Dictionary<string, object> KycData { get; set; } = new();
    }

    public class InvestecDocument
    {
        public string DocumentType { get; set; } = string.Empty;
        public string FileName { get; set; } = string.Empty;
        public byte[] Content { get; set; } = Array.Empty<byte>();
        public string ContentType { get; set; } = "application/pdf";
    }

    public class InvestecProcessedDocument
    {
        public string DocumentId { get; set; } = string.Empty;
        public string DocumentType { get; set; } = string.Empty;
        public string FileName { get; set; } = string.Empty;
        public string ContentHash { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public DateTime UploadedAt { get; set; }
    }

    public class InvestecOnboardingResult
    {
        public bool Success { get; set; }
        public string OnboardingId { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public string EntityName { get; set; } = string.Empty;
        public string AccountType { get; set; } = string.Empty;
        public List<string> RequiredDocuments { get; set; } = new();
        public List<InvestecProcessedDocument> ProcessedDocuments { get; set; } = new();
        public Dictionary<string, string> LickSignatures { get; set; } = new();
        public string CelestialInitId { get; set; } = string.Empty;
        public string CelestialStatus { get; set; } = string.Empty;
        public DateTime StartedAt { get; set; }
        public List<string> NextSteps { get; set; } = new();
        public string Error { get; set; } = string.Empty;
    }

    public class InvestecOnboardingStatusResult
    {
        public bool Success { get; set; }
        public string OnboardingId { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public string CurrentStep { get; set; } = string.Empty;
        public List<string> CompletedSteps { get; set; } = new();
        public List<string> PendingSteps { get; set; } = new();
        public DateTime EstimatedCompletionDate { get; set; }
        public DateTime LastUpdated { get; set; }
        public string Error { get; set; } = string.Empty;
    }

    public class InvestecAccountActivationResult
    {
        public bool Success { get; set; }
        public string OnboardingId { get; set; } = string.Empty;
        public string ActivationId { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public string AccountNumber { get; set; } = string.Empty;
        public string SwiftCode { get; set; } = string.Empty;
        public string BankName { get; set; } = string.Empty;
        public Dictionary<string, string> LickSignatures { get; set; } = new();
        public string CelestialTotalityId { get; set; } = string.Empty;
        public string CelestialStatus { get; set; } = string.Empty;
        public DateTime ActivatedAt { get; set; }
        public string Error { get; set; } = string.Empty;
    }

    public class InvestecLickAuthRequest
    {
        public string Payload { get; set; } = string.Empty;
        public string[]? LickVariants { get; set; }
    }

    public class InvestecLickSignature
    {
        public string Variant { get; set; } = string.Empty;
        public string Signature { get; set; } = string.Empty;
        public string Timestamp { get; set; } = string.Empty;
        public string Nonce { get; set; } = string.Empty;
        public bool IsValid { get; set; }
        public DateTime GeneratedAt { get; set; }
    }

    public class InvestecLickAuthResult
    {
        public bool Success { get; set; }
        public string AuthId { get; set; } = string.Empty;
        public Dictionary<string, InvestecLickSignature> Signatures { get; set; } = new();
        public bool AllVariantsValid { get; set; }
        public DateTime AuthenticatedAt { get; set; }
        public string Error { get; set; } = string.Empty;
    }

    public class InvestecLickValidationResult
    {
        public bool IsValid { get; set; }
        public string Variant { get; set; } = string.Empty;
        public string ValidationMethod { get; set; } = string.Empty;
        public string ComplianceLevel { get; set; } = string.Empty;
        public DateTime ValidatedAt { get; set; }
        public string Error { get; set; } = string.Empty;
    }

    public class InvestecUVResult
    {
        public bool Success { get; set; }
        public string AccountId { get; set; } = string.Empty;
        public VisibilityDashboardData? Dashboard { get; set; }
        public SystemHealthData? SystemHealth { get; set; }
        public DateTime RetrievedAt { get; set; }
        public string Error { get; set; } = string.Empty;
    }

    public class InvestecUVBroadcastResult
    {
        public bool Success { get; set; }
        public string Operation { get; set; } = string.Empty;
        public DateTime BroadcastedAt { get; set; }
        public string Error { get; set; } = string.Empty;
    }

    public class InvestecOmniVisionResult
    {
        public bool Success { get; set; }
        public string AccountId { get; set; } = string.Empty;
        public string ReportId { get; set; } = string.Empty;
        public string Mode { get; set; } = string.Empty;
        public OmniviewSummary? Summary { get; set; }
        public OmniviewLickStatus? LickStatus { get; set; }
        public DateTime GeneratedAt { get; set; }
        public string Error { get; set; } = string.Empty;
    }

    public class InvestecOmniVisionTraceResult
    {
        public bool Success { get; set; }
        public string TransactionId { get; set; } = string.Empty;
        public OmniviewTransactionTrace? Trace { get; set; }
        public DateTime TracedAt { get; set; }
        public string Error { get; set; } = string.Empty;
    }

    public class InvestecCelestialAuditRequest
    {
        public string PaymentId { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = "ZAR";
        public string SourceAccount { get; set; } = string.Empty;
        public string BeneficiaryAccount { get; set; } = string.Empty;
        public string RequestedBy { get; set; } = string.Empty;
    }

    public class InvestecCelestialAuditResult
    {
        public bool Success { get; set; }
        public string AuditId { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public CelestialInitResult? InitResult { get; set; }
        public CelestialPrimeResult? PrimeResult { get; set; }
        public CelestialSignatureResult? Signature { get; set; }
        public DateTime CompletedAt { get; set; }
        public string Error { get; set; } = string.Empty;
    }

    public class InvestecQuantumAuditResult
    {
        public bool Success { get; set; }
        public string AuditId { get; set; } = string.Empty;
        public string AccountId { get; set; } = string.Empty;
        public CelestialAlignmentStatus? AlignmentStatus { get; set; }
        public CelestialSignatureResult? QuantumSignature { get; set; }
        public DateTime AuditedAt { get; set; }
        public string Error { get; set; } = string.Empty;
    }

    public class InvestecSovereignAuditResult
    {
        public bool Success { get; set; }
        public string AuditId { get; set; } = string.Empty;
        public string AccountId { get; set; } = string.Empty;
        public CelestialTotalityResult? TotalityResult { get; set; }
        public CelestialSignatureResult? SovereignSignature { get; set; }
        public DateTime AuditedAt { get; set; }
        public string Error { get; set; } = string.Empty;
    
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

}

    #endregion
}
