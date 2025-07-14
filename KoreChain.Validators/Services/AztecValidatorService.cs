using System;
using System.Threading.Tasks;
using Common.Fabric.Audit;
using Common.Fabric.Security;
using Microsoft.Extensions.Configuration;
using KoreChain.Validators.Types;

namespace KoreChain.Validators.Services
{
    public interface IAztecValidatorService
    {
        Task<KoreChain.Validators.Types.ValidatorTransactionResult> CreateAztecTransactionAsync(string toAddress, double amount, string currency);
        Task<KoreChain.Validators.Types.ValidatorTransactionResult> ValidateTransactionAsync(string txHash);
        Task<bool> IsValidatorRunningAsync();
    }

    public class AztecValidatorService : BaseNonEVMValidatorService, IAztecValidatorService
    {
        public AztecValidatorService(IAuditTrail auditTrail, IConfiguration configuration, IEncryptionService encryption)
            : base(auditTrail, configuration, encryption, "Aztec")
        {
        }

        public async Task<KoreChain.Validators.Types.ValidatorTransactionResult> CreateAztecTransactionAsync(string toAddress, double amount, string currency)
        {
            var result = await CreateMockTransaction(toAddress, amount, currency);
            return new KoreChain.Validators.Types.ValidatorTransactionResult
            {
                Success = result.Success,
                TransactionHash = result.TransactionHash,
                Error = result.Error,
                NetworkName = "Aztec",
                Timestamp = DateTime.UtcNow
            };
        }

        public async Task<KoreChain.Validators.Types.ValidatorTransactionResult> ValidateTransactionAsync(string txHash)
        {
            if (string.IsNullOrWhiteSpace(txHash))
            {
                return new KoreChain.Validators.Types.ValidatorTransactionResult { Success = false, Error = "Transaction hash cannot be null or empty", NetworkName = "Aztec", Timestamp = DateTime.UtcNow };
            }
            return await Task.FromResult(new KoreChain.Validators.Types.ValidatorTransactionResult { Success = true, NetworkName = "Aztec", Timestamp = DateTime.UtcNow });
        }

        public async Task<bool> IsValidatorRunningAsync()
        {
            return await Task.FromResult(true);
        }
    }
}
