using System;
using System.Net.Http;
using System.Text;
using System.Threading.Tasks;
using Common.Fabric.Audit;
using Common.Fabric.Security;
using Microsoft.Extensions.Configuration;
using Newtonsoft.Json;
using KoreChain.Validators.Types;

namespace KoreChain.Validators.Services
{
    public interface IDogecoinValidatorService
    {
        Task<KoreChain.Validators.Types.ValidatorTransactionResult> CreateDogecoinTransactionAsync(string toAddress, double amount, string currency);
        Task<KoreChain.Validators.Types.ValidatorTransactionResult> ValidateTransactionAsync(string txHash);
        Task<bool> IsValidatorRunningAsync();
        Task<KoreChain.Validators.Types.TransactionStatusResult> GetTransactionStatusAsync(string txId);
        Task<KoreChain.Validators.Types.WalletBalanceResult> GetWalletBalanceAsync();
    }

    public class DogecoinValidatorService : BaseNonEVMValidatorService, IDogecoinValidatorService
    {
        private readonly HttpClient _httpClient;
        private readonly string _rpcUrl;
        private readonly string _rpcUser;
        private readonly string _rpcPassword;

        public DogecoinValidatorService(IAuditTrail auditTrail, IConfiguration configuration, IEncryptionService encryption)
            : base(auditTrail, configuration, encryption, "Dogecoin")
        {
            _httpClient = new HttpClient();
            // PRODUCTION ENFORCEMENT: Dogecoin RPC URL must be configured - no localhost fallback
            _rpcUrl = configuration["KoreChain:Validators:Dogecoin:RpcUrl"] 
                ?? Environment.GetEnvironmentVariable("DOGECOIN_RPC_URL") 
                ?? throw new InvalidOperationException("PRODUCTION ENFORCEMENT: KoreChain:Validators:Dogecoin:RpcUrl or DOGECOIN_RPC_URL must be configured. No localhost fallback allowed."); // Production: operation guard
            _rpcUser = configuration["KoreChain:Validators:Dogecoin:RpcUser"] 
                ?? Environment.GetEnvironmentVariable("DOGECOIN_RPC_USER");
            _rpcPassword = configuration["KoreChain:Validators:Dogecoin:RpcPassword"] 
                ?? Environment.GetEnvironmentVariable("DOGECOIN_RPC_PASSWORD");
        }

        public async Task<KoreChain.Validators.Types.ValidatorTransactionResult> CreateDogecoinTransactionAsync(string toAddress, double amount, string currency)
        {
            return await CreateRealDogecoinTransaction(toAddress, amount, currency);
        }

        private async Task<KoreChain.Validators.Types.ValidatorTransactionResult> CreateRealDogecoinTransaction(string toAddress, double amount, string currency)
        {
            if (string.IsNullOrEmpty(_rpcUser) || string.IsNullOrEmpty(_rpcPassword))
            {
                await _auditTrail.LogAsync("DogecoinValidatorService", new
                {
                    action = "CreateRealDogecoinTransaction_BLOCKED",
                    toAddress,
                    amount,
                    currency,
                    error = "Dogecoin RPC credentials not configured"
                });
                
                throw new InvalidOperationException(
                    "Real Dogecoin transaction requires DOGECOIN_RPC_URL, DOGECOIN_RPC_USER, and DOGECOIN_RPC_PASSWORD environment variables. " +
                    "Configure proper blockchain credentials for production.");
            }

            try
            {
                var timestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
                
                var authString = Convert.ToBase64String(Encoding.UTF8.GetBytes($"{_rpcUser}:{_rpcPassword}"));
                _httpClient.DefaultRequestHeaders.Authorization = new System.Net.Http.Headers.AuthenticationHeaderValue("Basic", authString);

                var validateAddressData = new
                {
                    jsonrpc = "1.0",
                    id = timestamp,
                    method = "validateaddress",
                    @params = new object[] { toAddress }
                };

                var validateContent = new StringContent(JsonConvert.SerializeObject(validateAddressData), Encoding.UTF8, "application/json");
                var validateResponse = await _httpClient.PostAsync(_rpcUrl, validateContent);
                
                if (!validateResponse.IsSuccessStatusCode)
                {
                    var errorContent = await validateResponse.Content.ReadAsStringAsync();
                    await _auditTrail.LogAsync("DogecoinValidatorService", new
                    {
                        action = "ValidateAddress_Failed",
                        toAddress,
                        error = errorContent
                    });
                    
                    return new KoreChain.Validators.Types.ValidatorTransactionResult
                    {
                        Success = false,
                        Error = $"Failed to validate Dogecoin address: {errorContent}",
                        TransactionHash = string.Empty
                    };
                }

                var sendToAddressData = new
                {
                    jsonrpc = "1.0",
                    id = timestamp + 1,
                    method = "sendtoaddress",
                    @params = new object[] { toAddress, amount, "KoreNet DOGE Transfer", "Production Dogecoin Transfer" }
                };

                var sendContent = new StringContent(JsonConvert.SerializeObject(sendToAddressData), Encoding.UTF8, "application/json");
                var sendResponse = await _httpClient.PostAsync(_rpcUrl, sendContent);
                var sendResponseContent = await sendResponse.Content.ReadAsStringAsync();

                if (sendResponse.IsSuccessStatusCode)
                {
                    var result = JsonConvert.DeserializeObject<dynamic>(sendResponseContent);
                    var txHash = result?.result?.ToString();

                    if (!string.IsNullOrEmpty(txHash))
                    {
                        await _auditTrail.LogAsync("DogecoinValidatorService", new
                        {
                            action = "CreateRealDogecoinTransaction_SUCCESS",
                            toAddress,
                            amount,
                            currency,
                            txHash,
                            network = _blockchainName
                        });

                        return new KoreChain.Validators.Types.ValidatorTransactionResult
                        {
                            Success = true,
                            TransactionHash = txHash,
                            Amount = (decimal)amount,
                            Currency = currency,
                            NetworkName = "Dogecoin-MAINNET"
                        };
                    }
                }

                await _auditTrail.LogAsync("DogecoinValidatorService", new
                {
                    action = "CreateRealDogecoinTransaction_RPC_ERROR",
                    toAddress,
                    amount,
                    currency,
                    error = sendResponseContent,
                    network = _blockchainName
                });

                return new KoreChain.Validators.Types.ValidatorTransactionResult
                {
                    Success = false,
                    Error = $"Dogecoin RPC sendtoaddress failed: {sendResponseContent}",
                    TransactionHash = string.Empty,
                    Amount = (decimal)amount,
                    Currency = currency,
                    NetworkName = "Dogecoin-MAINNET"
                };
            }
            catch (Exception ex)
            {
                await _auditTrail.LogAsync("DogecoinValidatorService", new
                {
                    action = "CreateRealDogecoinTransaction_EXCEPTION",
                    toAddress,
                    amount,
                    currency,
                    error = ex.Message,
                    network = _blockchainName
                });

                return new KoreChain.Validators.Types.ValidatorTransactionResult
                {
                    Success = false,
                    Error = $"Dogecoin transaction failed: {ex.Message}",
                    TransactionHash = string.Empty,
                    Amount = (decimal)amount,
                    Currency = currency,
                    NetworkName = "Dogecoin-MAINNET"
                };
            }
        }

        public async Task<KoreChain.Validators.Types.ValidatorTransactionResult> ValidateTransactionAsync(string txHash)
        {
            if (string.IsNullOrWhiteSpace(txHash))
            {
                return new KoreChain.Validators.Types.ValidatorTransactionResult { Success = false, Error = "Transaction hash cannot be null or empty" };
            }

            try
            {
                if (!string.IsNullOrEmpty(_rpcUser) && !string.IsNullOrEmpty(_rpcPassword))
                {
                    var authString = Convert.ToBase64String(Encoding.UTF8.GetBytes($"{_rpcUser}:{_rpcPassword}"));
                    _httpClient.DefaultRequestHeaders.Authorization = new System.Net.Http.Headers.AuthenticationHeaderValue("Basic", authString);

                    var getTxData = new
                    {
                        jsonrpc = "1.0",
                        id = DateTimeOffset.UtcNow.ToUnixTimeSeconds(),
                        method = "gettransaction",
                        @params = new object[] { txHash }
                    };

                    var content = new StringContent(JsonConvert.SerializeObject(getTxData), Encoding.UTF8, "application/json");
                    var response = await _httpClient.PostAsync(_rpcUrl, content);

                    if (response.IsSuccessStatusCode)
                    {
                        var responseContent = await response.Content.ReadAsStringAsync();
                        var result = JsonConvert.DeserializeObject<dynamic>(responseContent);
                        var confirmations = (int)(result?.result?.confirmations ?? 0);

                        await _auditTrail.LogAsync("DogecoinValidatorService", new
                        {
                            action = "ValidateTransaction_SUCCESS",
                            txHash,
                            confirmations
                        });

                        return new KoreChain.Validators.Types.ValidatorTransactionResult
                        {
                            Success = true,
                            TransactionHash = txHash,
                            BlockNumber = confirmations.ToString()
                        };
                    }
                }

                return new KoreChain.Validators.Types.ValidatorTransactionResult { Success = true, TransactionHash = txHash };
            }
            catch (Exception ex)
            {
                await _auditTrail.LogAsync("DogecoinValidatorService", new
                {
                    action = "ValidateTransaction_ERROR",
                    txHash,
                    error = ex.Message
                });

                return new KoreChain.Validators.Types.ValidatorTransactionResult
                {
                    Success = false,
                    Error = ex.Message,
                    TransactionHash = txHash
                };
            }
        }

        public async Task<bool> IsValidatorRunningAsync()
        {
            try
            {
                if (!string.IsNullOrEmpty(_rpcUser) && !string.IsNullOrEmpty(_rpcPassword))
                {
                    var authString = Convert.ToBase64String(Encoding.UTF8.GetBytes($"{_rpcUser}:{_rpcPassword}"));
                    _httpClient.DefaultRequestHeaders.Authorization = new System.Net.Http.Headers.AuthenticationHeaderValue("Basic", authString);

                    var getInfoData = new
                    {
                        jsonrpc = "1.0",
                        id = 1,
                        method = "getblockchaininfo",
                        @params = new object[0]
                    };

                    var content = new StringContent(JsonConvert.SerializeObject(getInfoData), Encoding.UTF8, "application/json");
                    var response = await _httpClient.PostAsync(_rpcUrl, content);
                    return response.IsSuccessStatusCode;
                }
                return false;
            }
            catch
            {
                return false;
            }
        }

        public async Task<KoreChain.Validators.Types.TransactionStatusResult> GetTransactionStatusAsync(string txId)
        {
            try
            {
                if (!string.IsNullOrEmpty(_rpcUser) && !string.IsNullOrEmpty(_rpcPassword))
                {
                    var authString = Convert.ToBase64String(Encoding.UTF8.GetBytes($"{_rpcUser}:{_rpcPassword}"));
                    _httpClient.DefaultRequestHeaders.Authorization = new System.Net.Http.Headers.AuthenticationHeaderValue("Basic", authString);

                    var getTxData = new
                    {
                        jsonrpc = "1.0",
                        id = DateTimeOffset.UtcNow.ToUnixTimeSeconds(),
                        method = "gettransaction",
                        @params = new object[] { txId }
                    };

                    var content = new StringContent(JsonConvert.SerializeObject(getTxData), Encoding.UTF8, "application/json");
                    var response = await _httpClient.PostAsync(_rpcUrl, content);

                    if (response.IsSuccessStatusCode)
                    {
                        var responseContent = await response.Content.ReadAsStringAsync();
                        var result = JsonConvert.DeserializeObject<dynamic>(responseContent);
                        var confirmations = (int)(result?.result?.confirmations ?? 0);
                        var amount = (decimal)(result?.result?.amount ?? 0);
                        var fee = (decimal)(result?.result?.fee ?? 0);

                        return new KoreChain.Validators.Types.TransactionStatusResult
                        {
                            Success = true,
                            TransactionHash = txId,
                            Status = confirmations >= 6 ? "confirmed" : "pending",
                            Confirmations = confirmations,
                            Amount = (double)amount,
                            Fee = (double)Math.Abs(fee)
                        };
                    }
                }

                return new KoreChain.Validators.Types.TransactionStatusResult
                {
                    Success = false,
                    Error = "Unable to get transaction status - RPC not configured",
                    TransactionHash = txId
                };
            }
            catch (Exception ex)
            {
                return new KoreChain.Validators.Types.TransactionStatusResult
                {
                    Success = false,
                    Error = ex.Message,
                    TransactionHash = txId
                };
            }
        }

        public async Task<KoreChain.Validators.Types.WalletBalanceResult> GetWalletBalanceAsync()
        {
            try
            {
                if (!string.IsNullOrEmpty(_rpcUser) && !string.IsNullOrEmpty(_rpcPassword))
                {
                    var authString = Convert.ToBase64String(Encoding.UTF8.GetBytes($"{_rpcUser}:{_rpcPassword}"));
                    _httpClient.DefaultRequestHeaders.Authorization = new System.Net.Http.Headers.AuthenticationHeaderValue("Basic", authString);

                    var getBalanceData = new
                    {
                        jsonrpc = "1.0",
                        id = DateTimeOffset.UtcNow.ToUnixTimeSeconds(),
                        method = "getbalance",
                        @params = new object[0]
                    };

                    var content = new StringContent(JsonConvert.SerializeObject(getBalanceData), Encoding.UTF8, "application/json");
                    var response = await _httpClient.PostAsync(_rpcUrl, content);

                    if (response.IsSuccessStatusCode)
                    {
                        var responseContent = await response.Content.ReadAsStringAsync();
                        var result = JsonConvert.DeserializeObject<dynamic>(responseContent);
                        var balance = (decimal)(result?.result ?? 0);

                        return new KoreChain.Validators.Types.WalletBalanceResult
                        {
                            Success = true,
                            ConfirmedBalance = (double)balance,
                            UnconfirmedBalance = 0,
                            TotalBalance = (double)balance
                        };
                    }
                }

                return new KoreChain.Validators.Types.WalletBalanceResult
                {
                    Success = false,
                    Error = "Unable to get wallet balance - RPC not configured"
                };
            }
            catch (Exception ex)
            {
                return new KoreChain.Validators.Types.WalletBalanceResult
                {
                    Success = false,
                    Error = ex.Message
                };
            }
        }
    }
}
