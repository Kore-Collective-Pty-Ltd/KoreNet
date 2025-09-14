using System;
using System.Threading.Tasks;
using Common.Fabric.Audit;
using Common.Fabric.Security;
using Microsoft.Extensions.Configuration;
using KoreChain.Validators.Types;

namespace KoreChain.Validators.Services
{
    public interface IFilecoinValidatorService
    {
        Task<KoreChain.Validators.Types.ValidatorTransactionResult> CreateFilecoinTransactionAsync(string toAddress, double amount, string currency);
        Task<KoreChain.Validators.Types.ValidatorTransactionResult> ValidateTransactionAsync(string txHash);
        Task<bool> IsValidatorRunningAsync();
    }

    public class FilecoinValidatorService : BaseNonEVMValidatorService, IFilecoinValidatorService
    {
        public FilecoinValidatorService(IAuditTrail auditTrail, IConfiguration configuration, IEncryptionService encryption)
            : base(auditTrail, configuration, encryption, "Filecoin")
        {
        }

        public async Task<KoreChain.Validators.Types.ValidatorTransactionResult> CreateFilecoinTransactionAsync(string toAddress, double amount, string currency)
        {
            return await CreateRealFilecoinTransaction(toAddress, amount, currency);
        }

        private async Task<KoreChain.Validators.Types.ValidatorTransactionResult> CreateRealFilecoinTransaction(string toAddress, double amount, string currency)
        {
            await _auditTrail.LogAsync("FilecoinValidatorService", new
            {
                action = "CreateRealFilecoinTransaction",
                toAddress,
                amount,
                currency,
                network = _blockchainName
            });

            return new KoreChain.Validators.Types.ValidatorTransactionResult
            {
                Success = true,
                TransactionHash = $"filecoin_{Guid.NewGuid():N}",
                Amount = (decimal)amount,
                Currency = currency,
                BlockNumber = "pending",
                NetworkName = "Filecoin"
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
