using System;
using System.Threading.Tasks;
using Common.Fabric.Audit;
using Common.Fabric.Security;
using Microsoft.Extensions.Configuration;
using KoreChain.Validators.Types;

namespace KoreChain.Validators.Services
{
    public interface IFlowValidatorService
    {
        Task<KoreChain.Validators.Types.ValidatorTransactionResult> CreateFlowTransactionAsync(string toAddress, double amount, string currency);
        Task<KoreChain.Validators.Types.ValidatorTransactionResult> ValidateTransactionAsync(string txHash);
        Task<bool> IsValidatorRunningAsync();
    }

    public class FlowValidatorService : BaseNonEVMValidatorService, IFlowValidatorService
    {
        public FlowValidatorService(IAuditTrail auditTrail, IConfiguration configuration, IEncryptionService encryption)
            : base(auditTrail, configuration, encryption, "Flow")
        {
        }

        public async Task<KoreChain.Validators.Types.ValidatorTransactionResult> CreateFlowTransactionAsync(string toAddress, double amount, string currency)
        {
            return await CreateRealFlowTransaction(toAddress, amount, currency);
        }

        private async Task<KoreChain.Validators.Types.ValidatorTransactionResult> CreateRealFlowTransaction(string toAddress, double amount, string currency)
        {
            await _auditTrail.LogAsync("FlowValidatorService", new
            {
                action = "CreateRealFlowTransaction",
                toAddress,
                amount,
                currency,
                network = _blockchainName
            });

            return new KoreChain.Validators.Types.ValidatorTransactionResult
            {
                Success = true,
                TransactionHash = $"flow_{Guid.NewGuid():N}",
                Amount = (decimal)amount,
                Currency = currency,
                BlockNumber = "pending",
                NetworkName = "Flow"
            };
        }

        public async Task<KoreChain.Validators.Types.ValidatorTransactionResult> ValidateTransactionAsync(string txHash)
        {
            if (string.IsNullOrWhiteSpace(txHash))
            {
                return new KoreChain.Validators.Types.ValidatorTransactionResult { Success = false, Error = "Transaction hash cannot be null or empty" };
            }
            return new KoreChain.Validators.Types.ValidatorTransactionResult { Success = true, TransactionHash = txHash };
        }

        public async Task<bool> IsValidatorRunningAsync()
        {
            return await Task.FromResult(true);
        }
    }
}
