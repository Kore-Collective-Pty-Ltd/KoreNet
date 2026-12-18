using System.Threading;
using System.Threading.Tasks;
using Common.Fabric.Compliance;

namespace Common.Fabric.Extensions
{
    public static class ComplianceEngineExtensions
    {
        public static Task<BaselComplianceResult> ValidateBaselIIIComplianceAsync(
            this IRegulatoryComplianceEngine engine,
            decimal amount,
            string currency,
            CancellationToken ct = default)
        {
            var request = new BaselComplianceRequest
            {
                InstitutionId = "KORENET_GLOBAL",
                AssetPortfolio = new AssetPortfolio
                {
                    Assets = new System.Collections.Generic.Dictionary<string, decimal>
                    {
                        [currency] = amount
                    }
                },
                CapitalStructure = new CapitalStructure
                {
                    CommonEquityTier1 = amount * 0.1m,
                    AdditionalTier1 = amount * 0.05m,
                    Tier2Capital = amount * 0.05m
                },
                LiquidityData = new LiquidityData
                {
                    HighQualityLiquidAssets = amount * 0.15m,
                    NetCashOutflows = amount * 0.1m,
                    AvailableStableFunding = amount * 1.2m,
                    RequiredStableFunding = amount
                },
                ExposureData = new ExposureData
                {
                    TotalExposure = amount,
                    OffBalanceSheetExposure = 0,
                    DerivativeExposure = 0
                }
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
                TransactionId = $"TXN-{System.DateTime.UtcNow:yyyyMMddHHmmss}",
                TransactionAmount = amount,
                Currency = currency,
                BeneficiaryInfo = new BeneficiaryInfo
                {
                    AccountNumber = destinationAccount,
                    Name = "Beneficiary",
                    Address = "Unknown",
                    Country = "Unknown"
                },
                OriginatorInfo = new OriginatorInfo
                {
                    AccountNumber = sourceAccount,
                    Name = "Originator",
                    Address = "Unknown",
                    Country = "Unknown"
                },
                EncryptedData = new EncryptedData
                {
                    Data = System.Array.Empty<byte>(),
                    EncryptionMethod = "AES-256-GCM",
                    Proof = System.Array.Empty<byte>()
                }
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
                RequestId = $"OFAC-{System.DateTime.UtcNow:yyyyMMddHHmmss}",
                Entities = new System.Collections.Generic.List<EntityInfo>
                {
                    new EntityInfo
                    {
                        Id = sourceAccount,
                        Name = sourceAccount,
                        Type = "Account",
                        Country = "Unknown"
                    },
                    new EntityInfo
                    {
                        Id = destinationAccount,
                        Name = destinationAccount,
                        Type = "Account",
                        Country = "Unknown"
                    }
                },
                FuzzyMatchThreshold = 0.8
            };

            return engine.ValidateOFACSanctionsAsync(request, ct);
        }
    }
}
