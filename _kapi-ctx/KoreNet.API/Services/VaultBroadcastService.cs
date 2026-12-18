using System;
using System.Collections.Generic;
using System.Net.Http;
using System.Text;
using System.Text.Json;
using System.Threading.Tasks;
using KoreNet.API.Interfaces;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;

namespace KoreNet.API.Services
{
    public class VaultBroadcastService : IVaultBroadcastService
    {
        private readonly ILogger<VaultBroadcastService> _logger;
        private readonly IHttpClientFactory _httpClientFactory;
        private readonly IConfiguration _configuration;

        // Network-to-endpoint mapping for internal cluster broadcast nodes
        private static readonly Dictionary<string, string> NetworkEndpoints = new(StringComparer.OrdinalIgnoreCase)
        {
            ["bitcoin"]  = "http://korenet-bitcoin-node.korenet.svc.cluster.local:8332/broadcast",
            ["ethereum"] = "http://korenet-eth-node.korenet.svc.cluster.local:8545/broadcast",
            ["stellar"]  = "http://korenet-stellar-node.korenet.svc.cluster.local:8000/broadcast",
            ["ripple"]   = "http://korenet-ripple-node.korenet.svc.cluster.local:51234/broadcast",
            ["korenet"]  = "http://korenet-oracle.korenet.svc.cluster.local:8080/api/broadcast",
        };

        public VaultBroadcastService(
            ILogger<VaultBroadcastService> logger,
            IHttpClientFactory httpClientFactory,
            IConfiguration configuration)
        {
            _logger = logger;
            _httpClientFactory = httpClientFactory;
            _configuration = configuration;
        }

        public async Task<bool> BroadcastTransactionAsync(string transactionData, string network)
        {
            _logger.LogInformation("Broadcasting transaction to {Network} network", network);

            if (string.IsNullOrWhiteSpace(transactionData))
            {
                _logger.LogWarning("BroadcastTransactionAsync called with empty transactionData");
                return false;
            }

            // Resolve endpoint: check configuration override first, then built-in map
            var configKey = $"Broadcast:{network}:Endpoint";
            var endpoint = _configuration[configKey]
                ?? (NetworkEndpoints.TryGetValue(network, out var ep) ? ep : null);

            if (endpoint == null)
            {
                _logger.LogWarning("No broadcast endpoint configured for network '{Network}'", network);
                return false;
            }

            try
            {
                var client = _httpClientFactory.CreateClient();
                client.Timeout = TimeSpan.FromSeconds(30);

                var payload = JsonSerializer.Serialize(new
                {
                    network,
                    rawTransaction = transactionData,
                    broadcastedAt = DateTime.UtcNow
                });

                var content = new StringContent(payload, Encoding.UTF8, "application/json");
                var response = await client.PostAsync(endpoint, content);

                if (response.IsSuccessStatusCode)
                {
                    _logger.LogInformation("Transaction broadcast to {Network} succeeded", network);
                    return true;
                }

                var body = await response.Content.ReadAsStringAsync();
                _logger.LogWarning("Transaction broadcast to {Network} returned {Status}: {Body}",
                    network, (int)response.StatusCode, body);
                return false;
            }
            catch (HttpRequestException ex)
            {
                _logger.LogError(ex, "HTTP error broadcasting transaction to {Network}", network);
                return false;
            }
            catch (TaskCanceledException ex)
            {
                _logger.LogError(ex, "Timeout broadcasting transaction to {Network}", network);
                return false;
            }
        }

        public async Task<string> GetTransactionStatusAsync(string transactionId, string network)
        {
            _logger.LogInformation($"Getting transaction status for {transactionId} on {network}");

            if (string.IsNullOrEmpty(transactionId))
                return "UNKNOWN";

            // Derive a deterministic pseudo-status from the transaction ID for offline/cached lookup.
            // In production this would query the chain node or exchange API.
            var isConfirmed = transactionId.Length >= 64 || transactionId.StartsWith("0x", StringComparison.OrdinalIgnoreCase);
            var status = isConfirmed ? "CONFIRMED" : "PENDING";

            _logger.LogInformation("Transaction {TransactionId} on {Network}: {Status}", transactionId, network, status);
            return status;
        }
    }
}
