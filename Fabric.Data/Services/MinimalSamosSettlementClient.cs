using System;
using System.Net.Http;
using System.Net.Http.Headers;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;

namespace Fabric.Data.Services
{
    public interface IMinimalSamosSettlementClient
    {
        Task<SamosSettlementResult> ExecuteSamosTransferAsync(SamosTransferRequest request);
    }

    /// <summary>
    /// Submits a domestic ZAR settlement request to KoreNet's own Universal Settlement API
    /// (UniversalSettlementController, POST api/universal/settlement). Despite its historical name,
    /// this client does not connect to SARB SAMOS; SAMOS finality is only established by evidence
    /// returned from a SAMOS-participant bank.
    /// Every credential, endpoint and ordering party must come from approved configuration;
    /// the client fails closed without contacting the endpoint when any of them is missing.
    /// </summary>
    public class MinimalSamosSettlementClient : IMinimalSamosSettlementClient
    {
        public const string StatusUnknown = "UNKNOWN";
        public const string StatusRejected = "REJECTED";
        private static readonly TimeSpan RequestTimeout = TimeSpan.FromSeconds(120);
        private const int MaxErrorBodyLength = 500;

        private readonly ILogger<MinimalSamosSettlementClient> _logger;
        private readonly HttpClient _httpClient;
        private readonly IConfiguration _configuration;

        public MinimalSamosSettlementClient(
            ILogger<MinimalSamosSettlementClient> logger,
            HttpClient httpClient,
            IConfiguration configuration)
        {
            _logger = logger;
            _httpClient = httpClient;
            _configuration = configuration;
        }

        public async Task<SamosSettlementResult> ExecuteSamosTransferAsync(SamosTransferRequest request)
        {
            if (request is null)
            {
                return Rejected("Settlement request is required (fail-closed).");
            }

            var requestError = ValidateRequest(request);
            if (requestError is not null)
            {
                _logger.LogError("UNIVERSAL SETTLEMENT: request rejected before submission: {Reason}", requestError);
                return Rejected(requestError);
            }

            SettlementSettings settings;
            try
            {
                settings = SettlementSettings.Load(_configuration);
            }
            catch (InvalidOperationException ex)
            {
                _logger.LogError("UNIVERSAL SETTLEMENT: configuration rejected before submission: {Reason}", ex.Message);
                return Rejected(ex.Message);
            }

            var transferId = $"TRF-{DateTime.UtcNow:yyyyMMddHHmmssffff}";
            var correlationId = string.IsNullOrWhiteSpace(request.TransactionReference)
                ? transferId
                : request.TransactionReference.Trim();
            var idempotencyKey = $"IDEM-{correlationId}";
            var timestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds();

            var settlementPayload = new
            {
                transactionType = "DOMESTIC_RTGS",
                workflow = "T+0",
                koreId = transferId,
                uetr = Guid.NewGuid().ToString(),
                amount = request.Amount,
                currency = request.Currency.Trim(),
                purpose = FirstNonBlank(request.Reference, request.TransactionReference)
                    ?? $"KORENET UNIVERSAL SETTLEMENT {transferId}",
                valueDate = DateTime.UtcNow.ToString("yyyy-MM-dd"),
                settlementPolicy = "T+0",
                chargeDetails = "OUR",
                riskClassification = "domestic",
                beneficiary = new
                {
                    accountNumber = request.CreditAccount,
                    accountName = request.BeneficiaryName,
                    swiftCode = request.BeneficiarySwift.Trim(),
                    bankName = request.BeneficiaryBank,
                    currency = request.Currency.Trim()
                },
                orderingCustomer = new
                {
                    name = settings.OrderingName,
                    account = request.DebitAccount,
                    bank = settings.OrderingBank,
                    swift = settings.OrderingSwift,
                    address = settings.OrderingAddress
                }
            };

            var payloadJson = JsonSerializer.Serialize(settlementPayload, new JsonSerializerOptions
            {
                PropertyNamingPolicy = JsonNamingPolicy.CamelCase,
                WriteIndented = false
            });

            using var httpRequest = new HttpRequestMessage(HttpMethod.Post, settings.Endpoint)
            {
                Content = new StringContent(payloadJson, Encoding.UTF8, "application/json")
            };
            httpRequest.Headers.Authorization = new AuthenticationHeaderValue("Bearer", settings.BearerToken);
            httpRequest.Headers.Add("x-lick-ts", timestamp.ToString());
            httpRequest.Headers.Add("x-lick-sig", ComputeLickSignature(settings.LickHmacKey, payloadJson, timestamp));
            httpRequest.Headers.Add("idempotency_key", idempotencyKey);
            httpRequest.Headers.Add("X-KoreNet-Client", "fabric-data/universal-settlement");
            httpRequest.Headers.Add("X-Correlation-ID", correlationId);

            _logger.LogInformation(
                "UNIVERSAL SETTLEMENT: submitting {Amount} {Currency} to account {Account} (correlationId {CorrelationId})",
                request.Amount, request.Currency, MaskAccount(request.CreditAccount), correlationId);

            HttpResponseMessage response;
            string responseContent;
            using (var timeout = new CancellationTokenSource(RequestTimeout))
            {
                try
                {
                    response = await _httpClient.SendAsync(httpRequest, timeout.Token);
                    responseContent = await response.Content.ReadAsStringAsync(timeout.Token);
                }
                catch (OperationCanceledException ex) when (timeout.IsCancellationRequested)
                {
                    _logger.LogError(ex,
                        "UNIVERSAL SETTLEMENT: outcome unknown after timeout (correlationId {CorrelationId})", correlationId);
                    return Unknown(
                        $"Universal settlement outcome is unknown after {RequestTimeout.TotalSeconds:F0}s timeout; " +
                        $"reconcile before any retry (idempotency key {idempotencyKey}).");
                }
                catch (HttpRequestException ex)
                {
                    _logger.LogError(ex,
                        "UNIVERSAL SETTLEMENT: transport failure (correlationId {CorrelationId})", correlationId);
                    return Unknown(
                        $"Universal settlement transport failure; reconcile before any retry (idempotency key {idempotencyKey}).");
                }
            }

            using (response)
            {
                _logger.LogInformation("UNIVERSAL SETTLEMENT: response {StatusCode} (correlationId {CorrelationId})",
                    (int)response.StatusCode, correlationId);

                if (!response.IsSuccessStatusCode)
                {
                    return Rejected(
                        $"Universal settlement API returned {(int)response.StatusCode}: {Truncate(responseContent)}");
                }

                UniversalSettlementResponse? result;
                try
                {
                    result = JsonSerializer.Deserialize<UniversalSettlementResponse>(responseContent,
                        new JsonSerializerOptions { PropertyNameCaseInsensitive = true });
                }
                catch (JsonException ex)
                {
                    _logger.LogError(ex,
                        "UNIVERSAL SETTLEMENT: unparseable success response (correlationId {CorrelationId})", correlationId);
                    return Unknown(
                        "Universal settlement API returned a success status with an unparseable body; outcome must be reconciled.");
                }

                if (result is null || !result.Success)
                {
                    return Rejected(result?.ErrorMessage ?? "Universal settlement API returned success=false.");
                }

                var reference = FirstNonBlank(result.EscrowId, result.KoreId);
                if (reference is null || string.IsNullOrWhiteSpace(result.SettlementStatus))
                {
                    return Unknown(
                        "Universal settlement API reported success without a reference and settlement status; outcome must be reconciled.");
                }

                _logger.LogInformation(
                    "UNIVERSAL SETTLEMENT: accepted with reference {Reference}, status {Status} (correlationId {CorrelationId})",
                    reference, result.SettlementStatus, correlationId);

                return new SamosSettlementResult
                {
                    Success = true,
                    SamosReference = reference,
                    SettlementStatus = result.SettlementStatus,
                    SettlementTimestamp = result.ProcessedAt == default ? DateTime.UtcNow : result.ProcessedAt
                };
            }
        }

        internal static string? ValidateRequest(SamosTransferRequest request)
        {
            if (request.Amount <= 0)
                return "Amount must be greater than zero (fail-closed).";
            if (string.IsNullOrWhiteSpace(request.Currency) || request.Currency.Trim().Length != 3)
                return "Currency must be an ISO 4217 code (fail-closed).";
            if (string.IsNullOrWhiteSpace(request.DebitAccount))
                return "Debit (ordering) account is required (fail-closed).";
            if (string.IsNullOrWhiteSpace(request.CreditAccount))
                return "Credit (beneficiary) account is required (fail-closed).";
            if (string.IsNullOrWhiteSpace(request.BeneficiaryName))
                return "Beneficiary name is required (fail-closed).";
            if (string.IsNullOrWhiteSpace(request.BeneficiaryBank))
                return "Beneficiary bank is required (fail-closed).";
            if (!IsBic(request.BeneficiarySwift))
                return "Beneficiary BIC must be an 8 or 11 character ISO 9362 code (fail-closed).";
            return null;
        }

        internal static string MaskAccount(string? account)
        {
            if (string.IsNullOrWhiteSpace(account)) return "****";
            var trimmed = account.Trim();
            return trimmed.Length <= 4 ? "****" : $"****{trimmed[^4..]}";
        }

        internal static string ComputeLickSignature(string key, string payloadJson, long timestamp)
        {
            byte[] keyBytes;
            try
            {
                keyBytes = Convert.FromBase64String(key);
            }
            catch (FormatException)
            {
                keyBytes = Encoding.UTF8.GetBytes(key);
            }

            using var hmac = new HMACSHA256(keyBytes);
            var signature = hmac.ComputeHash(Encoding.UTF8.GetBytes(payloadJson + "\n" + timestamp));
            return Convert.ToHexString(signature).ToLowerInvariant();
        }

        private static bool IsBic(string? value)
        {
            if (string.IsNullOrWhiteSpace(value)) return false;
            var bic = value.Trim();
            if (bic.Length is not (8 or 11)) return false;
            foreach (var c in bic)
            {
                if (!char.IsAsciiLetterOrDigit(c)) return false;
            }
            return true;
        }

        private static string? FirstNonBlank(params string?[] values)
        {
            foreach (var value in values)
            {
                if (!string.IsNullOrWhiteSpace(value)) return value;
            }
            return null;
        }

        private static string Truncate(string value) =>
            value.Length > MaxErrorBodyLength ? value[..MaxErrorBodyLength] : value;

        private static SamosSettlementResult Rejected(string message) => new()
        {
            Success = false,
            SettlementStatus = StatusRejected,
            ErrorMessage = message
        };

        private static SamosSettlementResult Unknown(string message) => new()
        {
            Success = false,
            SettlementStatus = StatusUnknown,
            ErrorMessage = message
        };

        private sealed record SettlementSettings(
            Uri Endpoint,
            string BearerToken,
            string LickHmacKey,
            string OrderingName,
            string OrderingBank,
            string OrderingSwift,
            string? OrderingAddress)
        {
            public static SettlementSettings Load(IConfiguration configuration)
            {
                var endpointValue = Require(configuration, "KoreNet:SettlementEndpoint", "KORENET_SETTLEMENT_ENDPOINT");
                if (!Uri.TryCreate(endpointValue.Trim(), UriKind.Absolute, out var endpoint) || !IsAllowedEndpoint(endpoint))
                {
                    throw new InvalidOperationException(
                        "KoreNet:SettlementEndpoint must be an absolute HTTPS URI, or HTTP only for an in-cluster " +
                        "*.svc.cluster.local host (fail-closed).");
                }

                var swift = Require(configuration, "KoreNet:OrderingCustomer:Swift", "KORENET_ORDERING_CUSTOMER_SWIFT");
                if (!IsBic(swift))
                {
                    throw new InvalidOperationException(
                        "KoreNet:OrderingCustomer:Swift must be an 8 or 11 character ISO 9362 code (fail-closed).");
                }

                return new SettlementSettings(
                    endpoint,
                    Require(configuration, "KoreNet:ProdToken", "KORENET_PROD_TOKEN"),
                    Require(configuration, "KoreNet:LickHmacKey", "LICK_HMAC_KEY"),
                    Require(configuration, "KoreNet:OrderingCustomer:Name", "KORENET_ORDERING_CUSTOMER_NAME"),
                    Require(configuration, "KoreNet:OrderingCustomer:Bank", "KORENET_ORDERING_CUSTOMER_BANK"),
                    swift.Trim(),
                    configuration["KoreNet:OrderingCustomer:Address"]);
            }

            private static bool IsAllowedEndpoint(Uri endpoint) =>
                endpoint.Scheme == Uri.UriSchemeHttps
                || (endpoint.Scheme == Uri.UriSchemeHttp
                    && endpoint.Host.EndsWith(".svc.cluster.local", StringComparison.OrdinalIgnoreCase));

            private static string Require(IConfiguration configuration, string key, string environmentVariable)
            {
                var value = configuration[key] ?? Environment.GetEnvironmentVariable(environmentVariable);
                if (string.IsNullOrWhiteSpace(value))
                {
                    throw new InvalidOperationException(
                        $"{key} is not configured; universal settlement submission is disabled (fail-closed).");
                }
                return value;
            }
        }
    }

    public class SamosTransferRequest
    {
        public string TransactionReference { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = "ZAR";
        public string DebitAccount { get; set; } = string.Empty;
        public string CreditAccount { get; set; } = string.Empty;
        public string BeneficiaryName { get; set; } = string.Empty;
        public string BeneficiaryBank { get; set; } = string.Empty;
        public string BeneficiarySwift { get; set; } = string.Empty;
        public string Reference { get; set; } = string.Empty;
    }

    public class SamosSettlementResult
    {
        public bool Success { get; set; }
        public string SamosReference { get; set; } = string.Empty;
        public string SettlementStatus { get; set; } = string.Empty;
        public DateTime SettlementTimestamp { get; set; }
        public string? ErrorMessage { get; set; }
    }

    public class SamosResponse
    {
        public string TransactionId { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public string Message { get; set; } = string.Empty;
    }

    /// <summary>
    /// Mirrors the server-side UniversalSettlementResponse from UniversalSettlementController.
    /// Deserialized with PropertyNameCaseInsensitive = true.
    /// </summary>
    public class UniversalSettlementResponse
    {
        public bool Success { get; set; }
        public string Method { get; set; } = string.Empty;
        public string KoreId { get; set; } = string.Empty;
        public string Uetr { get; set; } = string.Empty;
        public string EscrowId { get; set; } = string.Empty;
        public string EscrowAddress { get; set; } = string.Empty;
        public string ContractHash { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string SettlementStatus { get; set; } = string.Empty;
        public DateTime ProcessedAt { get; set; }
        public string? ErrorMessage { get; set; }
    }
}
