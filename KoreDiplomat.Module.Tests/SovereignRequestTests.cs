using ControlPlaneEvents.Publisher;
using FluentAssertions;
using FleetToolsClient;
using KoreDiplomat.Module.Models;
using KoreDiplomat.Module.Services;
using Microsoft.Extensions.Logging.Abstractions;
using Moq;
using Xunit;

namespace KoreDiplomat.Module.Tests;

public sealed class SovereignRequestTests
{
    private static DiplomatService BuildService()
    {
        var cpEvents = new Mock<IControlPlaneEventPublisher>();
        cpEvents
            .Setup(p => p.PublishAsync(
                It.IsAny<string>(), It.IsAny<string>(), It.IsAny<string>(),
                It.IsAny<string>(), It.IsAny<object?>(),
                It.IsAny<IEnumerable<string>?>(), It.IsAny<CancellationToken>()))
            .Returns(Task.CompletedTask);

        var fleet = new Mock<IFleetToolsClient>();
        fleet
            .Setup(f => f.PublishErrorAsync(It.IsAny<FleetToolsClient.Models.PublishErrorRequest>(), It.IsAny<CancellationToken>()))
            .Returns(Task.CompletedTask);

        return new(null!, cpEvents.Object, fleet.Object, NullLogger<DiplomatService>.Instance);
    }

    [Fact]
    public async Task Inquiry_without_evidence_throws_InvalidOperationException()
    {
        var svc = BuildService();
        var req = new SovereignInquiry
        {
            RequestId = "req-001",
            CorrelationId = "corr-001",
            RequestingSovereign = "TEST-AUTHORITY",
            TargetSovereign = "KORENET-CLEARING",
            Subject = "Settlement query",
            EvidenceRefs = [] // no evidence
        };

        var act = async () => await svc.SubmitRequestAsync(req);
        await act.Should().ThrowAsync<InvalidOperationException>()
            .WithMessage("*evidence*");
    }

    [Fact]
    public async Task TreatyOverride_without_AuthorisedBy_throws()
    {
        var svc = BuildService();
        var req = new SovereignTreatyOverride
        {
            RequestId = "req-override-001",
            CorrelationId = "corr-override-001",
            RequestingSovereign = "TEST-AUTHORITY",
            TargetSovereign = "KORENET-CLEARING",
            TreatyRef = "TREATY-ZA-001",
            OverrideScope = "Force Majeure",
            EvidenceRefs = ["evidence-001"],
            AuthorisedBy = "" // missing
        };

        var act = async () => await svc.SubmitRequestAsync(req);
        await act.Should().ThrowAsync<InvalidOperationException>()
            .WithMessage("*AuthorisedBy*");
    }

    [Fact]
    public async Task TreatyOverride_with_evidence_and_authorised_by_succeeds()
    {
        var svc = BuildService();
        var req = new SovereignTreatyOverride
        {
            RequestId = "req-override-ok",
            CorrelationId = "corr-override-ok",
            RequestingSovereign = "TEST-AUTHORITY",
            TargetSovereign = "KORENET-CLEARING",
            TreatyRef = "TREATY-ZA-001",
            OverrideScope = "Mutual Aid Activation",
            EvidenceRefs = ["evidence-001", "evidence-002"],
            AuthorisedBy = "PRAETOR-AUTHORITY"
        };

        var decision = await svc.SubmitRequestAsync(req);
        decision.Should().NotBeNull();
        decision.RequestId.Should().Be(req.RequestId);
    }

    [Fact]
    public async Task FreezeRequest_without_evidence_throws()
    {
        var svc = BuildService();
        var req = new SovereignFreezeRequest
        {
            RequestId = "req-freeze-001",
            CorrelationId = "corr-freeze-001",
            RequestingSovereign = "TEST-AUTHORITY",
            TargetSovereign = "KORENET-CLEARING",
            Target = "ZA-USD",
            Reason = "Compliance hold",
            EvidenceRefs = [] // no evidence
        };

        var act = async () => await svc.SubmitRequestAsync(req);
        await act.Should().ThrowAsync<InvalidOperationException>()
            .WithMessage("*evidence*");
    }

    [Fact]
    public async Task Approved_TreatyOverride_decision_without_LICK_sig_is_deferred()
    {
        var svc = BuildService();
        var req = new SovereignTreatyOverride
        {
            RequestId = "req-pending-lick",
            CorrelationId = "corr-pending",
            RequestingSovereign = "TEST-AUTHORITY",
            TargetSovereign = "KORENET-CLEARING",
            TreatyRef = "TREATY-ZA-002",
            OverrideScope = "Emergency",
            EvidenceRefs = ["evidence-001"],
            AuthorisedBy = "PRAETOR-AUTHORITY"
        };

        var decision = await svc.SubmitRequestAsync(req);
        // Without LICK signing the decision must remain PendingLickSignature, not Approved.
        decision.Outcome.Should().Be(DecisionOutcome.PendingLickSignature);
    }
}
