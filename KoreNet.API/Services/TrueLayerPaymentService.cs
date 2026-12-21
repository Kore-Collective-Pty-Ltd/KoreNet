using System.Net.Http.Headers;
using System.Text;
using System.Text.Json;
using KoreNet.API.Models.TrueLayer;

namespace KoreNet.API.Services;

public interface ITrueLayerPaymentService
{
    Task<TrueLayerPaymentResult> CreatePaymentAsync(
        TrueLayerPaymentRequest request,
        TrueLayerPaymentAuthorization authorization,
        CancellationToken cancellationToken = default);

    Task<TrueLayerPaymentResult> GetPaymentAsync(
        string paymentId,
        string correlationId,
        CancellationToken cancellationToken = default);
}

/// <summary>
/// Initiates TrueLayer payments. Every path is fail-closed: the service either performs
/// the real HTTP call and returns TrueLayer's own answer, or it raises. It never reports
/// a payment as created without a response from TrueLayer saying so.
///
/// Authorisation is required and carried, not decided here. The service will not transmit
/// without a <see cref="TrueLayerPaymentAuthorization"/> issued by the approval gate, so
/// no automated caller can initiate a payment on its own.
/// </summary>
public sealed class TrueLayerPaymentService : ITrueLayerPaymentService
{
    private const string PaymentsPath = "/v3/payments";

    private readonly HttpClient _httpClient;
    private readonly IConfiguration _configuration;
    private readonly TrueLayerRequestSigner _signer;
    private readonly ILogger<TrueLayerPaymentService> _logger;

    public TrueLayerPaymentService(
        HttpClient httpClient,
        IConfiguration configuration,
        TrueLayerRequestSigner signer,
        ILogger<TrueLayerPaymentService> logger)
    {
        _httpClient = httpClient;
        _configuration = configuration;
        _signer = signer;
        _logger = logger;
    }

    public async Task<TrueLayerPaymentResult> CreatePaymentAsync(
        TrueLayerPaymentRequest request,
        TrueLayerPaymentAuthorization authorization,
        CancellationToken cancellationToken = default)
    {
        ArgumentNullException.ThrowIfNull(request);
        EnsureAuthorized(authorization);
        EnsureRequestIsSane(request);

        var body = JsonSerializer.Serialize(new
        {
            amount_in_minor = request.AmountInMinor,
            currency = request.Currency,
            payment_method = new
            {
                type = "bank_transfer",
                beneficiary = new
                {
                    type = "external_account",
                    account_holder_name = request.BeneficiaryName,
                    reference = request.Reference,
                    account_identifier = new
                    {
                        type = "sort_code_account_number",
                        sort_code = request.BeneficiarySortCode,
                        account_number = request.BeneficiaryAccountNumber,
                    },
                },
            },
        });

        var signedHeaders = new[]
        {
            new KeyValuePair<string, string>("Idempotency-Key", request.IdempotencyKey),
        };

        // Signature covers the exact bytes sent; body must not be re-serialised after this.
        var signature = _signer.Sign("POST", PaymentsPath, signedHeaders, body);
        var accessToken = await GetAccessTokenAsync("payments", cancellationToken);

        using var httpRequest = new HttpRequestMessage(HttpMethod.Post, PaymentsPath)
        {
            Content = new StringContent(body, Encoding.UTF8, "application/json"),
        };
        httpRequest.Headers.Authorization = new AuthenticationHeaderValue("Bearer", accessToken);
        httpRequest.Headers.Add("Idempotency-Key", request.IdempotencyKey);
        httpRequest.Headers.Add("Tl-Signature", signature);

        _logger.LogInformation(
            "TrueLayer payment initiate. CorrelationId={CorrelationId} RunbookId={RunbookId} "
            + "AuthorizationReference={AuthorizationReference} ApprovedBy={ApprovedBy} "
            + "IdempotencyKey={IdempotencyKey} AmountInMinor={AmountInMinor} Currency={Currency}",
            authorization.CorrelationId,
            authorization.RunbookId,
            authorization.AuthorizationReference,
            authorization.ApprovedBy,
            request.IdempotencyKey,
            request.AmountInMinor,
            request.Currency);

        var response = await _httpClient.SendAsync(httpRequest, cancellationToken);
        var responseBody = await response.Content.ReadAsStringAsync(cancellationToken);

        if (!response.IsSuccessStatusCode)
        {
            _logger.LogError(
                "TrueLayer payment rejected. CorrelationId={CorrelationId} Status={StatusCode} Body={Body}",
                authorization.CorrelationId,
                (int)response.StatusCode,
                responseBody);

            throw new InvalidOperationException(
                $"TrueLayer rejected the payment ({(int)response.StatusCode}). The payment was NOT "
                + $"created. CorrelationId={authorization.CorrelationId}. Response: {responseBody}");
        }

        return ParseResult(responseBody, authorization.CorrelationId);
    }

    public async Task<TrueLayerPaymentResult> GetPaymentAsync(
        string paymentId,
        string correlationId,
        CancellationToken cancellationToken = default)
    {
        if (string.IsNullOrWhiteSpace(paymentId))
        {
            throw new ArgumentException("paymentId is required.", nameof(paymentId));
        }

        var accessToken = await GetAccessTokenAsync("payments", cancellationToken);

        using var httpRequest = new HttpRequestMessage(HttpMethod.Get, $"{PaymentsPath}/{paymentId}");
        httpRequest.Headers.Authorization = new AuthenticationHeaderValue("Bearer", accessToken);

        var response = await _httpClient.SendAsync(httpRequest, cancellationToken);
        var responseBody = await response.Content.ReadAsStringAsync(cancellationToken);

        if (!response.IsSuccessStatusCode)
        {
            throw new InvalidOperationException(
                $"TrueLayer payment status lookup failed ({(int)response.StatusCode}) for {paymentId}. "
                + $"Status is UNKNOWN — do not infer success. Response: {responseBody}");
        }

        return ParseResult(responseBody, correlationId);
    }

    private static void EnsureAuthorized(TrueLayerPaymentAuthorization authorization)
    {
        ArgumentNullException.ThrowIfNull(authorization);

        if (string.IsNullOrWhiteSpace(authorization.AuthorizationReference)
            || string.IsNullOrWhiteSpace(authorization.RunbookId)
            || string.IsNullOrWhiteSpace(authorization.ApprovedBy)
            || string.IsNullOrWhiteSpace(authorization.CorrelationId))
        {
            throw new InvalidOperationException(
                "TrueLayer payment initiation requires a complete authorization "
                + "(AuthorizationReference, RunbookId, ApprovedBy, CorrelationId) issued by the "
                + "approval gate. Refusing to transmit an unauthorised payment.");
        }
    }

    private static void EnsureRequestIsSane(TrueLayerPaymentRequest request)
    {
        if (request.AmountInMinor <= 0)
        {
            throw new ArgumentException(
                "AmountInMinor must be a positive integer in minor units.", nameof(request));
        }

        if (string.IsNullOrWhiteSpace(request.IdempotencyKey))
        {
            throw new ArgumentException(
                "IdempotencyKey is required; without it a retry becomes a second payment.",
                nameof(request));
        }

        if (string.IsNullOrWhiteSpace(request.Currency)
            || string.IsNullOrWhiteSpace(request.BeneficiaryName)
            || string.IsNullOrWhiteSpace(request.BeneficiaryAccountNumber)
            || string.IsNullOrWhiteSpace(request.BeneficiarySortCode)
            || string.IsNullOrWhiteSpace(request.Reference))
        {
            throw new ArgumentException(
                "Currency, beneficiary details and reference are all required.", nameof(request));
        }
    }

    private static TrueLayerPaymentResult ParseResult(string responseBody, string correlationId)
    {
        JsonElement root;
        try
        {
            root = JsonSerializer.Deserialize<JsonElement>(responseBody);
        }
        catch (JsonException ex)
        {
            throw new InvalidOperationException(
                "TrueLayer returned a success status with an unparseable body; payment state is "
                + $"UNKNOWN. CorrelationId={correlationId}. Body: {responseBody}", ex);
        }

        var paymentId = root.TryGetProperty("id", out var id) ? id.GetString() : null;
        var status = root.TryGetProperty("status", out var st) ? st.GetString() : null;

        if (string.IsNullOrWhiteSpace(paymentId) || string.IsNullOrWhiteSpace(status))
        {
            throw new InvalidOperationException(
                "TrueLayer response is missing id or status; payment state is UNKNOWN. "
                + $"CorrelationId={correlationId}. Body: {responseBody}");
        }

        return new TrueLayerPaymentResult
        {
            PaymentId = paymentId,
            Status = status,
            RawResponse = responseBody,
            CorrelationId = correlationId,
            ReceivedAtUtc = DateTimeOffset.UtcNow,
        };
    }

    private async Task<string> GetAccessTokenAsync(string scope, CancellationToken cancellationToken)
    {
        var clientId = _configuration["OpenBanking:TrueLayer:ClientId"];
        var clientSecret = _configuration["OpenBanking:TrueLayer:ClientSecret"];
        if (string.IsNullOrWhiteSpace(clientId) || string.IsNullOrWhiteSpace(clientSecret))
        {
            throw new InvalidOperationException(
                "TrueLayer OAuth credentials are not configured "
                + "(OpenBanking:TrueLayer:ClientId / :ClientSecret).");
        }

        var isSandbox = clientId.StartsWith("sandbox-", StringComparison.OrdinalIgnoreCase);
        var authBaseUrl = _configuration["OpenBanking:TrueLayer:AuthBaseUrl"]
            ?? (isSandbox ? "https://auth.truelayer-sandbox.com" : "https://auth.truelayer.com");

        using var tokenRequest = new HttpRequestMessage(HttpMethod.Post, $"{authBaseUrl}/connect/token")
        {
            Content = new FormUrlEncodedContent(new Dictionary<string, string>
            {
                ["grant_type"] = "client_credentials",
                ["client_id"] = clientId,
                ["client_secret"] = clientSecret,
                ["scope"] = scope,
            }),
        };

        var response = await _httpClient.SendAsync(tokenRequest, cancellationToken);
        var body = await response.Content.ReadAsStringAsync(cancellationToken);
        if (!response.IsSuccessStatusCode)
        {
            throw new InvalidOperationException(
                $"TrueLayer token request failed ({(int)response.StatusCode}): {body}");
        }

        var token = JsonSerializer.Deserialize<JsonElement>(body)
            .TryGetProperty("access_token", out var at) ? at.GetString() : null;

        return string.IsNullOrWhiteSpace(token)
            ? throw new InvalidOperationException("TrueLayer token response contained no access_token.")
            : token;
    }
}
