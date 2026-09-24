using KoreNet.Governance.Enums;
using KoreNet.Governance.Exceptions;
using KoreNet.Governance.Models;
using KoreNet.TransactionGate;
using Microsoft.Extensions.Logging.Abstractions;
using Xunit;

namespace KoreNet.Governance.Tests;

/// <summary>
/// End-to-end scenario tests for governance pipeline enforcement.
/// </summary>
public class GovernanceScenarioTests
{
    [Fact]
    public void GovernanceRejectionException_HasVerdictDetails()
    {
        var verdict = new GovernanceVerdict
        {
            Allowed = false,
            Decision = GovernanceDecision.Reject,
            ReasonCode = "SANCTIONS_HIT",
            TransactionId = "txn-001",
            CorrelationId = "corr-001",
            EvaluationId = Guid.NewGuid().ToString("N"),
            EvaluatedAtUtc = DateTimeOffset.UtcNow
        };

        var exception = new GovernanceRejectionException(verdict);

        Assert.Equal(verdict, exception.Verdict);
        Assert.Contains("SANCTIONS_HIT", exception.Message);
    }

    [Fact]
    public void GovernanceVerdict_AllowDecision()
    {
        var verdict = new GovernanceVerdict
        {
            Allowed = true,
            Decision = GovernanceDecision.Allow,
            ReasonCode = "ALL_LAYERS_PASS",
            TransactionId = "txn-allow",
            CorrelationId = "corr-allow",
            EvaluationId = Guid.NewGuid().ToString("N"),
            EvaluatedAtUtc = DateTimeOffset.UtcNow,
            BankingLayerResults = new List<LayerEvaluation>(),
            OmegaLayerResults = new List<LayerEvaluation>()
        };

        Assert.True(verdict.Allowed);
        Assert.Equal(GovernanceDecision.Allow, verdict.Decision);
    }

    [Fact]
    public void GovernanceVerdict_HoldDecision()
    {
        var verdict = new GovernanceVerdict
        {
            Allowed = false,
            Decision = GovernanceDecision.Hold,
            ReasonCode = "CAPITAL_ADEQUACY_BREACH",
            TransactionId = "txn-hold",
            CorrelationId = "corr-hold",
            EvaluationId = Guid.NewGuid().ToString("N"),
            EvaluatedAtUtc = DateTimeOffset.UtcNow
        };

        Assert.False(verdict.Allowed);
        Assert.Equal(GovernanceDecision.Hold, verdict.Decision);
    }

    [Fact]
    public void GovernanceVerdict_EscalateDecision()
    {
        var verdict = new GovernanceVerdict
        {
            Allowed = false,
            Decision = GovernanceDecision.Escalate,
            ReasonCode = "MULTI_LAYER_THREAT",
            TransactionId = "txn-escalate",
            CorrelationId = "corr-escalate",
            EvaluationId = Guid.NewGuid().ToString("N"),
            EvaluatedAtUtc = DateTimeOffset.UtcNow
        };

        Assert.False(verdict.Allowed);
        Assert.Equal(GovernanceDecision.Escalate, verdict.Decision);
    }

    [Fact]
    public void GovernanceVerdict_KillSwitchDecision()
    {
        var verdict = new GovernanceVerdict
        {
            Allowed = false,
            Decision = GovernanceDecision.KillSwitch,
            ReasonCode = "SOVEREIGN_INVARIANT_VIOLATION",
            TransactionId = "txn-kill",
            CorrelationId = "corr-kill",
            EvaluationId = Guid.NewGuid().ToString("N"),
            EvaluatedAtUtc = DateTimeOffset.UtcNow
        };

        Assert.False(verdict.Allowed);
        Assert.Equal(GovernanceDecision.KillSwitch, verdict.Decision);
    }

    [Fact]
    public void GovernanceVerdict_AllowWithConditions()
    {
        var verdict = new GovernanceVerdict
        {
            Allowed = true,
            Decision = GovernanceDecision.AllowWithConditions,
            ReasonCode = "CONDITIONAL_POLICY_BREACH",
            TransactionId = "txn-cond",
            CorrelationId = "corr-cond",
            EvaluationId = Guid.NewGuid().ToString("N"),
            EvaluatedAtUtc = DateTimeOffset.UtcNow,
            Conditions = new List<GovernanceCondition>
            {
                new() { ConditionCode = "MANUAL_APPROVAL_REQUIRED", Description = "Manual approval needed for large amount" }
            }
        };

        Assert.True(verdict.Allowed);
        Assert.Equal(GovernanceDecision.AllowWithConditions, verdict.Decision);
        Assert.Single(verdict.Conditions);
    }

    [Fact]
    public void LayerEvaluation_HasRequiredFields()
    {
        var eval = new LayerEvaluation
        {
            LayerName = "TestLayer",
            Order = 1,
            Status = LayerEvaluationStatus.Pass,
            ReasonCode = "TEST_PASS",
            ReasonDescription = "Test passed",
            IsBlocking = false,
            EvaluatedAtUtc = DateTimeOffset.UtcNow,
            DurationMs = 5.2
        };

        Assert.Equal("TestLayer", eval.LayerName);
        Assert.Equal(1, eval.Order);
        Assert.Equal(LayerEvaluationStatus.Pass, eval.Status);
        Assert.Equal("TEST_PASS", eval.ReasonCode);
        Assert.False(eval.IsBlocking);
    }

    [Fact]
    public void BypassDetection_Scans_Successfully()
    {
        var service = new BypassDetectionService(
            NullLogger<BypassDetectionService>.Instance);

        var findings = service.ScanForBypasses();

        Assert.NotNull(findings);
    }

    [Fact]
    public void TransactionContext_HasAllFields()
    {
        var ctx = new TransactionContext
        {
            TransactionId = "txn-001",
            CorrelationId = "corr-001",
            IdempotencyKey = "idem-001",
            OperationType = "Transfer",
            Channel = "API",
            SourceSystem = "KoreNet",
            Currency = "USD",
            Amount = 10000m,
            SourceVaultId = "vault-001",
            DestinationVaultId = "vault-002",
            SourceAccountId = "acc-001",
            DestinationAccountId = "acc-002",
            CorridorCode = "US-UK",
            PaymentRail = "SWIFT",
            CounterpartyId = "cp-001",
            CounterpartyBic = "CHASUS33",
            CounterpartyCountry = "US",
            ActorUserId = "user-001",
            ActorServiceId = "svc-001",
            InitiatedAtUtc = DateTimeOffset.UtcNow
        };

        Assert.Equal("txn-001", ctx.TransactionId);
        Assert.Equal("corr-001", ctx.CorrelationId);
        Assert.Equal("Transfer", ctx.OperationType);
        Assert.Equal(10000m, ctx.Amount);
        Assert.Equal("USD", ctx.Currency);
        Assert.Equal("SWIFT", ctx.PaymentRail);
    }
}
