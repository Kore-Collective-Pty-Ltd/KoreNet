using System.Globalization;
using System.Net.Http.Json;
using System.Text.Json;

namespace KoreOracle.Module.Services;

public sealed record BlockchainObservation(string Network, string DataType, decimal Value, string Unit, long BlockNumber, string Source, DateTime Timestamp, IReadOnlyDictionary<string, object> AdditionalData);

public interface IBlockchainReadClient
{
    Task<BlockchainObservation> GetDataAsync(string network, string dataType, CancellationToken cancellationToken);
}

public sealed class BlockchainReadClient(IHttpClientFactory httpClientFactory, IConfiguration configuration) : IBlockchainReadClient
{
    public async Task<BlockchainObservation> GetDataAsync(string network, string dataType, CancellationToken cancellationToken)
    {
        var normalizedNetwork = network.Trim().ToLowerInvariant();
        var endpoint = configuration[$"KoreOracle:BlockchainRpcEndpoints:{normalizedNetwork}"];
        if (string.IsNullOrWhiteSpace(endpoint)) throw new OracleProviderException($"No approved RPC endpoint is configured for {normalizedNetwork}");

        var (method, unit, divisor) = dataType.Trim().ToLowerInvariant() switch
        {
            "blocknumber" or "block-number" or "height" => ("eth_blockNumber", "block", 1m),
            "chainid" or "chain-id" => ("eth_chainId", "chain-id", 1m),
            "gas" or "gasprice" or "gas-price" => ("eth_gasPrice", "gwei", 1_000_000_000m),
            _ => throw new ArgumentException($"Unsupported blockchain data type: {dataType}", nameof(dataType))
        };

        using var request = new HttpRequestMessage(HttpMethod.Post, endpoint)
        {
            Content = JsonContent.Create(new { jsonrpc = "2.0", id = 1, method, @params = Array.Empty<object>() })
        };
        using var response = await httpClientFactory.CreateClient().SendAsync(request, cancellationToken);
        if (!response.IsSuccessStatusCode) throw new OracleProviderException($"Blockchain RPC returned HTTP {(int)response.StatusCode}");
        using var document = await JsonDocument.ParseAsync(await response.Content.ReadAsStreamAsync(cancellationToken), cancellationToken: cancellationToken);
        if (document.RootElement.TryGetProperty("error", out var error)) throw new OracleProviderException($"Blockchain RPC rejected {method}: {error.GetRawText()}");
        var result = document.RootElement.GetProperty("result").GetString();
        if (string.IsNullOrWhiteSpace(result) || !result.StartsWith("0x", StringComparison.OrdinalIgnoreCase) || !long.TryParse(result[2..], NumberStyles.HexNumber, CultureInfo.InvariantCulture, out var raw)) throw new OracleProviderException($"Blockchain RPC returned an invalid {method} result");
        var value = raw / divisor;
        var blockNumber = method == "eth_blockNumber" ? raw : 0;
        return new(normalizedNetwork, dataType, value, unit, blockNumber, "configured-json-rpc", DateTime.UtcNow, new Dictionary<string, object> { ["rpcMethod"] = method, ["raw"] = result });
    }
}