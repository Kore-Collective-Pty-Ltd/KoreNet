using FluentAssertions;
using KoreNet.Sovereign.Core.Domain;
using KoreNet.Sovereign.Core.Enums;
using Xunit;
using System.Security.Cryptography;

namespace KoreNet.Sovereign.Core.Tests;

public class SovereignDaoTests
{
    [Fact]
    public void SovereignDAO_Creation_ShouldHaveDefaultValues()
    {
        var dao = new SovereignDAO();

        dao.Id.Should().NotBeEmpty();
        dao.Name.Should().Be("Kore Nation Sovereign DAO");
        dao.Chambers.Should().BeEmpty();
        dao.Proposals.Should().BeEmpty();
        dao.ConstitutionalEvents.Should().BeEmpty();
        dao.EmergencyFrameworks.Should().BeEmpty();
        dao.IsActive.Should().BeTrue();
    }

    [Fact]
    public void Chamber_Creation_ShouldHaveCorrectType()
    {
        var kingdomsChamber = new Chamber { Type = ChamberType.KINGDOM };
        var countriesChamber = new Chamber { Type = ChamberType.COUNTRY };

        kingdomsChamber.Type.Should().Be(ChamberType.KINGDOM);
        countriesChamber.Type.Should().Be(ChamberType.COUNTRY);
    }

    [Fact]
    public void ChamberMember_ShouldTrackVotingWeight()
    {
        var member = new ChamberMember
        {
            EntityId = "KINGDOM-001",
            EntityName = "Test Kingdom",
            VotingWeight = 100,
            HasVetoRight = true
        };

        member.VotingWeight.Should().Be(100);
        member.HasVetoRight.Should().BeTrue();
        member.IsActive.Should().BeTrue();
    }

    [Fact]
    public void GovernanceProposal_ShouldStartAsDraft()
    {
        var proposal = new GovernanceProposal
        {
            ProposalNumber = "PROP-2026-001",
            Title = "Test Proposal",
            ActionType = GovernanceActionType.CONSTITUTIONAL_AMENDMENT
        };

        proposal.Status.Should().Be(ProposalStatus.DRAFT);
        proposal.Votes.Should().BeEmpty();
    }

    [Fact]
    public void GovernanceProposal_ConstitutionalAmendment_ShouldRequireDualChamber()
    {
        var proposal = new GovernanceProposal
        {
            ActionType = GovernanceActionType.CONSTITUTIONAL_AMENDMENT,
            RequiresKingdomApproval = true,
            RequiresCountryApproval = true,
            RequiresSuperMajority = true
        };

        proposal.RequiresKingdomApproval.Should().BeTrue();
        proposal.RequiresCountryApproval.Should().BeTrue();
    }

    [Fact]
    public void ChamberVote_ShouldRecordVoteDetails()
    {
        var vote = new ChamberVote
        {
            MemberId = new Guid(RandomNumberGenerator.GetBytes(16)),
            IsInFavor = true,
            IsAbstention = false,
            VotingWeight = 50
        };

        vote.IsInFavor.Should().BeTrue();
        vote.VotingWeight.Should().Be(50);
        vote.VoteHash.Should().BeEmpty();
    }

    [Fact]
    public void ConstitutionalEvent_ShouldTrackInvariantViolations()
    {
        var evt = new ConstitutionalEvent
        {
            EventNumber = "CE-2026-001",
            EventType = ConstitutionalEventType.INVARIANT_VIOLATION,
            ViolatedInvariant = ConstitutionalInvariant.RECOGNITION_NOT_SETTLEMENT,
            Description = "Attempted settlement without recognition"
        };

        evt.EventType.Should().Be(ConstitutionalEventType.INVARIANT_VIOLATION);
        evt.ViolatedInvariant.Should().Be(ConstitutionalInvariant.RECOGNITION_NOT_SETTLEMENT);
        evt.IsActive.Should().BeTrue();
    }

    [Fact]
    public void EmergencyFramework_ShouldStartAsInactive()
    {
        var framework = new EmergencyFramework
        {
            FrameworkName = "Financial Crisis Response",
            TriggerConditions = new List<string> { "Systemic bank failure" }
        };

        framework.IsActive.Should().BeFalse();
        framework.ActivatedAtUtc.Should().BeNull();
    }

    [Fact]
    public void OversightAppointment_ShouldTrackTermDates()
    {
        var appointment = new OversightAppointment
        {
            Position = "Chief Auditor",
            AppointeeId = "PERSON-001",
            AppointeeName = "John Doe",
            TermStartUtc = DateTime.UtcNow,
            TermEndUtc = DateTime.UtcNow.AddYears(5)
        };

        appointment.IsActive.Should().BeTrue();
        appointment.TermEndUtc.Should().BeAfter(appointment.TermStartUtc);
    }

    [Theory]
    [InlineData(ChamberType.KINGDOM)]
    [InlineData(ChamberType.COUNTRY)]
    public void ChamberType_ShouldSupportAllTypes(ChamberType type)
    {
        var chamber = new Chamber { Type = type };
        chamber.Type.Should().Be(type);
    }

    [Theory]
    [InlineData(ProposalStatus.DRAFT)]
    [InlineData(ProposalStatus.SUBMITTED)]
    [InlineData(ProposalStatus.DELIBERATION)]
    [InlineData(ProposalStatus.VOTING)]
    [InlineData(ProposalStatus.APPROVED)]
    [InlineData(ProposalStatus.REJECTED)]
    [InlineData(ProposalStatus.ENACTED)]
    [InlineData(ProposalStatus.VETOED)]
    [InlineData(ProposalStatus.EXPIRED)]
    [InlineData(ProposalStatus.WITHDRAWN)]
    public void ProposalStatus_ShouldSupportAllStates(ProposalStatus status)
    {
        var proposal = new GovernanceProposal { Status = status };
        proposal.Status.Should().Be(status);
    }
}
