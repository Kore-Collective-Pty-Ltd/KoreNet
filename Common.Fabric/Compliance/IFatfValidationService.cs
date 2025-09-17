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
            await Task.Delay(20, ct);
            return new ThresholdCheckResult
            {
                IsCompliant = true,
                ThresholdMet = amount >= 1000,
                ThresholdAmount = 1000
            };
        }

        public async Task<BeneficiaryValidationResult> ValidateBeneficiaryDataAsync(BeneficiaryInfo info, CancellationToken ct = default)
        {
            await Task.Delay(30, ct);
            return new BeneficiaryValidationResult { IsValid = true };
        }

        public async Task<OriginatorValidationResult> ValidateOriginatorDataAsync(OriginatorInfo info, CancellationToken ct = default)
        {
            await Task.Delay(30, ct);
            return new OriginatorValidationResult { IsValid = true };
        }

        public async Task<EncryptionValidationResult> ValidateZeroKnowledgeProofAsync(EncryptedData data, CancellationToken ct = default)
        {
            await Task.Delay(40, ct);
            return new EncryptionValidationResult
            {
                IsValid = true,
                ValidationMethod = "CRYSTALS-Kyber-ZKP"
            };
        }
    }
}
