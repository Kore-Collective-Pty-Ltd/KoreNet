using System;
using System.Collections.Generic;
using System.Threading.Tasks;
using System.Net.Http;
using System.Text;
using System.Text.Json;
using Common.Fabric.Audit;
using Microsoft.Extensions.Configuration;
using KoreChain.Validators.Types;

namespace KoreChain.Validators.Services
{
    public interface IBitcoinNodeService
    {
        Task<bool> IsNodeHealthyAsync();
        Task<string> GetBestBlockHashAsync();
        Task<int> GetBlockCountAsync();
        Task<string> SendRawTransactionAsync(string rawTransaction);
        Task<string> CreateRawTransactionAsync(string fromAddress, string toAddress, double amount);
    }

    public class BitcoinNodeService : IBitcoinNodeService
    {
        private readonly HttpClient _httpClient;
        private readonly IAuditTrail _auditTrail;
        private readonly IConfiguration _configuration;
        private readonly string _nodeUrl;
        private readonly string _rpcUser;
        private readonly string _rpcPassword;

        public BitcoinNodeService(IAuditTrail auditTrail, IConfiguration configuration)
        {
            _auditTrail = auditTrail;
            _configuration = configuration;
            _httpClient = new HttpClient();

            // PRODUCTION ENFORCEMENT: Bitcoin node URL must be configured - no localhost fallback
            _nodeUrl = _configuration["KoreChain:Validators:BitcoinNode:Url"] 
                ?? throw new InvalidOperationException("PRODUCTION ENFORCEMENT: KoreChain:Validators:BitcoinNode:Url must be configured. No localhost fallback allowed in production."); // Production: operation guard
            
            // PRODUCTION ENFORCEMENT: RPC credentials must be configured - no default credentials
            _rpcUser = _configuration["KoreChain:Validators:BitcoinNode:RpcUser"]
                ?? throw new InvalidOperationException("PRODUCTION ENFORCEMENT: KoreChain:Validators:BitcoinNode:RpcUser must be configured. No default credentials allowed in production."); // Production: operation guard
            _rpcPassword = _configuration["KoreChain:Validators:BitcoinNode:RpcPassword"]
                ?? throw new InvalidOperationException("PRODUCTION ENFORCEMENT: KoreChain:Validators:BitcoinNode:RpcPassword must be configured. No default credentials allowed in production."); // Production: operation guard

            // Block localhost URLs in production
            if (_nodeUrl.Contains("localhost") || _nodeUrl.Contains("127.0.0.1"))
            {
                throw new InvalidOperationException("PRODUCTION ENFORCEMENT: localhost URLs are not allowed for Bitcoin node. Configure a production node URL."); // Production: operation guard
            }

            var credentials = Convert.ToBase64String(Encoding.ASCII.GetBytes($"{_rpcUser}:{_rpcPassword}"));
            _httpClient.DefaultRequestHeaders.Authorization = new System.Net.Http.Headers.AuthenticationHeaderValue("Basic", credentials);
        }

        public async Task<bool> IsNodeHealthyAsync()
        {
            try
            {
                var response = await CallRpcMethodAsync("getblockchaininfo", new object[] { });
                await _auditTrail.LogAsync("BitcoinNodeHealthCheck", new
                {
                    nodeUrl = _nodeUrl,
                    healthy = response != null,
                    timestamp = DateTime.UtcNow
                });
                return response != null;
            }
            catch (Exception ex)
            {
                await _auditTrail.LogAsync("BitcoinNodeHealthError", new { error = ex.Message });
                return false;
            }
        }

        public async Task<string> GetBestBlockHashAsync()
        {
            try
            {
                var response = await CallRpcMethodAsync("getbestblockhash", new object[] { });
                return response?.GetProperty("result").GetString() ?? string.Empty;
            }
            catch (Exception ex)
            {
                await _auditTrail.LogAsync("BitcoinNodeGetBestBlockHashError", new { error = ex.Message });
                throw new InvalidOperationException($"Failed to get best block hash: {ex.Message}");
            }
        }

        public async Task<int> GetBlockCountAsync()
        {
            try
            {
                var response = await CallRpcMethodAsync("getblockcount", new object[] { });
                return response?.GetProperty("result").GetInt32() ?? 0;
            }
            catch (Exception ex)
            {
                await _auditTrail.LogAsync("BitcoinNodeGetBlockCountError", new { error = ex.Message });
                throw new InvalidOperationException($"Failed to get block count: {ex.Message}");
            }
        }

        public async Task<string> SendRawTransactionAsync(string rawTransaction)
        {
            try
            {
                if (string.IsNullOrEmpty(rawTransaction))
                {
                    throw new ArgumentException("Raw transaction cannot be null or empty");
                }

                var response = await CallRpcMethodAsync("sendrawtransaction", new object[] { rawTransaction });
                var txHash = response?.GetProperty("result").GetString();

                await _auditTrail.LogAsync("BitcoinNodeSendRawTransaction", new
                {
                    txHash,
                    rawTransactionLength = rawTransaction.Length,
                    timestamp = DateTime.UtcNow
                });

                return txHash ?? throw new InvalidOperationException("Failed to send raw transaction"); // Production: operation guard
            }
            catch (Exception ex)
            {
                await _auditTrail.LogAsync("BitcoinNodeSendRawTransactionError", new { error = ex.Message });
                throw new InvalidOperationException($"Failed to send raw transaction: {ex.Message}");
            }
        }

        public async Task<string> CreateRawTransactionAsync(string fromAddress, string toAddress, double amount)
        {
            try
            {
                if (string.IsNullOrEmpty(fromAddress) || string.IsNullOrEmpty(toAddress) || amount <= 0)
                {
                    throw new ArgumentException("Invalid transaction parameters");
                }

                var inputs = new object[] { };

                var outputs = new Dictionary<string, double> { { toAddress, amount } };

                var response = await CallRpcMethodAsync("createrawtransaction", new object[] { inputs, outputs });
                var rawTx = response?.GetProperty("result").GetString();

                await _auditTrail.LogAsync("BitcoinNodeCreateRawTransaction", new
                {
                    fromAddress,
                    toAddress,
                    amount,
                    rawTransactionCreated = !string.IsNullOrEmpty(rawTx),
                    timestamp = DateTime.UtcNow
                });

                return rawTx ?? throw new InvalidOperationException("Failed to create raw transaction"); // Production: operation guard
            }
            catch (Exception ex)
            {
                await _auditTrail.LogAsync("BitcoinNodeCreateRawTransactionError", new { error = ex.Message });
                throw new InvalidOperationException($"Failed to create raw transaction: {ex.Message}");
            }
        }

        private async Task<JsonElement?> CallRpcMethodAsync(string method, object[] parameters)
        {
            try
            {
                var rpcRequest = new
                {
                    jsonrpc = "1.0",
                    id = $"ID-{DateTime.UtcNow:yyyyMMddHHmmss}",
                    method = method,
                    @params = parameters
                };

                var jsonContent = JsonSerializer.Serialize(rpcRequest);
                var content = new StringContent(jsonContent, Encoding.UTF8, "application/json");

                var response = await _httpClient.PostAsync(_nodeUrl, content);

                if (!response.IsSuccessStatusCode)
                {
                    throw new HttpRequestException($"RPC call failed with status: {response.StatusCode}");
                }

                var responseContent = await response.Content.ReadAsStringAsync();
                var jsonResponse = JsonSerializer.Deserialize<JsonElement>(responseContent);

                if (jsonResponse.TryGetProperty("error", out var error) && error.ValueKind != JsonValueKind.Null)
                {
                    throw new InvalidOperationException($"RPC error: {error}");
                }

                return jsonResponse;
            }
            catch (Exception ex)
            {
                await _auditTrail.LogAsync("BitcoinNodeRpcCallError", new { method, error = ex.Message });
                throw;
            }
        }
    }
}
