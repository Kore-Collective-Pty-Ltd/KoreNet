using FluentAssertions;
using KoreNet.Sovereign.Core.Domain;
using KoreNet.Sovereign.Core.Enums;
using Xunit;
using System.Security.Cryptography;

namespace KoreNet.Sovereign.Core.Tests;

public class ArbitrationCourtTests
{
    [Fact]
    public void ArbitrationCourt_Creation_ShouldHaveDefaultValues()
    {
        var court = new ArbitrationCourt();

        court.Id.Should().NotBeEmpty();
        court.Name.Should().Be("Kore Nation Financial Arbitration Court");
        court.Code.Should().Be("KNFAC");
        court.IsActive.Should().BeTrue();
        court.Disputes.Should().BeEmpty();
        court.Arbitrators.Should().BeEmpty();
        court.Rulings.Should().BeEmpty();
    }

    [Fact]
    public void Dispute_ShouldStartAsFiled()
    {
        var dispute = new Dispute
        {
            CaseNumber = "DISP-2026-001",
            ClaimantId = "ENTITY-001",
            ClaimantName = "Test Claimant",
            RespondentId = "ENTITY-002",
            RespondentName = "Test Respondent",
            Type = DisputeType.CONTRACT
        };

        dispute.Status.Should().Be(DisputeStatus.FILED);
        dispute.Type.Should().Be(DisputeType.CONTRACT);
    }

    [Theory]
    [InlineData(DisputeType.CONTRACT)]
    [InlineData(DisputeType.SETTLEMENT)]
    [InlineData(DisputeType.CUSTODY)]
    [InlineData(DisputeType.REGULATORY)]
    [InlineData(DisputeType.LICENSING)]
    [InlineData(DisputeType.INSURANCE_CLAIM)]
    [InlineData(DisputeType.TITLE)]
    [InlineData(DisputeType.GOVERNANCE)]
    [InlineData(DisputeType.CROSS_BORDER)]
    [InlineData(DisputeType.CONSTITUTIONAL)]
    public void Dispute_ShouldSupportAllTypes(DisputeType type)
    {
        var dispute = new Dispute { Type = type };
        dispute.Type.Should().Be(type);
    }

    [Theory]
    [InlineData(DisputeStatus.FILED)]
    [InlineData(DisputeStatus.ACKNOWLEDGED)]
    [InlineData(DisputeStatus.MEDIATION)]
    [InlineData(DisputeStatus.ARBITRATION)]
    [InlineData(DisputeStatus.HEARING_SCHEDULED)]
    [InlineData(DisputeStatus.HEARING_IN_PROGRESS)]
    [InlineData(DisputeStatus.AWAITING_RULING)]
    [InlineData(DisputeStatus.RULING_ISSUED)]
    public void DisputeStatus_ShouldSupportAllStates(DisputeStatus status)
    {
        var dispute = new Dispute { Status = status };
        dispute.Status.Should().Be(status);
    }

    [Fact]
    public void ArbitrationRuling_ShouldBeBinding()
    {
        var ruling = new ArbitrationRuling
        {
            RulingNumber = "RUL-2026-001",
            DisputeId = new Guid(RandomNumberGenerator.GetBytes(16)),
            RulingType = "FINAL_JUDGMENT",
            IsBinding = true,
            Decision = "The respondent shall pay damages of EUR 1,000,000"
        };

        ruling.IsBinding.Should().BeTrue();
        ruling.RulingType.Should().Be("FINAL_JUDGMENT");
        ruling.IsAppealed.Should().BeFalse();
    }

    [Fact]
    public void EnforcementAction_ShouldTrackExecution()
    {
        var action = new EnforcementAction
        {
            ActionNumber = "ENF-2026-001",
            RulingId = new Guid(RandomNumberGenerator.GetBytes(16)),
            ActionType = "ASSET_FREEZE",
            TargetEntityId = "ENTITY-001",
            TargetEntityName = "Test Entity"
        };

        action.ActionType.Should().Be("ASSET_FREEZE");
        action.IsExecuted.Should().BeFalse();
    }

    [Fact]
    public void Arbitrator_ShouldHaveQualifications()
    {
        var arbitrator = new Arbitrator
        {
            ArbitratorNumber = "ARB-001",
            Name = "Judge Smith",
            Qualifications = new List<string> { "Former High Court Judge", "20 years experience" },
            Specializations = new List<string> { "Banking", "Securities" },
            IsActive = true
        };

        arbitrator.Qualifications.Should().HaveCount(2);
        arbitrator.Specializations.Should().HaveCount(2);
    }

    [Fact]
    public void DisputeHearing_ShouldTrackParticipants()
    {
        var hearing = new DisputeHearing
        {
            HearingNumber = "HRG-2026-001",
            DisputeId = new Guid(RandomNumberGenerator.GetBytes(16)),
            ScheduledAtUtc = DateTime.UtcNow.AddDays(30),
            HearingType = "ORAL_ARGUMENT",
            IsVirtual = true
        };

        hearing.HearingType.Should().Be("ORAL_ARGUMENT");
        hearing.IsVirtual.Should().BeTrue();
        hearing.IsCompleted.Should().BeFalse();
    }

    [Fact]
    public void RulingOrder_ShouldTrackCompliance()
    {
        var order = new RulingOrder
        {
            OrderNumber = 1,
            OrderType = "PAYMENT",
            Description = "Pay damages within 30 days",
            ObligorId = "ENTITY-001",
            ObligorName = "Test Obligor",
            ComplianceDeadlineUtc = DateTime.UtcNow.AddDays(30)
        };

        order.IsComplied.Should().BeFalse();
        order.ComplianceDeadlineUtc.Should().BeAfter(DateTime.UtcNow);
    }

    [Fact]
    public void DisputeDocument_ShouldTrackSubmission()
    {
        var document = new DisputeDocument
        {
            DocumentNumber = "DOC-2026-001",
            DocumentType = "EVIDENCE",
            Title = "Contract Agreement",
            SubmittedById = "PARTY-001",
            SubmittedByName = "Test Party"
        };

        document.DocumentType.Should().Be("EVIDENCE");
        document.IsConfidential.Should().BeFalse();
    }
}
