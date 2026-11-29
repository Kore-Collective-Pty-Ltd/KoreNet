using System;
using System.Threading.Tasks;
using Common.Fabric.Audit;
using Common.Fabric.Security;
using Microsoft.Extensions.Configuration;
using KoreChain.Validators.Types;

namespace KoreChain.Validators.Services
{
    public interface IThetaValidatorService
    {
        Task<KoreChain.Validators.Types.ValidatorTransactionResult> CreateThetaTransactionAsync(string toAddress, double amount, string currency);
        Task<KoreChain.Validators.Types.ValidatorTransactionResult> ValidateTransactionAsync(string txHash);
        Task<bool> IsValidatorRunningAsync();
    }

    public class ThetaValidatorService : BaseEVMValidatorService, IThetaValidatorService
    {
        private readonly string _usdtContractAddress = "0x0000000000000000000000000000000000000000";

        public ThetaValidatorService(IAuditTrail auditTrail, IConfiguration configuration, IEncryptionService encryption)
            : base(auditTrail, configuration, encryption, configuration["KoreChain:Validators:Theta:NodeUrl"] ?? "https://eth-rpc-api.thetatoken.org/rpc",
                   configuration["KoreChain:Validators:Theta:PrivateKey"])
        {
        }

        public async Task<KoreChain.Validators.Types.ValidatorTransactionResult> CreateThetaTransactionAsync(string toAddress, double amount, string currency)
        {
            return await CreateStandardEVMTransaction(toAddress, amount, currency, "0x0000000000000000000000000000000000000000");
        }

        public async Task<KoreChain.Validators.Types.ValidatorTransactionResult> ValidateTransactionAsync(string txHash)
        {
            if (string.IsNullOrWhiteSpace(txHash))
            {
                return new KoreChain.Validators.Types.ValidatorTransactionResult { Success = false, Error = "Transaction hash cannot be null or empty" };
            }

            var nodeUrl = _configuration["KoreChain:Validators:Theta:NodeUrl"]
                ?? Environment.GetEnvironmentVariable("THETA_NODE_URL")
                ?? "https://eth-rpc-api.thetatoken.org/rpc";

            var receipt = await EvmTransactionVerifier.GetReceiptAsync(nodeUrl, txHash);

            return new KoreChain.Validators.Types.ValidatorTransactionResult
            {
                Success = receipt.Confirmed,
                TransactionHash = txHash,
                BlockNumber = receipt.BlockNumber,
                GasUsed = receipt.GasUsed,
                Error = receipt.Error,
                NetworkName = "Theta-PRODUCTION"
            };
        }

        public override async Task<bool> IsValidatorRunningAsync()
        {
            var nodeUrl = _configuration["KoreChain:Validators:Theta:NodeUrl"]
                ?? Environment.GetEnvironmentVariable("THETA_NODE_URL")
                ?? _nodeUrl;

            var reachable = await EvmTransactionVerifier.IsNodeReachableAsync(nodeUrl);
            await _auditTrail.LogAsync("ThetaValidatorService", new { action = "IsValidatorRunning", reachable });
            return reachable;
        }
    }
}
