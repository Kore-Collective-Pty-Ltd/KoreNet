using System.Text.Json;
using KoreOrchestrator.Module.Models;
using KoreOrchestrator.Module.Services;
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
            evidence ?? CompleteEvidence());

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
}