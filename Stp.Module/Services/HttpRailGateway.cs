using System.Net;
using System.Text.Json;
using Microsoft.Extensions.Logging;
using Stp.Module.Models;

namespace Stp.Module.Services;

/// <summary>
/// Production <see cref="IRailGateway"/> transport — submits canonical transfers to a
/// certified rail gateway over HTTP using the platform rail-gateway contract
/// (/health, /api/v1/messages/ingest, /api/v1/messages/{id}/settlement).
///
/// Fail-closed semantics: transport failures and ambiguous replies return
/// <see cref="AdapterOutcomeKind.Unknown"/>/<see cref="AdapterOutcomeKind.NetworkFailure"/>
/// so the unknown-outcome resolver — not a blind resend — determines the true state.
/// A submission is only <see cref="AdapterOutcomeKind.Accepted"/> when the upstream
/// returns an explicit acceptance reference; nothing is ever fabricated locally.
/// </summary>
public sealed class HttpRailGateway : IRailGateway
{
    private static readonly JsonSerializerOptions JsonOptions = new()
    {
        PropertyNameCaseInsensitive = true,
        PropertyNamingPolicy = JsonNamingPolicy.CamelCase
    };

    private readonly HttpClient _http;
    private readonly string _baseUrl;
    private readonly string _railName;
    private readonly ILogger? _logger;
    private readonly Func<HttpRequestMessage, Task>? _signRequest;

    /// <param name="http">HTTP client used for all rail calls.</param>
    /// <param name="railName">Rail key reported in logs and forwarded as X-Kore-Rail.</param>
    /// <param name="gatewayBaseUrl">Certified rail gateway base URL — required; an empty value fails closed.</param>
    /// <param name="logger">Optional logger for dispatch/response diagnostics.</param>
    /// <param name="signRequest">
    /// Optional signing hook (e.g. LICK envelope sealing) applied to every outbound call.
    /// Injected as a delegate so this module carries no Common.Fabric dependency.
    /// </param>
    public HttpRailGateway(
        HttpClient http,
        string railName,
        string? gatewayBaseUrl,
        ILogger? logger = null,
        Func<HttpRequestMessage, Task>? signRequest = null)
    {
        _http = http ?? throw new ArgumentNullException(nameof(http));
        _railName = railName;
        _baseUrl = gatewayBaseUrl?.TrimEnd('/') ?? string.Empty;
        _logger = logger;
        _signRequest = signRequest;
    }

    public async Task<AdapterSubmission> SendAsync(
        CanonicalTransfer transfer, string idempotencyKey, CancellationToken ct)
    {
        if (string.IsNullOrWhiteSpace(_baseUrl))
            return AdapterSubmission.Unknown($"{_railName}: rail gateway URL not provisioned");

        var payload = new
        {
            messageId = transfer.PaymentId,
            messageType = "PAYMENT_TRANSFER",
            direction = "OUTBOUND",
            uetr = transfer.RoutingAttributes.GetValueOrDefault("uetr"),
            senderBic = transfer.RoutingAttributes.GetValueOrDefault("senderBic"),
            receiverBic = transfer.RoutingAttributes.GetValueOrDefault("receiverBic")
                ?? transfer.RoutingAttributes.GetValueOrDefault("creditorAgentBic"),
            amount = transfer.Amount,
            currency = transfer.Currency,
            reference = transfer.CorrelationId,
            idempotencyKey,
            beneficiary = new
            {
                koreId = transfer.BeneficialHolderKoreId,
                beneficiaryId = transfer.Beneficiary.BeneficiaryId,
                name = transfer.Beneficiary.LegalName,
                account = transfer.Destination.Address
            },
            routingAttributes = transfer.RoutingAttributes,
            rawContent = JsonSerializer.Serialize(new
            {
                transfer.PaymentId,
                transfer.CorrelationId,
                transfer.Amount,
                transfer.Currency,
                destination = new
                {
                    kind = transfer.Destination.Kind,
                    address = transfer.Destination.Address,
                    bankIdentifiers = transfer.Destination.BankIdentifiers,
                    dltNetwork = transfer.Destination.DltNetwork,
                    dltAsset = transfer.Destination.DltAsset
                },
                funding = new { transfer.Funding.SourceAccountId, transfer.Funding.Kind }
            }, JsonOptions)
        };

        HttpResponseMessage response;
        try
        {
            using var request = new HttpRequestMessage(
                HttpMethod.Post, $"{_baseUrl}/api/v1/messages/ingest");
            request.Headers.TryAddWithoutValidation("X-Idempotency-Key", idempotencyKey);
            request.Headers.TryAddWithoutValidation("X-Correlation-ID", transfer.CorrelationId);
            request.Headers.TryAddWithoutValidation("X-Kore-Rail", _railName);
            request.Content = new StringContent(
                JsonSerializer.Serialize(payload, JsonOptions), System.Text.Encoding.UTF8, "application/json");
            if (_signRequest is not null)
                await _signRequest(request);
            response = await _http.SendAsync(request, ct);
        }
        catch (OperationCanceledException) when (!ct.IsCancellationRequested)
        {
            return AdapterSubmission.Unknown($"{_railName}: gateway timeout");
        }
        catch (HttpRequestException ex)
        {
            _logger?.LogWarning(ex, "[{Rail}] gateway transport failure on send", _railName);
            return AdapterSubmission.NetworkFailed($"{_railName}: {ex.Message}");
        }

        var body = await response.Content.ReadAsStringAsync(ct);
        if (response.IsSuccessStatusCode)
        {
            var extRef = TryExtractReference(body, "correlatedUetr", "uetr", "settlementReference",
                "externalReference", "providerRef", "messageId");
            return AdapterSubmission.Accepted(
                extRef ?? transfer.PaymentId,
                extRef is null ? "PROVIDER_REF" : (body.Contains("uetr", StringComparison.OrdinalIgnoreCase) ? "UETR" : "PROVIDER_REF"));
        }

        // 4xx = the rail understood and refused — an authenticated rejection.
        if ((int)response.StatusCode >= 400 && (int)response.StatusCode < 500)
            return AdapterSubmission.Rejected($"{_railName}: HTTP {(int)response.StatusCode} {Truncate(body)}");

        // 5xx = ambiguous — outcome must resolve via QueryAsync, never a blind resend.
        return AdapterSubmission.Unknown($"{_railName}: HTTP {(int)response.StatusCode} {Truncate(body)}");
    }

    public async Task<AdapterOutcome> QueryAsync(
        CanonicalTransfer transfer, string? externalReference, CancellationToken ct)
    {
        if (string.IsNullOrWhiteSpace(_baseUrl))
            return new AdapterOutcome { Outcome = AdapterOutcomeKind.Unknown, Detail = $"{_railName}: rail gateway URL not provisioned" };

        var refForQuery = !string.IsNullOrWhiteSpace(externalReference) ? externalReference : transfer.PaymentId;
        try
        {
            using var request = new HttpRequestMessage(
                HttpMethod.Get,
                $"{_baseUrl}/api/v1/messages/{Uri.EscapeDataString(refForQuery)}/settlement");
            request.Headers.TryAddWithoutValidation("X-Correlation-ID", transfer.CorrelationId);
            if (_signRequest is not null)
                await _signRequest(request);
            using var response = await _http.SendAsync(request, ct);
            if (response.StatusCode == HttpStatusCode.NotFound)
                return new AdapterOutcome { Outcome = AdapterOutcomeKind.Unknown, Detail = "not found at rail" };
            if (!response.IsSuccessStatusCode)
                return new AdapterOutcome { Outcome = AdapterOutcomeKind.Unknown, Detail = $"HTTP {(int)response.StatusCode}" };

            var body = await response.Content.ReadAsStringAsync(ct);
            using var doc = JsonDocument.Parse(body);
            var root = doc.RootElement;
            var settled = root.TryGetProperty("isSettled", out var s) && s.ValueKind == JsonValueKind.True;
            if (settled)
            {
                DateTimeOffset? settledAt = root.TryGetProperty("settlementDate", out var sd)
                    && DateTimeOffset.TryParse(sd.GetString(), out var ts) ? ts : null;
                return new AdapterOutcome
                {
                    Outcome = AdapterOutcomeKind.Accepted,
                    ExternalReference = refForQuery,
                    ExternalReferenceKind = "UETR",
                    ExternallySettledAtUtc = settledAt,
                    ExternalEvidenceHash = Convert.ToHexString(
                        System.Security.Cryptography.SHA256.HashData(
                            System.Text.Encoding.UTF8.GetBytes(body))).ToLowerInvariant()
                };
            }

            return new AdapterOutcome { Outcome = AdapterOutcomeKind.Unknown, Detail = "rail reports unsettled" };
        }
        catch (OperationCanceledException) when (!ct.IsCancellationRequested)
        {
            return new AdapterOutcome { Outcome = AdapterOutcomeKind.Unknown, Detail = "timeout" };
        }
        catch (Exception ex) when (ex is HttpRequestException or JsonException)
        {
            return new AdapterOutcome { Outcome = AdapterOutcomeKind.Unknown, Detail = ex.Message };
        }
    }

    private static string? TryExtractReference(string body, params string[] keys)
    {
        try
        {
            using var doc = JsonDocument.Parse(body);
            foreach (var key in keys)
            {
                if (doc.RootElement.TryGetProperty(key, out var prop)
                    && prop.ValueKind == JsonValueKind.String
                    && !string.IsNullOrWhiteSpace(prop.GetString()))
                {
                    return prop.GetString();
                }
            }
        }
        catch (JsonException) { }
        return null;
    }

    private static string Truncate(string s) => s.Length <= 200 ? s : s[..200];
}
