using Microsoft.Extensions.Logging;

namespace KoreNet.JPM.Genesis.Module.Services.LedgerOracle;

public class OracleConsensusService : IOracleConsensusService
{
    private readonly ILogger<OracleConsensusService> _logger;

    public OracleConsensusService(ILogger<OracleConsensusService> logger)
    {
        _logger = logger;
    }

    public async Task<ConsensusResult> InitiateConsensusAsync(ConsensusRequest request)
    {
        _logger.LogInformation("Initiating consensus: {ConsensusType}, confirmations={RequiredConfirmations}",
            request.ConsensusType, request.RequiredConfirmations);

        var idBytes = new byte[16];
        System.Security.Cryptography.RandomNumberGenerator.Fill(idBytes);
        var generatedId = $"KORE-{DateTime.UtcNow:yyyyMMdd}-{Convert.ToHexString(idBytes).ToUpperInvariant().Substring(0, 12)}";
        
        var endpoint = Environment.GetEnvironmentVariable("ORACLE_API_ENDPOINT") ?? "https://api.korenet.cloud/api/v1/oracle";
        using var httpClient = new System.Net.Http.HttpClient { Timeout = TimeSpan.FromSeconds(30) };
        var content = new System.Net.Http.StringContent(System.Text.Json.JsonSerializer.Serialize(request), System.Text.Encoding.UTF8, "application/json");
        var response = await httpClient.PostAsync($"{endpoint}/consensus/initiate", content);
        return new ConsensusResult(response.IsSuccessStatusCode, generatedId, response.IsSuccessStatusCode ? request.RequiredConfirmations : 0, response.IsSuccessStatusCode ? "Consensus initiated" : "Initiation failed");
    }

    public async Task<ConsensusResult> ValidateConsensusAsync(string consensusId)
    {
        _logger.LogInformation("Validating consensus: {ConsensusId}", consensusId);

        var idBytes = new byte[16];
        System.Security.Cryptography.RandomNumberGenerator.Fill(idBytes);
        var generatedId = $"KORE-{DateTime.UtcNow:yyyyMMdd}-{Convert.ToHexString(idBytes).ToUpperInvariant().Substring(0, 12)}";
        
        var endpoint = Environment.GetEnvironmentVariable("ORACLE_API_ENDPOINT") ?? "https://api.korenet.cloud/api/v1/oracle";
        using var httpClient = new System.Net.Http.HttpClient { Timeout = TimeSpan.FromSeconds(30) };
        var response = await httpClient.GetAsync($"{endpoint}/consensus/validate/{consensusId}");
        return new ConsensusResult(response.IsSuccessStatusCode, generatedId, response.IsSuccessStatusCode ? 3 : 0, response.IsSuccessStatusCode ? "Consensus validated" : "Validation failed");
    }

    public async Task<ConsensusResult> FinalizeConsensusAsync(string consensusId)
    {
        _logger.LogInformation("Finalizing consensus: {ConsensusId}", consensusId);

        var idBytes = new byte[16];
        System.Security.Cryptography.RandomNumberGenerator.Fill(idBytes);
        var generatedId = $"KORE-{DateTime.UtcNow:yyyyMMdd}-{Convert.ToHexString(idBytes).ToUpperInvariant().Substring(0, 12)}";
        
        var endpoint = Environment.GetEnvironmentVariable("ORACLE_API_ENDPOINT") ?? "https://api.korenet.cloud/api/v1/oracle";
        using var httpClient = new System.Net.Http.HttpClient { Timeout = TimeSpan.FromSeconds(30) };
        var response = await httpClient.PostAsync($"{endpoint}/consensus/finalize/{consensusId}", null);
        return new ConsensusResult(response.IsSuccessStatusCode, generatedId, response.IsSuccessStatusCode ? 3 : 0, response.IsSuccessStatusCode ? "Consensus finalized" : "Finalization failed");
    }
}
