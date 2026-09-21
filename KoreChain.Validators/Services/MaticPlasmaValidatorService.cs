using System;
using System.Threading.Tasks;
using Common.Fabric.Audit;
using Common.Fabric.Security;
using Microsoft.Extensions.Configuration;
using KoreChain.Validators.Types;

namespace KoreChain.Validators.Services
{
    public interface IMaticPlasmaValidatorService
    {
        Task<KoreChain.Validators.Types.ValidatorTransactionResult> CreateMaticPlasmaTransactionAsync(string toAddress, double amount, string currency);
        Task<KoreChain.Validators.Types.ValidatorTransactionResult> ValidateTransactionAsync(string txHash);
        Task<bool> IsValidatorRunningAsync();
    }

    public class MaticPlasmaValidatorService : BaseEVMValidatorService, IMaticPlasmaValidatorService
    {
        private readonly string _usdtContractAddress = "0xc2132D05D31c914a87C6611C10748AEb04B58e8F";

        public MaticPlasmaValidatorService(IAuditTrail auditTrail, IConfiguration configuration, IEncryptionService encryption)
            : base(auditTrail, configuration, encryption, configuration["KoreChain:Validators:MaticPlasma:NodeUrl"] ?? "https://rpc-mainnet.matic.network",
                   configuration["KoreChain:Validators:MaticPlasma:PrivateKey"])
        {
        }

        public async Task<KoreChain.Validators.Types.ValidatorTransactionResult> CreateMaticPlasmaTransactionAsync(string toAddress, double amount, string currency)
        {
            return await CreateStandardEVMTransaction(toAddress, amount, currency, "0xc2132D05D31c914a87C6611C10748AEb04B58e8F");
        }

        public async Task<KoreChain.Validators.Types.ValidatorTransactionResult> ValidateTransactionAsync(string txHash)
        {
            if (string.IsNullOrWhiteSpace(txHash))
            {
                return new KoreChain.Validators.Types.ValidatorTransactionResult { Success = false, Error = "Transaction hash cannot be null or empty" };
            }

            var nodeUrl = _configuration["KoreChain:Validators:MaticPlasma:NodeUrl"]
                ?? Environment.GetEnvironmentVariable("MATIC_PLASMA_NODE_URL")
                ?? "https://polygon-rpc.com";

            var receipt = await EvmTransactionVerifier.GetReceiptAsync(nodeUrl, txHash);

            return new KoreChain.Validators.Types.ValidatorTransactionResult
            {
                Success = receipt.Confirmed,
                TransactionHash = txHash,
                BlockNumber = receipt.BlockNumber,
                GasUsed = receipt.GasUsed,
                Error = receipt.Error,
                NetworkName = "MaticPlasma-PRODUCTION"
            };
        }

        public override async Task<bool> IsValidatorRunningAsync()
        {
            var nodeUrl = _configuration["KoreChain:Validators:MaticPlasma:NodeUrl"]
                ?? Environment.GetEnvironmentVariable("MATICPLASMA_NODE_URL")
                ?? _nodeUrl;

            var reachable = await EvmTransactionVerifier.IsNodeReachableAsync(nodeUrl);
            await _auditTrail.LogAsync("MaticPlasmaValidatorService", new { action = "IsValidatorRunning", reachable });
            return reachable;
        }
    }
}
