using Microsoft.Extensions.Logging;
using Moq;
using Sentinel.Core.Models;
using Sentinel.Core.Services;
using Xunit;

namespace Sentinel.Core.Tests.Services
{
    public class KESFIntegrationTests
    {
        private readonly Mock<ILogger<CallableVaultService>> _mockVaultLogger;
        private readonly Mock<ILogger<LegalComplianceValidator>> _mockComplianceLogger;
        private readonly CallableVaultService _vaultService;
        private readonly LegalComplianceValidator _complianceValidator;

        public KESFIntegrationTests()
        {
            _mockVaultLogger = new Mock<ILogger<CallableVaultService>>();
            _mockComplianceLogger = new Mock<ILogger<LegalComplianceValidator>>();
            _vaultService = new CallableVaultService(_mockVaultLogger.Object);
            _complianceValidator = new LegalComplianceValidator(_mockComplianceLogger.Object);
        }

        [Fact]
        public async Task InitializeKESFEscrow_ValidRequest_ReturnsSuccess()
        {
            var request = new KESFEscrowRequest
            {
                AssetId = "TEST_ASSET_001",
                TitleValue = 1000000m,
                Parties = new List<string> { "KORE:BUYER001", "KORE:SELLER001" },
                VaultId = "VAULT_TEST_001",
                Conditions = new List<EscrowCondition>
                {
                    new EscrowCondition { ConditionId = "funds_locked", Type = "funds", IsRequired = true, IsMet = false },
                    new EscrowCondition { ConditionId = "title_verified", Type = "title", IsRequired = true, IsMet = false }
                }
            };

            var result = await _vaultService.InitializeKESFEscrowAsync(request);

            Assert.NotNull(result);
            Assert.NotEmpty(result.EscrowId);
            Assert.Equal("Initialized", result.Status);
            Assert.Equal(request.AssetId, result.AssetId);
            Assert.Equal(request.TitleValue, result.TitleValue);
        }

        [Fact]
        public async Task ValidateEscrowConditions_AllConditionsMet_ReturnsSuccess()
        {
            var escrowId = "TEST_ESCROW_001";
            var conditions = new List<EscrowCondition>
            {
                new EscrowCondition { ConditionId = "funds_locked", IsRequired = true, IsMet = true },
                new EscrowCondition { ConditionId = "title_verified", IsRequired = true, IsMet = true },
                new EscrowCondition { ConditionId = "inspection_passed", IsRequired = false, IsMet = true }
            };

            var result = await _vaultService.ValidateEscrowConditionsAsync(escrowId, conditions);

            Assert.NotNull(result);
            Assert.Equal("CONDITIONS_MET", result.Status);
            Assert.True(result.AllConditionsMet);
            Assert.True(result.RequiredConditionsMet);
        }

        [Fact]
        public async Task ProcessEscrowRelease_ValidSignatures_ReturnsSuccess()
        {
            var escrowId = "TEST_ESCROW_002";
            var releaseSignatures = new List<ReleaseSignature>
            {
                new ReleaseSignature { SignerId = "KORE:BUYER001", Signature = "sig1", IsValid = true, SignedAt = DateTime.UtcNow },
                new ReleaseSignature { SignerId = "KORE:SELLER001", Signature = "sig2", IsValid = true, SignedAt = DateTime.UtcNow }
            };

            var result = await _vaultService.ProcessEscrowReleaseAsync(escrowId, releaseSignatures);

            Assert.NotNull(result);
            Assert.Equal("RELEASED", result.Status);
            Assert.NotNull(result.SettlementRecord);
            Assert.True(result.SettlementRecord.SettlementComplete);
            Assert.NotEmpty(result.TransactionId);
        }

        [Fact]
        public async Task ValidateUCC1Filing_ValidRequest_ReturnsSuccess()
        {
            var request = new UCC1FilingRequest
            {
                AssetId = "REAL_ESTATE_001",
                DebtorName = "John Doe",
                SecuredPartyName = "ABC Bank",
                CollateralDescription = "Single family home at 123 Main Street",
                FilingJurisdiction = "CA",
                CollateralValue = 500000m
            };

            var result = await _complianceValidator.ValidateUCC1FilingAsync(request);

            Assert.NotNull(result);
            Assert.True(result.IsValid);
            Assert.Equal("UCC1", result.FilingType);
            Assert.NotEmpty(result.FilingId);
            Assert.Equal(ValidationLevel.HIGH, result.ValidationLevel);
        }

        [Fact]
        public async Task ProcessUCC3Release_ValidRequest_ReturnsSuccess()
        {
            var request = new UCC3ReleaseRequest
            {
                AssetId = "REAL_ESTATE_001",
                OriginalFilingId = "UCC1-20250726-ABC12345",
                AuthorizedParty = "ABC Bank",
                FilingJurisdiction = "CA",
                ReleaseType = UCC3ReleaseType.FullRelease
            };

            var result = await _complianceValidator.ProcessUCC3ReleaseAsync(request);

            Assert.NotNull(result);
            Assert.True(result.IsValid);
            Assert.Equal("UCC3", result.FilingType);
            Assert.NotEmpty(result.FilingId);
            Assert.Equal(request.OriginalFilingId, result.OriginalFilingId);
        }

        [Fact]
        public async Task ValidateKESFCompliance_AllRequirementsMet_ReturnsSuccess()
        {
            var request = new KESFComplianceRequest
            {
                EscrowId = "TEST_ESCROW_003",
                UCC1Validated = true,
                UCC3Cleared = true,
                PartiesSigned = true,
                FundsVerified = true,
                TitleVerified = true,
                RiskScore = 0.05,
            };

            var result = await _complianceValidator.ValidateKESFComplianceAsync(request);

            Assert.NotNull(result);
            Assert.True(result.IsValid);
            Assert.Equal("KESF", result.Framework);
            Assert.Equal(1.0, result.ValidationScore);
        }

        [Fact]
        public async Task ValidateKESFCompliance_HighRiskScore_ReturnsFailed()
        {
            var request = new KESFComplianceRequest
            {
                EscrowId = "TEST_ESCROW_004",
                UCC1Validated = true,
                UCC3Cleared = true,
                PartiesSigned = true,
                FundsVerified = true,
                TitleVerified = true,
                RiskScore = 0.15, // Above threshold
            };

            var result = await _complianceValidator.ValidateKESFComplianceAsync(request);

            Assert.NotNull(result);
            Assert.False(result.IsValid);
            Assert.Equal("KESF", result.Framework);
            Assert.True(result.ValidationScore < 1.0);
        }

        [Fact]
        public async Task ProcessEscrowRelease_InsufficientSignatures_ThrowsException()
        {
            var escrowId = "TEST_ESCROW_005";
            var releaseSignatures = new List<ReleaseSignature>
            {
                new ReleaseSignature { SignerId = "KORE:BUYER001", Signature = "sig1", IsValid = true }
            };

            await Assert.ThrowsAsync<InvalidOperationException>(
                () => _vaultService.ProcessEscrowReleaseAsync(escrowId, releaseSignatures)
            );
        }

        [Fact]
        public async Task ValidateUCC1Filing_MissingRequiredFields_ReturnsInvalid()
        {
            var request = new UCC1FilingRequest
            {
                AssetId = "INVALID_ASSET",
                DebtorName = "", // Missing required field
                SecuredPartyName = "ABC Bank",
                CollateralDescription = "Test collateral",
                FilingJurisdiction = "CA"
            };

            var result = await _complianceValidator.ValidateUCC1FilingAsync(request);

            Assert.NotNull(result);
            Assert.False(result.IsValid);
            Assert.Equal(ValidationLevel.LOW, result.ValidationLevel);
        }
    }
}
