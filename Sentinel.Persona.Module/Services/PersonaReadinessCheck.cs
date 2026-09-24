using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using Common.Fabric.Messaging;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Diagnostics.HealthChecks;
using Microsoft.Extensions.Logging;
using ReadinessResult = Microsoft.Extensions.Diagnostics.HealthChecks.HealthCheckResult;

namespace Sentinel.Persona.Module.Services;

public sealed class PersonaReadinessCheck(
    IConfiguration configuration,
    IHttpClientFactory clients,
    IMessageBus bus,
    ILogger<PersonaReadinessCheck> logger) : IHealthCheck
{
    public async Task<ReadinessResult> CheckHealthAsync(
        HealthCheckContext context, CancellationToken cancellationToken = default)
    {
        var correlationId = Guid.NewGuid().ToString();
        var result = await ProbeAsync(correlationId, cancellationToken);
        return result.Status == HealthStatus.Healthy
            ? result
            : await FailureAsync(result.Description ?? "DEPENDENCY_CHECK_FAILED", correlationId);
    }

    private async Task<ReadinessResult> ProbeAsync(string correlationId, CancellationToken cancellationToken)
    {
        try
        {
            var endpoint = configuration["Fabric:DataApiEndpoint"]
                ?? Environment.GetEnvironmentVariable("FABRIC_DATA_API_ENDPOINT");
            var key = configuration["Fabric:LickHmacKey"]
                ?? Environment.GetEnvironmentVariable("KORE_LICK_HMAC_KEY");
            if (!Uri.TryCreate(endpoint, UriKind.Absolute, out var address)
                || address.Scheme is not ("http" or "https")
                || !string.IsNullOrEmpty(address.UserInfo)
                || !string.IsNullOrEmpty(address.Query)
                || !string.IsNullOrEmpty(address.Fragment)
                || string.IsNullOrWhiteSpace(key))
            {
                return ReadinessResult.Unhealthy("CONFIGURATION_INVALID");
            }

            using var timeout = CancellationTokenSource.CreateLinkedTokenSource(cancellationToken);
            timeout.CancelAfter(TimeSpan.FromSeconds(3));
            using var client = clients.CreateClient("sentinel-persona-readiness");
            using var request = new HttpRequestMessage(HttpMethod.Get, new Uri(address, "/health/ready"));
            var timestamp = DateTimeOffset.UtcNow.ToUnixTimeMilliseconds().ToString(
                System.Globalization.CultureInfo.InvariantCulture);
            var signature = HMACSHA256.HashData(Encoding.UTF8.GetBytes(key), Encoding.UTF8.GetBytes("\n" + timestamp));
            request.Headers.Add("x-lick-ts", timestamp);
            request.Headers.Add("x-lick-sig", Convert.ToHexString(signature).ToLowerInvariant());
            request.Headers.Add("x-sentinel-trace", correlationId);
            using var response = await client.SendAsync(request, timeout.Token);
            if (!response.IsSuccessStatusCode)
            {
                return ReadinessResult.Unhealthy("DEPENDENCY_NOT_READY");
            }

            using var document = JsonDocument.Parse(await response.Content.ReadAsStringAsync(timeout.Token));
            var root = document.RootElement;
            if (root.ValueKind != JsonValueKind.Object
                || !root.TryGetProperty("status", out var status) || status.ValueKind != JsonValueKind.String || status.GetString() != "ready"
                || !root.TryGetProperty("service", out var service) || service.ValueKind != JsonValueKind.String || service.GetString() != "Fabric.Data"
                || !root.TryGetProperty("database", out var database) || database.ValueKind != JsonValueKind.String || database.GetString() != "connected")
            {
                return ReadinessResult.Unhealthy("DEPENDENCY_RESPONSE_INVALID");
            }
            return ReadinessResult.Healthy("Persona Fabric dependency is ready");
        }
        catch (Exception error) when (error is HttpRequestException or OperationCanceledException or JsonException)
        {
            return ReadinessResult.Unhealthy("DEPENDENCY_CHECK_FAILED");
        }
    }

    private async Task<ReadinessResult> FailureAsync(string code, string correlationId)
    {
        logger.LogError("Persona readiness failed: {Code}; correlationId={CorrelationId}; severity=HIGH; source=sentinel-persona-readiness; timestamp={TimestampUtc}",
            code, correlationId, DateTimeOffset.UtcNow);
        await bus.PublishAsync<object>("korenet-infrastructure-errors", new
        {
            correlationId, causationId = correlationId, severity = "HIGH",
            source = "sentinel-persona-readiness", timestampUtc = DateTimeOffset.UtcNow,
            eventType = "sentinel.persona.readiness.failed", code,
        });
        return ReadinessResult.Unhealthy(code);
    }
}