using FluentAssertions;
using KoreNet.Sovereign.Core.Domain;
using KoreNet.Sovereign.Core.Enums;
using Xunit;

namespace KoreNet.Sovereign.Core.Tests;

public class CustodialTrustTests
{
    [Fact]
    public void CustodialTrust_Creation_ShouldHaveDefaultValues()
    {
        var trust = new CustodialTrust();

        trust.Id.Should().NotBeEmpty();
        trust.Name.Should().Be("Kore Nation Custodial Trust");
        trust.Code.Should().Be("KNCT");
        trust.IsActive.Should().BeTrue();
        trust.TitleRegistry.Should().BeEmpty();
        trust.BeneficialOwnerships.Should().BeEmpty();
        trust.VaultAttestations.Should().BeEmpty();
        trust.RehypothecationControls.Should().BeEmpty();
    }

    [Fact]
    public void TitleRegistration_ShouldTrackOwnership()
    {
        var title = new TitleRegistration
        {
            TitleNumber = "TITLE-2026-001",
            TitleType = TitleType.LEGAL_OWNERSHIP,
            AssetDescription = "Commercial Property",
            LegalOwnerId = "ENTITY-001",
            LegalOwnerName = "Test Corporation"
        };

        title.TitleType.Should().Be(TitleType.LEGAL_OWNERSHIP);
        title.IsEncumbered.Should().BeFalse();
        title.IsActive.Should().BeTrue();
    }

    [Theory]
    [InlineData(TitleType.LEGAL_OWNERSHIP)]
    [InlineData(TitleType.BENEFICIAL_OWNERSHIP)]
    [InlineData(TitleType.SECURITY_INTEREST)]
    [InlineData(TitleType.PLEDGE)]
    [InlineData(TitleType.LIEN)]
    [InlineData(TitleType.TRUST_INTEREST)]
    [InlineData(TitleType.CUSTODIAL)]
    [InlineData(TitleType.NOMINEE)]
    [InlineData(TitleType.JOINT)]
    [InlineData(TitleType.ENCUMBERED)]
    public void TitleRegistration_ShouldSupportAllTypes(TitleType type)
    {
        var title = new TitleRegistration { TitleType = type };
        title.TitleType.Should().Be(type);
    }

    [Fact]
    public void BeneficialOwnership_ShouldTrackPercentage()
    {
        var ownership = new BeneficialOwnership
        {
            OwnershipNumber = "BO-2026-001",
            BeneficialOwnerId = "PERSON-001",
            BeneficialOwnerName = "John Doe",
            OwnershipPercentage = 25m,
            IsUltimate = true
        };

        ownership.OwnershipPercentage.Should().Be(25m);
        ownership.IsUltimate.Should().BeTrue();
        ownership.IsActive.Should().BeTrue();
    }

    [Fact]
    public void VaultAttestation_ShouldBeVerifiable()
    {
        var attestation = new VaultAttestation
        {
            AttestationNumber = "VA-2026-001",
            VaultId = "VAULT-001",
            VaultName = "Primary Custody Vault",
            VaultType = "PHYSICAL",
            TotalAssetsValue = 1000000000m,
            ValuationCurrency = "EUR"
        };

        attestation.TotalAssetsValue.Should().Be(1000000000m);
        attestation.HasDiscrepancies.Should().BeFalse();
    }

    [Fact]
    public void RehypothecationControl_ShouldPreventReuse()
    {
        var control = new RehypothecationControl
        {
            ControlNumber = "NRC-2026-001",
            AssetId = "ASSET-001",
            AssetDescription = "Client Securities",
            Status = RehypothecationStatus.PROHIBITED,
            RehypothecationAllowed = false
        };

        control.Status.Should().Be(RehypothecationStatus.PROHIBITED);
        control.RehypothecationAllowed.Should().BeFalse();
    }

    [Theory]
    [InlineData(RehypothecationStatus.PROHIBITED)]
    [InlineData(RehypothecationStatus.ALLOWED_WITH_CONSENT)]
    [InlineData(RehypothecationStatus.LIMITED)]
    [InlineData(RehypothecationStatus.UNRESTRICTED)]
    [InlineData(RehypothecationStatus.REHYPOTHECATED)]
    [InlineData(RehypothecationStatus.CHAIN_DETECTED)]
    public void RehypothecationControl_ShouldSupportAllStatuses(RehypothecationStatus status)
    {
        var control = new RehypothecationControl { Status = status };
        control.Status.Should().Be(status);
    }

    [Fact]
    public void TitleTransfer_ShouldTrackParties()
    {
        var transfer = new TitleTransfer
        {
            TransferNumber = "TT-2026-001",
            TransferorId = "ENTITY-001",
            TransferorName = "Seller Corp",
            TransfereeId = "ENTITY-002",
            TransfereeName = "Buyer Corp",
            TransferReason = "Sale"
        };

        transfer.TransferorId.Should().NotBe(transfer.TransfereeId);
        transfer.TransferReason.Should().Be("Sale");
    }

    [Fact]
    public void TitleEncumbrance_ShouldTrackLien()
    {
        var encumbrance = new TitleEncumbrance
        {
            EncumbranceType = "MORTGAGE",
            Description = "First mortgage",
            EncumbranceHolderId = "BANK-001",
            EncumbranceHolderName = "Test Bank",
            SecuredAmount = 500000m,
            Currency = "EUR"
        };

        encumbrance.EncumbranceType.Should().Be("MORTGAGE");
        encumbrance.IsActive.Should().BeTrue();
    }

    [Fact]
    public void VaultAttestationLine_ShouldTrackAssets()
    {
        var line = new VaultAttestationLine
        {
            AssetId = "GOLD-001",
            AssetType = "GOLD",
            AssetDescription = "Gold Bullion",
            Quantity = 1000m,
            Unit = "TROY_OZ",
            UnitValue = 2000m,
            TotalValue = 2000000m,
            IsVerified = true
        };

        line.TotalValue.Should().Be(line.Quantity * line.UnitValue);
        line.IsVerified.Should().BeTrue();
    }
}
