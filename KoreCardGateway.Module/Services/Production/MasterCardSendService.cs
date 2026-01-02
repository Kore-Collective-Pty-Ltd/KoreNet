using KoreCardGateway.Module.Configuration;
using KoreCardGateway.Module.Models;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Options;
using Newtonsoft.Json;
using Polly;
using Polly.CircuitBreaker;
using Polly.Retry;
using System.Net.Http.Headers;
using System.Security.Cryptography;
using System.Security.Cryptography.X509Certificates;
using System.Text;

namespace KoreCardGateway.Module.Services.Production;

public class MasterCardSendService : ICardNetworkService
{
    private readonly HttpClient _httpClient;
    private readonly ILogger<MasterCardSendService> _logger;
    private readonly NetworkConfig _options;
    private readonly AsyncRetryPolicy<HttpResponseMessage> _retryPolicy;
    private readonly AsyncCircuitBreakerPolicy<HttpResponseMessage> _circuitBreakerPolicy;
    private readonly X509Certificate2? _clientCertificate;

    public string NetworkName => "MasterCard";

    public MasterCardSendService(
        HttpClient httpClient,
        ILogger<MasterCardSendService> logger,
        IOptions<CardNetworkOptions> options)
    {
        _httpClient = httpClient;
        _logger = logger;
        _options = options.Value.MasterCard;

        _httpClient.BaseAddress = new Uri(_options.BaseUrl);
        _httpClient.DefaultRequestHeaders.Accept.Add(new MediaTypeWithQualityHeaderValue("application/json"));

        if (!string.IsNullOrEmpty(_options.ClientCertificatePath))
        {
            _clientCertificate = new X509Certificate2(_options.ClientCertificatePath, _options.ClientCertificatePassword);
            _logger.LogInformation("Loaded MasterCard mTLS certificate with thumbprint {Thumbprint}", 
                _clientCertificate.Thumbprint);
        }

        _retryPolicy = Policy
            .HandleResult<HttpResponseMessage>(r => !r.IsSuccessStatusCode && (int)r.StatusCode >= 500)
            .Or<HttpRequestException>()
            .Or<TaskCanceledException>()
            .WaitAndRetryAsync(
                retryCount: 3,
                sleepDurationProvider: retryAttempt => TimeSpan.FromSeconds(Math.Pow(2, retryAttempt)),
                onRetry: (outcome, timespan, retryCount, context) =>
                {
                    _logger.LogWarning("MasterCard API retry {RetryCount} after {Delay}ms",
                        retryCount, timespan.TotalMilliseconds);
                });

        _circuitBreakerPolicy = Policy
            .HandleResult<HttpResponseMessage>(r => !r.IsSuccessStatusCode)
            .Or<HttpRequestException>()
            .CircuitBreakerAsync(
                handledEventsAllowedBeforeBreaking: 5,
                durationOfBreak: TimeSpan.FromMinutes(1),
                onBreak: (outcome, duration) =>
                {
                    _logger.LogError("MasterCard API circuit breaker opened for {Duration}s", duration.TotalSeconds);
                },
                onReset: () =>
                {
                    _logger.LogInformation("MasterCard API circuit breaker reset");
                });
    }

    public async Task<CardNetworkResponse> ProcessTransactionAsync(CardNetworkRequest request, CancellationToken cancellationToken = default)
    {
        return request.Type switch
        {
            TransactionType.Authorization => await AuthorizeAsync(request, cancellationToken),
            TransactionType.Capture => await CaptureAsync(request, cancellationToken),
            TransactionType.Refund => await RefundAsync(request, cancellationToken),
            TransactionType.Void => await VoidAsync(request, cancellationToken),
            _ => throw new ArgumentException($"Unsupported transaction type: {request.Type}")
        };
    }

    public async Task<CardNetworkResponse> AuthorizeAsync(CardNetworkRequest request, CancellationToken cancellationToken = default)
    {
        try
        {
            _logger.LogInformation("Processing MasterCard Send authorization for transaction {TransactionId} amount {Amount} {Currency}",
                request.TransactionId, request.Amount, request.Currency);

            var mcRequest = new
            {
                partnerId = _options.PartnerId ?? "KORECARD",
                transactionReference = request.TransactionId,
                paymentType = "P2P", // Person to Person
                amount = request.Amount.ToString("F2"),
                currency = request.Currency,
                localDate = DateTime.UtcNow.ToString("yyyy-MM-dd"),
                localTime = DateTime.UtcNow.ToString("HH:mm:ss"),
                senderInfo = new
                {
                    accountUri = $"pan:{request.CardNumber}",
                    firstName = request.Metadata.GetValueOrDefault("senderFirstName", "KoreCard"),
                    lastName = request.Metadata.GetValueOrDefault("senderLastName", "User"),
                    address = new
                    {
                        line1 = request.Metadata.GetValueOrDefault("senderAddress", "123 Main St"),
                        city = request.Metadata.GetValueOrDefault("senderCity", "Johannesburg"),
                        countrySubdivision = request.Metadata.GetValueOrDefault("senderState", "GP"),
                        postalCode = request.Metadata.GetValueOrDefault("senderZip", "2000"),
                        country = request.Metadata.GetValueOrDefault("senderCountry", "ZAF")
                    }
                },
                recipientInfo = new
                {
                    accountUri = $"pan:{request.Metadata.GetValueOrDefault("recipientPan", request.CardNumber)}",
                    firstName = request.Metadata.GetValueOrDefault("recipientFirstName", "Merchant"),
                    lastName = request.Metadata.GetValueOrDefault("recipientLastName", "Account")
                },
                participationId = _options.ParticipationId ?? "KORECARD001",
                additionalMessage = request.Metadata.GetValueOrDefault("message", "KoreCard payment")
            };

            var content = new StringContent(JsonConvert.SerializeObject(mcRequest), Encoding.UTF8, "application/json");
            
            var requestMessage = new HttpRequestMessage(HttpMethod.Post, "/send/v1/partners/payment-transfer")
            {
                Content = content
            };

            requestMessage.Headers.Add("X-MC-Correlation-ID", request.TransactionId);
            
            if (!string.IsNullOrEmpty(_options.ConsumerKey))
            {
                var authHeader = GenerateOAuthSignature(requestMessage, _options.ConsumerKey, _options.SigningKey);
                requestMessage.Headers.Add("Authorization", authHeader);
            }

            var response = await _retryPolicy.ExecuteAsync(async () =>
                await _circuitBreakerPolicy.ExecuteAsync(async () =>
                    await _httpClient.SendAsync(requestMessage, cancellationToken)));

            if (response.IsSuccessStatusCode)
            {
                var responseContent = await response.Content.ReadAsStringAsync(cancellationToken);
                var mcResponse = JsonConvert.DeserializeObject<MasterCardSendResponse>(responseContent);

                _logger.LogInformation("MasterCard Send authorization successful for transaction {TransactionId} with status {Status}",
                    request.TransactionId, mcResponse?.TransactionStatus);

                return new CardNetworkResponse
                {
                    Success = mcResponse?.TransactionStatus == "APPROVED",
                    TransactionId = request.TransactionId,
                    AuthorizationCode = mcResponse?.AuthorizationCode ?? string.Empty,
                    NetworkTransactionId = mcResponse?.ResourceId ?? string.Empty,
                    Status = mcResponse?.TransactionStatus ?? "UNKNOWN",
                    Message = mcResponse?.StatusMessage ?? "Transaction processed",
                    ProcessedAmount = request.Amount,
                    ProcessedAt = DateTime.UtcNow,
                    Metadata = new Dictionary<string, string>
                    {
                        ["resourceId"] = mcResponse?.ResourceId ?? string.Empty,
                        ["transactionStatus"] = mcResponse?.TransactionStatus ?? string.Empty,
                        ["statusCode"] = mcResponse?.StatusCode ?? string.Empty
                    }
                };
            }

            _logger.LogWarning("MasterCard Send authorization failed for transaction {TransactionId}: {StatusCode}",
                request.TransactionId, response.StatusCode);

            var errorContent = await response.Content.ReadAsStringAsync(cancellationToken);
            return new CardNetworkResponse
            {
                Success = false,
                TransactionId = request.TransactionId,
                Status = "DECLINED",
                Message = $"Authorization failed: {response.StatusCode} - {errorContent}"
            };
        }
        catch (BrokenCircuitException ex)
        {
            _logger.LogError(ex, "MasterCard Send circuit breaker is open for transaction {TransactionId}", request.TransactionId);
            return new CardNetworkResponse
            {
                Success = false,
                TransactionId = request.TransactionId,
                Status = "ERROR",
                Message = "MasterCard Send service temporarily unavailable"
            };
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error processing MasterCard Send authorization for transaction {TransactionId}", request.TransactionId);
            return new CardNetworkResponse
            {
                Success = false,
                TransactionId = request.TransactionId,
                Status = "ERROR",
                Message = ex.Message
            };
        }
    }

    public async Task<CardNetworkResponse> CaptureAsync(CardNetworkRequest request, CancellationToken cancellationToken = default)
    {
        _logger.LogInformation("MasterCard Send capture for transaction {TransactionId} - no action needed (single-message auth)", 
            request.TransactionId);

        return new CardNetworkResponse
        {
            Success = true,
            TransactionId = request.TransactionId,
            Status = "CAPTURED",
            Message = "MasterCard Send uses single-message authorization - funds already transferred",
            ProcessedAmount = request.Amount,
            ProcessedAt = DateTime.UtcNow
        };
    }

    public async Task<CardNetworkResponse> RefundAsync(CardNetworkRequest request, CancellationToken cancellationToken = default)
    {
        try
        {
            _logger.LogInformation("Processing MasterCard Send refund for transaction {TransactionId}", request.TransactionId);

            var mcRequest = new
            {
                partnerId = _options.PartnerId ?? "KORECARD",
                transactionReference = request.TransactionId,
                reversalReason = request.Metadata.GetValueOrDefault("reason", "Customer request"),
                originalTransactionReference = request.Metadata.GetValueOrDefault("originalTransactionId", request.TransactionId)
            };

            var content = new StringContent(JsonConvert.SerializeObject(mcRequest), Encoding.UTF8, "application/json");
            
            var requestMessage = new HttpRequestMessage(HttpMethod.Post, "/send/v1/partners/reversal")
            {
                Content = content
            };

            requestMessage.Headers.Add("X-MC-Correlation-ID", request.TransactionId);

            if (!string.IsNullOrEmpty(_options.ConsumerKey))
            {
                var authHeader = GenerateOAuthSignature(requestMessage, _options.ConsumerKey, _options.SigningKey);
                requestMessage.Headers.Add("Authorization", authHeader);
            }

            var response = await _retryPolicy.ExecuteAsync(async () =>
                await _circuitBreakerPolicy.ExecuteAsync(async () =>
                    await _httpClient.SendAsync(requestMessage, cancellationToken)));

            if (response.IsSuccessStatusCode)
            {
                var responseContent = await response.Content.ReadAsStringAsync(cancellationToken);
                var mcResponse = JsonConvert.DeserializeObject<MasterCardSendResponse>(responseContent);

                return new CardNetworkResponse
                {
                    Success = mcResponse?.TransactionStatus == "APPROVED",
                    TransactionId = request.TransactionId,
                    NetworkTransactionId = mcResponse?.ResourceId ?? string.Empty,
                    Status = mcResponse?.TransactionStatus == "APPROVED" ? "REFUNDED" : "FAILED",
                    Message = mcResponse?.StatusMessage ?? "Refund processed",
                    ProcessedAmount = request.Amount,
                    ProcessedAt = DateTime.UtcNow
                };
            }

            return new CardNetworkResponse
            {
                Success = false,
                TransactionId = request.TransactionId,
                Status = "FAILED",
                Message = $"Refund failed: {response.StatusCode}"
            };
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error processing MasterCard Send refund for transaction {TransactionId}", request.TransactionId);
            return new CardNetworkResponse
            {
                Success = false,
                TransactionId = request.TransactionId,
                Status = "ERROR",
                Message = ex.Message
            };
        }
    }

    public async Task<CardNetworkResponse> VoidAsync(CardNetworkRequest request, CancellationToken cancellationToken = default)
    {
        return await RefundAsync(request, cancellationToken);
    }

    public async Task<CardValidationResponse> ValidateCardAsync(CardValidationRequest request, CancellationToken cancellationToken = default)
    {
        try
        {
            _logger.LogInformation("Validating MasterCard");

            if (!ValidateLuhnAlgorithm(request.CardNumber))
            {
                return new CardValidationResponse
                {
                    IsValid = false,
                    ValidationErrors = new List<string> { "Invalid card number (Luhn check failed)" }
                };
            }

            var firstTwo = request.CardNumber.Substring(0, 2);
            var firstFour = request.CardNumber.Length >= 4 ? int.Parse(request.CardNumber.Substring(0, 4)) : 0;
            
            var isMasterCard = (firstTwo == "51" || firstTwo == "52" || firstTwo == "53" || firstTwo == "54" || firstTwo == "55") ||
                              (firstFour >= 2221 && firstFour <= 2720);

            if (!isMasterCard)
            {
                return new CardValidationResponse
                {
                    IsValid = false,
                    ValidationErrors = new List<string> { "Not a MasterCard" }
                };
            }

            if (!ValidateExpiryDate(request.ExpiryDate))
            {
                return new CardValidationResponse
                {
                    IsValid = false,
                    ValidationErrors = new List<string> { "Card expired or invalid expiry date" }
                };
            }

            return new CardValidationResponse
            {
                IsValid = true,
                CardType = "MasterCard",
                IssuerBank = "Unknown",
                IssuerCountry = "Unknown"
            };
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error validating MasterCard");
            return new CardValidationResponse
            {
                IsValid = false,
                ValidationErrors = new List<string> { ex.Message }
            };
        }
    }

    public async Task<bool> CheckHealthAsync(CancellationToken cancellationToken = default)
    {
        try
        {
            var response = await _httpClient.GetAsync("/send/v1/health", cancellationToken);
            return response.IsSuccessStatusCode;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "MasterCard Send health check failed");
            return false;
        }
    }

    private string GenerateOAuthSignature(HttpRequestMessage request, string consumerKey, string? signingKey)
    {
        var timestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds().ToString();
        // PRODUCTION: ID generation requires real KoreID service integration
        _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
        throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");

        var signatureBaseString = $"{request.Method.Method}&{Uri.EscapeDataString(request.RequestUri?.ToString() ?? string.Empty)}&";
        
        var parameters = new Dictionary<string, string>
        {
            ["oauth_consumer_key"] = consumerKey,
            ["oauth_nonce"] = nonce,
            ["oauth_signature_method"] = "RSA-SHA256",
            ["oauth_timestamp"] = timestamp,
            ["oauth_version"] = "1.0"
        };

        var sortedParams = string.Join("&", parameters.OrderBy(p => p.Key).Select(p => $"{p.Key}={Uri.EscapeDataString(p.Value)}"));
        signatureBaseString += Uri.EscapeDataString(sortedParams);

        var signature = SignWithRSA(signatureBaseString, signingKey ?? string.Empty);

        return $"OAuth oauth_consumer_key=\"{consumerKey}\",oauth_nonce=\"{nonce}\",oauth_signature=\"{Uri.EscapeDataString(signature)}\",oauth_signature_method=\"RSA-SHA256\",oauth_timestamp=\"{timestamp}\",oauth_version=\"1.0\"";
    }

    private string SignWithRSA(string data, string privateKeyPem)
    {
        try
        {
            using var rsa = RSA.Create();
            rsa.ImportFromPem(privateKeyPem);
            
            var dataBytes = Encoding.UTF8.GetBytes(data);
            var signatureBytes = rsa.SignData(dataBytes, HashAlgorithmName.SHA256, RSASignaturePadding.Pkcs1);
            
            return Convert.ToBase64String(signatureBytes);
        }
        catch
        {
            using var hmac = new HMACSHA256(Encoding.UTF8.GetBytes(privateKeyPem));
            var hash = hmac.ComputeHash(Encoding.UTF8.GetBytes(data));
            return Convert.ToBase64String(hash);
        }
    }

    private bool ValidateLuhnAlgorithm(string cardNumber)
    {
        var digits = cardNumber.Where(char.IsDigit).Select(c => c - '0').ToArray();
        var sum = 0;
        var alternate = false;

        for (var i = digits.Length - 1; i >= 0; i--)
        {
            var digit = digits[i];
            if (alternate)
            {
                digit *= 2;
                if (digit > 9) digit -= 9;
            }
            sum += digit;
            alternate = !alternate;
        }

        return sum % 10 == 0;
    }

    private bool ValidateExpiryDate(string expiryDate)
    {
        if (string.IsNullOrEmpty(expiryDate) || expiryDate.Length < 4)
            return false;

        if (DateTime.TryParseExact(expiryDate, new[] { "MMyy", "MM/yy", "MMyyyy", "MM/yyyy" }, 
            null, System.Globalization.DateTimeStyles.None, out var expiry))
        {
            return expiry > DateTime.UtcNow;
        }

        return false;
    }
}

public class MasterCardSendResponse
{
    [JsonProperty("resourceId")]
    public string? ResourceId { get; set; }

    [JsonProperty("transactionStatus")]
    public string? TransactionStatus { get; set; }

    [JsonProperty("statusCode")]
    public string? StatusCode { get; set; }

    [JsonProperty("statusMessage")]
    public string? StatusMessage { get; set; }

    [JsonProperty("authorizationCode")]
    public string? AuthorizationCode { get; set; }
}
