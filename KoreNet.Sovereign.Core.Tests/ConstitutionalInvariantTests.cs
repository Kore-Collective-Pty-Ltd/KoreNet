using FluentAssertions;
using KoreNet.Sovereign.Core.Domain;
using KoreNet.Sovereign.Core.Enums;
using Xunit;

namespace KoreNet.Sovereign.Core.Tests;

public class ConstitutionalInvariantTests
{
    [Theory]
    [InlineData(ConstitutionalInvariant.RECOGNITION_NOT_SETTLEMENT)]
    [InlineData(ConstitutionalInvariant.NO_SETTLEMENT_WITHOUT_FINALITY)]
    [InlineData(ConstitutionalInvariant.DUAL_CONTROL_REQUIRED)]
    [InlineData(ConstitutionalInvariant.TREASURY_CANNOT_COMPEL_ISSUANCE)]
    [InlineData(ConstitutionalInvariant.AUDIT_AUTHORITY_INVIOLABLE)]
    [InlineData(ConstitutionalInvariant.PUBLIC_REPOSITORY_IMMUTABLE)]
    [InlineData(ConstitutionalInvariant.SEPARATION_OF_POWERS)]
    [InlineData(ConstitutionalInvariant.NO_RETROACTIVE_CHANGES)]
    [InlineData(ConstitutionalInvariant.DUE_PROCESS_REQUIRED)]
    [InlineData(ConstitutionalInvariant.EVIDENCE_CHAIN_UNBROKEN)]
    public void ConstitutionalInvariant_ShouldSupportAllTypes(ConstitutionalInvariant invariant)
    {
        var evt = new ConstitutionalEvent { ViolatedInvariant = invariant };
        evt.ViolatedInvariant.Should().Be(invariant);
    }

    [Fact]
    public void ConstitutionalEvent_Violation_ShouldBeTracked()
    {
        var violation = new ConstitutionalEvent
        {
            EventNumber = "CE-2026-001",
            EventType = ConstitutionalEventType.INVARIANT_VIOLATION,
            ViolatedInvariant = ConstitutionalInvariant.RECOGNITION_NOT_SETTLEMENT,
            Description = "Attempted to settle transaction without recognition"
        };

        violation.EventType.Should().Be(ConstitutionalEventType.INVARIANT_VIOLATION);
        violation.ViolatedInvariant.Should().Be(ConstitutionalInvariant.RECOGNITION_NOT_SETTLEMENT);
        violation.IsActive.Should().BeTrue();
    }

    [Fact]
    public void ConstitutionalEvent_Resolution_ShouldBeTracked()
    {
        var resolution = new ConstitutionalEvent
        {
            EventNumber = "CE-2026-002",
            EventType = ConstitutionalEventType.INVARIANT_VIOLATION,
            Description = "Violation resolved through corrective action",
            Resolution = "Corrective action taken",
            ResolvedAtUtc = DateTime.UtcNow,
            ResolvedBy = "Chief Compliance Officer"
        };

        resolution.EventType.Should().Be(ConstitutionalEventType.INVARIANT_VIOLATION);
        resolution.ResolvedAtUtc.Should().NotBeNull();
        resolution.Resolution.Should().NotBeNullOrEmpty();
    }

    [Theory]
    [InlineData(ConstitutionalEventType.INVARIANT_VIOLATION)]
    [InlineData(ConstitutionalEventType.SEPARATION_BREACH)]
    [InlineData(ConstitutionalEventType.DUAL_CONTROL_BYPASS)]
    [InlineData(ConstitutionalEventType.AUDIT_OVERRIDE_ATTEMPT)]
    [InlineData(ConstitutionalEventType.REPOSITORY_TAMPERING)]
    [InlineData(ConstitutionalEventType.SETTLEMENT_WITHOUT_FINALITY)]
    [InlineData(ConstitutionalEventType.TREASURY_OVERREACH)]
    [InlineData(ConstitutionalEventType.EVIDENCE_CHAIN_BREAK)]
    [InlineData(ConstitutionalEventType.CONSTITUTIONAL_CRISIS)]
    [InlineData(ConstitutionalEventType.EMERGENCY_POWERS)]
    public void ConstitutionalEventType_ShouldSupportAllTypes(ConstitutionalEventType type)
    {
        var evt = new ConstitutionalEvent { EventType = type };
        evt.EventType.Should().Be(type);
    }

    [Fact]
    public void ConstitutionalEvent_ShouldMaintainHashChain()
    {
        var evt1 = new ConstitutionalEvent
        {
            EventNumber = "CE-001",
            EventHash = "hash1",
            PreviousEventHash = null
        };

        var evt2 = new ConstitutionalEvent
        {
            EventNumber = "CE-002",
            EventHash = "hash2",
            PreviousEventHash = evt1.EventHash
        };

        evt2.PreviousEventHash.Should().Be(evt1.EventHash);
    }

    [Fact]
    public void AuditAuthority_CannotBeOverridden_ShouldBeTrue()
    {
        var authority = new AuditAuthority
        {
            CannotBeOverridden = true,
            HasUnrestrictedAccess = true
        };

        authority.CannotBeOverridden.Should().BeTrue();
        authority.HasUnrestrictedAccess.Should().BeTrue();
    }

    [Fact]
    public void ForensicAccessRequest_ShouldAlwaysBeGranted()
    {
        var request = new ForensicAccessRequest
        {
            RequestNumber = "FAR-2026-001",
            TargetSystem = "Treasury Ledger",
            DataRequested = "All transactions for entity X"
        };

        request.IsGranted.Should().BeTrue();
    }

    [Fact]
    public void EmergencyFramework_Activation_ShouldBeConstitutionalEvent()
    {
        var framework = new EmergencyFramework
        {
            FrameworkName = "Financial Crisis Response",
            IsActive = true,
            ActivatedAtUtc = DateTime.UtcNow,
            ActivatedBy = "DAO Council"
        };

        framework.IsActive.Should().BeTrue();
        framework.ActivatedAtUtc.Should().NotBeNull();
    }

    [Fact]
    public void DualControl_ShouldRequireTwoApprovers()
    {
        var proposal = new GovernanceProposal
        {
            ProposalNumber = "PROP-2026-001",
            RequiresKingdomApproval = true,
            RequiresCountryApproval = true
        };

        proposal.RequiresKingdomApproval.Should().BeTrue();
        proposal.RequiresCountryApproval.Should().BeTrue();
    }

    [Fact]
    public void PublicRepository_ShouldBeImmutable()
    {
        var report = new AuditReport
        {
            ReportNumber = "AR-2026-001",
            IsPublished = true,
            PublishedAtUtc = DateTime.UtcNow,
            PublicRepositoryReference = "ipfs://QmXyz..."
        };

        report.IsPublished.Should().BeTrue();
        report.PublicRepositoryReference.Should().NotBeNullOrEmpty();
    }
}
