using System;
using System.Threading.Tasks;
using System.Numerics;
using Nethereum.Web3;
using Nethereum.Web3.Accounts;
using Nethereum.Contracts;
using Common.Fabric.Audit;
using Common.Fabric.Security;
using Microsoft.Extensions.Configuration;
using KoreChain.Validators.Types;

namespace KoreChain.Validators.Services
{
    public interface IPolygonValidatorService
    {
        Task<KoreChain.Validators.Types.ValidatorTransactionResult> CreatePolygonTransactionAsync(string toAddress, double amount, string currency);
        Task<KoreChain.Validators.Types.ValidatorTransactionResult> ValidateTransactionAsync(string txHash);
        Task<bool> IsValidatorRunningAsync();
    }

    public class PolygonValidatorService : IPolygonValidatorService
    {
        private readonly Web3 _web3;
        private readonly IAuditTrail _auditTrail;
        private readonly IConfiguration _configuration;
        private readonly IEncryptionService _encryption;
        
        private readonly string _usdtContractAddress = "0xc2132D05D31c914a87C6611C10748AEb04B58e8F";

        public PolygonValidatorService(IAuditTrail auditTrail, IConfiguration configuration, IEncryptionService encryption)
        {
            _auditTrail = auditTrail;
            _configuration = configuration;
            _encryption = encryption;
            
            var nodeUrl = _configuration["KoreChain:Validators:Polygon:NodeUrl"] ?? "https://polygon-rpc.com";
            var privateKey = _configuration["KoreChain:Validators:Polygon:PrivateKey"];
            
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

        public async Task<KoreChain.Validators.Types.ValidatorTransactionResult> CreatePolygonTransactionAsync(string toAddress, double amount, string currency)
        {
            try
            {
                if (string.IsNullOrEmpty(toAddress) || !toAddress.StartsWith("0x") || toAddress.Length != 42)
                {
                    await _auditTrail.LogAsync("PolygonValidatorInvalidAddress", new { toAddress, amount, currency });
                    return new KoreChain.Validators.Types.ValidatorTransactionResult 
                    { 
                        Success = false, 
                        Error = "Invalid Polygon address format",
                        TransactionHash = string.Empty
                    };
                }

                if (currency.ToUpper() == "USDT")
                {
                    return await CreateUsdtTransactionAsync(toAddress, amount);
                }
                else if (currency.ToUpper() == "MATIC")
                {
                    return await CreateMaticTransactionAsync(toAddress, amount);
                }
                else
                {
                    await _auditTrail.LogAsync("PolygonValidatorUnsupportedCurrency", new { toAddress, amount, currency });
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
                await _auditTrail.LogAsync("PolygonValidatorError", new { error = ex.Message, toAddress, amount, currency });
                return new KoreChain.Validators.Types.ValidatorTransactionResult 
                { 
                    Success = false, 
                    Error = ex.Message,
                    TransactionHash = string.Empty
                };
            }
        }

        private async Task<KoreChain.Validators.Types.ValidatorTransactionResult> CreateUsdtTransactionAsync(string toAddress, double amount)
        {
            var amountInUnits = new BigInteger(amount * 1000000); // USDT has 6 decimals
            var standardTokenService = new StandardTokenService(_web3, _usdtContractAddress);
            
            var transferFunction = new Nethereum.StandardTokenEIP20.ContractDefinition.TransferFunction()
            {
                To = toAddress,
                Value = amountInUnits
            };
            
            var txHash = await standardTokenService.TransferRequestAndWaitForReceiptAsync(transferFunction);
            
            await _auditTrail.LogAsync("PolygonValidatorUsdtTransaction", new 
            { 
                toAddress, 
                amount, 
                txHash = txHash.TransactionHash,
                blockNumber = txHash.BlockNumber.Value,
                gasUsed = txHash.GasUsed.Value,
                timestamp = DateTime.UtcNow
            });

            return new KoreChain.Validators.Types.ValidatorTransactionResult 
            { 
                Success = true, 
                TransactionHash = txHash.TransactionHash,
                BlockNumber = txHash.BlockNumber.Value.ToString(),
                GasUsed = txHash.GasUsed.Value.ToString()
            };
        }

        private async Task<KoreChain.Validators.Types.ValidatorTransactionResult> CreateMaticTransactionAsync(string toAddress, double amount)
        {
            var amountInWei = Web3.Convert.ToWei((decimal)amount);
            var txHash = await _web3.Eth.GetEtherTransferService().TransferEtherAndWaitForReceiptAsync(toAddress, (decimal)amount);
            
            await _auditTrail.LogAsync("PolygonValidatorMaticTransaction", new 
            { 
                toAddress, 
                amount, 
                txHash = txHash.TransactionHash,
                blockNumber = txHash.BlockNumber.Value,
                gasUsed = txHash.GasUsed.Value,
                timestamp = DateTime.UtcNow
            });

            return new KoreChain.Validators.Types.ValidatorTransactionResult 
            { 
                Success = true, 
                TransactionHash = txHash.TransactionHash,
                BlockNumber = txHash.BlockNumber.Value.ToString(),
                GasUsed = txHash.GasUsed.Value.ToString()
            };
        }

        public async Task<KoreChain.Validators.Types.ValidatorTransactionResult> ValidateTransactionAsync(string txHash)
        {
            var receipt = await _web3.Eth.Transactions.GetTransactionReceipt.SendRequestAsync(txHash);
            
            if (receipt != null)
            {
                return new KoreChain.Validators.Types.ValidatorTransactionResult 
                { 
                    Success = receipt.Status.Value == 1,
                    TransactionHash = txHash,
                    BlockNumber = receipt.BlockNumber.Value.ToString(),
                    GasUsed = receipt.GasUsed.Value.ToString()
                };
            }

            return new KoreChain.Validators.Types.ValidatorTransactionResult 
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
}
