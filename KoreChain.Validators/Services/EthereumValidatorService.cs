using System;
using System.Threading.Tasks;
using System.Numerics;
using Nethereum.Web3;
using Nethereum.Web3.Accounts;
using Nethereum.Contracts;
using Nethereum.StandardTokenEIP20;
using Common.Fabric.Audit;
using Common.Fabric.Security;
using Microsoft.Extensions.Configuration;

namespace KoreChain.Validators.Services
{
    public interface IEthereumValidatorService
    {
        Task<ValidatorTransactionResult> CreateEthereumTransactionAsync(string toAddress, double amount, string currency);
        Task<ValidatorTransactionResult> ValidateTransactionAsync(string txHash);
        Task<bool> IsValidatorRunningAsync();
    }

    public class EthereumValidatorService : IEthereumValidatorService
    {
        private readonly Web3 _web3;
        private readonly IAuditTrail _auditTrail;
        private readonly IConfiguration _configuration;
        private readonly IEncryptionService _encryption;
        
        private readonly string _usdtContractAddress = "0xdAC17F958D2ee523a2206206994597C13D831ec7";

        public EthereumValidatorService(IAuditTrail auditTrail, IConfiguration configuration, IEncryptionService encryption)
        {
            _auditTrail = auditTrail;
            _configuration = configuration;
            _encryption = encryption;
            
            var nodeUrl = _configuration["KoreChain:Validators:Ethereum:NodeUrl"] ?? "http://localhost:8545";
            var privateKey = _configuration["KoreChain:Validators:Ethereum:PrivateKey"];
            
            if (!string.IsNullOrEmpty(privateKey))
            {
                var account = new Account(privateKey);
                _web3 = new Web3(account, nodeUrl);
            }
            else
            {
                _web3 = new Web3(nodeUrl);
            }
        }

        public async Task<ValidatorTransactionResult> CreateEthereumTransactionAsync(string toAddress, double amount, string currency)
        {
            try
            {
                if (string.IsNullOrEmpty(toAddress) || !toAddress.StartsWith("0x") || toAddress.Length != 42)
                {
                    await _auditTrail.LogAsync("EthereumValidatorInvalidAddress", new { toAddress, amount, currency });
                    return new ValidatorTransactionResult 
                    { 
                        Success = false, 
                        Error = "Invalid Ethereum address format",
                        TransactionHash = string.Empty
                    };
                }

                if (currency.ToUpper() == "USDT")
                {
                    return await CreateUsdtTransactionAsync(toAddress, amount);
                }
                else if (currency.ToUpper() == "ETH")
                {
                    return await CreateEthTransactionAsync(toAddress, amount);
                }
                else
                {
                    await _auditTrail.LogAsync("EthereumValidatorUnsupportedCurrency", new { toAddress, amount, currency });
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
                await _auditTrail.LogAsync("EthereumValidatorError", new { error = ex.Message, toAddress, amount, currency });
                return new ValidatorTransactionResult 
                { 
                    Success = false, 
                    Error = ex.Message,
                    TransactionHash = string.Empty
                };
            }
        }

        private async Task<ValidatorTransactionResult> CreateUsdtTransactionAsync(string toAddress, double amount)
        {
            var amountInWei = Web3.Convert.ToWei(amount, 6);
            var standardTokenService = new StandardTokenService(_web3, _usdtContractAddress);
            
            var transferFunction = standardTokenService.GetTransferFunction();
            transferFunction.To = toAddress;
            transferFunction.Value = new BigInteger(amountInWei);
            
            var txHash = await standardTokenService.TransferRequestAndWaitForReceiptAsync(transferFunction);
            
            await _auditTrail.LogAsync("EthereumValidatorUsdtTransaction", new 
            { 
                toAddress, 
                amount, 
                txHash = txHash.TransactionHash,
                blockNumber = txHash.BlockNumber.Value,
                gasUsed = txHash.GasUsed.Value,
                timestamp = DateTime.UtcNow
            });

            return new ValidatorTransactionResult 
            { 
                Success = true, 
                TransactionHash = txHash.TransactionHash,
                BlockNumber = txHash.BlockNumber.Value.ToString(),
                GasUsed = txHash.GasUsed.Value.ToString()
            };
        }

        private async Task<ValidatorTransactionResult> CreateEthTransactionAsync(string toAddress, double amount)
        {
            var amountInWei = Web3.Convert.ToWei(amount);
            var txHash = await _web3.Eth.GetEtherTransferService().TransferEtherAndWaitForReceiptAsync(toAddress, amountInWei);
            
            await _auditTrail.LogAsync("EthereumValidatorEthTransaction", new 
            { 
                toAddress, 
                amount, 
                txHash = txHash.TransactionHash,
                blockNumber = txHash.BlockNumber.Value,
                gasUsed = txHash.GasUsed.Value,
                timestamp = DateTime.UtcNow
            });

            return new ValidatorTransactionResult 
            { 
                Success = true, 
                TransactionHash = txHash.TransactionHash,
                BlockNumber = txHash.BlockNumber.Value.ToString(),
                GasUsed = txHash.GasUsed.Value.ToString()
            };
        }

        public async Task<ValidatorTransactionResult> ValidateTransactionAsync(string txHash)
        {
            var receipt = await _web3.Eth.Transactions.GetTransactionReceipt.SendRequestAsync(txHash);
            
            if (receipt != null)
            {
                return new ValidatorTransactionResult 
                { 
                    Success = receipt.Status.Value == 1,
                    TransactionHash = txHash,
                    BlockNumber = receipt.BlockNumber.Value.ToString(),
                    GasUsed = receipt.GasUsed.Value.ToString()
                };
            }

            return new ValidatorTransactionResult 
            { 
                Success = false, 
                Error = "Transaction not found",
                TransactionHash = txHash
            };
        }

        public async Task<bool> IsValidatorRunningAsync()
        {
            try
            {
                var blockNumber = await _web3.Eth.Blocks.GetBlockNumber.SendRequestAsync();
                return blockNumber != null;
            }
            catch
            {
                return false;
            }
        }
    }

    public class ValidatorTransactionResult
    {
        public bool Success { get; set; }
        public string TransactionHash { get; set; } = string.Empty;
        public string BlockNumber { get; set; } = string.Empty;
        public string GasUsed { get; set; } = string.Empty;
        public string Error { get; set; } = string.Empty;
    }
}
