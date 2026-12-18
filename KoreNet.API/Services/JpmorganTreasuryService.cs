using System;
using System.Collections.Generic;
using System.Net.Http;
using System.Net.Http.Headers;
using System.Text;
using System.Text.Json;
using System.Text.RegularExpressions;
using System.Threading.Tasks;
using Azure.Identity;
using Azure.Security.KeyVault.Secrets;
using global::Common.Fabric.Audit;
using global::Common.Fabric.Services;
using KoreNet.API.Handlers;
using KoreNet.API.Models;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;

namespace KoreNet.API.Services
{
    /// <summary>
    /// Submits JPMorgan treasury payment orders on behalf of the governed
    /// runbook executor (GlobalPI ledger-sync instructions).
    ///
    /// This service has NO synthetic or fallback path. It fails closed when
    /// bank credentials, the sender account secret, or the JPM API endpoint
    /// are unconfigured, and it reports Success=false with an UNKNOWN outcome
    /// for any bank response that is missing bank-issued identifiers. A
    /// successful result means JPMorgan's API accepted a real instruction —
    /// nothing here marks anything settled.
    /// </summary>
    public class JpmorganTreasuryService : IJpmorganTreasuryService
    {
        private readonly HttpClient _httpClient;
        private readonly IConfiguration _configuration;
        private readonly ILogger<JpmorganTreasuryService> _logger;
        private readonly IKoreIdService _koreIdService;
        private readonly IAuditTrail _auditTrail;
        private readonly IUniversalLickService _universalLickService;
        private readonly IULLBroadcastService _ullBroadcastService;
        private readonly SecretClient _secretClient;
        private readonly string _baseUrl;
        private readonly string _tokenUrl;
        private readonly string _paymentOrdersPath;

        private static readonly Regex SecretRefPattern =
            new Regex(@"^koreconfigsa/(?<name>[A-Za-z0-9][A-Za-z0-9-]{2,127})$", RegexOptions.Compiled);

        // Reference shapes the synthetic connector and fabricating endpoints
        // mint locally. A bank never returns these.
        private static readonly Regex FabricatedReferencePattern = new Regex(
            @"^(INTL-PAY-|INTL-CNF-|INTL-UETR-|SYNTH-|SIM-|TEST-|WF-PAY-|WF-TRC-|ACH-|FEDWIRE-|FW-|GPI-)[A-Z0-9-]*$",
            RegexOptions.Compiled | RegexOptions.IgnoreCase);

        private static readonly HashSet<string> PlaceholderValues = new HashSet<string>(StringComparer.OrdinalIgnoreCase)
        {
            "pending", "tbd", "tba", "n/a", "na", "none", "null", "unknown", "unavailable",
            "awaiting", "processing", "test", "placeholder", "xxx", "xxxx", "0", "-", "--",
            "unresolved", "required_before_execution"
        };

        private static readonly HashSet<string> AllowedRails = new HashSet<string>(StringComparer.OrdinalIgnoreCase)
        {
            "BOOK_TRANSFER", "FEDWIRE", "SWIFT_GPI"
        };

        public JpmorganTreasuryService(
            HttpClient httpClient,
            IConfiguration configuration,
            ILogger<JpmorganTreasuryService> logger,
            IKoreIdService koreIdService,
            IAuditTrail auditTrail,
            IUniversalLickService universalLickService,
            IULLBroadcastService ullBroadcastService,
            SecretClient? secretClient = null)
        {
            _httpClient = httpClient;
            _configuration = configuration;
            _logger = logger;
            _koreIdService = koreIdService;
            _auditTrail = auditTrail;
            _universalLickService = universalLickService;
            _ullBroadcastService = ullBroadcastService;

            var keyVaultUrl = "https://koreconfigsa.vault.azure.net/";
            _secretClient = secretClient ?? new SecretClient(new Uri(keyVaultUrl), global::Common.Fabric.Security.AzureCredentialFactory.Create());

            _baseUrl = _configuration["JpmorganPayments:BaseUrl"]
                ?? Environment.GetEnvironmentVariable("JPM_PAYMENTS_BASE_URL")
                ?? string.Empty;
            _tokenUrl = _configuration["JpmorganPayments:TokenUrl"]
                ?? Environment.GetEnvironmentVariable("JPM_PAYMENTS_TOKEN_URL")
                ?? string.Empty;
            _paymentOrdersPath = _configuration["JpmorganPayments:PaymentOrdersPath"]
                ?? Environment.GetEnvironmentVariable("JPM_PAYMENTS_ORDERS_PATH")
                ?? "/tsapi/v1/payments";
        }

        public async Task<JpmorganTreasuryPaymentOrderResult> SubmitPaymentOrderAsync(
            JpmorganTreasuryPaymentOrderRequest request)
        {
            var operationKoreId = _koreIdService.GenerateEntityKoreId();
            try
            {
                _logger.LogInformation(
                    "[JPM-TREASURY] Payment order {InstructionId} UETR {Uetr}: {Amount} {Currency} via {Rail} to {Bic}",
                    request.InstructionId, request.Uetr, request.Amount, request.Currency,
                    request.Rail, request.BeneficiaryBic);

                ValidateRequest(request);

                var senderAccount = await ResolveSenderAccountAsync(request.SenderAccountSecretRef);
                var accessToken = await GetAccessTokenAsync();

                var lickSignature = await _universalLickService.GenerateEscrowSignatureAsync(
                    request.SenderTreasuryId,
                    "JPM_PAYMENT_ORDER",
                    "jpmorgan-treasury-service");

                var paymentOrder = new
                {
                    paymentType = request.Rail,
                    requestedExecutionDate = DateTime.UtcNow.ToString("yyyy-MM-dd"),
                    debtor = new
                    {
                        name = _configuration["JpmorganPayments:DebtorName"]
                            ?? Environment.GetEnvironmentVariable("JPM_DEBTOR_NAME")
                            ?? throw new InvalidOperationException("JPM debtor legal name not configured"),
                        accountNumber = senderAccount,
                    },
                    creditor = new
                    {
                        name = request.BeneficiaryName,
                        bankName = request.BeneficiaryBank,
                        bic = request.BeneficiaryBic,
                        accountNumber = request.BeneficiaryAccountNumber,
                    },
                    instructedAmount = new
                    {
                        amount = request.Amount,
                        currency = request.Currency,
                    },
                    endToEndIdentification = request.Uetr,
                    instructionIdentification = request.InstructionId,
                    remittanceInformation = request.RemittanceInfo,
                    metadata = new
                    {
                        runbookId = request.RunbookId,
                        senderTreasuryId = request.SenderTreasuryId,
                        corridor = request.Corridor,
                        operationKoreId,
                    },
                };

                var requestMessage = new HttpRequestMessage(
                    HttpMethod.Post,
                    new Uri(new Uri(_baseUrl.TrimEnd('/') + "/"), _paymentOrdersPath.TrimStart('/')))
                {
                    Content = new StringContent(JsonSerializer.Serialize(paymentOrder), Encoding.UTF8, "application/json"),
                };
                requestMessage.Headers.Authorization = new AuthenticationHeaderValue("Bearer", accessToken);
                // The UETR is the idempotency key end to end — JPM dedupes on it,
                // the ledger-sync reconciler tracks it, and the executor binds it.
                requestMessage.Headers.Add("X-Idempotency-Key", request.Uetr);
                requestMessage.Headers.Add("X-Request-ID", request.Uetr);
                requestMessage.Headers.Add("X-Correlation-ID", operationKoreId);
                requestMessage.Headers.Accept.Add(new MediaTypeWithQualityHeaderValue("application/json"));

                var response = await _httpClient.SendAsync(requestMessage);
                var responseContent = await response.Content.ReadAsStringAsync();

                if (!response.IsSuccessStatusCode)
                {
                    _logger.LogError(
                        "[JPM-TREASURY] Payment order {InstructionId} rejected by JPM API: {StatusCode} {Response}",
                        request.InstructionId, (int)response.StatusCode, responseContent);

                    await _auditTrail.LogAsync("JpmorganTreasuryPaymentOrderRejected", new
                    {
                        operationKoreId,
                        instructionId = request.InstructionId,
                        uetr = request.Uetr,
                        statusCode = (int)response.StatusCode,
                        response = responseContent,
                    });

                    // Non-2xx leaves the outcome UNKNOWN — the instruction may or
                    // may not have reached JPM. Bank inquiry required; no retry.
                    return new JpmorganTreasuryPaymentOrderResult
                    {
                        Success = false,
                        OperationKoreId = operationKoreId,
                        Uetr = request.Uetr,
                        Status = "UNKNOWN",
                        SubmittedAt = DateTime.UtcNow,
                        Error = $"JPMorgan payments API returned {(int)response.StatusCode}; outcome is UNKNOWN and requires bank inquiry",
                    };
                }

                var parsed = ParseJson(responseContent, operationKoreId, request);
                if (parsed == null)
                {
                    return new JpmorganTreasuryPaymentOrderResult
                    {
                        Success = false,
                        OperationKoreId = operationKoreId,
                        Uetr = request.Uetr,
                        Status = "UNKNOWN",
                        SubmittedAt = DateTime.UtcNow,
                        Error = "JPMorgan payments API returned a non-JSON success response; outcome is UNKNOWN and requires bank inquiry",
                    };
                }

                if (parsed.Value.TryGetProperty("synthetic", out var synthetic) && synthetic.GetBoolean())
                {
                    _logger.LogError("[JPM-TREASURY] Response for {InstructionId} is marked synthetic; refusing", request.InstructionId);
                    return new JpmorganTreasuryPaymentOrderResult
                    {
                        Success = false,
                        OperationKoreId = operationKoreId,
                        Uetr = request.Uetr,
                        Status = "UNKNOWN",
                        SubmittedAt = DateTime.UtcNow,
                        Error = "Response is marked synthetic; it is not bank-issued",
                    };
                }

                var paymentId = ReadString(parsed.Value, "paymentId")
                    ?? ReadString(parsed.Value, "paymentIdentification");
                var bankReference = ReadString(parsed.Value, "bankReference")
                    ?? ReadString(parsed.Value, "endToEndIdentification")
                    ?? ReadString(parsed.Value, "transactionReference");
                var bankStatus = ReadString(parsed.Value, "status")
                    ?? ReadString(parsed.Value, "transactionStatus");

                if (!IsBankIssued(paymentId) || !IsBankIssued(bankReference) || !IsBankIssued(bankStatus))
                {
                    _logger.LogError(
                        "[JPM-TREASURY] Incomplete bank response for {InstructionId}: paymentId={Pid} bankReference={Ref} status={St}",
                        request.InstructionId, paymentId, bankReference, bankStatus);

                    await _auditTrail.LogAsync("JpmorganTreasuryPaymentOrderAmbiguous", new
                    {
                        operationKoreId,
                        instructionId = request.InstructionId,
                        uetr = request.Uetr,
                        response = responseContent,
                    });

                    return new JpmorganTreasuryPaymentOrderResult
                    {
                        Success = false,
                        OperationKoreId = operationKoreId,
                        Uetr = request.Uetr,
                        Status = "UNKNOWN",
                        SubmittedAt = DateTime.UtcNow,
                        Error = "JPMorgan returned success without bank-issued payment id, reference and status; outcome is UNKNOWN and requires bank inquiry",
                    };
                }

                var ullBroadcast = await _ullBroadcastService.BroadcastAccountRegistrationAsync(
                    request.SenderTreasuryId,
                    $"JPM Payment Order - {request.BeneficiaryName}",
                    new Dictionary<string, object>
                    {
                        ["instructionId"] = request.InstructionId,
                        ["uetr"] = request.Uetr,
                        ["paymentId"] = paymentId,
                        ["bankReference"] = bankReference,
                        ["amount"] = request.Amount,
                        ["currency"] = request.Currency,
                        ["rail"] = request.Rail,
                        ["corridor"] = request.Corridor,
                        ["beneficiaryBic"] = request.BeneficiaryBic,
                        ["lickSignature"] = lickSignature.Signature,
                    });

                await _auditTrail.LogAsync("JpmorganTreasuryPaymentOrderAccepted", new
                {
                    operationKoreId,
                    instructionId = request.InstructionId,
                    uetr = request.Uetr,
                    paymentId,
                    bankReference,
                    bankStatus,
                    amount = request.Amount,
                    currency = request.Currency,
                    rail = request.Rail,
                    corridor = request.Corridor,
                    ullBroadcastId = ullBroadcast.BroadcastId,
                });

                return new JpmorganTreasuryPaymentOrderResult
                {
                    Success = true,
                    OperationKoreId = operationKoreId,
                    PaymentId = paymentId,
                    BankReference = bankReference,
                    Status = bankStatus,
                    Uetr = request.Uetr,
                    Amount = request.Amount,
                    Currency = request.Currency,
                    BeneficiaryAccount = request.BeneficiaryAccountNumber,
                    Rail = request.Rail,
                    LickSignature = lickSignature.Signature,
                    UllBroadcastId = ullBroadcast.BroadcastId,
                    SubmittedAt = DateTime.UtcNow,
                };
            }
            catch (Exception ex) when (!(ex is InvalidOperationException))
            {
                _logger.LogError(ex, "[JPM-TREASURY] Payment order {InstructionId} failed", request.InstructionId);
                throw;
            }
        }

        private void ValidateRequest(JpmorganTreasuryPaymentOrderRequest request)
        {
            if (string.IsNullOrWhiteSpace(request.InstructionId)
                || string.IsNullOrWhiteSpace(request.Uetr)
                || !Guid.TryParse(request.Uetr, out _))
                throw new InvalidOperationException("instructionId and a valid UUID uetr are required");

            if (string.IsNullOrWhiteSpace(request.SenderTreasuryId)
                || string.IsNullOrWhiteSpace(request.BeneficiaryName)
                || string.IsNullOrWhiteSpace(request.BeneficiaryBic)
                || string.IsNullOrWhiteSpace(request.BeneficiaryAccountNumber))
                throw new InvalidOperationException("sender treasury, beneficiary name, BIC and account are required");

            if (!decimal.TryParse(request.Amount, System.Globalization.NumberStyles.AllowDecimalPoint,
                    System.Globalization.CultureInfo.InvariantCulture, out var amount) || amount <= 0)
                throw new InvalidOperationException("amount must be a positive decimal value");

            if (decimal.Round(amount, 2) != amount)
                throw new InvalidOperationException("amount must have at most two decimal places");

            if (!string.Equals(request.Currency, "USD", StringComparison.Ordinal))
                throw new InvalidOperationException("currency must be USD for this corridor");

            if (!AllowedRails.Contains(request.Rail))
                throw new InvalidOperationException($"rail '{request.Rail}' is not supported by this endpoint");

            if (!SecretRefPattern.IsMatch(request.SenderAccountSecretRef ?? string.Empty))
                throw new InvalidOperationException(
                    "senderAccountSecretRef must be a koreconfigsa/<secret-name> Key Vault reference");
        }

        private async Task<string> ResolveSenderAccountAsync(string secretRef)
        {
            var secretName = SecretRefPattern.Match(secretRef).Groups["name"].Value;
            try
            {
                var secret = await _secretClient.GetSecretAsync(secretName);
                var value = secret.Value.Value;
                if (string.IsNullOrWhiteSpace(value) || PlaceholderValues.Contains(value))
                    throw new InvalidOperationException(
                        $"Key Vault secret '{secretName}' resolved to a placeholder, not an account");
                return value;
            }
            catch (Exception ex) when (!(ex is InvalidOperationException))
            {
                throw new InvalidOperationException(
                    $"JPM treasury sender account secret '{secretName}' could not be resolved from Key Vault; refusing to submit", ex);
            }
        }

        private async Task<string> GetAccessTokenAsync()
        {
            if (string.IsNullOrWhiteSpace(_baseUrl) || string.IsNullOrWhiteSpace(_tokenUrl))
                throw new InvalidOperationException(
                    "JPMorgan payments API endpoints are not configured (JpmorganPayments:BaseUrl/TokenUrl)");

            var clientId = await GetSecretOrConfigAsync("JPM-PAYMENTS-CLIENT-ID",
                "JpmorganPayments:ClientId", "JPM_PAYMENTS_CLIENT_ID");
            var clientSecret = await GetSecretOrConfigAsync("JPM-PAYMENTS-CLIENT-SECRET",
                "JpmorganPayments:ClientSecret", "JPM_PAYMENTS_CLIENT_SECRET");

            var tokenRequest = new HttpRequestMessage(HttpMethod.Post, _tokenUrl)
            {
                Content = new FormUrlEncodedContent(new Dictionary<string, string>
                {
                    ["grant_type"] = "client_credentials",
                    ["client_id"] = clientId,
                    ["client_secret"] = clientSecret,
                    ["scope"] = _configuration["JpmorganPayments:Scope"]
                        ?? Environment.GetEnvironmentVariable("JPM_PAYMENTS_SCOPE")
                        ?? "payments",
                }),
            };

            var tokenResponse = await _httpClient.SendAsync(tokenRequest);
            var tokenBody = await tokenResponse.Content.ReadAsStringAsync();
            if (!tokenResponse.IsSuccessStatusCode)
                throw new InvalidOperationException(
                    $"JPMorgan OAuth token request failed with {(int)tokenResponse.StatusCode}; refusing to submit without a bank-issued token");

            using var doc = JsonDocument.Parse(tokenBody);
            var token = doc.RootElement.TryGetProperty("access_token", out var t) ? t.GetString() : null;
            if (string.IsNullOrWhiteSpace(token))
                throw new InvalidOperationException("JPMorgan OAuth response carried no access_token; refusing to submit");

            return token;
        }

        private async Task<string> GetSecretOrConfigAsync(string secretName, string configKey, string envKey)
        {
            try
            {
                var secret = await _secretClient.GetSecretAsync(secretName);
                if (!string.IsNullOrWhiteSpace(secret.Value.Value))
                    return secret.Value.Value;
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "[JPM-TREASURY] Key Vault secret {Secret} unavailable; trying configuration", secretName);
            }

            return _configuration[configKey]
                ?? Environment.GetEnvironmentVariable(envKey)
                ?? throw new InvalidOperationException(
                    $"{secretName} not configured (Key Vault, {configKey} or {envKey}); refusing to submit");
        }

        private JsonElement? ParseJson(string body, string operationKoreId, JpmorganTreasuryPaymentOrderRequest request)
        {
            try
            {
                return JsonSerializer.Deserialize<JsonElement>(body);
            }
            catch
            {
                return null;
            }
        }

        private static string? ReadString(JsonElement element, string property)
            => element.TryGetProperty(property, out var value) && value.ValueKind == JsonValueKind.String
                ? value.GetString()
                : null;

        private static bool IsBankIssued(string? value)
            => !string.IsNullOrWhiteSpace(value)
               && !PlaceholderValues.Contains(value)
               && !FabricatedReferencePattern.IsMatch(value);
    }
}
