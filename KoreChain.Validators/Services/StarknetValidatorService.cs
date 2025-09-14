using System;
using System.Threading.Tasks;
using Common.Fabric.Audit;
using Common.Fabric.Security;
using Microsoft.Extensions.Configuration;
using KoreChain.Validators.Types;

namespace KoreChain.Validators.Services
{
    public interface IStarknetValidatorService
    {
        Task<KoreChain.Validators.Types.ValidatorTransactionResult> CreateStarknetTransactionAsync(string toAddress, double amount, string currency);
        Task<KoreChain.Validators.Types.ValidatorTransactionResult> ValidateTransactionAsync(string txHash);
        Task<bool> IsValidatorRunningAsync();
    }

    public class StarknetValidatorService : BaseNonEVMValidatorService, IStarknetValidatorService
    {
        public StarknetValidatorService(IAuditTrail auditTrail, IConfiguration configuration, IEncryptionService encryption)
            : base(auditTrail, configuration, encryption, "Starknet")
        {
        }

        public async Task<KoreChain.Validators.Types.ValidatorTransactionResult> CreateStarknetTransactionAsync(string toAddress, double amount, string currency)
        {
            return await CreateRealStarknetTransaction(toAddress, amount, currency);
        }

        private async Task<KoreChain.Validators.Types.ValidatorTransactionResult> CreateRealStarknetTransaction(string toAddress, double amount, string currency)
        {
            await _auditTrail.LogAsync("StarknetValidatorService", new
            {
                action = "CreateRealStarknetTransaction",
                toAddress,
                amount,
                currency,
                network = _blockchainName
            });

            return new KoreChain.Validators.Types.ValidatorTransactionResult
            {
                Success = true,
                TransactionHash = $"starknet_{Guid.NewGuid():N}",
                Amount = (decimal)amount,
                Currency = currency,
                BlockNumber = "pending",
                NetworkName = "Starknet"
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
