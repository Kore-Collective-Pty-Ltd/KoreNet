using FluentAssertions;
using Microsoft.Extensions.Logging;
using Moq;
using Sentinel.Krpt.Api.Config;
using Sentinel.Krpt.Api.Models;
using Sentinel.Krpt.Api.Services;
using Xunit;
using System.Security.Cryptography;

namespace Sentinel.Krpt.Api.Tests;

public class EscalationStateMachineTests
{
    private readonly Mock<ILogger<EscalationStateMachine>> _loggerMock;
    private readonly Mock<IPdfGenerator> _pdfGeneratorMock;
    private readonly MergedSentinelConfig _config;
    private readonly EscalationStateMachine _stateMachine;

    public EscalationStateMachineTests()
    {
        _loggerMock = new Mock<ILogger<EscalationStateMachine>>();
        _pdfGeneratorMock = new Mock<IPdfGenerator>();
        _config = CreateTestConfig();
        _stateMachine = new EscalationStateMachine(_loggerMock.Object, _config, _pdfGeneratorMock.Object);
    }

    private static MergedSentinelConfig CreateTestConfig()
    {
        return new MergedSentinelConfig
        {
            Core = new SentinelCoreConfig
            {
                Version = 1,
                Mode = "LIVE",
                Environment = "test",
                Authority = new AuthorityConfig
                {
                    HumanGate = new HumanGateConfig
                    {
                        Mode = "SINGLE_STEP",
                        RequiredActor = "bryan@korenet.cloud",
                        AllowedActors = new List<string> { "bryan@korenet.cloud" },
                        AllowDelegation = false,
                        EnforceStrictIdentity = true
                    }
                },
                Invariants = new InvariantsConfig
                {
                    NoSilentFailures = true,
                    MonotonicEscalation = true,
                    Tier5IsPrepOnly = true,
                    EvidenceRequiredForEscalation = true,
                    ImmutableAudit = true
                }
            },
            EscalationPolicy = new EscalationPolicyConfig
            {
                Sentinel = new SentinelTiersConfig
                {
                    Tiers = new List<TierConfig>
                    {
                        new() { Tier = 0, State = "TIER_0_OBSERVATION", Auto = true, NextOnSlaBreach = 1, Actions = new List<string> { "START_ACK_TIMER" } },
                        new() { Tier = 1, State = "TIER_1_TECH_NUDGE", Auto = true, NextOnNoResponse = 2, Actions = new List<string> { "GENERATE_DOC:TECHNICAL_INQUIRY_PACK" } },
                        new() { Tier = 2, State = "TIER_2_OPS_ESCALATION", Auto = true, NextOnSilence = 3, Actions = new List<string> { "GENERATE_DOC:OPS_EVIDENCE_PACK" } },
                        new() { Tier = 3, State = "TIER_3_COMPLIANCE_NOTICE", Auto = true, NextOnSilence = 4, Actions = new List<string> { "GENERATE_DOC:COMPLIANCE_NOTICE" } },
                        new() { Tier = 4, State = "TIER_4_EXEC_NOTICE", Auto = true, NextOnDenialOrSilence = 5, Actions = new List<string> { "GENERATE_DOC:EXECUTIVE_BRIEF" } },
                        new() { Tier = 5, State = "TIER_5_REGULATORY_READY_DRAFT", Auto = true, PrepOnly = true, Actions = new List<string> { "GENERATE_DOC:REGULATORY_READINESS_PACK" }, HumanGate = new TierHumanGateConfig { RequiredForState = "READY_FOR_SUBMISSION", Action = "AUTHORIZE_REGULATORY_SUBMISSION", Actor = "bryan@korenet.cloud" } }
                    }
                }
            },
            SlaOverrides = new SlaOverridesConfig
            {
                Sentinel = new SentinelSlaConfig
                {
                    SlaOverrides = new SlaOverridesDefinition
                    {
                        Default = new DefaultSlaConfig
                        {
                            Tier0Hours = 24,
                            Tier1Hours = 48,
                            Tier2Hours = 72,
                            Tier3Hours = 120,
                            Tier4Hours = 168
                        }
                    }
                }
            }
        };
    }

    private static EscalationCase CreateTestCase(int tier = 0, CaseState? state = null)
    {
        return new EscalationCase
        {
            KoreId = $"KORE-TEST-{new Guid(RandomNumberGenerator.GetBytes(16)):N}",
            CorrelationId = new Guid(RandomNumberGenerator.GetBytes(16)).ToString(),
            Bank = "TestBank",
            Channel = "SWIFT",
            Amount = 500000,
            Currency = "USD",
            ValueDate = DateTime.UtcNow,
            PostedAt = DateTime.UtcNow,
            LedgerHash = "abc123def456",
            AckStatus = AckStatus.ACK_MISSING,
            Tier = tier,
            State = state ?? (CaseState)tier,
            TierEnteredAt = DateTime.UtcNow,
            SlaDeadlineAt = DateTime.UtcNow.AddHours(24),
            Materiality = Materiality.HIGH,
            CreatedAt = DateTime.UtcNow,
            UpdatedAt = DateTime.UtcNow
        };
    }

    [Fact]
    public void TierProgression_WithSlaBreach_ShouldEscalateToNextTier()
    {
        var testCase = CreateTestCase(tier: 0, state: CaseState.TIER_0_OBSERVATION);
        _pdfGeneratorMock.Setup(p => p.GenerateDocument(It.IsAny<EscalationCase>(), It.IsAny<string>()))
            .Returns("/path/to/doc.pdf");

        var request = new CaseActionRequest
        {
            KoreId = testCase.KoreId,
            Action = "ENTER_TIER",
            TargetTier = 1
        };

        var response = _stateMachine.ProcessAction(testCase, request);

        response.Success.Should().BeTrue();
        response.NewTier.Should().Be(1);
        response.NewState.Should().Be(CaseState.TIER_1_TECH_NUDGE);
        testCase.Tier.Should().Be(1);
        testCase.State.Should().Be(CaseState.TIER_1_TECH_NUDGE);
    }

    [Fact]
    public void TierProgression_ThroughAllTiers_ShouldSucceed()
    {
        var testCase = CreateTestCase(tier: 0, state: CaseState.TIER_0_OBSERVATION);
        _pdfGeneratorMock.Setup(p => p.GenerateDocument(It.IsAny<EscalationCase>(), It.IsAny<string>()))
            .Returns("/path/to/doc.pdf");

        for (int targetTier = 1; targetTier <= 4; targetTier++)
        {
            var request = new CaseActionRequest
            {
                KoreId = testCase.KoreId,
                Action = "ENTER_TIER",
                TargetTier = targetTier
            };

            var response = _stateMachine.ProcessAction(testCase, request);

            response.Success.Should().BeTrue($"Transition to tier {targetTier} should succeed");
            response.NewTier.Should().Be(targetTier);
        }

        testCase.Tier.Should().Be(4);
        testCase.State.Should().Be(CaseState.TIER_4_EXEC_NOTICE);
    }

    [Fact]
    public void TierProgression_CannotGoBackwards_MonotonicEnforced()
    {
        var testCase = CreateTestCase(tier: 3, state: CaseState.TIER_3_COMPLIANCE_NOTICE);

        var request = new CaseActionRequest
        {
            KoreId = testCase.KoreId,
            Action = "ENTER_TIER",
            TargetTier = 2
        };

        var response = _stateMachine.ProcessAction(testCase, request);

        response.Success.Should().BeFalse();
        response.Error.Should().Contain("Monotonic escalation enforced");
        testCase.Tier.Should().Be(3);
    }

    [Fact]
    public void AckReceived_ShouldAutoCloseCase()
    {
        var testCase = CreateTestCase(tier: 2, state: CaseState.TIER_2_OPS_ESCALATION);

        var request = new CaseActionRequest
        {
            KoreId = testCase.KoreId,
            Action = "CLOSE_CASE"
        };

        var response = _stateMachine.ProcessAction(testCase, request);

        response.Success.Should().BeTrue();
        response.NewState.Should().Be(CaseState.CLOSED);
        testCase.State.Should().Be(CaseState.CLOSED);
        testCase.AckStatus.Should().Be(AckStatus.ACK_RECEIVED);
    }

    [Fact]
    public void Tier5_PrepOnly_CannotDirectlyEnter()
    {
        var testCase = CreateTestCase(tier: 4, state: CaseState.TIER_4_EXEC_NOTICE);

        var request = new CaseActionRequest
        {
            KoreId = testCase.KoreId,
            Action = "ENTER_TIER",
            TargetTier = 5
        };

        var response = _stateMachine.ProcessAction(testCase, request);

        response.Success.Should().BeFalse();
        response.Error.Should().Contain("prep-only");
        testCase.Tier.Should().Be(4);
    }

    [Fact]
    public void Tier5_PrepOnly_MustUsePrepAction()
    {
        var testCase = CreateTestCase(tier: 4, state: CaseState.TIER_4_EXEC_NOTICE);
        _pdfGeneratorMock.Setup(p => p.GenerateDocument(It.IsAny<EscalationCase>(), It.IsAny<string>()))
            .Returns("/path/to/regulatory_pack.pdf");

        var request = new CaseActionRequest
        {
            KoreId = testCase.KoreId,
            Action = "PREP_TIER5_REGULATORY_PACK"
        };

        var response = _stateMachine.ProcessAction(testCase, request);

        response.Success.Should().BeTrue();
        response.NewTier.Should().Be(5);
        response.NewState.Should().Be(CaseState.TIER_5_REGULATORY_READY_DRAFT);
        testCase.State.Should().Be(CaseState.TIER_5_REGULATORY_READY_DRAFT);
        testCase.NextAction.Should().Contain("HUMAN_GATE");
    }

    [Fact]
    public void Tier5_CannotSubmit_WithoutHumanGate()
    {
        var testCase = CreateTestCase(tier: 5, state: CaseState.TIER_5_REGULATORY_READY_DRAFT);

        var request = new CaseActionRequest
        {
            KoreId = testCase.KoreId,
            Action = "ENTER_TIER",
            TargetTier = 6
        };

        var response = _stateMachine.ProcessAction(testCase, request);

        response.Success.Should().BeFalse();
        testCase.State.Should().Be(CaseState.TIER_5_REGULATORY_READY_DRAFT);
    }

    [Fact]
    public void HumanAck_WithCorrectActor_ShouldAuthorizeSubmission()
    {
        var testCase = CreateTestCase(tier: 5, state: CaseState.TIER_5_REGULATORY_READY_DRAFT);

        var request = new HumanAckRequest
        {
            KoreId = testCase.KoreId,
            Actor = "bryan@korenet.cloud",
            RequestedAction = "AUTHORIZE_REGULATORY_SUBMISSION",
            Timestamp = DateTime.UtcNow
        };

        var response = _stateMachine.ProcessHumanAck(testCase, request);

        response.Success.Should().BeTrue();
        response.NewState.Should().Be(CaseState.READY_FOR_SUBMISSION);
        testCase.State.Should().Be(CaseState.READY_FOR_SUBMISSION);
    }

    [Fact]
    public void HumanAck_WithWrongActor_ShouldFail()
    {
        var testCase = CreateTestCase(tier: 5, state: CaseState.TIER_5_REGULATORY_READY_DRAFT);

        var request = new HumanAckRequest
        {
            KoreId = testCase.KoreId,
            Actor = "unauthorized@example.com",
            RequestedAction = "AUTHORIZE_REGULATORY_SUBMISSION",
            Timestamp = DateTime.UtcNow
        };

        var response = _stateMachine.ProcessHumanAck(testCase, request);

        response.Success.Should().BeFalse();
        response.Error.Should().Contain("Actor mismatch");
        testCase.State.Should().Be(CaseState.TIER_5_REGULATORY_READY_DRAFT);
    }

    [Fact]
    public void HumanAck_NotAtTier5_ShouldFail()
    {
        var testCase = CreateTestCase(tier: 3, state: CaseState.TIER_3_COMPLIANCE_NOTICE);

        var request = new HumanAckRequest
        {
            KoreId = testCase.KoreId,
            Actor = "bryan@korenet.cloud",
            RequestedAction = "AUTHORIZE_REGULATORY_SUBMISSION",
            Timestamp = DateTime.UtcNow
        };

        var response = _stateMachine.ProcessHumanAck(testCase, request);

        response.Success.Should().BeFalse();
        response.Error.Should().Contain("TIER_5_REGULATORY_READY_DRAFT");
        testCase.State.Should().Be(CaseState.TIER_3_COMPLIANCE_NOTICE);
    }

    [Fact]
    public void HumanAck_WithWrongAction_ShouldFail()
    {
        var testCase = CreateTestCase(tier: 5, state: CaseState.TIER_5_REGULATORY_READY_DRAFT);

        var request = new HumanAckRequest
        {
            KoreId = testCase.KoreId,
            Actor = "bryan@korenet.cloud",
            RequestedAction = "WRONG_ACTION",
            Timestamp = DateTime.UtcNow
        };

        var response = _stateMachine.ProcessHumanAck(testCase, request);

        response.Success.Should().BeFalse();
        response.Error.Should().Contain("Invalid requested action");
        testCase.State.Should().Be(CaseState.TIER_5_REGULATORY_READY_DRAFT);
    }

    [Fact]
    public void CanTransitionTo_ShouldEnforceMonotonicEscalation()
    {
        var testCase = CreateTestCase(tier: 2, state: CaseState.TIER_2_OPS_ESCALATION);

        _stateMachine.CanTransitionTo(testCase, 3).Should().BeTrue();
        _stateMachine.CanTransitionTo(testCase, 4).Should().BeTrue();
        _stateMachine.CanTransitionTo(testCase, 5).Should().BeTrue();
        _stateMachine.CanTransitionTo(testCase, 1).Should().BeFalse();
        _stateMachine.CanTransitionTo(testCase, 0).Should().BeFalse();
        _stateMachine.CanTransitionTo(testCase, 2).Should().BeFalse();
    }

    [Fact]
    public void CanTransitionTo_ClosedCase_ShouldReturnFalse()
    {
        var testCase = CreateTestCase(tier: 2, state: CaseState.CLOSED);

        _stateMachine.CanTransitionTo(testCase, 3).Should().BeFalse();
        _stateMachine.CanTransitionTo(testCase, 4).Should().BeFalse();
        _stateMachine.CanTransitionTo(testCase, 5).Should().BeFalse();
    }

    [Fact]
    public void CalculateSlaDeadline_ShouldReturnCorrectDeadline()
    {
        var testCase = CreateTestCase(tier: 0);
        var beforeCalculation = DateTime.UtcNow;

        var deadline = _stateMachine.CalculateSlaDeadline(testCase, 0);

        deadline.Should().BeAfter(beforeCalculation.AddHours(23));
        deadline.Should().BeBefore(beforeCalculation.AddHours(25));
    }

    [Fact]
    public void RecordResponse_ShouldUpdateClassification()
    {
        var testCase = CreateTestCase(tier: 2, state: CaseState.TIER_2_OPS_ESCALATION);

        var request = new CaseActionRequest
        {
            KoreId = testCase.KoreId,
            Action = "RECORD_RESPONSE",
            ResponseClassification = "CONFIRMED_DELAY"
        };

        var response = _stateMachine.ProcessAction(testCase, request);

        response.Success.Should().BeTrue();
        testCase.LastResponseClassification.Should().Be(ResponseClassification.CONFIRMED_DELAY);
        testCase.LastContactAt.Should().NotBeNull();
    }
}
