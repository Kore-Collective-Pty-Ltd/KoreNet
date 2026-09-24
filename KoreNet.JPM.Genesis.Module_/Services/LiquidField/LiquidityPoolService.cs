using Microsoft.Extensions.Logging;

namespace KoreNet.JPM.Genesis.Module.Services.LiquidField;

public class LiquidityPoolService : ILiquidityPoolService
{
    private readonly ILogger<LiquidityPoolService> _logger;

    public LiquidityPoolService(ILogger<LiquidityPoolService> logger)
    {
        _logger = logger;
    }

    public async Task<PoolResult> CreateLiquidityPoolAsync(LiquidityPoolRequest request)
    {
        _logger.LogInformation("Creating liquidity pool: {PoolName}, currencies={CurrencyCount}",
            request.PoolName, request.Currencies.Length);

        var idBytes = new byte[16];
        System.Security.Cryptography.RandomNumberGenerator.Fill(idBytes);
        var generatedId = $"KORE-{DateTime.UtcNow:yyyyMMdd}-{Convert.ToHexString(idBytes).ToUpperInvariant().Substring(0, 12)}";
        
        var endpoint = Environment.GetEnvironmentVariable("LIQUIDITY_POOL_API_ENDPOINT") ?? "https://api.korenet.cloud/api/v1/liquidity-pool";
        using var httpClient = new System.Net.Http.HttpClient { Timeout = TimeSpan.FromSeconds(30) };
        var content = new System.Net.Http.StringContent(System.Text.Json.JsonSerializer.Serialize(request), System.Text.Encoding.UTF8, "application/json");
        var response = await httpClient.PostAsync($"{endpoint}/create", content);
        var initialBalance = request.InitialAmounts.Length > 0 ? request.InitialAmounts[0] : 0m;
        return new PoolResult(response.IsSuccessStatusCode, generatedId, initialBalance, response.IsSuccessStatusCode ? "Pool created" : "Creation failed");
    }

    public async Task<PoolResult> AddLiquidityAsync(string poolId, decimal amount, string currency)
    {
        _logger.LogInformation("Adding liquidity to pool: {PoolId}, amount={Amount} {Currency}",
            poolId, amount, currency);

        var idBytes = new byte[16];
        System.Security.Cryptography.RandomNumberGenerator.Fill(idBytes);
        var generatedId = $"KORE-{DateTime.UtcNow:yyyyMMdd}-{Convert.ToHexString(idBytes).ToUpperInvariant().Substring(0, 12)}";
        
        var endpoint = Environment.GetEnvironmentVariable("LIQUIDITY_POOL_API_ENDPOINT") ?? "https://api.korenet.cloud/api/v1/liquidity-pool";
        using var httpClient = new System.Net.Http.HttpClient { Timeout = TimeSpan.FromSeconds(30) };
        var content = new System.Net.Http.StringContent(System.Text.Json.JsonSerializer.Serialize(new { poolId, amount, currency }), System.Text.Encoding.UTF8, "application/json");
        var response = await httpClient.PostAsync($"{endpoint}/add", content);
        return new PoolResult(response.IsSuccessStatusCode, generatedId, amount, response.IsSuccessStatusCode ? "Liquidity added" : "Addition failed");
    }

    public async Task<PoolResult> RemoveLiquidityAsync(string poolId, decimal amount, string currency)
    {
        _logger.LogInformation("Removing liquidity from pool: {PoolId}, amount={Amount} {Currency}",
            poolId, amount, currency);

        var idBytes = new byte[16];
        System.Security.Cryptography.RandomNumberGenerator.Fill(idBytes);
        var generatedId = $"KORE-{DateTime.UtcNow:yyyyMMdd}-{Convert.ToHexString(idBytes).ToUpperInvariant().Substring(0, 12)}";
        
        var endpoint = Environment.GetEnvironmentVariable("LIQUIDITY_POOL_API_ENDPOINT") ?? "https://api.korenet.cloud/api/v1/liquidity-pool";
        using var httpClient = new System.Net.Http.HttpClient { Timeout = TimeSpan.FromSeconds(30) };
        var content = new System.Net.Http.StringContent(System.Text.Json.JsonSerializer.Serialize(new { poolId, amount, currency }), System.Text.Encoding.UTF8, "application/json");
        var response = await httpClient.PostAsync($"{endpoint}/remove", content);
        return new PoolResult(response.IsSuccessStatusCode, generatedId, amount, response.IsSuccessStatusCode ? "Liquidity removed" : "Removal failed");
    }

    public async Task<PoolResult> GetPoolStatusAsync(string poolId)
    {
        _logger.LogInformation("Getting pool status: {PoolId}", poolId);

        var idBytes = new byte[16];
        System.Security.Cryptography.RandomNumberGenerator.Fill(idBytes);
        var generatedId = $"KORE-{DateTime.UtcNow:yyyyMMdd}-{Convert.ToHexString(idBytes).ToUpperInvariant().Substring(0, 12)}";
        
        var endpoint = Environment.GetEnvironmentVariable("LIQUIDITY_POOL_API_ENDPOINT") ?? "https://api.korenet.cloud/api/v1/liquidity-pool";
        using var httpClient = new System.Net.Http.HttpClient { Timeout = TimeSpan.FromSeconds(30) };
        var response = await httpClient.GetAsync($"{endpoint}/status/{poolId}");
        return new PoolResult(response.IsSuccessStatusCode, generatedId, 0, response.IsSuccessStatusCode ? "Status retrieved" : "Status retrieval failed");
    }
}
