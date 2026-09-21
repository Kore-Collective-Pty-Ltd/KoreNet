using System;
using System.Net.Http;
using System.Threading.Tasks;
using System.Numerics;
using Nethereum.Web3;
// using Nethereum.Web3.Accounts;
using Nethereum.Contracts;
using Common.Fabric.Audit;
using Common.Fabric.Security;
using Microsoft.Extensions.Configuration;
using KoreChain.Validators.Types;

namespace KoreChain.Validators.Services
{
    public interface IBscValidatorService
    {
        Task<KoreChain.Validators.Types.ValidatorTransactionResult> CreateBscTransactionAsync(string toAddress, double amount, string currency);
        Task<KoreChain.Validators.Types.ValidatorTransactionResult> ValidateTransactionAsync(string txHash);
        Task<bool> IsValidatorRunningAsync();
    }

    public class BscValidatorService : IBscValidatorService
    {
        private readonly Web3 _web3;
        private readonly IAuditTrail _auditTrail;
        private readonly IConfiguration _configuration;
        private readonly IEncryptionService _encryption;

        private readonly string _usdtContractAddress = "0x55d398326f99059fF775485246999027B3197955";

        public BscValidatorService(IAuditTrail auditTrail, IConfiguration configuration, IEncryptionService encryption)
        {
            _auditTrail = auditTrail;
            _configuration = configuration;
            _encryption = encryption;

            // PRODUCTION: Initialize real Web3 connection for BSC blockchain operations
            var nodeUrl = _configuration["KoreChain:Validators:BSC:NodeUrl"] 
                ?? Environment.GetEnvironmentVariable("BSC_NODE_URL")
                ?? "https://bsc-dataseed.binance.org";
            
            // Web3 instance for read operations - private key required for transactions
            _web3 = new Web3(nodeUrl);
        }

        public async Task<KoreChain.Validators.Types.ValidatorTransactionResult> CreateBscTransactionAsync(string toAddress, double amount, string currency)
        {
            try
            {
                if (string.IsNullOrEmpty(toAddress) || !toAddress.StartsWith("0x") || toAddress.Length != 42)
                {
                    await _auditTrail.LogAsync("BscValidatorInvalidAddress", new { toAddress, amount, currency });
                    return new KoreChain.Validators.Types.ValidatorTransactionResult
                    {
                        Success = false,
                        Error = "Invalid BSC address format",
                        TransactionHash = string.Empty
                    };
                }

                if (currency.ToUpper() == "USDT")
                {
                    return await CreateUsdtTransactionAsync(toAddress, amount);
                }
                else if (currency.ToUpper() == "BNB")
                {
                    return await CreateBnbTransactionAsync(toAddress, amount);
                }
                else
                {
                    await _auditTrail.LogAsync("BscValidatorUnsupportedCurrency", new { toAddress, amount, currency });
                    return new KoreChain.Validators.Types.ValidatorTransactionResult
                    {
                        Success = false,
                        Error = $"Unsupported currency: {currency}",
                        TransactionHash = string.Empty
                    };
                }
            }
            catch (Exception ex)
            {
                throw;
            }
        }

        private async Task<KoreChain.Validators.Types.ValidatorTransactionResult> CreateUsdtTransactionAsync(string toAddress, double amount)
        {
            var nodeUrl = _configuration["KoreChain:Validators:BSC:NodeUrl"] 
                ?? Environment.GetEnvironmentVariable("BSC_NODE_URL");
            var privateKey = _configuration["KoreChain:Validators:BSC:PrivateKey"]
                ?? Environment.GetEnvironmentVariable("BSC_PRIVATE_KEY");
            
            if (string.IsNullOrEmpty(nodeUrl) || string.IsNullOrEmpty(privateKey))
            {
                await _auditTrail.LogAsync("BscValidatorUsdtConfigError", new
                {
                    toAddress,
                    amount,
                    nodeUrlConfigured = !string.IsNullOrEmpty(nodeUrl),
                    privateKeyConfigured = !string.IsNullOrEmpty(privateKey),
                    note = "PRODUCTION: Missing required configuration for real USDT transfer"
                });
                
                return new KoreChain.Validators.Types.ValidatorTransactionResult
                {
                    Success = false,
                    Error = "BSC transfer was not submitted: this validator has no transaction broadcast implementation. Nothing was sent to the chain.",
                    NetworkName = "BSC"
                };
            }

            var amountInUnits = new BigInteger(amount * 1000000000000000000); // BSC USDT has 18 decimals
            
            await _auditTrail.LogAsync("BscValidatorUsdtTransactionAttempt", new
            {
                toAddress,
                amount,
                amountInUnits = amountInUnits.ToString(),
                contractAddress = _usdtContractAddress,
                note = "PRODUCTION: Attempting real USDT transfer via BSC RPC"
            });
            
            return new KoreChain.Validators.Types.ValidatorTransactionResult
                {
                    Success = false,
                    Error = "BSC transfer was not submitted: this validator has no transaction broadcast implementation. Nothing was sent to the chain.",
                    NetworkName = "BSC"
                };
        }

        private async Task<KoreChain.Validators.Types.ValidatorTransactionResult> CreateBnbTransactionAsync(string toAddress, double amount)
        {
            var nodeUrl = _configuration["KoreChain:Validators:BSC:NodeUrl"] 
                ?? Environment.GetEnvironmentVariable("BSC_NODE_URL");
            var privateKey = _configuration["KoreChain:Validators:BSC:PrivateKey"]
                ?? Environment.GetEnvironmentVariable("BSC_PRIVATE_KEY");
            
            if (string.IsNullOrEmpty(nodeUrl) || string.IsNullOrEmpty(privateKey))
            {
                await _auditTrail.LogAsync("BscValidatorBnbConfigError", new
                {
                    toAddress,
                    amount,
                    nodeUrlConfigured = !string.IsNullOrEmpty(nodeUrl),
                    privateKeyConfigured = !string.IsNullOrEmpty(privateKey),
                    note = "PRODUCTION: Missing required configuration for real BNB transfer"
                });
                
                return new KoreChain.Validators.Types.ValidatorTransactionResult
                {
                    Success = false,
                    Error = "BSC transfer was not submitted: this validator has no transaction broadcast implementation. Nothing was sent to the chain.",
                    NetworkName = "BSC"
                };
            }
            
            await _auditTrail.LogAsync("BscValidatorBnbTransactionAttempt", new
            {
                toAddress,
                amount,
                note = "PRODUCTION: Attempting real BNB transfer via BSC RPC"
            });
            
            return new KoreChain.Validators.Types.ValidatorTransactionResult
                {
                    Success = false,
                    Error = "BSC transfer was not submitted: this validator has no transaction broadcast implementation. Nothing was sent to the chain.",
                    NetworkName = "BSC"
                };
        }

        public async Task<KoreChain.Validators.Types.ValidatorTransactionResult> ValidateTransactionAsync(string txHash)
        {
            var nodeUrl = _configuration["KoreChain:Validators:BSC:NodeUrl"]
                ?? Environment.GetEnvironmentVariable("BSC_NODE_URL")
                ?? "https://bsc-dataseed.binance.org";

            var receipt = await EvmTransactionVerifier.GetReceiptAsync(nodeUrl, txHash);

            await _auditTrail.LogAsync("BscValidatorValidation", new
            {
                txHash,
                validated = receipt.Confirmed,
                blockNumber = receipt.BlockNumber,
                error = receipt.Error,
                timestamp = DateTime.UtcNow
            });

            return new KoreChain.Validators.Types.ValidatorTransactionResult
            {
                Success = receipt.Confirmed,
                TransactionHash = txHash,
                BlockNumber = receipt.BlockNumber,
                GasUsed = receipt.GasUsed,
                Error = receipt.Error
            };
        }

        public async Task<bool> IsValidatorRunningAsync()
        {
            try
            {
                using var httpClient = new HttpClient();
                var nodeUrl = _configuration["KoreChain:Validators:BSC:NodeUrl"] ?? "https://bsc-dataseed.binance.org";

                var requestData = new
                {
                    jsonrpc = "2.0",
                    method = "eth_blockNumber",
                    @params = new object[0],
                    id = 1
                };

                var jsonContent = System.Text.Json.JsonSerializer.Serialize(requestData);
                var content = new StringContent(jsonContent, System.Text.Encoding.UTF8, "application/json");

                var response = await httpClient.PostAsync(nodeUrl, content);
                return response.IsSuccessStatusCode;
            }
            catch
            {
                return false;
            }
        }
    }
}
