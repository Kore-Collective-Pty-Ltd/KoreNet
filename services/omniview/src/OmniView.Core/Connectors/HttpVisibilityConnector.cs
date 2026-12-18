using System.Net.Http.Json;
using System.Text.Json;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Options;
using OmniView.Core.Models;

namespace OmniView.Core.Connectors;

/// <summary>
/// Generic HTTP-based visibility connector that routes repair requests
/// to configured bank/core system endpoints.
/// </summary>
public sealed class HttpVisibilityConnector : IVisibilityConnector
{
    private readonly HttpClient _httpClient;
    private readonly VisibilityConnectorsConfig _config;
    private readonly ILogger<HttpVisibilityConnector> _logger;

    public string Name => "http-generic";

    public HttpVisibilityConnector(
        HttpClient httpClient,
        IOptions<VisibilityConnectorsConfig> config,
        ILogger<HttpVisibilityConnector> logger)
    {
        _httpClient = httpClient;
        _config = config.Value;
        _logger = logger;
    }

    public bool CanHandle(VisibilityRecord record)
    {
        if (string.IsNullOrWhiteSpace(record.BankName))
            return false;

        return _config.Mappings.Any(m =>
            string.Equals(m.BankName, record.BankName, StringComparison.OrdinalIgnoreCase));
    }

    public async Task<ConnectorResult> ExecuteAsync(VisibilityRecord record, CancellationToken ct = default)
    {
        var mapping = _config.Mappings.FirstOrDefault(m =>
            string.Equals(m.BankName, record.BankName, StringComparison.OrdinalIgnoreCase));

        if (mapping is null)
        {
            return ConnectorResult.Fail($"No mapping found for bank: {record.BankName}");
        }

        try
        {
            var endpoint = ResolveEndpoint(mapping.Endpoint, record);
            var request = new HttpRequestMessage(new HttpMethod(mapping.HttpMethod), endpoint);

            ApplyAuth(request, mapping);
            ApplyCustomHeaders(request, mapping);

            var payload = BuildPayload(record);
            request.Content = JsonContent.Create(payload);

            _logger.LogInformation(
                "Executing visibility repair for {BankName} via {Endpoint}",
                record.BankName, endpoint);

            var response = await _httpClient.SendAsync(request, ct);
            var responseBody = await response.Content.ReadAsStringAsync(ct);

            if (response.IsSuccessStatusCode)
            {
                var externalRef = TryExtractExternalRef(responseBody);
                _logger.LogInformation(
                    "Visibility repair succeeded for record {RecordId}, ExternalRef: {ExternalRef}",
                    record.Id, externalRef);

                return ConnectorResult.Ok(
                    $"Repair executed successfully via {mapping.BankName}",
                    externalRef);
            }

            _logger.LogWarning(
                "Visibility repair failed for record {RecordId}: {StatusCode} - {Body}",
                record.Id, response.StatusCode, responseBody);

            return ConnectorResult.Fail(
                $"HTTP {(int)response.StatusCode}: {responseBody}");
        }
        catch (Exception ex)
        {
            _logger.LogError(ex,
                "Exception during visibility repair for record {RecordId}",
                record.Id);

            return ConnectorResult.Fail($"Exception: {ex.Message}");
        }
    }

    private static string ResolveEndpoint(string template, VisibilityRecord record)
    {
        return template
            .Replace("{vaultId}", Uri.EscapeDataString(record.VaultId))
            .Replace("{koreId}", Uri.EscapeDataString(record.KoreId ?? string.Empty))
            .Replace("{uetr}", Uri.EscapeDataString(record.Uetr ?? string.Empty))
            .Replace("{amount}", record.Amount.ToString("F2"))
            .Replace("{currency}", Uri.EscapeDataString(record.Currency));
    }

    private static void ApplyAuth(HttpRequestMessage request, ConnectorMapping mapping)
    {
        if (string.IsNullOrWhiteSpace(mapping.AuthHeaderEnv))
            return;

        var token = Environment.GetEnvironmentVariable(mapping.AuthHeaderEnv);
        if (!string.IsNullOrWhiteSpace(token))
        {
            request.Headers.TryAddWithoutValidation("Authorization", $"Bearer {token}");
        }
    }

    private static void ApplyCustomHeaders(HttpRequestMessage request, ConnectorMapping mapping)
    {
        if (mapping.CustomHeaders is null)
            return;

        foreach (var (key, value) in mapping.CustomHeaders)
        {
            request.Headers.TryAddWithoutValidation(key, value);
        }
    }

    private static object BuildPayload(VisibilityRecord record)
    {
        return new
        {
            recordId = record.Id,
            vaultId = record.VaultId,
            bankAccountNumber = record.BankAccountNumber,
            bankName = record.BankName,
            swiftOrIban = record.SwiftOrIban,
            koreId = record.KoreId,
            uetr = record.Uetr,
            amount = record.Amount,
            currency = record.Currency,
            direction = record.Direction,
            status = record.Status,
            timestampUtc = record.TimestampUtc,
            sourceSystem = record.SourceSystem
        };
    }

    private static string? TryExtractExternalRef(string responseBody)
    {
        try
        {
            using var doc = JsonDocument.Parse(responseBody);
            if (doc.RootElement.TryGetProperty("jobId", out var jobId))
                return jobId.GetString();
            if (doc.RootElement.TryGetProperty("traceId", out var traceId))
                return traceId.GetString();
            if (doc.RootElement.TryGetProperty("externalRef", out var extRef))
                return extRef.GetString();
            if (doc.RootElement.TryGetProperty("id", out var id))
                return id.GetString();
        }
        catch
        {
            // Ignore JSON parsing errors
        }
        return null;
    }
}
