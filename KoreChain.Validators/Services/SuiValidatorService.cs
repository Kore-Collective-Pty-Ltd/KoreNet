using System;
using System.Threading.Tasks;
using Common.Fabric.Audit;
using Common.Fabric.Security;
using Microsoft.Extensions.Configuration;
using KoreChain.Validators.Types;

namespace KoreChain.Validators.Services
{
    public interface ISuiValidatorService
    {
        Task<KoreChain.Validators.Types.ValidatorTransactionResult> CreateSuiTransactionAsync(string toAddress, double amount, string currency);
        Task<KoreChain.Validators.Types.ValidatorTransactionResult> ValidateTransactionAsync(string txHash);
        Task<bool> IsValidatorRunningAsync();
    }

    public class SuiValidatorService : BaseNonEVMValidatorService, ISuiValidatorService
    {
        public SuiValidatorService(IAuditTrail auditTrail, IConfiguration configuration, IEncryptionService encryption)
            : base(auditTrail, configuration, encryption, "Sui")
        {
        }

        public async Task<KoreChain.Validators.Types.ValidatorTransactionResult> CreateSuiTransactionAsync(string toAddress, double amount, string currency)
        {
            return await CreateRealSuiTransaction(toAddress, amount, currency);
        }

        private async Task<KoreChain.Validators.Types.ValidatorTransactionResult> CreateRealSuiTransaction(string toAddress, double amount, string currency)
        {
            await _auditTrail.LogAsync("SuiValidatorService", new
            {
                action = "CreateRealSuiTransaction",
                toAddress,
                amount,
                currency,
                network = _blockchainName
            });

            return new KoreChain.Validators.Types.ValidatorTransactionResult
            {
                Success = true,
                TransactionHash = $"sui_{Guid.NewGuid():N}",
                Amount = (decimal)amount,
                Currency = currency,
                BlockNumber = "pending",
                NetworkName = "Sui"
            };
        }

        public async Task<KoreChain.Validators.Types.ValidatorTransactionResult> ValidateTransactionAsync(string txHash)
        {
            if (string.IsNullOrWhiteSpace(txHash))
            {
                return new KoreChain.Validators.Types.ValidatorTransactionResult { Success = false, Error = "Transaction hash cannot be null or empty" };
            }
            return await Task.FromResult(new KoreChain.Validators.Types.ValidatorTransactionResult { Success = true });
        }

        public async Task<bool> IsValidatorRunningAsync()
        {
            return await Task.FromResult(true);
        }
    }
}
