using System;
using System.Threading.Tasks;
using Common.Fabric.Audit;
using Common.Fabric.Security;
using Microsoft.Extensions.Configuration;
using KoreChain.Validators.Types;

namespace KoreChain.Validators.Services
{
    public interface IOmgNetworkValidatorService
    {
        Task<KoreChain.Validators.Types.ValidatorTransactionResult> CreateOmgNetworkTransactionAsync(string toAddress, double amount, string currency);
        Task<KoreChain.Validators.Types.ValidatorTransactionResult> ValidateTransactionAsync(string txHash);
        Task<bool> IsValidatorRunningAsync();
    }

    public class OmgNetworkValidatorService : BaseEVMValidatorService, IOmgNetworkValidatorService
    {
        private readonly string _usdtContractAddress = "0x0000000000000000000000000000000000000000";

        public OmgNetworkValidatorService(IAuditTrail auditTrail, IConfiguration configuration, IEncryptionService encryption)
            : base(auditTrail, configuration, encryption, configuration["KoreChain:Validators:OmgNetwork:NodeUrl"] ?? "https://mainnet.omg.network",
                   configuration["KoreChain:Validators:OmgNetwork:PrivateKey"])
        {
        }

        public async Task<KoreChain.Validators.Types.ValidatorTransactionResult> CreateOmgNetworkTransactionAsync(string toAddress, double amount, string currency)
        {
            return await CreateStandardEVMTransaction(toAddress, amount, currency, "0x0000000000000000000000000000000000000000");
        }

        public async Task<KoreChain.Validators.Types.ValidatorTransactionResult> ValidateTransactionAsync(string txHash)
        {
            if (string.IsNullOrWhiteSpace(txHash))
            {
                return new KoreChain.Validators.Types.ValidatorTransactionResult { Success = false, Error = "Transaction hash cannot be null or empty" };
            }

            // OMG settles to Ethereum; without a configured endpoint there is nothing to verify against.
            var nodeUrl = _configuration["KoreChain:Validators:OmgNetwork:NodeUrl"]
                ?? Environment.GetEnvironmentVariable("OMG_NETWORK_NODE_URL");

            var receipt = await EvmTransactionVerifier.GetReceiptAsync(nodeUrl, txHash);

            return new KoreChain.Validators.Types.ValidatorTransactionResult
            {
                Success = receipt.Confirmed,
                TransactionHash = txHash,
                BlockNumber = receipt.BlockNumber,
                GasUsed = receipt.GasUsed,
                Error = receipt.Error,
                NetworkName = "OmgNetwork-PRODUCTION"
            };
        }

        public override async Task<bool> IsValidatorRunningAsync()
        {
            var nodeUrl = _configuration["KoreChain:Validators:OmgNetwork:NodeUrl"]
                ?? Environment.GetEnvironmentVariable("OMGNETWORK_NODE_URL")
                ?? _nodeUrl;

            var reachable = await EvmTransactionVerifier.IsNodeReachableAsync(nodeUrl);
            await _auditTrail.LogAsync("OmgNetworkValidatorService", new { action = "IsValidatorRunning", reachable });
            return reachable;
        }
    }
}
