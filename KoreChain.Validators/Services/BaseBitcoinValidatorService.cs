using System;
using System.Threading.Tasks;
using Common.Fabric.Audit;
using Common.Fabric.Security;
using Microsoft.Extensions.Configuration;
using KoreChain.Validators.Types;

namespace KoreChain.Validators.Services
{
    public abstract class BaseBitcoinValidatorService : IBaseValidatorService
    {
        protected readonly IAuditTrail _auditTrail;
        protected readonly IConfiguration _configuration;
        protected readonly IEncryptionService _encryption;
        protected readonly string _networkName;
        protected readonly string _nodeUrl;
        protected readonly string _privateKey;

        protected BaseBitcoinValidatorService(IAuditTrail auditTrail, IConfiguration configuration, IEncryptionService encryption, string networkName, string nodeUrl, string privateKey)
        {
            _auditTrail = auditTrail;
            _configuration = configuration;
            _encryption = encryption;
            _networkName = networkName;
            _privateKey = privateKey;
            
            var isProduction = Environment.GetEnvironmentVariable("ASPNETCORE_ENVIRONMENT") == "Production";
            
            if (string.IsNullOrEmpty(nodeUrl) || nodeUrl.Contains("localhost"))
            {
                if (isProduction)
                {
                    throw new InvalidOperationException(
                        $"Production {networkName} validator requires a real node endpoint. " +
                        $"Configure KoreChain:Validators:{networkName}:NodeUrl with a production endpoint. " +
                        "Localhost endpoints are not allowed in production.");
                }
            }
            _nodeUrl = nodeUrl;
        }

        public virtual async Task<KoreChain.Validators.Types.ValidatorTransactionResult> CreateBaseTransactionAsync(string toAddress, double amount, string currency)
        {
            return await CreateStandardBitcoinTransaction(toAddress, amount);
        }

        /// <summary>
        /// Confirms a transaction against the configured node. Shared by every Bitcoin-family fork;
        /// they differ only in RPC endpoint, so none of them needs to override this.
        /// </summary>
        public virtual async Task<KoreChain.Validators.Types.ValidatorTransactionResult> ValidateTransactionAsync(string txHash)
        {
            var rpcUrl = _configuration[$"KoreChain:Validators:{_networkName}:NodeUrl"] ?? _nodeUrl;
            var rpcUser = _configuration[$"KoreChain:Validators:{_networkName}:RpcUser"]
                ?? Environment.GetEnvironmentVariable($"{_networkName.ToUpperInvariant()}_RPC_USERNAME")
                ?? Environment.GetEnvironmentVariable("BITCOIN_RPC_USERNAME");
            var rpcPassword = _configuration[$"KoreChain:Validators:{_networkName}:RpcPassword"]
                ?? Environment.GetEnvironmentVariable($"{_networkName.ToUpperInvariant()}_RPC_PASSWORD")
                ?? Environment.GetEnvironmentVariable("BITCOIN_RPC_PASSWORD");

            var lookup = await NonEvmTransactionVerifier.GetBitcoinFamilyAsync(
                rpcUrl, txHash, rpcUser, rpcPassword);

            await _auditTrail.LogAsync($"{_networkName}ValidatorValidation", new
            {
                txHash,
                validated = lookup.Confirmed,
                blockReference = lookup.BlockReference,
                error = lookup.Error,
                timestamp = DateTime.UtcNow
            });

            return new KoreChain.Validators.Types.ValidatorTransactionResult
            {
                Success = lookup.Confirmed,
                TransactionHash = txHash,
                BlockNumber = lookup.BlockReference,
                Error = lookup.Error
            };
        }

        public abstract Task<bool> IsValidatorRunningAsync();

        protected async Task<KoreChain.Validators.Types.ValidatorTransactionResult> CreateStandardBitcoinTransaction(string toAddress, double amount)
        {
            try
            {
                if (string.IsNullOrEmpty(toAddress) || (!toAddress.StartsWith("1") && !toAddress.StartsWith("3") && !toAddress.StartsWith("bc1")))
                {
                    return new KoreChain.Validators.Types.ValidatorTransactionResult
                    {
                        Success = false,
                        Error = $"Invalid {_networkName} address format",
                        TransactionHash = string.Empty
                    };
                }

                if (amount <= 0 || amount > 100)
                {
                    return new KoreChain.Validators.Types.ValidatorTransactionResult
                    {
                        Success = false,
                        Error = $"Invalid {_networkName} transfer amount - must be between 0 and 100 BTC",
                        TransactionHash = string.Empty
                    };
                }

                var txHash = await ExecuteBitcoinTransaction(toAddress, amount);

                await _auditTrail.LogAsync($"{_networkName}ValidatorTransaction", new
                {
                    toAddress,
                    amount,
                    txHash,
                    network = _networkName,
                    timestamp = DateTime.UtcNow
                });

                return new KoreChain.Validators.Types.ValidatorTransactionResult
                {
                    Success = true,
                    TransactionHash = txHash,
                    BlockNumber = "0",
                    GasUsed = "0"
                };
            }
            catch (Exception ex)
            {
                throw;
            }
        }

        protected virtual async Task<string> ExecuteBitcoinTransaction(string toAddress, double amount)
        {
            try
            {
                var rpcUrl = _configuration[$"KoreChain:Validators:{_networkName}:NodeUrl"] ?? _nodeUrl;
                var rpcUser = _configuration[$"KoreChain:Validators:{_networkName}:RpcUser"] ?? Environment.GetEnvironmentVariable("BITCOIN_RPC_USERNAME") ?? "bitcoin";
                var rpcPassword = _configuration[$"KoreChain:Validators:{_networkName}:RpcPassword"] ?? Environment.GetEnvironmentVariable("BITCOIN_RPC_PASSWORD") ?? "password";

                using var httpClient = new System.Net.Http.HttpClient();
                var credentials = Convert.ToBase64String(System.Text.Encoding.ASCII.GetBytes($"{rpcUser}:{rpcPassword}"));
                httpClient.DefaultRequestHeaders.Authorization = new System.Net.Http.Headers.AuthenticationHeaderValue("Basic", credentials);

                var rpcRequest = new
                {
                    jsonrpc = "1.0",
                    id = $"ID-{DateTime.UtcNow:yyyyMMddHHmmss}",
                    method = "sendtoaddress",
                    @params = new object[] { toAddress, amount }
                };

                var jsonContent = System.Text.Json.JsonSerializer.Serialize(rpcRequest);
                var content = new System.Net.Http.StringContent(jsonContent, System.Text.Encoding.UTF8, "application/json");

                var response = await httpClient.PostAsync(rpcUrl, content);
                var responseContent = await response.Content.ReadAsStringAsync();

                if (!response.IsSuccessStatusCode)
                {
                    await _auditTrail.LogAsync($"{_networkName}TransactionFailed", new
                    {
                        toAddress,
                        amount,
                        error = $"RPC call failed with status: {response.StatusCode}",
                        responseContent
                    });
                    throw new InvalidOperationException($"Bitcoin RPC call failed: {response.StatusCode}");
                }

                var jsonResponse = System.Text.Json.JsonSerializer.Deserialize<System.Text.Json.JsonElement>(responseContent);

                if (jsonResponse.TryGetProperty("error", out var error) && error.ValueKind != System.Text.Json.JsonValueKind.Null)
                {
                    var errorMessage = error.GetProperty("message").GetString();
                    await _auditTrail.LogAsync($"{_networkName}TransactionFailed", new
                    {
                        toAddress,
                        amount,
                        error = errorMessage
                    });
                    throw new InvalidOperationException($"Bitcoin RPC error: {errorMessage}");
                }

                var txHash = jsonResponse.GetProperty("result").GetString();

                await _auditTrail.LogAsync($"{_networkName}TransactionSuccess", new
                {
                    toAddress,
                    amount,
                    txHash,
                    timestamp = DateTime.UtcNow
                });

                return txHash ?? throw new InvalidOperationException("Transaction hash is null"); // Production: operation guard
            }
            catch (Exception ex)
            {
                await _auditTrail.LogAsync($"{_networkName}TransactionException", new
                {
                    toAddress,
                    amount,
                    error = ex.Message,
                    stackTrace = ex.StackTrace
                });
                throw;
            }
        }
    }
}
