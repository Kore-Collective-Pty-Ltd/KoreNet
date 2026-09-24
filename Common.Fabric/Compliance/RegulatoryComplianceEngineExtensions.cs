using System.Threading;
using System.Threading.Tasks;
using Common.Fabric.Compliance;

namespace Common.Fabric.Compliance
{
    public static class RegulatoryComplianceEngineExtensions
    {
        public static Task<BaselComplianceResult> ValidateBaselIIIComplianceAsync(
            this IRegulatoryComplianceEngine engine,
            decimal amount,
            string currency,
            CancellationToken ct = default)
        {
            var request = new BaselComplianceRequest
            {
                InstitutionId = "GLOBAL-PAYMENT",
                AssetPortfolio = new AssetPortfolio
                {
                    Assets = new System.Collections.Generic.Dictionary<string, decimal>
                    {
                        [currency] = amount
                    }
                },
                CapitalStructure = new CapitalStructure(),
                LiquidityData = new LiquidityData(),
                ExposureData = new ExposureData()
            };
            return engine.ValidateBaselIIIComplianceAsync(request, ct);
        }

        public static Task<FatfComplianceResult> ValidateFATFTravelRuleAsync(
            this IRegulatoryComplianceEngine engine,
            string sourceAccount,
            string destinationAccount,
            decimal amount,
            string currency,
            CancellationToken ct = default)
        {
            var request = new FatfTravelRuleRequest
            {
                TransactionId = $"ID-{DateTime.UtcNow:yyyyMMddHHmmss}",
                TransactionAmount = amount,
                Currency = currency,
                OriginatorInfo = new OriginatorInfo
                {
                    AccountNumber = sourceAccount
                },
                BeneficiaryInfo = new BeneficiaryInfo
                {
                    AccountNumber = destinationAccount
                },
                EncryptedData = new EncryptedData()
            };
            return engine.ValidateFATFTravelRuleAsync(request, ct);
        }

        public static Task<OfacComplianceResult> ValidateOFACSanctionsAsync(
            this IRegulatoryComplianceEngine engine,
            string sourceAccount,
            string destinationAccount,
            CancellationToken ct = default)
        {
            var request = new OfacSanctionsRequest
            {
                RequestId = $"ID-{DateTime.UtcNow:yyyyMMddHHmmss}",
                Entities = new System.Collections.Generic.List<EntityInfo>
                {
                    new EntityInfo
                    {
                        Id = sourceAccount,
                        Name = sourceAccount,
                        Type = "Account"
                    },
                    new EntityInfo
                    {
                        Id = destinationAccount,
                        Name = destinationAccount,
                        Type = "Account"
                    }
                },
                FuzzyMatchThreshold = 0.8
            };
            return engine.ValidateOFACSanctionsAsync(request, ct);
        }
    }
}
