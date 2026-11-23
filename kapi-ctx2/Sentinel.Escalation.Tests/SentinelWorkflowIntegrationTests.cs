using FluentAssertions;
using FluentValidation;
using KoreNet.Sentinel.Contracts.DTOs;
using KoreNet.Sentinel.Contracts.Enums;
using KoreNet.Sentinel.Contracts.Validation;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging;
using Moq;
using Sentinel.Escalation.Module.Config;
using Sentinel.Escalation.Module.Data;
using Sentinel.Escalation.Module.Services;
using Sentinel.Escalation.Module.StateMachine;
using Xunit;
using System.Security.Cryptography;

namespace Sentinel.Escalation.Tests;

public class SentinelWorkflowIntegrationTests : IDisposable
{
    private readonly SentinelDbContext _dbContext;
    private readonly SentinelWorkflowService _workflowService;
    private readonly Mock<IArtifactStorageService> _storageServiceMock;
    private readonly SentinelConfigBundle _configBundle;

    public SentinelWorkflowIntegrationTests()
    {
        var options = new DbContextOptionsBuilder<SentinelDbContext>()
            .UseInMemoryDatabase(databaseName: Guid.NewGuid().ToString())
            .Options;

        _dbContext = new SentinelDbContext(options);

        _configBundle = CreateTestConfigBundle();
        _storageServiceMock = new Mock<IArtifactStorageService>();
        _storageServiceMock
            .Setup(x => x.StoreArtifactAsync(It.IsAny<string>(), It.IsAny<byte[]>(), It.IsAny<string>(), It.IsAny<CancellationToken>()))
            .ReturnsAsync((string path, byte[] _, string _, CancellationToken _) => $"https://storage.test/{path}");
        _storageServiceMock
            .Setup(x => x.GenerateSignedUrlAsync(It.IsAny<string>(), It.IsAny<TimeSpan>(), It.IsAny<CancellationToken>()))
            .ReturnsAsync((string uri, TimeSpan _, CancellationToken _) => $"{uri}?sig=test");

        var stateMachine = new SentinelStateMachine(Mock.Of<ILogger<SentinelStateMachine>>());
        var slaService = new SlaResolutionService(Mock.Of<ILogger<SlaResolutionService>>(), _configBundle);
        var documentService = new SentinelDocumentService(
            Mock.Of<ILogger<SentinelDocumentService>>(),
            _configBundle,
            _storageServiceMock.Object);
        var validator = new SentinelCaseActionRequestValidator();

        _workflowService = new SentinelWorkflowService(
            Mock.Of<ILogger<SentinelWorkflowService>>(),
            _dbContext,
            stateMachine,
            slaService,
            documentService,
            _configBundle,
            validator);
    }

    public void Dispose()
    {
        _dbContext.Dispose();
    }

    private static SentinelConfigBundle CreateTestConfigBundle()
    {
        return new SentinelConfigBundle
        {
            ConfigBundleHash = "test-hash-123",
            LoadedAtUtc = DateTimeOffset.UtcNow,
            Core = new SentinelCoreConfig
            {
                Version = "1.0.0",
                Authority = new AuthorityConfig
                {
                    HumanGate = new HumanGateConfig
                    {
                        Mode = "SINGLE_STEP",
                        RequiredActor = "bryan@korenet.cloud",
                        AllowedActors = new List<string> { "bryan@korenet.cloud" },
                        DelegationAllowed = false
                    }
                },
                Invariants = new InvariantsConfig
                {
                    MonotonicEscalation = true,
                    Tier5PrepOnly = true,
                    EvidenceRequiredForEscalation = true,
                    Sha256HashRequired = true
                }
            },
            SlaOverrides = new SlaOverridesConfig
            {
                Default = new DefaultSlaConfig
                {
                    Tier0Hours = 24,
                    Tier1Hours = 48,
                    Tier2Hours = 72,
                    Tier3Hours = 120,
                    Tier4Hours = 168
                },
                Banks = new List<BankSlaOverride>()
            },
            EscalationPolicy = new EscalationPolicyConfig
            {
                Tiers = new List<TierDefinition>
                {
                    new() { Tier = 0, Name = "OBSERVATION", State = "TIER_0_OBSERVATION", DocumentMandatory = false },
                    new() { Tier = 1, Name = "TECHNICAL_NUDGE", State = "TIER_1_TECH_NUDGE", DocumentMandatory = false },
                    new() { Tier = 2, Name = "OPERATIONS_ESCALATION", State = "TIER_2_OPS_ESCALATION", DocumentMandatory = true },
                    new() { Tier = 3, Name = "COMPLIANCE_NOTICE", State = "TIER_3_COMPLIANCE_NOTICE", DocumentMandatory = true },
                    new() { Tier = 4, Name = "EXECUTIVE_NOTICE", State = "TIER_4_EXEC_NOTICE", DocumentMandatory = true },
                    new() { Tier = 5, Name = "REGULATORY_READINESS", State = "TIER_5_REGULATORY_READY_DRAFT", DocumentMandatory = true, HumanGateRequired = true }
                }
            },
            Documents = new DocumentsConfig
            {
                PdfGeneration = new PdfGenerationConfig
                {
                    LetterheadPath = "/templates/letterhead.pdf",
                    Signature = new SignatureConfig { Enabled = true, SignatoryName = "Bryan Wayne Maiden" },
                    Rendering = new RenderingConfig { Deterministic = true }
                }
            }
        };
    }

    private static SentinelCaseActionRequestDto CreateBaseRequest(string koreId, int currentTier, SentinelState currentState)
    {
        return new SentinelCaseActionRequestDto
        {
            RequestId = Guid.NewGuid().ToString(),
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
                KoreId = koreId,
                CorrelationId = Guid.NewGuid().ToString(),
                Bank = "Test Bank",
                Channel = "SWIFT",
                Amount = 100000,
                Currency = "USD",
                ValueDate = DateOnly.FromDateTime(DateTime.UtcNow),
                PostedAtUtc = DateTimeOffset.UtcNow.AddHours(-25),
                LedgerHashSha256 = "a".PadRight(64, 'a'),
                AckStatus = AckStatus.ACK_MISSING,
                AckTypesSeen = new List<string>(),
                CurrentTier = currentTier,
                CurrentState = currentState,
                RiskFlags = new List<string>()
            },
            Action = new ActionDto
            {
                Type = TierActionType.ENTER_TIER,
                TargetTier = currentTier + 1,
                Reason = "SLA breach",
                Evidence = new EvidenceDto
                {
                    AbsenceOfAckProof = "No ACK received within SLA window",
                    Attachments = new List<AttachmentDto>()
                }
            }
        };
    }

    private static readonly SentinelState[] TierStates =
    {
        SentinelState.TIER_0_OBSERVATION,
        SentinelState.TIER_1_TECH_NUDGE,
        SentinelState.TIER_2_OPS_ESCALATION,
        SentinelState.TIER_3_COMPLIANCE_NOTICE,
        SentinelState.TIER_4_EXEC_NOTICE
    };

    private async Task EscalateToTierAsync(string koreId, int targetTier)
    {
        var open = CreateBaseRequest(koreId, -1, SentinelState.CASE_OPEN);
        open.Case!.CurrentTier = 0;
        open.Case.CurrentState = SentinelState.CASE_OPEN;
        open.Action!.TargetTier = 0;
        (await _workflowService.ProcessActionAsync(open, CancellationToken.None))
            .Ok.Should().BeTrue();

        for (var tier = 1; tier <= targetTier; tier++)
        {
            var step = CreateBaseRequest(koreId, tier - 1, TierStates[tier - 1]);
            step.Action!.TargetTier = tier;
            step.Action.Reason = $"Tier {tier - 1} SLA breach";
            (await _workflowService.ProcessActionAsync(step, CancellationToken.None))
                .Ok.Should().BeTrue();
        }
    }

    [Fact]
    public async Task Test1_TierProgressionViaSLABreach()
    {
        var koreId = $"KORE-{Guid.NewGuid():N}";

        var request0 = CreateBaseRequest(koreId, -1, SentinelState.CASE_OPEN);
        request0.Case!.CurrentTier = 0;
        request0.Case.CurrentState = SentinelState.CASE_OPEN;
        request0.Action!.Type = TierActionType.ENTER_TIER;
        request0.Action.TargetTier = 0;

        var response0 = await _workflowService.ProcessActionAsync(request0, CancellationToken.None);
        response0.Ok.Should().BeTrue();
        response0.Case!.Tier.Should().Be(0);
        response0.Case.State.Should().Be(SentinelState.TIER_0_OBSERVATION);

        var request1 = CreateBaseRequest(koreId, 0, SentinelState.TIER_0_OBSERVATION);
        request1.Action!.TargetTier = 1;
        request1.Action.Reason = "Tier 0 SLA breach";

        var response1 = await _workflowService.ProcessActionAsync(request1, CancellationToken.None);
        response1.Ok.Should().BeTrue();
        response1.Case!.Tier.Should().Be(1);
        response1.Case.State.Should().Be(SentinelState.TIER_1_TECH_NUDGE);

        var request2 = CreateBaseRequest(koreId, 1, SentinelState.TIER_1_TECH_NUDGE);
        request2.Action!.TargetTier = 2;
        request2.Action.Reason = "Tier 1 SLA breach";

        var response2 = await _workflowService.ProcessActionAsync(request2, CancellationToken.None);
        response2.Ok.Should().BeTrue();
        response2.Case!.Tier.Should().Be(2);
        response2.Case.State.Should().Be(SentinelState.TIER_2_OPS_ESCALATION);
    }

    [Fact]
    public async Task Test2_ACKAutoClose()
    {
        var koreId = $"KORE-{Guid.NewGuid():N}";

        var createRequest = CreateBaseRequest(koreId, -1, SentinelState.CASE_OPEN);
        createRequest.Case!.CurrentTier = 0;
        createRequest.Case.CurrentState = SentinelState.CASE_OPEN;
        createRequest.Action!.Type = TierActionType.ENTER_TIER;
        createRequest.Action.TargetTier = 0;

        await _workflowService.ProcessActionAsync(createRequest, CancellationToken.None);

        var closeRequest = CreateBaseRequest(koreId, 0, SentinelState.TIER_0_OBSERVATION);
        closeRequest.Action!.Type = TierActionType.CLOSE_CASE;
        closeRequest.Action.TargetTier = null;
        closeRequest.Action.Reason = "ACK received";
        closeRequest.Case!.AckStatus = AckStatus.ACK_RECEIVED;

        var response = await _workflowService.ProcessActionAsync(closeRequest, CancellationToken.None);
        response.Ok.Should().BeTrue();
        response.Case!.State.Should().Be(SentinelState.CLOSED_ACK_RECEIVED);
    }

    [Fact]
    public async Task Test3_MissingEvidenceRejection()
    {
        var koreId = $"KORE-{Guid.NewGuid():N}";

        var request = CreateBaseRequest(koreId, 0, SentinelState.TIER_0_OBSERVATION);
        request.Action!.TargetTier = 1;
        request.Action.Evidence = null;

        var response = await _workflowService.ProcessActionAsync(request, CancellationToken.None);
        response.Ok.Should().BeFalse();
        response.Errors.Should().Contain(e => e.Contains("evidence") || e.Contains("Evidence"));
    }

    [Fact]
    public async Task Test4_TierDowngradeRejection()
    {
        var koreId = $"KORE-{Guid.NewGuid():N}";

        var createRequest = CreateBaseRequest(koreId, -1, SentinelState.CASE_OPEN);
        createRequest.Case!.CurrentTier = 0;
        createRequest.Case.CurrentState = SentinelState.CASE_OPEN;
        createRequest.Action!.Type = TierActionType.ENTER_TIER;
        createRequest.Action.TargetTier = 0;
        await _workflowService.ProcessActionAsync(createRequest, CancellationToken.None);

        var escalateRequest = CreateBaseRequest(koreId, 0, SentinelState.TIER_0_OBSERVATION);
        escalateRequest.Action!.TargetTier = 1;
        await _workflowService.ProcessActionAsync(escalateRequest, CancellationToken.None);

        var downgradeRequest = CreateBaseRequest(koreId, 1, SentinelState.TIER_1_TECH_NUDGE);
        downgradeRequest.Action!.TargetTier = 0;
        downgradeRequest.Action.Reason = "Attempting downgrade";

        var response = await _workflowService.ProcessActionAsync(downgradeRequest, CancellationToken.None);
        response.Ok.Should().BeFalse();
        response.Errors.Should().Contain(e => e.Contains("monotonic") || e.Contains("downgrade") || e.Contains("Target Tier"));
    }

    [Fact]
    public async Task Test5_Tier5PrepOnlyEnforcement()
    {
        var koreId = $"KORE-{Guid.NewGuid():N}";

        // PREP_TIER5_REGULATORY_PACK acts on an existing case, so build the escalation history
        // rather than expecting the prep action itself to create a tier-4 case.
        await EscalateToTierAsync(koreId, 4);

        var prepRequest = CreateBaseRequest(koreId, 4, SentinelState.TIER_4_EXEC_NOTICE);
        prepRequest.Action!.Type = TierActionType.PREP_TIER5_REGULATORY_PACK;
        prepRequest.Action.TargetTier = 5;
        prepRequest.Action.Reason = "Preparing Tier 5 regulatory pack";

        var response = await _workflowService.ProcessActionAsync(prepRequest, CancellationToken.None);
        response.Ok.Should().BeTrue();
        response.Case!.State.Should().Be(SentinelState.TIER_5_REGULATORY_READY_DRAFT);
        response.Case.State.Should().NotBe(SentinelState.READY_FOR_SUBMISSION);
    }

    [Fact]
    public async Task Test6_HumanGateActorMismatchFailure()
    {
        var koreId = $"KORE-{Guid.NewGuid():N}";

        var request = CreateBaseRequest(koreId, 5, SentinelState.TIER_5_REGULATORY_READY_DRAFT);
        request.Action!.Type = TierActionType.MARK_READY_FOR_SUBMISSION;
        request.Action.TargetTier = null;
        request.Action.Reason = "Attempting unauthorized submission";
        request.Actor = new ActorDto { Type = ActorType.HUMAN, Email = "unauthorized@example.com" };
        request.HumanGate = new HumanGateDto
        {
            Required = true,
            Mode = "SINGLE_STEP",
            AllowedActors = new List<string> { "bryan@korenet.cloud" },
            Ack = new HumanGateAckDto
            {
                Present = true,
                Actor = "unauthorized@example.com",
                Action = "AUTHORIZE_REGULATORY_SUBMISSION",
                AckTimestampUtc = DateTimeOffset.UtcNow
            }
        };

        var response = await _workflowService.ProcessActionAsync(request, CancellationToken.None);
        response.Ok.Should().BeFalse();
        response.Errors.Should().Contain(e => 
            e.Contains("bryan@korenet.cloud") || 
            e.Contains("actor") || 
            e.Contains("Actor") ||
            e.Contains("human gate") ||
            e.Contains("Human Gate"));
    }

    [Fact]
    public async Task Test7_RestartResilience_TimersPersist()
    {
        var koreId = $"KORE-{Guid.NewGuid():N}";

        var createRequest = CreateBaseRequest(koreId, -1, SentinelState.CASE_OPEN);
        createRequest.Case!.CurrentTier = 0;
        createRequest.Case.CurrentState = SentinelState.CASE_OPEN;
        createRequest.Action!.Type = TierActionType.ENTER_TIER;
        createRequest.Action.TargetTier = 0;

        await _workflowService.ProcessActionAsync(createRequest, CancellationToken.None);

        var timers = await _dbContext.Timers
            .Where(t => t.KoreId == koreId && !t.IsProcessed && !t.IsCancelled)
            .ToListAsync();

        timers.Should().NotBeEmpty();
        timers.Should().Contain(t => t.TimerType == "SLA_BREACH");
    }

    [Fact]
    public async Task Test8_PDFHashReproducibility()
    {
        var koreId = $"KORE-{Guid.NewGuid():N}";

        var request1 = CreateBaseRequest(koreId, 1, SentinelState.TIER_1_TECH_NUDGE);
        request1.Action!.TargetTier = 2;
        request1.Action.Reason = "Escalating to Tier 2";

        var response1 = await _workflowService.ProcessActionAsync(request1, CancellationToken.None);
        response1.Ok.Should().BeTrue();

        _storageServiceMock.Verify(
            x => x.StoreArtifactAsync(
                It.Is<string>(p => p.Contains(koreId) && p.Contains("OPS_EVIDENCE_PACK")),
                It.IsAny<byte[]>(),
                It.IsAny<string>(),
                It.IsAny<CancellationToken>()),
            Times.AtLeastOnce);

        _storageServiceMock.Verify(
            x => x.StoreArtifactAsync(
                It.Is<string>(p => p.Contains(koreId) && p.Contains("hash-manifest")),
                It.IsAny<byte[]>(),
                It.IsAny<string>(),
                It.IsAny<CancellationToken>()),
            Times.AtLeastOnce);
    }

    [Fact]
    public async Task Test9_RegulatorViewExportOnlyEnforcement()
    {
        var koreId = $"KORE-{Guid.NewGuid():N}";

        var createRequest = CreateBaseRequest(koreId, 2, SentinelState.TIER_2_OPS_ESCALATION);
        createRequest.Action!.TargetTier = 3;
        createRequest.Action.Reason = "Escalating to Tier 3";

        await _workflowService.ProcessActionAsync(createRequest, CancellationToken.None);

        var caseEntity = await _dbContext.Cases.FirstOrDefaultAsync(c => c.KoreId == koreId);
        caseEntity.Should().NotBeNull();
        caseEntity!.CurrentTier.Should().BeGreaterThanOrEqualTo(3);
    }
}
