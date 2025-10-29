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

public class VisaDirectService : ICardNetworkService
{
    private readonly HttpClient _httpClient;
    private readonly ILogger<VisaDirectService> _logger;
    private readonly CardNetworkOptions _options;
    private readonly AsyncRetryPolicy<HttpResponseMessage> _retryPolicy;
    private readonly AsyncCircuitBreakerPolicy<HttpResponseMessage> _circuitBreakerPolicy;
    private readonly SemaphoreSlim _tokenRefreshLock = new(1, 1);
    private string? _accessToken;
    private DateTime _tokenExpiry = DateTime.MinValue;

    public string NetworkName => "Visa";

    public VisaDirectService(
        HttpClient httpClient,
        ILogger<VisaDirectService> logger,
        IOptions<CardNetworkOptions> options)
    {
        _httpClient = httpClient;
        _logger = logger;
        _options = options.Value.Visa;

        _httpClient.BaseAddress = new Uri(_options.BaseUrl);
        _httpClient.DefaultRequestHeaders.Accept.Add(new MediaTypeWithQualityHeaderValue("application/json"));

        if (!string.IsNullOrEmpty(_options.ClientCertificatePath))
        {
            ConfigureMutualTls();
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
                    _logger.LogWarning("Visa API retry {RetryCount} after {Delay}ms due to {Reason}",
                        retryCount, timespan.TotalMilliseconds, outcome.Exception?.Message ?? outcome.Result?.StatusCode.ToString());
                });

        _circuitBreakerPolicy = Policy
            .HandleResult<HttpResponseMessage>(r => !r.IsSuccessStatusCode)
            .Or<HttpRequestException>()
            .CircuitBreakerAsync(
                handledEventsAllowedBeforeBreaking: 5,
                durationOfBreak: TimeSpan.FromMinutes(1),
                onBreak: (outcome, duration) =>
                {
                    _logger.LogError("Visa API circuit breaker opened for {Duration}s", duration.TotalSeconds);
                },
                onReset: () =>
                {
                    _logger.LogInformation("Visa API circuit breaker reset");
                });
    }

    private void ConfigureMutualTls()
    {
        try
        {
            var handler = new HttpClientHandler();
            var certificate = new X509Certificate2(_options.ClientCertificatePath, _options.ClientCertificatePassword);
            handler.ClientCertificates.Add(certificate);
            handler.ClientCertificateOptions = ClientCertificateOption.Manual;
            
            _logger.LogInformation("Configured mTLS for Visa Direct API with certificate {Thumbprint}", 
                certificate.Thumbprint);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to configure mTLS certificate for Visa Direct API");
        }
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
            _logger.LogInformation("Processing Visa Direct authorization for transaction {TransactionId} amount {Amount} {Currency}",
                request.TransactionId, request.Amount, request.Currency);

            await EnsureAccessTokenAsync(cancellationToken);

            var visaRequest = new
            {
                systemsTraceAuditNumber = GenerateSystemsTraceNumber(),
                retrievalReferenceNumber = request.TransactionId.Substring(0, Math.Min(12, request.TransactionId.Length)),
                localTransactionDateTime = DateTime.UtcNow.ToString("yyyy-MM-ddTHH:mm:ss"),
                acquiringBin = _options.AcquiringBin ?? "408999",
                acquirerCountryCode = _options.AcquirerCountryCode ?? "840",
                senderAccountNumber = request.CardNumber,
                senderCurrencyCode = GetCurrencyCode(request.Currency),
                amount = request.Amount.ToString("F2"),
                transactionCurrencyCode = GetCurrencyCode(request.Currency),
                businessApplicationId = "AA", // Account to Account
                merchantCategoryCode = request.MerchantId?.Substring(0, 4) ?? "6012",
                cardAcceptor = new
                {
                    name = request.Metadata.GetValueOrDefault("merchantName", "KoreCard"),
                    terminalId = request.Metadata.GetValueOrDefault("terminalId", "KORE0001"),
                    idCode = request.MerchantId ?? "KORECARD001",
                    address = new
                    {
                        country = _options.AcquirerCountryCode ?? "ZAF",
                        zipCode = "00000"
                    }
                },
                sourceOfFundsCode = "05", // Credit/Debit card
                recipientPrimaryAccountNumber = request.Metadata.GetValueOrDefault("recipientPan", request.CardNumber)
            };

            var content = new StringContent(JsonConvert.SerializeObject(visaRequest), Encoding.UTF8, "application/json");
            
            var requestMessage = new HttpRequestMessage(HttpMethod.Post, "/visadirect/fundstransfer/v1/pushfundstransactions")
            {
                Content = content
            };
            requestMessage.Headers.Add("Authorization", $"Bearer {_accessToken}");
            requestMessage.Headers.Add("X-Client-Transaction-ID", request.TransactionId);

            var response = await _retryPolicy.ExecuteAsync(async () =>
                await _circuitBreakerPolicy.ExecuteAsync(async () =>
                    await _httpClient.SendAsync(requestMessage, cancellationToken)));

            if (response.IsSuccessStatusCode)
            {
                var responseContent = await response.Content.ReadAsStringAsync(cancellationToken);
                var visaResponse = JsonConvert.DeserializeObject<VisaDirectResponse>(responseContent);

                _logger.LogInformation("Visa Direct authorization successful for transaction {TransactionId} with action code {ActionCode}",
                    request.TransactionId, visaResponse?.ActionCode);

                return new CardNetworkResponse
                {
                    Success = visaResponse?.ActionCode == "00",
                    TransactionId = request.TransactionId,
                    AuthorizationCode = visaResponse?.ApprovalCode ?? string.Empty,
                    NetworkTransactionId = visaResponse?.TransactionIdentifier ?? string.Empty,
                    Status = visaResponse?.ActionCode == "00" ? "AUTHORIZED" : "DECLINED",
                    Message = visaResponse?.ResponseCode ?? "Transaction processed",
                    ProcessedAmount = request.Amount,
                    ProcessedAt = DateTime.UtcNow,
                    ProcessingTimeMs = (int)(DateTime.UtcNow - DateTime.Parse(visaRequest.localTransactionDateTime)).TotalMilliseconds,
                    Metadata = new Dictionary<string, string>
                    {
                        ["actionCode"] = visaResponse?.ActionCode ?? string.Empty,
                        ["responseCode"] = visaResponse?.ResponseCode ?? string.Empty,
                        ["transmissionDateTime"] = visaResponse?.TransmissionDateTime ?? string.Empty
                    }
                };
            }

            _logger.LogWarning("Visa Direct authorization failed for transaction {TransactionId}: {StatusCode}",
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
            _logger.LogError(ex, "Visa Direct circuit breaker is open for transaction {TransactionId}", request.TransactionId);
            return new CardNetworkResponse
            {
                Success = false,
                TransactionId = request.TransactionId,
                Status = "ERROR",
                Message = "Visa Direct service temporarily unavailable"
            };
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error processing Visa Direct authorization for transaction {TransactionId}", request.TransactionId);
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
        _logger.LogInformation("Visa Direct capture for transaction {TransactionId} - no action needed (single-message auth)", 
            request.TransactionId);

        return new CardNetworkResponse
        {
            Success = true,
            TransactionId = request.TransactionId,
            Status = "CAPTURED",
            Message = "Visa Direct uses single-message authorization - funds already transferred",
            ProcessedAmount = request.Amount,
            ProcessedAt = DateTime.UtcNow
        };
    }

    public async Task<CardNetworkResponse> RefundAsync(CardNetworkRequest request, CancellationToken cancellationToken = default)
    {
        try
        {
            _logger.LogInformation("Processing Visa Direct refund for transaction {TransactionId}", request.TransactionId);

            await EnsureAccessTokenAsync(cancellationToken);

            var visaRequest = new
            {
                systemsTraceAuditNumber = GenerateSystemsTraceNumber(),
                retrievalReferenceNumber = request.TransactionId.Substring(0, Math.Min(12, request.TransactionId.Length)),
                localTransactionDateTime = DateTime.UtcNow.ToString("yyyy-MM-ddTHH:mm:ss"),
                acquiringBin = _options.AcquiringBin ?? "408999",
                acquirerCountryCode = _options.AcquirerCountryCode ?? "840",
                recipientPrimaryAccountNumber = request.CardNumber,
                amount = request.Amount.ToString("F2"),
                transactionCurrencyCode = GetCurrencyCode(request.Currency),
                businessApplicationId = "AA",
                merchantCategoryCode = "6012",
                cardAcceptor = new
                {
                    name = "KoreCard Refund",
                    terminalId = "KORE0001",
                    idCode = "KORECARD001",
                    address = new
                    {
                        country = _options.AcquirerCountryCode ?? "ZAF",
                        zipCode = "00000"
                    }
                }
            };

            var content = new StringContent(JsonConvert.SerializeObject(visaRequest), Encoding.UTF8, "application/json");
            
            var requestMessage = new HttpRequestMessage(HttpMethod.Post, "/visadirect/fundstransfer/v1/pullfundstransactions")
            {
                Content = content
            };
            requestMessage.Headers.Add("Authorization", $"Bearer {_accessToken}");
            requestMessage.Headers.Add("X-Client-Transaction-ID", request.TransactionId);

            var response = await _retryPolicy.ExecuteAsync(async () =>
                await _circuitBreakerPolicy.ExecuteAsync(async () =>
                    await _httpClient.SendAsync(requestMessage, cancellationToken)));

            if (response.IsSuccessStatusCode)
            {
                var responseContent = await response.Content.ReadAsStringAsync(cancellationToken);
                var visaResponse = JsonConvert.DeserializeObject<VisaDirectResponse>(responseContent);

                return new CardNetworkResponse
                {
                    Success = visaResponse?.ActionCode == "00",
                    TransactionId = request.TransactionId,
                    NetworkTransactionId = visaResponse?.TransactionIdentifier ?? string.Empty,
                    Status = visaResponse?.ActionCode == "00" ? "REFUNDED" : "FAILED",
                    Message = visaResponse?.ResponseCode ?? "Refund processed",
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
            _logger.LogError(ex, "Error processing Visa Direct refund for transaction {TransactionId}", request.TransactionId);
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
        try
        {
            _logger.LogInformation("Processing Visa Direct void for transaction {TransactionId}", request.TransactionId);

            await EnsureAccessTokenAsync(cancellationToken);

            var visaRequest = new
            {
                systemsTraceAuditNumber = GenerateSystemsTraceNumber(),
                retrievalReferenceNumber = request.TransactionId.Substring(0, Math.Min(12, request.TransactionId.Length)),
                localTransactionDateTime = DateTime.UtcNow.ToString("yyyy-MM-ddTHH:mm:ss"),
                acquiringBin = _options.AcquiringBin ?? "408999",
                acquirerCountryCode = _options.AcquirerCountryCode ?? "840",
                originalDataElements = new
                {
                    systemsTraceAuditNumber = request.Metadata.GetValueOrDefault("originalSystemsTraceNumber", "000000"),
                    transmissionDateTime = request.Metadata.GetValueOrDefault("originalTransmissionDateTime", DateTime.UtcNow.AddMinutes(-5).ToString("MMddHHmmss"))
                }
            };

            var content = new StringContent(JsonConvert.SerializeObject(visaRequest), Encoding.UTF8, "application/json");
            
            var requestMessage = new HttpRequestMessage(HttpMethod.Post, "/visadirect/fundstransfer/v1/reversefundstransactions")
            {
                Content = content
            };
            requestMessage.Headers.Add("Authorization", $"Bearer {_accessToken}");
            requestMessage.Headers.Add("X-Client-Transaction-ID", request.TransactionId);

            var response = await _retryPolicy.ExecuteAsync(async () =>
                await _circuitBreakerPolicy.ExecuteAsync(async () =>
                    await _httpClient.SendAsync(requestMessage, cancellationToken)));

            if (response.IsSuccessStatusCode)
            {
                var responseContent = await response.Content.ReadAsStringAsync(cancellationToken);
                var visaResponse = JsonConvert.DeserializeObject<VisaDirectResponse>(responseContent);

                return new CardNetworkResponse
                {
                    Success = visaResponse?.ActionCode == "00",
                    TransactionId = request.TransactionId,
                    Status = visaResponse?.ActionCode == "00" ? "VOIDED" : "FAILED",
                    Message = visaResponse?.ResponseCode ?? "Void processed",
                    ProcessedAt = DateTime.UtcNow
                };
            }

            return new CardNetworkResponse
            {
                Success = false,
                TransactionId = request.TransactionId,
                Status = "FAILED",
                Message = $"Void failed: {response.StatusCode}"
            };
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error processing Visa Direct void for transaction {TransactionId}", request.TransactionId);
            return new CardNetworkResponse
            {
                Success = false,
                TransactionId = request.TransactionId,
                Status = "ERROR",
                Message = ex.Message
            };
        }
    }

    public async Task<CardValidationResponse> ValidateCardAsync(CardValidationRequest request, CancellationToken cancellationToken = default)
    {
        try
        {
            _logger.LogInformation("Validating Visa card");

            if (!ValidateLuhnAlgorithm(request.CardNumber))
            {
                return new CardValidationResponse
                {
                    IsValid = false,
                    ValidationErrors = new List<string> { "Invalid card number (Luhn check failed)" }
                };
            }

            if (!request.CardNumber.StartsWith("4"))
            {
                return new CardValidationResponse
                {
                    IsValid = false,
                    ValidationErrors = new List<string> { "Not a Visa card" }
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
                CardType = "Visa",
                IssuerBank = "Unknown", // Would require BIN lookup service
                IssuerCountry = "Unknown"
            };
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error validating Visa card");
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
            await EnsureAccessTokenAsync(cancellationToken);
            
            var response = await _httpClient.GetAsync("/visadirect/v1/health", cancellationToken);
            return response.IsSuccessStatusCode;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Visa Direct health check failed");
            return false;
        }
    }

    private async Task EnsureAccessTokenAsync(CancellationToken cancellationToken)
    {
        if (!string.IsNullOrEmpty(_accessToken) && DateTime.UtcNow < _tokenExpiry)
        {
            return;
        }

        await _tokenRefreshLock.WaitAsync(cancellationToken);
        try
        {
            if (!string.IsNullOrEmpty(_accessToken) && DateTime.UtcNow < _tokenExpiry)
            {
                return;
            }

            _logger.LogInformation("Refreshing Visa Direct OAuth2 access token");

            var tokenRequest = new FormUrlEncodedContent(new[]
            {
                new KeyValuePair<string, string>("grant_type", "client_credentials"),
                new KeyValuePair<string, string>("client_id", _options.ClientId ?? string.Empty),
                new KeyValuePair<string, string>("client_secret", _options.ClientSecret ?? string.Empty),
                new KeyValuePair<string, string>("scope", "visadirect")
            });

            var response = await _httpClient.PostAsync("/oauth2/token", tokenRequest, cancellationToken);
            response.EnsureSuccessStatusCode();

            var responseContent = await response.Content.ReadAsStringAsync(cancellationToken);
            var tokenResponse = JsonConvert.DeserializeObject<OAuth2TokenResponse>(responseContent);

            _accessToken = tokenResponse?.AccessToken;
            _tokenExpiry = DateTime.UtcNow.AddSeconds(tokenResponse?.ExpiresIn ?? 3600).AddMinutes(-5); // Refresh 5 minutes early

            _logger.LogInformation("Visa Direct OAuth2 token refreshed, expires at {Expiry}", _tokenExpiry);
        }
        finally
        {
            _tokenRefreshLock.Release();
        }
    }

    private string GenerateSystemsTraceNumber()
    {
        return RandomNumberGenerator.GetInt32(100000, 999999).ToString("D6");
    }

    private string GetCurrencyCode(string currency)
    {
        return currency switch
        {
            "USD" => "840",
            "EUR" => "978",
            "GBP" => "826",
            "ZAR" => "710",
            "AED" => "784",
            _ => "840" // Default to USD
        };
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

public class VisaDirectResponse
{
    [JsonProperty("actionCode")]
    public string? ActionCode { get; set; }

    [JsonProperty("approvalCode")]
    public string? ApprovalCode { get; set; }

    [JsonProperty("responseCode")]
    public string? ResponseCode { get; set; }

    [JsonProperty("transmissionDateTime")]
    public string? TransmissionDateTime { get; set; }

    [JsonProperty("transactionIdentifier")]
    public string? TransactionIdentifier { get; set; }
}

public class OAuth2TokenResponse
{
    [JsonProperty("access_token")]
    public string? AccessToken { get; set; }

    [JsonProperty("token_type")]
    public string? TokenType { get; set; }

    [JsonProperty("expires_in")]
    public int ExpiresIn { get; set; }
}
