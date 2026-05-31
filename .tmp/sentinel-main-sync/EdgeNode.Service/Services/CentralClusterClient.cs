using KoreNet.EdgeNode.Configuration;
using KoreNet.EdgeNode.Models;
using Microsoft.Extensions.Options;

namespace KoreNet.EdgeNode.Services;

public interface ICentralClusterClient
{
    Task<string> RelayTransactionAsync(TransactionRelayRequest request);
    Task SendHeartbeatAsync(HeartbeatMessage heartbeat);
    Task<bool> CheckConnectivityAsync();
}

public sealed class CentralClusterClient : ICentralClusterClient
{
    private readonly CentralClusterConfig _config;
    private readonly BankConfiguration _bank;
    private readonly HttpClient _httpClient;
    private readonly ILogger<CentralClusterClient> _logger;

    public CentralClusterClient(
        IOptions<EdgeNodeConfiguration> edgeConfig,
        IOptions<BankConfiguration> bank,
        IHttpClientFactory httpClientFactory,
        ILogger<CentralClusterClient> logger)
    {
        _config = edgeConfig.Value.CentralCluster;
        _bank = bank.Value;
        _httpClient = httpClientFactory.CreateClient("CentralCluster");
        _httpClient.BaseAddress = new Uri(_config.Endpoint);
        _httpClient.DefaultRequestHeaders.Add("X-Edge-Node-Id", $"edge-{_bank.Code.ToLowerInvariant()}");
        _httpClient.DefaultRequestHeaders.Add("X-Bank-Code", _bank.Code);
        _logger = logger;
    }

    public async Task<string> RelayTransactionAsync(TransactionRelayRequest request)
    {
        _logger.LogDebug(
            "Relaying transaction {TransactionId} to central cluster via {TunnelType}",
            request.TransactionId, _config.TunnelType);

        var response = await _httpClient.PostAsJsonAsync(
            "/api/v1/edge/transactions/relay", request);

        response.EnsureSuccessStatusCode();

        var result = await response.Content.ReadFromJsonAsync<RelayAckResponse>();
        return result?.AckId ?? throw new InvalidOperationException("No ACK received from central cluster");
    }

    public async Task SendHeartbeatAsync(HeartbeatMessage heartbeat)
    {
        try
        {
            var response = await _httpClient.PostAsJsonAsync(
                "/api/v1/edge/heartbeat", heartbeat);
            response.EnsureSuccessStatusCode();
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex,
                "Failed to send heartbeat to central cluster from edge-{BankCode}",
                _bank.Code.ToLowerInvariant());
        }
    }

    public async Task<bool> CheckConnectivityAsync()
    {
        try
        {
            var response = await _httpClient.GetAsync("/health/live");
            return response.IsSuccessStatusCode;
        }
        catch
        {
            return false;
        }
    }

    private sealed record RelayAckResponse(string AckId, DateTimeOffset Timestamp);
}
