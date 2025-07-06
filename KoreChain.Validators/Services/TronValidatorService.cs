using System;
using System.Threading.Tasks;
using TronNet;
using TronNet.Protocol;
using Common.Fabric.Audit;
using Common.Fabric.Security;
using Microsoft.Extensions.Configuration;

namespace KoreChain.Validators.Services
{
    public interface ITronValidatorService
    {
        Task<ValidatorTransactionResult> CreateTronTransactionAsync(string toAddress, double amount, string currency);
        Task<ValidatorTransactionResult> ValidateTransactionAsync(string txHash);
        Task<bool> IsValidatorRunningAsync();
    }

    public class TronValidatorService : ITronValidatorService
    {
        private readonly ITronClient _tronClient;
        private readonly IAuditTrail _auditTrail;
        private readonly IConfiguration _configuration;
        private readonly IEncryptionService _encryption;
        
        private readonly string _usdtContractAddress = "TR7NHqjeKQxGTCi8q8ZY4pL8otSzgjLj6t";

        public TronValidatorService(IAuditTrail auditTrail, IConfiguration configuration, IEncryptionService encryption)
        {
            _auditTrail = auditTrail;
            _configuration = configuration;
            _encryption = encryption;
            
            var nodeUrl = _configuration["KoreChain:Validators:Tron:NodeUrl"] ?? "https://api.trongrid.io";
            var privateKey = _configuration["KoreChain:Validators:Tron:PrivateKey"];
            
            _tronClient = TronClient.CreateClient(nodeUrl, privateKey);
        }

        public async Task<ValidatorTransactionResult> CreateTronTransactionAsync(string toAddress, double amount, string currency)
        {
            try
            {
                if (string.IsNullOrEmpty(toAddress) || !toAddress.StartsWith("T") || toAddress.Length != 34)
                {
                    await _auditTrail.LogAsync("TronValidatorInvalidAddress", new { toAddress, amount, currency });
                    return new ValidatorTransactionResult 
                    { 
                        Success = false, 
                        Error = "Invalid Tron address format",
                        TransactionHash = string.Empty
                    };
                }

                if (currency.ToUpper() == "USDT")
                {
                    return await CreateUsdtTrc20TransactionAsync(toAddress, amount);
                }
                else if (currency.ToUpper() == "TRX")
                {
                    return await CreateTrxTransactionAsync(toAddress, amount);
                }
                else
                {
                    await _auditTrail.LogAsync("TronValidatorUnsupportedCurrency", new { toAddress, amount, currency });
                    return new ValidatorTransactionResult 
                    { 
                        Success = false, 
                        Error = $"Unsupported currency: {currency}",
                        TransactionHash = string.Empty
                    };
                }
            }
            catch (Exception ex)
            {
                await _auditTrail.LogAsync("TronValidatorError", new { error = ex.Message, toAddress, amount, currency });
                return new ValidatorTransactionResult 
                { 
                    Success = false, 
                    Error = ex.Message,
                    TransactionHash = string.Empty
                };
            }
        }

        private async Task<ValidatorTransactionResult> CreateUsdtTrc20TransactionAsync(string toAddress, double amount)
        {
            var amountInUnits = (long)(amount * 1000000);
            
            var transaction = await _tronClient.GetContract(_usdtContractAddress)
                .GetFunction("transfer")
                .CallAsync<string>(toAddress, amountInUnits);
            
            await _auditTrail.LogAsync("TronValidatorUsdtTransaction", new 
            { 
                toAddress, 
                amount, 
                txHash = transaction,
                timestamp = DateTime.UtcNow
            });

            return new ValidatorTransactionResult 
            { 
                Success = true, 
                TransactionHash = transaction
            };
        }

        private async Task<ValidatorTransactionResult> CreateTrxTransactionAsync(string toAddress, double amount)
        {
            var amountInSun = (long)(amount * 1000000);
            
            var transaction = await _tronClient.SendTransactionAsync(toAddress, amountInSun);
            
            await _auditTrail.LogAsync("TronValidatorTrxTransaction", new 
            { 
                toAddress, 
                amount, 
                txHash = transaction,
                timestamp = DateTime.UtcNow
            });

            return new ValidatorTransactionResult 
            { 
                Success = true, 
                TransactionHash = transaction
            };
        }

        public async Task<ValidatorTransactionResult> ValidateTransactionAsync(string txHash)
        {
            return new ValidatorTransactionResult 
            { 
                Success = true, 
                TransactionHash = txHash
            };
        }

        public async Task<bool> IsValidatorRunningAsync()
        {
            try
            {
                var nodeInfo = await _tronClient.GetNodeInfoAsync();
                return nodeInfo != null;
            }
            catch
            {
                return false;
            }
        }
    }
}
