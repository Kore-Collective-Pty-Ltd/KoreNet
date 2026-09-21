using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;

namespace PaymentReconciliation.Module.Services;

public sealed class HttpPaymentReconciliationBackendReadiness : IPaymentReconciliationBackendReadiness
{
    private readonly HttpClient _httpClient;
    private readonly IConfiguration _configuration;
    private readonly ILogger<HttpPaymentReconciliationBackendReadiness> _logger;

    public HttpPaymentReconciliationBackendReadiness(
        HttpClient httpClient,
        IConfiguration configuration,
        ILogger<HttpPaymentReconciliationBackendReadiness> logger)
    {
        _httpClient = httpClient;
        _configuration = configuration;
        _logger = logger;
    }

    public async Task<BackendReadinessResult> CheckAsync(CancellationToken cancellationToken = default)
    {
        var configuredUrl = _configuration["PaymentReconciliation:BackendReadinessUrl"];
        if (!Uri.TryCreate(configuredUrl, UriKind.Absolute, out var readinessUri) ||
            (!string.Equals(readinessUri.Scheme, Uri.UriSchemeHttp, StringComparison.OrdinalIgnoreCase) &&
             !string.Equals(readinessUri.Scheme, Uri.UriSchemeHttps, StringComparison.OrdinalIgnoreCase)))
        {
            return new BackendReadinessResult(false, "Backend readiness endpoint is not configured.");
        }

        try
        {
            using var response = await _httpClient.GetAsync(
                readinessUri,
                HttpCompletionOption.ResponseHeadersRead,
                cancellationToken);

            return response.IsSuccessStatusCode
                ? new BackendReadinessResult(true, "Backend readiness endpoint is reachable.")
                : new BackendReadinessResult(
                    false,
                    $"Backend readiness endpoint returned HTTP {(int)response.StatusCode}.");
        }
        catch (OperationCanceledException) when (!cancellationToken.IsCancellationRequested)
        {
            _logger.LogWarning("Payment reconciliation backend readiness check timed out");
            return new BackendReadinessResult(false, "Backend readiness endpoint timed out.");
        }
        catch (HttpRequestException exception)
        {
            _logger.LogWarning(exception, "Payment reconciliation backend readiness endpoint is unreachable");
            return new BackendReadinessResult(false, "Backend readiness endpoint is unreachable.");
        }
    }
}