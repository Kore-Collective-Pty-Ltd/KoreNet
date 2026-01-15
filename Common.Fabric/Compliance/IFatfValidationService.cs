using System.Threading;
using System.Threading.Tasks;

namespace Common.Fabric.Compliance
{
    public interface IFatfValidationService
    {
        Task<ThresholdCheckResult> CheckThresholdRequirementAsync(decimal amount, string currency, CancellationToken ct = default);
        Task<BeneficiaryValidationResult> ValidateBeneficiaryDataAsync(BeneficiaryInfo info, CancellationToken ct = default);
        Task<OriginatorValidationResult> ValidateOriginatorDataAsync(OriginatorInfo info, CancellationToken ct = default);
        Task<EncryptionValidationResult> ValidateZeroKnowledgeProofAsync(EncryptedData data, CancellationToken ct = default);
    }

    public class FatfValidationService : IFatfValidationService
    {
        public async Task<ThresholdCheckResult> CheckThresholdRequirementAsync(decimal amount, string currency, CancellationToken ct = default)
        {
            await Task.CompletedTask;
            // PRODUCTION: FATF threshold validation requires real compliance service integration
            throw new InvalidOperationException(
                $"FATF threshold validation requires real compliance service integration. " +
                $"No hardcoded IsCompliant=true allowed in production. Amount: {amount} {currency}");
        }

        public async Task<BeneficiaryValidationResult> ValidateBeneficiaryDataAsync(BeneficiaryInfo info, CancellationToken ct = default)
        {
            await Task.CompletedTask;
            // PRODUCTION: FATF beneficiary validation requires real compliance service integration
            throw new InvalidOperationException(
                "FATF beneficiary validation requires real compliance service integration. " +
                "No hardcoded IsValid=true allowed in production.");
        }

        public async Task<OriginatorValidationResult> ValidateOriginatorDataAsync(OriginatorInfo info, CancellationToken ct = default)
        {
            await Task.CompletedTask;
            // PRODUCTION: FATF originator validation requires real compliance service integration
            throw new InvalidOperationException(
                "FATF originator validation requires real compliance service integration. " +
                "No hardcoded IsValid=true allowed in production.");
        }

        public async Task<EncryptionValidationResult> ValidateZeroKnowledgeProofAsync(EncryptedData data, CancellationToken ct = default)
        {
            await Task.CompletedTask;
            // PRODUCTION: ZKP validation requires real cryptographic service integration
            throw new InvalidOperationException(
                "Zero-knowledge proof validation requires real cryptographic service integration. " +
                "No hardcoded IsValid=true allowed in production.");
        }
    }
}
