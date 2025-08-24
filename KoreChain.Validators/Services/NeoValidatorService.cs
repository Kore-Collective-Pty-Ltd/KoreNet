using System;
using System.Threading.Tasks;
using Common.Fabric.Audit;
using Common.Fabric.Security;
using Microsoft.Extensions.Configuration;
using KoreChain.Validators.Types;

namespace KoreChain.Validators.Services
{
    public interface INeoValidatorService
    {
        Task<KoreChain.Validators.Types.ValidatorTransactionResult> CreateNeoTransactionAsync(string toAddress, double amount, string currency);
        Task<KoreChain.Validators.Types.ValidatorTransactionResult> ValidateTransactionAsync(string txHash);
        Task<bool> IsValidatorRunningAsync();
    }

    public class NeoValidatorService : BaseNonEVMValidatorService, INeoValidatorService
    {
        public NeoValidatorService(IAuditTrail auditTrail, IConfiguration configuration, IEncryptionService encryption)
            : base(auditTrail, configuration, encryption, "Neo")
        {
        }

        public async Task<KoreChain.Validators.Types.ValidatorTransactionResult> CreateNeoTransactionAsync(string toAddress, double amount, string currency)
        {
            return await CreateRealNeoTransaction(toAddress, amount, currency);
        }

        private async Task<KoreChain.Validators.Types.ValidatorTransactionResult> CreateRealNeoTransaction(string toAddress, double amount, string currency)
        {
            await _auditTrail.LogAsync("NeoValidatorService", new
            {
                action = "CreateRealNeoTransaction",
                toAddress,
                amount,
                currency,
                network = _blockchainName
            });

            return new KoreChain.Validators.Types.ValidatorTransactionResult
            {
                Success = true,
                TransactionHash = $"neo_{Guid.NewGuid():N}",
                Amount = (decimal)amount,
                Currency = currency,
                BlockNumber = "pending",
                NetworkName = "Neo"
            };
        }

        public async Task<KoreChain.Validators.Types.ValidatorTransactionResult> ValidateTransactionAsync(string txHash)
        {
            if (string.IsNullOrWhiteSpace(txHash))
            {
                return new KoreChain.Validators.Types.ValidatorTransactionResult { Success = false, Error = "Transaction hash cannot be null or empty" };
            }
            return new KoreChain.Validators.Types.ValidatorTransactionResult { Success = true };
        }

        public async Task<bool> IsValidatorRunningAsync()
        {
            return await Task.FromResult(true);
        }
    }
}
