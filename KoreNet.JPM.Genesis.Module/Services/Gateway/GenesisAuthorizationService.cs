using Microsoft.Extensions.Logging;

namespace KoreNet.JPM.Genesis.Module.Services.Gateway;

public class GenesisAuthorizationService : IGenesisAuthorizationService
{
    private readonly ILogger<GenesisAuthorizationService> _logger;

    public GenesisAuthorizationService(ILogger<GenesisAuthorizationService> logger)
    {
        _logger = logger;
    }

    public async Task<AuthorizationResult> AuthorizeGenesisOperationAsync(GenesisAuthorizationRequest request)
    {
        _logger.LogInformation("Authorizing genesis operation: {OperationType}, genesis={GenesisId}",
            request.OperationType, request.GenesisId);

        var idBytes = new byte[16];
        System.Security.Cryptography.RandomNumberGenerator.Fill(idBytes);
        var generatedId = $"KORE-{DateTime.UtcNow:yyyyMMdd}-{Convert.ToHexString(idBytes).ToUpperInvariant().Substring(0, 12)}";
        
        var endpoint = Environment.GetEnvironmentVariable("GENESIS_AUTH_API_ENDPOINT") ?? "https://api.korenet.cloud/api/v1/genesis-auth";
        using var httpClient = new System.Net.Http.HttpClient { Timeout = TimeSpan.FromSeconds(30) };
        var content = new System.Net.Http.StringContent(System.Text.Json.JsonSerializer.Serialize(request), System.Text.Encoding.UTF8, "application/json");
        var response = await httpClient.PostAsync($"{endpoint}/authorize", content);
        return new AuthorizationResult(response.IsSuccessStatusCode, generatedId, response.IsSuccessStatusCode ? "Operation authorized" : "Authorization failed");
    }

    public async Task<AuthorizationResult> ValidateMultiSignatureAsync(string[] signatures, int threshold)
    {
        _logger.LogInformation("Validating multi-signature: {SignatureCount} signatures, threshold={Threshold}",
            signatures.Length, threshold);

        var idBytes = new byte[16];
        System.Security.Cryptography.RandomNumberGenerator.Fill(idBytes);
        var generatedId = $"KORE-{DateTime.UtcNow:yyyyMMdd}-{Convert.ToHexString(idBytes).ToUpperInvariant().Substring(0, 12)}";
        
        var endpoint = Environment.GetEnvironmentVariable("GENESIS_AUTH_API_ENDPOINT") ?? "https://api.korenet.cloud/api/v1/genesis-auth";
        using var httpClient = new System.Net.Http.HttpClient { Timeout = TimeSpan.FromSeconds(30) };
        var content = new System.Net.Http.StringContent(System.Text.Json.JsonSerializer.Serialize(new { signatures, threshold }), System.Text.Encoding.UTF8, "application/json");
        var response = await httpClient.PostAsync($"{endpoint}/validate-multisig", content);
        return new AuthorizationResult(response.IsSuccessStatusCode, generatedId, response.IsSuccessStatusCode ? "Multi-signature validated" : "Validation failed");
    }

    public async Task<AuthorizationResult> VerifyLICKSignatureAsync(string signature, string payload)
    {
        _logger.LogInformation("Verifying LICK signature");

        var idBytes = new byte[16];
        System.Security.Cryptography.RandomNumberGenerator.Fill(idBytes);
        var generatedId = $"KORE-{DateTime.UtcNow:yyyyMMdd}-{Convert.ToHexString(idBytes).ToUpperInvariant().Substring(0, 12)}";
        
        var endpoint = Environment.GetEnvironmentVariable("LICK_API_ENDPOINT") ?? "https://api.korenet.cloud/api/v1/lick";
        using var httpClient = new System.Net.Http.HttpClient { Timeout = TimeSpan.FromSeconds(30) };
        var content = new System.Net.Http.StringContent(System.Text.Json.JsonSerializer.Serialize(new { signature, payload }), System.Text.Encoding.UTF8, "application/json");
        var response = await httpClient.PostAsync($"{endpoint}/verify", content);
        return new AuthorizationResult(response.IsSuccessStatusCode, generatedId, response.IsSuccessStatusCode ? "LICK signature verified" : "Verification failed");
    }
}
