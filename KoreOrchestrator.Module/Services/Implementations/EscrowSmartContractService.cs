using Microsoft.Extensions.Logging;

namespace KoreOrchestrator.Module.Services.Implementations;

/// <summary>
/// Production escrow smart contract service — fail-closed on all HTTP failures.
/// Makes real HTTP calls to the escrow API endpoint for lock/release operations.
/// </summary>
public class EscrowSmartContractService : IEscrowSmartContractService
{
    private readonly ILogger<EscrowSmartContractService> _logger;
    private readonly IConfiguration _configuration;

    public EscrowSmartContractService(
        IConfiguration configuration,
        ILogger<EscrowSmartContractService> logger)
    {
        _configuration = configuration;
        _logger = logger;
    }

    public async Task<object> LockFundsAsync(object request, CancellationToken ct = default)
    {
        var escrowEndpoint = _configuration["Integrations:Escrow:Url"]
            ?? Environment.GetEnvironmentVariable("ESCROW_API_ENDPOINT")
            ?? "https://api.korenet.cloud/api/v1/escrow";

        try
        {
            using var httpClient = new System.Net.Http.HttpClient();
            httpClient.Timeout = TimeSpan.FromSeconds(30);

            var json = System.Text.Json.JsonSerializer.Serialize(request);
            var content = new System.Net.Http.StringContent(json, System.Text.Encoding.UTF8, "application/json");

            var timestamp = DateTimeOffset.UtcNow.ToUnixTimeMilliseconds().ToString();
            var lickKey = Environment.GetEnvironmentVariable("KORE_LICK_HMAC_KEY") ?? string.Empty;

            if (!string.IsNullOrEmpty(lickKey))
            {
                var canonical = json + "\n" + timestamp;
                using var hmac = new System.Security.Cryptography.HMACSHA256(System.Text.Encoding.UTF8.GetBytes(lickKey));
                var hash = hmac.ComputeHash(System.Text.Encoding.UTF8.GetBytes(canonical));
                var signature = BitConverter.ToString(hash).Replace("-", "").ToLowerInvariant();

                httpClient.DefaultRequestHeaders.Add("x-lick-ts", timestamp);
                httpClient.DefaultRequestHeaders.Add("x-lick-sig", signature);
            }

            var response = await httpClient.PostAsync($"{escrowEndpoint}/lock", content, ct);

            if (!response.IsSuccessStatusCode)
            {
                _logger.LogError("Escrow lock funds failed with status {StatusCode}", response.StatusCode);
                throw new InvalidOperationException($"Escrow lock funds failed: HTTP {(int)response.StatusCode} {response.StatusCode}");
            }

            var responseContent = await response.Content.ReadAsStringAsync(ct);
            var result = System.Text.Json.JsonSerializer.Deserialize<Dictionary<string, object>>(responseContent);

            _logger.LogInformation("Escrow funds locked successfully");
            return result ?? new Dictionary<string, object> { ["success"] = true, ["status"] = "LOCKED" };
        }
        catch (HttpRequestException ex)
        {
            _logger.LogError(ex, "Escrow lock funds HTTP request failed — fail-closed");
            throw new InvalidOperationException($"Escrow lock funds failed (fail-closed): {ex.Message}", ex);
        }
        catch (TaskCanceledException ex)
        {
            _logger.LogError(ex, "Escrow lock funds timed out — fail-closed");
            throw new InvalidOperationException($"Escrow lock funds timed out (fail-closed): {ex.Message}", ex);
        }
    }

    public async Task<object> ReleaseFundsAsync(object request, CancellationToken ct = default)
    {
        var escrowEndpoint = _configuration["Integrations:Escrow:Url"]
            ?? Environment.GetEnvironmentVariable("ESCROW_API_ENDPOINT")
            ?? "https://api.korenet.cloud/api/v1/escrow";

        try
        {
            using var httpClient = new System.Net.Http.HttpClient();
            httpClient.Timeout = TimeSpan.FromSeconds(30);

            var json = System.Text.Json.JsonSerializer.Serialize(request);
            var content = new System.Net.Http.StringContent(json, System.Text.Encoding.UTF8, "application/json");

            var timestamp = DateTimeOffset.UtcNow.ToUnixTimeMilliseconds().ToString();
            var lickKey = Environment.GetEnvironmentVariable("KORE_LICK_HMAC_KEY") ?? string.Empty;

            if (!string.IsNullOrEmpty(lickKey))
            {
                var canonical = json + "\n" + timestamp;
                using var hmac = new System.Security.Cryptography.HMACSHA256(System.Text.Encoding.UTF8.GetBytes(lickKey));
                var hash = hmac.ComputeHash(System.Text.Encoding.UTF8.GetBytes(canonical));
                var signature = BitConverter.ToString(hash).Replace("-", "").ToLowerInvariant();

                httpClient.DefaultRequestHeaders.Add("x-lick-ts", timestamp);
                httpClient.DefaultRequestHeaders.Add("x-lick-sig", signature);
            }

            var response = await httpClient.PostAsync($"{escrowEndpoint}/release", content, ct);

            if (!response.IsSuccessStatusCode)
            {
                _logger.LogError("Escrow release funds failed with status {StatusCode}", response.StatusCode);
                throw new InvalidOperationException($"Escrow release funds failed: HTTP {(int)response.StatusCode} {response.StatusCode}");
            }

            var responseContent = await response.Content.ReadAsStringAsync(ct);
            var result = System.Text.Json.JsonSerializer.Deserialize<Dictionary<string, object>>(responseContent);

            _logger.LogInformation("Escrow funds released successfully");
            return result ?? new Dictionary<string, object> { ["success"] = true, ["status"] = "RELEASED" };
        }
        catch (HttpRequestException ex)
        {
            _logger.LogError(ex, "Escrow release funds HTTP request failed — fail-closed");
            throw new InvalidOperationException($"Escrow release funds failed (fail-closed): {ex.Message}", ex);
        }
        catch (TaskCanceledException ex)
        {
            _logger.LogError(ex, "Escrow release funds timed out — fail-closed");
            throw new InvalidOperationException($"Escrow release funds timed out (fail-closed): {ex.Message}", ex);
        }
    }
}
