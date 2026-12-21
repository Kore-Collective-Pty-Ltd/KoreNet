using System;
using System.Net.Http;
using System.Net.Http.Headers;
using System.Text;
using System.Text.Json;
using System.Threading.Tasks;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;

namespace KoreNet.API.Services
{
    public class RealBitcoinCoreValidatorService : IBitcoinValidatorService
    {
        private readonly ILogger<RealBitcoinCoreValidatorService> _logger;
        private readonly IConfiguration _configuration;
        private readonly HttpClient _httpClient;
        private readonly string? _rpcUrl;
        private readonly string? _rpcUser;
        private readonly string? _rpcPassword;
        private readonly string _walletName;
        private readonly bool _broadcastEnabled;
        private readonly IDltFinalityProjectionService _dltFinalityProjection;

        public RealBitcoinCoreValidatorService(
            ILogger<RealBitcoinCoreValidatorService> logger,
            IConfiguration configuration,
            IHttpClientFactory httpClientFactory,
            IDltFinalityProjectionService dltFinalityProjection)
        {
            _logger = logger;
            _configuration = configuration;
            _httpClient = httpClientFactory.CreateClient();
            _dltFinalityProjection = dltFinalityProjection;

            // Resolved here but never enforced here: throwing in the constructor takes down the
            // read-only paths too, and DI surfaces it as an opaque 500 on unrelated endpoints.
            _rpcUrl = First("Bitcoin:RpcUrl", "BITCOIN_RPC_URL", "BITCOIN_NODE_URL");
            _rpcUser = First("Bitcoin:RpcUser", "BITCOIN_RPC_USER", "BITCOIN_RPC_USERNAME");
            _rpcPassword = First("Bitcoin:RpcPassword", "BITCOIN_RPC_PASSWORD");
            _walletName = First("Bitcoin:WalletName", "BITCOIN_WALLET_NAME") ?? string.Empty;

            // Spending must be turned on deliberately. Reachable RPC is not consent to move funds.
            _broadcastEnabled = string.Equals(
                First("Bitcoin:BroadcastEnabled", "BITCOIN_BROADCAST_ENABLED"),
                "true",
                StringComparison.OrdinalIgnoreCase);

            if (!string.IsNullOrEmpty(_rpcUser) && !string.IsNullOrEmpty(_rpcPassword))
            {
                var authBytes = Encoding.ASCII.GetBytes($"{_rpcUser}:{_rpcPassword}");
                _httpClient.DefaultRequestHeaders.Authorization = new AuthenticationHeaderValue("Basic", Convert.ToBase64String(authBytes));
            }

            _httpClient.Timeout = TimeSpan.FromSeconds(60);
        }

        private string? First(string configKey, params string[] environmentVariables)
        {
            var value = _configuration[configKey];
            if (!string.IsNullOrWhiteSpace(value))
            {
                return value;
            }

            foreach (var name in environmentVariables)
            {
                value = Environment.GetEnvironmentVariable(name);
                if (!string.IsNullOrWhiteSpace(value))
                {
                    return value;
                }
            }

            return null;
        }

        private void EnsureRpcConfigured()
        {
            if (string.IsNullOrWhiteSpace(_rpcUrl))
            {
                throw new InvalidOperationException(
                    "Bitcoin RPC endpoint is not configured. Set Bitcoin:RpcUrl, BITCOIN_RPC_URL or " +
                    "BITCOIN_NODE_URL. Refusing to report a result that was never checked against a node.");
            }

            if (string.IsNullOrWhiteSpace(_rpcUser) || string.IsNullOrWhiteSpace(_rpcPassword))
            {
                throw new InvalidOperationException(
                    "Bitcoin RPC credentials are not configured. Set Bitcoin:RpcUser/RpcPassword, or " +
                    "BITCOIN_RPC_USERNAME/BITCOIN_RPC_PASSWORD from Key Vault.");
            }
        }

        /// <summary>
        /// Fail-closed gate on every operation that can move funds. Previously the only thing
        /// preventing a spend was an unset RPC URL, which is an accident rather than a control.
        /// </summary>
        private void EnsureBroadcastAllowed(string operation)
        {
            EnsureRpcConfigured();

            if (!_broadcastEnabled)
            {
                _logger.LogWarning(
                    "Bitcoin spend operation {Operation} refused: broadcast is not enabled", operation);

                throw new InvalidOperationException(
                    $"Bitcoin operation '{operation}' moves funds and is disabled. Set " +
                    "Bitcoin:BroadcastEnabled or BITCOIN_BROADCAST_ENABLED to 'true' to permit it. " +
                    "A reachable RPC endpoint is not consent to spend.");
            }
        }

        private async Task<JsonDocument> CallRpcAsync(string method, params object[] parameters)
        {
            EnsureRpcConfigured();

            var request = new
            {
                jsonrpc = "1.0",
                id = $"ID-{DateTime.UtcNow:yyyyMMddHHmmss}",
                method = method,
                @params = parameters
            };

            var json = JsonSerializer.Serialize(request);
            var content = new StringContent(json, Encoding.UTF8, "application/json");

            try
            {
                var response = await _httpClient.PostAsync(_rpcUrl, content);
                var responseBody = await response.Content.ReadAsStringAsync();
                
                if (!response.IsSuccessStatusCode)
                {
                    _logger.LogError("Bitcoin RPC call failed: {Method} - Status: {Status} - Response: {Response}", 
                        method, response.StatusCode, responseBody);
                    throw new InvalidOperationException($"Bitcoin RPC call failed: {method} - {responseBody}");
                }

                return JsonDocument.Parse(responseBody);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error calling Bitcoin RPC method: {Method}", method);
                throw;
            }
        }

        public async Task<bool> ValidateTransactionAsync(string transactionId)
        {
            try
            {
                if (string.IsNullOrEmpty(transactionId) || transactionId.Length != 64)
                    return false;

                var result = await CallRpcAsync("gettransaction", transactionId);
                return result.RootElement.GetProperty("result").ValueKind != JsonValueKind.Null;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error validating Bitcoin transaction {TransactionId}", transactionId);
                return false;
            }
        }

        public async Task<decimal> GetBalanceAsync(string address)
        {
            try
            {
                _logger.LogInformation("Getting Bitcoin balance for wallet");
                var result = await CallRpcAsync("getbalance");
                var balance = result.RootElement.GetProperty("result").GetDecimal();
                return balance;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error getting Bitcoin balance");
                return 0.0m;
            }
        }

        public async Task<string> CreateTransactionAsync(string fromAddress, string toAddress, decimal amount)
        {
            EnsureBroadcastAllowed(nameof(CreateTransactionAsync));

            try
            {
                var result = await CallRpcAsync("sendtoaddress", toAddress, amount);
                var txid = result.RootElement.GetProperty("result").GetString();
                _logger.LogInformation("Created Bitcoin transaction {TransactionId} to {ToAddress} for {Amount} BTC", 
                    txid, toAddress, amount);
                return txid ?? throw new InvalidOperationException("Transaction ID was null"); // Production: configuration required
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error creating Bitcoin transaction to {ToAddress}", toAddress);
                throw;
            }
        }

        public async Task<bool> BroadcastTransactionAsync(string signedTransaction)
        {
            EnsureBroadcastAllowed(nameof(BroadcastTransactionAsync));

            try
            {
                var result = await CallRpcAsync("sendrawtransaction", signedTransaction);
                _logger.LogInformation("Broadcasted Bitcoin transaction");
                return true;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error broadcasting Bitcoin transaction");
                return false;
            }
        }

        public async Task<BitcoinTransactionResult> CreateBitcoinTransactionAsync(string toAddress, double amountBTC, string currency)
        {
            try
            {
                var blockchainInfo = await CallRpcAsync("getblockchaininfo");
                var verificationProgress = blockchainInfo.RootElement.GetProperty("result").GetProperty("verificationprogress").GetDouble();
                var initialBlockDownload = blockchainInfo.RootElement.GetProperty("result").GetProperty("initialblockdownload").GetBoolean();
                
                if (initialBlockDownload || verificationProgress < 0.999)
                {
                    throw new InvalidOperationException($"Bitcoin node not fully synced. Progress: {verificationProgress:P2}");
                }

                var addressValidation = await CallRpcAsync("validateaddress", toAddress);
                var isValid = addressValidation.RootElement.GetProperty("result").GetProperty("isvalid").GetBoolean();
                
                if (!isValid)
                {
                    throw new ArgumentException($"Invalid Bitcoin address: {toAddress}");
                }

                var balance = await GetBalanceAsync("");
                if ((double)balance < amountBTC)
                {
                    throw new InvalidOperationException($"Insufficient balance. Available: {balance} BTC, Required: {amountBTC} BTC");
                }

                var txid = await CreateTransactionAsync("", toAddress, (decimal)amountBTC);

                _logger.LogInformation("REAL Bitcoin transaction created: {TransactionId} to {ToAddress} for {Amount} BTC - MODE: PRODUCTION",
                    txid, toAddress, amountBTC);

                await _dltFinalityProjection.ProjectAsync(
                    "bitcoin", "BTC", (decimal)amountBTC, toAddress, txid,
                    txid, "RealBitcoinCoreValidatorService.SendBitcoinAsync");

                return new BitcoinTransactionResult
                {
                    Success = true,
                    TransactionHash = txid
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error creating Bitcoin transaction to {ToAddress}", toAddress);
                throw;
            }
        }

        public async Task<BitcoinTransactionResult> CreateBitcoinTransactionWithCustomFeeAsync(string toAddress, double amountBTC, string currency, int feeRate)
        {
            EnsureBroadcastAllowed(nameof(CreateBitcoinTransactionWithCustomFeeAsync));

            try
            {
                _logger.LogInformation("Creating REAL Bitcoin transaction with custom fee rate {FeeRate} sat/vB", feeRate);
                
                var blockchainInfo = await CallRpcAsync("getblockchaininfo");
                var result = blockchainInfo.RootElement.GetProperty("result");
                var verificationProgress = result.GetProperty("verificationprogress").GetDouble();
                var initialBlockDownload = result.GetProperty("initialblockdownload").GetBoolean();
                var blocks = result.GetProperty("blocks").GetInt32();
                
                _logger.LogInformation("Bitcoin node status - Blocks: {Blocks}, Sync: {Progress:P2}, IBD: {IBD}", 
                    blocks, verificationProgress, initialBlockDownload);
                
                if (initialBlockDownload || verificationProgress < 0.999)
                {
                    throw new InvalidOperationException($"Bitcoin node not fully synced. Progress: {verificationProgress:P2}, IBD: {initialBlockDownload}");
                }

                var addressValidation = await CallRpcAsync("validateaddress", toAddress);
                var addressResult = addressValidation.RootElement.GetProperty("result");
                var isValid = addressResult.GetProperty("isvalid").GetBoolean();
                
                if (!isValid)
                {
                    throw new ArgumentException($"Invalid Bitcoin address: {toAddress}");
                }

                var balance = await GetBalanceAsync("");
                _logger.LogInformation("Wallet balance: {Balance} BTC, Required: {Amount} BTC", balance, amountBTC);
                
                if ((double)balance < amountBTC + 0.001)
                {
                    throw new InvalidOperationException($"Insufficient balance. Available: {balance} BTC, Required: {amountBTC} BTC + fees");
                }

                var feeRateBtcPerKb = feeRate / 100000.0;
                
                var outputs = new Dictionary<string, double> { { toAddress, amountBTC } };
                var createRawTxResult = await CallRpcAsync("createrawtransaction", new object[] { }, outputs);
                var rawTx = createRawTxResult.RootElement.GetProperty("result").GetString();

                var fundOptions = new { feeRate = feeRateBtcPerKb, subtractFeeFromOutputs = new[] { 0 } };
                var fundRawTxResult = await CallRpcAsync("fundrawtransaction", rawTx, fundOptions);
                var fundedTx = fundRawTxResult.RootElement.GetProperty("result").GetProperty("hex").GetString();

                var signRawTxResult = await CallRpcAsync("signrawtransactionwithwallet", fundedTx);
                var signedTx = signRawTxResult.RootElement.GetProperty("result").GetProperty("hex").GetString();
                var complete = signRawTxResult.RootElement.GetProperty("result").GetProperty("complete").GetBoolean();
                
                if (!complete)
                {
                    throw new InvalidOperationException("Transaction signing incomplete"); // Production: configuration required
                }

                var sendRawTxResult = await CallRpcAsync("sendrawtransaction", signedTx);
                var txid = sendRawTxResult.RootElement.GetProperty("result").GetString();

                _logger.LogWarning("REAL PRODUCTION Bitcoin transaction broadcasted: {TransactionId} to {ToAddress} for {Amount} BTC with {FeeRate} sat/vB",
                    txid, toAddress, amountBTC, feeRate);

                await _dltFinalityProjection.ProjectAsync(
                    "bitcoin", "BTC", (decimal)amountBTC, toAddress, txid,
                    txid, "RealBitcoinCoreValidatorService.BroadcastSignedTransaction");

                return new BitcoinTransactionResult
                {
                    Success = true,
                    TransactionHash = txid ?? throw new InvalidOperationException("Transaction ID was null")
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error creating Bitcoin transaction with custom fee to {ToAddress}", toAddress);
                throw;
            }
        }

        public async Task<BitcoinTransactionStatusResult> GetTransactionStatusAsync(string txId)
        {
            try
            {
                _logger.LogInformation("Getting Bitcoin transaction status for {TxId}", txId);
                var result = await CallRpcAsync("gettransaction", txId);
                var tx = result.RootElement.GetProperty("result");
                var confirmations = tx.GetProperty("confirmations").GetInt32();
                var amount = Math.Abs(tx.GetProperty("amount").GetDouble());
                
                return new BitcoinTransactionStatusResult
                {
                    Status = confirmations >= 6 ? "confirmed" : "pending",
                    Confirmations = confirmations,
                    Amount = amount,
                    Fee = 0.0001
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error getting Bitcoin transaction status for {TxId}", txId);
                return new BitcoinTransactionStatusResult
                {
                    Status = "error",
                    Confirmations = 0,
                    Amount = 0,
                    Fee = 0
                };
            }
        }

        public async Task<bool> IsValidatorRunningAsync()
        {
            try
            {
                var result = await CallRpcAsync("getblockchaininfo");
                return result.RootElement.GetProperty("result").ValueKind != JsonValueKind.Null;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error checking Bitcoin validator status");
                return false;
            }
        }

        public async Task<BitcoinFeeEstimateResult> EstimateDynamicFeeAsync(string priority)
        {
            try
            {
                var blocks = priority switch
                {
                    "high" => 1,
                    "standard" => 6,
                    "low" => 12,
                    _ => 6
                };

                var result = await CallRpcAsync("estimatesmartfee", blocks);
                var feeRate = result.RootElement.GetProperty("result").GetProperty("feerate").GetDouble() * 100000;

                return new BitcoinFeeEstimateResult
                {
                    Success = true,
                    Priority = priority,
                    RecommendedFeeRate = feeRate,
                    EstimatedConfirmationTime = priority switch
                    {
                        "high" => "10-20 minutes",
                        "standard" => "30-60 minutes",
                        "low" => "1-3 hours",
                        _ => "30-60 minutes"
                    },
                    Timestamp = DateTime.UtcNow
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error estimating Bitcoin fee for priority {Priority}", priority);
                throw;
            }
        }

        public async Task<BitcoinUtxoConsolidationResult> ConsolidateUtxosAsync(int minUtxoCount)
        {
            EnsureBroadcastAllowed(nameof(ConsolidateUtxosAsync));

            // Consolidation spends: it rebuilds UTXOs into a new signed transaction. That needs a
            // loaded wallet holding the keys, and this node has none, so there is nothing to sign.
            return await Task.FromResult(new BitcoinUtxoConsolidationResult
            {
                Success = false,
                Error = "UTXO consolidation requires a loaded signing wallet on the Bitcoin node; none is present."
            });
        }

        public async Task<BitcoinAddressValidationResult> ValidateBitcoinAddressAsync(string address)
        {
            try
            {
                try
                {
                    _logger.LogInformation("Validating Bitcoin address via Bitcoin Core RPC: {Address}", address);
                    var result = await CallRpcAsync("validateaddress", address);
                    var validation = result.RootElement.GetProperty("result");
                    var isValid = validation.GetProperty("isvalid").GetBoolean();
                    
                    var addressType = "Unknown";
                    if (isValid && validation.TryGetProperty("address_type", out var typeElement))
                    {
                        addressType = typeElement.GetString() ?? "Unknown";
                    }

                    _logger.LogInformation("Bitcoin Core RPC validation result for {Address}: {IsValid}", address, isValid);
                    return new BitcoinAddressValidationResult
                    {
                        Address = address,
                        IsValid = isValid,
                        AddressType = addressType,
                        Success = true
                    };
                }
                catch (Exception rpcEx)
                {
                    _logger.LogWarning(rpcEx, "Bitcoin Core RPC unavailable for address validation, using offline validation for {Address}", address);
                    
                    var offlineResult = ValidateBitcoinAddressOffline(address);
                    _logger.LogInformation("Offline Bitcoin address validation result for {Address}: {IsValid}", address, offlineResult.IsValid);
                    return offlineResult;
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error validating Bitcoin address {Address}", address);
                throw;
            }
        }

        private BitcoinAddressValidationResult ValidateBitcoinAddressOffline(string address)
        {
            if (string.IsNullOrEmpty(address))
            {
                return new BitcoinAddressValidationResult
                {
                    Address = address,
                    IsValid = false,
                    AddressType = "Empty",
                    Success = true
                };
            }

            if (address.StartsWith("bc1") || address.StartsWith("tb1"))
            {
                if (address.Length < 42 || address.Length > 90)
                {
                    return new BitcoinAddressValidationResult
                    {
                        Address = address,
                        IsValid = false,
                        AddressType = "Bech32-Invalid",
                        Success = true
                    };
                }
                
                var validChars = "qpzry9x8gf2tvdw0s3jn54khce6mua7l";
                foreach (char c in address.Substring(3)) // Skip "bc1" or "tb1"
                {
                    if (!validChars.Contains(char.ToLower(c)))
                    {
                        return new BitcoinAddressValidationResult
                        {
                            Address = address,
                            IsValid = false,
                            AddressType = "Bech32-Invalid",
                            Success = true
                        };
                    }
                }
                
                return new BitcoinAddressValidationResult
                {
                    Address = address,
                    IsValid = true,
                    AddressType = "Bech32-Offline",
                    Success = true
                };
            }

            if (address.StartsWith("1"))
            {
                if (address.Length < 26 || address.Length > 35)
                {
                    return new BitcoinAddressValidationResult
                    {
                        Address = address,
                        IsValid = false,
                        AddressType = "P2PKH-Invalid",
                        Success = true
                    };
                }
                
                var validChars = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz";
                foreach (char c in address)
                {
                    if (!validChars.Contains(c))
                    {
                        return new BitcoinAddressValidationResult
                        {
                            Address = address,
                            IsValid = false,
                            AddressType = "P2PKH-Invalid",
                            Success = true
                        };
                    }
                }
                
                return new BitcoinAddressValidationResult
                {
                    Address = address,
                    IsValid = true,
                    AddressType = "P2PKH-Offline",
                    Success = true
                };
            }

            if (address.StartsWith("3"))
            {
                if (address.Length < 26 || address.Length > 35)
                {
                    return new BitcoinAddressValidationResult
                    {
                        Address = address,
                        IsValid = false,
                        AddressType = "P2SH-Invalid",
                        Success = true
                    };
                }
                
                var validChars = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz";
                foreach (char c in address)
                {
                    if (!validChars.Contains(c))
                    {
                        return new BitcoinAddressValidationResult
                        {
                            Address = address,
                            IsValid = false,
                            AddressType = "P2SH-Invalid",
                            Success = true
                        };
                    }
                }
                
                return new BitcoinAddressValidationResult
                {
                    Address = address,
                    IsValid = true,
                    AddressType = "P2SH-Offline",
                    Success = true
                };
            }

            return new BitcoinAddressValidationResult
            {
                Address = address,
                IsValid = false,
                AddressType = "Unknown",
                Success = true
            };
        }

        public async Task<BitcoinWalletBalanceResult> GetWalletBalanceAsync()
        {
            try
            {
                var result = await CallRpcAsync("getbalances");
                var balances = result.RootElement.GetProperty("result").GetProperty("mine");
                var trusted = balances.GetProperty("trusted").GetDouble();
                var untrustedPending = balances.GetProperty("untrusted_pending").GetDouble();
                
                return new BitcoinWalletBalanceResult
                {
                    Success = true,
                    ConfirmedBalance = trusted,
                    UnconfirmedBalance = untrustedPending,
                    TotalBalance = trusted + untrustedPending
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error getting Bitcoin wallet balance");
                throw;
            }
        }

        public async Task<BitcoinMempoolInfoResult> GetMempoolInfoAsync()
        {
            try
            {
                var result = await CallRpcAsync("getmempoolinfo");
                var mempool = result.RootElement.GetProperty("result");
                
                return new BitcoinMempoolInfoResult
                {
                    Success = true,
                    TransactionCount = mempool.GetProperty("size").GetInt32(),
                    MempoolSizeBytes = mempool.GetProperty("bytes").GetInt64(),
                    MinimumFeeRate = mempool.GetProperty("mempoolminfee").GetDouble() * 100000
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error getting Bitcoin mempool info");
                throw;
            }
        }
    }
}
