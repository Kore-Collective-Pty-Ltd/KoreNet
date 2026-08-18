using System.Text.Json;
using ControlPlaneEvents.Models;
using ControlPlaneEvents.Publisher;
using KoreOrchestrator.Module.Controllers;
using KoreOrchestrator.Module.Models;
using KoreOrchestrator.Module.Services;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Logging.Abstractions;
using Moq;
using Xunit;

namespace KoreNet.API.Tests;

public sealed class OmegaMasterControlPlaneTests
{
    private static readonly DateTimeOffset CommandTimestamp =
        new(2026, 8, 18, 12, 0, 0, TimeSpan.Zero);

    [Fact]
    public void Evaluate_AllStagesWithEvidence_AllowsSpendablePromotion()
    {
        var result = new OmegaMasterControlPlane().Evaluate(BuildRequest());

        Assert.True(result.Accepted);
        Assert.Equal("ALLOW", result.Decision);
        Assert.Equal(OmegaSettlementTruthState.Spendable, result.TruthState);
        Assert.Equal(Enum.GetValues<OmegaOrchestrationStage>(), result.CompletedStages);
    }

    [Fact]
    public void Evaluate_MissingExternalConfirmation_DeniesAndKeepsFundsNotVisible()
    {
        var evidence = CompleteEvidence()
            .Where(item => item.Stage != OmegaOrchestrationStage.ConfirmExternally)
            .ToArray();

        var result = new OmegaMasterControlPlane().Evaluate(BuildRequest(evidence));

        Assert.False(result.Accepted);
        Assert.Equal(OmegaSettlementTruthState.NotVisible, result.TruthState);
        Assert.Equal(OmegaOrchestrationStage.ConfirmExternally, result.FailedStage);
    }

    [Fact]
    public void Evaluate_OutOfOrderStage_DeniesAtExpectedStage()
    {
        var evidence = CompleteEvidence();
        (evidence[2], evidence[3]) = (evidence[3], evidence[2]);

        var result = new OmegaMasterControlPlane().Evaluate(BuildRequest(evidence));

        Assert.False(result.Accepted);
        Assert.Equal("stage_order_invalid", result.DecisionReason);
        Assert.Equal(OmegaOrchestrationStage.Authenticate, result.FailedStage);
    }

    [Fact]
    public void Evaluate_SelfAssertedExternalConfirmation_DeniesSpendablePromotion()
    {
        var evidence = CompleteEvidence();
        var index = Array.FindIndex(evidence, item => item.Stage == OmegaOrchestrationStage.ConfirmExternally);
        evidence[index] = evidence[index] with
        {
            Source = OmegaEvidenceSource.InternalSystem,
            IndependentlyVerified = false
        };

        var result = new OmegaMasterControlPlane().Evaluate(BuildRequest(evidence));

        Assert.False(result.Accepted);
        Assert.Equal("external_confirmation_unverified", result.DecisionReason);
        Assert.Equal(OmegaSettlementTruthState.NotVisible, result.TruthState);
    }

    [Fact]
    public void Evaluate_UnverifiedReconciliation_DeniesSpendablePromotion()
    {
        var evidence = CompleteEvidence();
        var index = Array.FindIndex(evidence, item => item.Stage == OmegaOrchestrationStage.Reconcile);
        evidence[index] = evidence[index] with { IndependentlyVerified = false };

        var result = new OmegaMasterControlPlane().Evaluate(BuildRequest(evidence));

        Assert.False(result.Accepted);
        Assert.Equal("reconciliation_unverified", result.DecisionReason);
        Assert.Equal(OmegaOrchestrationStage.Reconcile, result.FailedStage);
    }

    [Fact]
    public void Evaluate_DuplicateJsonKey_RejectsPayload()
    {
        var request = BuildRequest() with { RawPayload = "{\"amount\":1,\"amount\":2}" };

        Assert.Throws<JsonException>(() => new OmegaMasterControlPlane().Evaluate(request));
    }

    [Fact]
    public void Evaluate_CanonicalPayloadHash_IsIndependentOfPropertyOrder()
    {
        var controlPlane = new OmegaMasterControlPlane();
        var first = controlPlane.Evaluate(BuildRequest() with { RawPayload = "{\"currency\":\"ZAR\",\"amount\":100}" });
        var second = controlPlane.Evaluate(BuildRequest() with { RawPayload = "{\"amount\":100,\"currency\":\"ZAR\"}" });

        Assert.Equal(first.PayloadHash, second.PayloadHash);
    }

    [Fact]
    public async Task EvaluateAndPublish_AcceptedDecision_EmitsCanonicalReceipt()
    {
        ControlPlaneEvent? published = null;
        var publisher = new Mock<IControlPlaneEventPublisher>();
        publisher
            .Setup(item => item.PublishAsync(It.IsAny<ControlPlaneEvent>(), It.IsAny<CancellationToken>()))
            .Callback<ControlPlaneEvent, CancellationToken>((item, _) => published = item)
            .Returns(Task.CompletedTask);
        var service = new OmegaControlPlaneDecisionService(
            new OmegaMasterControlPlane(), publisher.Object, new FixedTimeProvider(CommandTimestamp));

        var receipt = await service.EvaluateAndPublishAsync(BuildRequest());

        Assert.True(receipt.Result.Accepted);
        Assert.Equal(Enum.GetValues<OmegaControlPlaneNode>(), receipt.Nodes.Select(item => item.Node));
        Assert.All(receipt.Nodes, item => Assert.Equal(OmegaControlPlaneNodeStatus.Verified, item.Status));
        Assert.NotNull(published);
        Assert.Equal(ControlPlaneEventTypes.OmegaControlPlaneDecision, published.EventType);
        Assert.Equal("corr-001", published.CorrelationId);
        Assert.Equal(receipt.EventId, published.EventId);
        Assert.Equal("cause-001", published.CausationId);
        Assert.Equal("tenant-001", published.TenantId);
        Assert.Equal("cmd-001", published.IdempotencyKey);
        Assert.Equal("policy-1.0", published.PolicyVersion);
        Assert.Equal("approval-001", published.AuthorizationReference);
        Assert.Equal(18, published.EvidenceRefs.Count);
        Assert.IsType<OmegaControlPlaneDecision>(published.Payload);
    }

    [Fact]
    public async Task EvaluateAndPublish_DeniedDecision_PublishesNotVisibleTruth()
    {
        ControlPlaneEvent? published = null;
        var publisher = new Mock<IControlPlaneEventPublisher>();
        publisher
            .Setup(item => item.PublishAsync(It.IsAny<ControlPlaneEvent>(), It.IsAny<CancellationToken>()))
            .Callback<ControlPlaneEvent, CancellationToken>((item, _) => published = item)
            .Returns(Task.CompletedTask);
        var service = new OmegaControlPlaneDecisionService(
            new OmegaMasterControlPlane(), publisher.Object, new FixedTimeProvider(CommandTimestamp));
        var evidence = CompleteEvidence()
            .Where(item => item.Stage != OmegaOrchestrationStage.ConfirmExternally)
            .ToArray();

        var receipt = await service.EvaluateAndPublishAsync(BuildRequest(evidence));

        Assert.False(receipt.Result.Accepted);
        Assert.Equal(OmegaSettlementTruthState.NotVisible, receipt.Result.TruthState);
        Assert.Equal("HIGH", published?.Severity);
        var decision = Assert.IsType<OmegaControlPlaneDecision>(published?.Payload);
        Assert.Equal(receipt.Result.AuditId, decision.AuditId);
        Assert.Equal(
            OmegaControlPlaneNodeStatus.Blocked,
            receipt.Nodes.Single(item => item.Node == OmegaControlPlaneNode.SettlementTruth).Status);
        Assert.All(
            receipt.Nodes.Where(item => item.Node > OmegaControlPlaneNode.SettlementTruth),
            item => Assert.Equal(OmegaControlPlaneNodeStatus.NotReached, item.Status));
    }

    [Fact]
    public async Task EvaluateEndpoint_InvalidTenant_ReturnsBadRequest()
    {
        var service = new Mock<IOmegaControlPlaneDecisionService>();
        service
            .Setup(item => item.EvaluateAndPublishAsync(It.IsAny<OmegaOperationRequest>(), It.IsAny<CancellationToken>()))
            .ThrowsAsync(new ArgumentException("TenantId is required."));
        var controller = new OmegaControlPlaneController(
            service.Object,
            NullLogger<OmegaControlPlaneController>.Instance);

        var response = await controller.EvaluateAsync(BuildRequest() with { TenantId = "" }, CancellationToken.None);

        Assert.IsType<BadRequestObjectResult>(response.Result);
    }

    [Fact]
    public async Task EvaluateEndpoint_PublicationFailure_ReturnsServiceUnavailable()
    {
        var service = new Mock<IOmegaControlPlaneDecisionService>();
        service
            .Setup(item => item.EvaluateAndPublishAsync(It.IsAny<OmegaOperationRequest>(), It.IsAny<CancellationToken>()))
            .ThrowsAsync(new InvalidOperationException("Event publisher unavailable."));
        var controller = new OmegaControlPlaneController(
            service.Object,
            NullLogger<OmegaControlPlaneController>.Instance);

        var response = await controller.EvaluateAsync(BuildRequest(), CancellationToken.None);

        var unavailable = Assert.IsType<ObjectResult>(response.Result);
        Assert.Equal(503, unavailable.StatusCode);
    }

    private static OmegaOperationRequest BuildRequest(IReadOnlyList<OmegaStageEvidence>? evidence = null) =>
        new(
            "cmd-001",
            "corr-001",
            "cause-001",
            "operator-001",
            CommandTimestamp,
            "policy-1.0",
            "approval-001",
            "{\"amount\":100,\"currency\":\"ZAR\"}",
            OmegaSettlementTruthState.Spendable,
            evidence ?? CompleteEvidence(),
            "tenant-001");

    private static OmegaStageEvidence[] CompleteEvidence() =>
        Enum.GetValues<OmegaOrchestrationStage>()
            .Select((stage, index) => new OmegaStageEvidence(
                stage,
                true,
                $"evidence:{stage}",
                CommandTimestamp.AddSeconds(index + 1),
                SourceFor(stage),
                $"authority:{stage}",
                new string('a', 64),
                stage is OmegaOrchestrationStage.ConfirmExternally or OmegaOrchestrationStage.Reconcile))
            .ToArray();

    private static OmegaEvidenceSource SourceFor(OmegaOrchestrationStage stage) => stage switch
    {
        OmegaOrchestrationStage.ConfirmExternally => OmegaEvidenceSource.ExternalFinancialSystem,
        OmegaOrchestrationStage.Reconcile => OmegaEvidenceSource.ReconciliationEngine,
        OmegaOrchestrationStage.SealEvidence => OmegaEvidenceSource.EvidenceStore,
        _ => OmegaEvidenceSource.InternalSystem
    };

    private sealed class FixedTimeProvider(DateTimeOffset now) : TimeProvider
    {
        public override DateTimeOffset GetUtcNow() => now;
    }
}