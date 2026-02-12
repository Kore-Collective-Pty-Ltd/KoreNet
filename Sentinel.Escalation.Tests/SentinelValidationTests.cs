using FluentAssertions;
using FluentValidation;
using KoreNet.Sentinel.Contracts.DTOs;
using KoreNet.Sentinel.Contracts.Enums;
using KoreNet.Sentinel.Contracts.Validation;
using Xunit;
using System.Security.Cryptography;

namespace Sentinel.Escalation.Tests;

public class SentinelValidationTests
{
    private readonly SentinelCaseActionRequestValidator _validator;

    public SentinelValidationTests()
    {
        _validator = new SentinelCaseActionRequestValidator();
    }

    private static SentinelCaseActionRequestDto CreateValidRequest()
    {
        return new SentinelCaseActionRequestDto
        {
            RequestId = new Guid(RandomNumberGenerator.GetBytes(16)).ToString(),
            TimestampUtc = DateTimeOffset.UtcNow,
            Actor = new ActorDto { Type = ActorType.SYSTEM },
            HumanGate = new HumanGateDto
            {
                Required = false,
                Mode = "SINGLE_STEP",
                AllowedActors = new List<string> { "bryan@korenet.cloud" },
                Ack = new HumanGateAckDto { Present = false }
            },
            Case = new CaseDto
            {
                KoreId = "KORE-123",
                CorrelationId = new Guid(RandomNumberGenerator.GetBytes(16)).ToString(),
                Bank = "Test Bank",
                Channel = "SWIFT",
                Amount = 100000,
                Currency = "USD",
                ValueDate = DateOnly.FromDateTime(DateTime.UtcNow),
                PostedAtUtc = DateTimeOffset.UtcNow.AddHours(-25),
                LedgerHashSha256 = "a".PadRight(64, 'a'),
                AckStatus = AckStatus.ACK_MISSING,
                AckTypesSeen = new List<string>(),
                CurrentTier = 0,
                CurrentState = SentinelState.TIER_0_OBSERVATION,
                RiskFlags = new List<string>()
            },
            Action = new ActionDto
            {
                Type = TierActionType.ENTER_TIER,
                TargetTier = 1,
                Reason = "SLA breach",
                Evidence = new EvidenceDto
                {
                    AbsenceOfAckProof = "No ACK received within SLA window",
                    Attachments = new List<AttachmentDto>()
                }
            }
        };
    }

    [Fact]
    public void Validate_ValidRequest_Passes()
    {
        var request = CreateValidRequest();
        var result = _validator.Validate(request);
        result.IsValid.Should().BeTrue();
    }

    [Fact]
    public void Validate_MissingRequestId_Fails()
    {
        var request = CreateValidRequest();
        request.RequestId = null!;
        var result = _validator.Validate(request);
        result.IsValid.Should().BeFalse();
        result.Errors.Should().Contain(e => e.PropertyName.Contains("RequestId"));
    }

    [Fact]
    public void Validate_MissingKoreId_Fails()
    {
        var request = CreateValidRequest();
        request.Case!.KoreId = null!;
        var result = _validator.Validate(request);
        result.IsValid.Should().BeFalse();
        result.Errors.Should().Contain(e => e.PropertyName.Contains("KoreId"));
    }

    [Fact]
    public void Validate_MissingCorrelationId_Fails()
    {
        var request = CreateValidRequest();
        request.Case!.CorrelationId = null!;
        var result = _validator.Validate(request);
        result.IsValid.Should().BeFalse();
        result.Errors.Should().Contain(e => e.PropertyName.Contains("CorrelationId"));
    }

    [Fact]
    public void Validate_InvalidLedgerHash_Fails()
    {
        var request = CreateValidRequest();
        request.Case!.LedgerHashSha256 = "invalid";
        var result = _validator.Validate(request);
        result.IsValid.Should().BeFalse();
        result.Errors.Should().Contain(e => e.PropertyName.Contains("LedgerHashSha256"));
    }

    [Fact]
    public void Validate_InvalidCurrency_Fails()
    {
        var request = CreateValidRequest();
        request.Case!.Currency = "INVALID";
        var result = _validator.Validate(request);
        result.IsValid.Should().BeFalse();
        result.Errors.Should().Contain(e => e.PropertyName.Contains("Currency"));
    }

    [Fact]
    public void Validate_MissingEvidence_ForEscalation_Fails()
    {
        var request = CreateValidRequest();
        request.Action!.Evidence = null;
        var result = _validator.Validate(request);
        result.IsValid.Should().BeFalse();
    }

    [Fact]
    public void Validate_MissingAbsenceOfAckProof_ForEscalation_Fails()
    {
        var request = CreateValidRequest();
        request.Action!.Evidence!.AbsenceOfAckProof = null!;
        var result = _validator.Validate(request);
        result.IsValid.Should().BeFalse();
    }

    [Fact]
    public void Validate_TierDowngrade_Fails()
    {
        var request = CreateValidRequest();
        request.Case!.CurrentTier = 2;
        request.Action!.TargetTier = 1;
        var result = _validator.Validate(request);
        result.IsValid.Should().BeFalse();
        result.Errors.Should().Contain(e => e.ErrorMessage.Contains("Target Tier"));
    }

    [Fact]
    public void Validate_TierSkip_Fails()
    {
        var request = CreateValidRequest();
        request.Case!.CurrentTier = 0;
        request.Action!.TargetTier = 3;
        var result = _validator.Validate(request);
        result.IsValid.Should().BeFalse();
        result.Errors.Should().Contain(e => e.ErrorMessage.Contains("Target Tier"));
    }

    [Fact]
    public void Validate_MarkReadyForSubmission_WithoutBryanActor_Fails()
    {
        var request = CreateValidRequest();
        request.Action!.Type = TierActionType.MARK_READY_FOR_SUBMISSION;
        request.Action.TargetTier = null;
        request.Case!.CurrentState = SentinelState.TIER_5_REGULATORY_READY_DRAFT;
        request.Actor = new ActorDto { Type = ActorType.HUMAN, Email = "other@example.com" };
        request.HumanGate = new HumanGateDto
        {
            Required = true,
            Mode = "SINGLE_STEP",
            AllowedActors = new List<string> { "bryan@korenet.cloud" },
            Ack = new HumanGateAckDto
            {
                Present = true,
                Actor = "other@example.com",
                Action = "AUTHORIZE_REGULATORY_SUBMISSION",
                AckTimestampUtc = DateTimeOffset.UtcNow
            }
        };

        var result = _validator.Validate(request);
        result.IsValid.Should().BeFalse();
        result.Errors.Should().Contain(e => e.ErrorMessage.Contains("bryan@korenet.cloud"));
    }

    [Fact]
    public void Validate_MarkReadyForSubmission_WithBryanActor_Passes()
    {
        var request = CreateValidRequest();
        request.Action!.Type = TierActionType.MARK_READY_FOR_SUBMISSION;
        request.Action.TargetTier = null;
        request.Action.Evidence = null;
        request.Case!.CurrentState = SentinelState.TIER_5_REGULATORY_READY_DRAFT;
        request.Case.CurrentTier = 5;
        request.Actor = new ActorDto { Type = ActorType.HUMAN, Email = "bryan@korenet.cloud" };
        request.HumanGate = new HumanGateDto
        {
            Required = true,
            Mode = "SINGLE_STEP",
            AllowedActors = new List<string> { "bryan@korenet.cloud" },
            Ack = new HumanGateAckDto
            {
                Present = true,
                Actor = "bryan@korenet.cloud",
                Action = "AUTHORIZE_REGULATORY_SUBMISSION",
                AckTimestampUtc = DateTimeOffset.UtcNow
            }
        };

        var result = _validator.Validate(request);
        result.IsValid.Should().BeTrue();
    }

    [Fact]
    public void Validate_AbortAndRollback_WithoutBryanActor_Fails()
    {
        var request = CreateValidRequest();
        request.Action!.Type = TierActionType.ABORT_AND_ROLLBACK;
        request.Action.TargetTier = null;
        request.Action.Evidence = null;
        request.Actor = new ActorDto { Type = ActorType.HUMAN, Email = "other@example.com" };
        request.HumanGate = new HumanGateDto
        {
            Required = true,
            Mode = "SINGLE_STEP",
            AllowedActors = new List<string> { "bryan@korenet.cloud" },
            Ack = new HumanGateAckDto
            {
                Present = true,
                Actor = "other@example.com",
                Action = "ABORT_AND_ROLLBACK",
                AckTimestampUtc = DateTimeOffset.UtcNow
            }
        };

        var result = _validator.Validate(request);
        result.IsValid.Should().BeFalse();
        result.Errors.Should().Contain(e => e.ErrorMessage.Contains("bryan@korenet.cloud"));
    }

    [Fact]
    public void Validate_PrepTier5_FromTier4_Passes()
    {
        var request = CreateValidRequest();
        request.Action!.Type = TierActionType.PREP_TIER5_REGULATORY_PACK;
        request.Action.TargetTier = 5;
        request.Case!.CurrentTier = 4;
        request.Case.CurrentState = SentinelState.TIER_4_EXEC_NOTICE;

        var result = _validator.Validate(request);
        result.IsValid.Should().BeTrue();
    }

    [Fact]
    public void Validate_PrepTier5_FromTier2_Fails()
    {
        var request = CreateValidRequest();
        request.Action!.Type = TierActionType.PREP_TIER5_REGULATORY_PACK;
        request.Action.TargetTier = 5;
        request.Case!.CurrentTier = 2;
        request.Case.CurrentState = SentinelState.TIER_2_OPS_ESCALATION;

        var result = _validator.Validate(request);
        result.IsValid.Should().BeFalse();
    }

    [Fact]
    public void Validate_CloseCase_WithoutEvidence_Passes()
    {
        var request = CreateValidRequest();
        request.Action!.Type = TierActionType.CLOSE_CASE;
        request.Action.TargetTier = null;
        request.Action.Evidence = null;
        request.Case!.AckStatus = AckStatus.ACK_RECEIVED;

        var result = _validator.Validate(request);
        result.IsValid.Should().BeTrue();
    }

    [Fact]
    public void Validate_MissingReason_Fails()
    {
        var request = CreateValidRequest();
        request.Action!.Reason = null!;
        var result = _validator.Validate(request);
        result.IsValid.Should().BeFalse();
        result.Errors.Should().Contain(e => e.PropertyName.Contains("Reason"));
    }

    [Fact]
    public void Validate_InvalidAttachmentHash_Fails()
    {
        var request = CreateValidRequest();
        request.Action!.Evidence!.Attachments = new List<AttachmentDto>
        {
            new AttachmentDto
            {
                Name = "test.pdf",
                Uri = "https://storage.test/test.pdf",
                Sha256 = "invalid"
            }
        };
        var result = _validator.Validate(request);
        result.IsValid.Should().BeFalse();
        result.Errors.Should().Contain(e => e.PropertyName.Contains("Sha256"));
    }
}
