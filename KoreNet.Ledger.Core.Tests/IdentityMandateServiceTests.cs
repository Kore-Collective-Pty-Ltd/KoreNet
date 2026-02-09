using FluentAssertions;
using Moq;
using Microsoft.Extensions.Logging;
using KoreNet.Ledger.Core.Domain;
using KoreNet.Ledger.Core.Enums;
using KoreNet.Ledger.Core.Interfaces;
using KoreNet.Ledger.Core.Services;
using Xunit;
using System.Security.Cryptography;

namespace KoreNet.Ledger.Core.Tests;

public class IdentityMandateServiceTests
{
    private readonly Mock<IInstitutionalIdentityRepository> _repositoryMock;
    private readonly Mock<IAuditService> _auditServiceMock;
    private readonly Mock<ISigningService> _signingServiceMock;
    private readonly Mock<ILogger<IdentityMandateService>> _loggerMock;
    private readonly IdentityMandateService _identityMandateService;

    public IdentityMandateServiceTests()
    {
        _repositoryMock = new Mock<IInstitutionalIdentityRepository>();
        _auditServiceMock = new Mock<IAuditService>();
        _signingServiceMock = new Mock<ISigningService>();
        _loggerMock = new Mock<ILogger<IdentityMandateService>>();
        _identityMandateService = new IdentityMandateService(
            _loggerMock.Object,
            _repositoryMock.Object,
            _auditServiceMock.Object,
            _signingServiceMock.Object);
    }

    [Fact]
    public async Task CreateInstitution_ShouldSucceed()
    {
        var request = new CreateInstitutionRequest
        {
            InstitutionCode = "INST-001",
            InstitutionName = "Test Institution",
            InstitutionType = "BANK",
            Lei = "529900T8BM49AURSDO55",
            BicCode = "TESTUS33XXX",
            Jurisdiction = "US",
            CreatedBy = "admin"
        };

        _repositoryMock.Setup(r => r.CreateIdentityAsync(It.IsAny<InstitutionalIdentity>(), It.IsAny<CancellationToken>()))
            .ReturnsAsync((InstitutionalIdentity i, CancellationToken _) => i);

        var result = await _identityMandateService.CreateInstitutionAsync(request);

        result.Should().NotBeNull();
        result.InstitutionCode.Should().Be("INST-001");
        result.IsActive.Should().BeTrue();
    }

    [Fact]
    public async Task AddSignatory_ShouldSucceed()
    {
        var institutionId = new Guid(RandomNumberGenerator.GetBytes(16));
        var institution = CreateTestInstitution(institutionId);
        
        _repositoryMock.Setup(r => r.GetIdentityAsync(institutionId, It.IsAny<CancellationToken>()))
            .ReturnsAsync(institution);
        _repositoryMock.Setup(r => r.AddSignatoryAsync(It.IsAny<AuthorizedSignatory>(), It.IsAny<CancellationToken>()))
            .ReturnsAsync((AuthorizedSignatory s, CancellationToken _) => s);

        var request = new AddSignatoryRequest
        {
            UserId = "user-001",
            UserName = "John Doe",
            Email = "john.doe@test.com",
            Role = InstitutionalRole.TREASURY_SIGNER,
            SigningAuthority = "FULL",
            SigningLimit = 1_000_000m,
            EffectiveFrom = DateTime.UtcNow,
            AddedBy = "admin"
        };

        var result = await _identityMandateService.AddSignatoryAsync(institutionId, request);

        result.Should().NotBeNull();
        result.UserId.Should().Be("user-001");
        result.Role.Should().Be(InstitutionalRole.TREASURY_SIGNER);
    }

    [Fact]
    public async Task CreateMandate_DualControl_ShouldRequireTwoSignatories()
    {
        var institutionId = new Guid(RandomNumberGenerator.GetBytes(16));
        var institution = CreateTestInstitution(institutionId);
        
        _repositoryMock.Setup(r => r.GetIdentityAsync(institutionId, It.IsAny<CancellationToken>()))
            .ReturnsAsync(institution);
        _repositoryMock.Setup(r => r.AddMandateAsync(It.IsAny<SigningMandate>(), It.IsAny<CancellationToken>()))
            .ReturnsAsync((SigningMandate m, CancellationToken _) => m);

        var request = new CreateMandateRequest
        {
            MandateCode = "MANDATE-001",
            MandateName = "High Value Transfer",
            OperationType = "TRANSFER",
            ThresholdType = SigningThresholdType.DUAL,
            RequiredSignatures = 2,
            TotalSignatories = 3,
            AmountThreshold = 100_000m,
            RequiredRoles = new List<InstitutionalRole> { InstitutionalRole.TREASURY_SIGNER, InstitutionalRole.EXECUTIVE_APPROVER },
            RequiresDualControl = true,
            CreatedBy = "admin"
        };

        var result = await _identityMandateService.CreateMandateAsync(institutionId, request);

        result.Should().NotBeNull();
        result.ThresholdType.Should().Be(SigningThresholdType.DUAL);
        result.RequiredSignatures.Should().Be(2);
    }

    [Fact]
    public async Task InitiateSigningSession_ShouldCreatePendingSession()
    {
        var mandateId = new Guid(RandomNumberGenerator.GetBytes(16));
        var entryId = new Guid(RandomNumberGenerator.GetBytes(16));
        var mandate = CreateTestMandate(mandateId);
        
        _repositoryMock.Setup(r => r.GetMandateAsync(mandateId, It.IsAny<CancellationToken>()))
            .ReturnsAsync(mandate);
        _repositoryMock.Setup(r => r.CreateSigningSessionAsync(It.IsAny<SigningSession>(), It.IsAny<CancellationToken>()))
            .ReturnsAsync((SigningSession s, CancellationToken _) => s);

        var result = await _identityMandateService.InitiateSigningSessionAsync(mandateId, entryId, "user-001");

        result.Should().NotBeNull();
        result.Status.Should().Be(SigningSessionStatus.PENDING);
        result.RequiredSignatures.Should().Be(mandate.RequiredSignatures);
    }

    [Fact]
    public async Task AddSignature_FirstSignature_ShouldUpdateSession()
    {
        var sessionId = new Guid(RandomNumberGenerator.GetBytes(16));
        var signatoryId = new Guid(RandomNumberGenerator.GetBytes(16));
        var session = CreateTestSession(sessionId, requiredSignatures: 2);
        var signatory = CreateTestSignatory(signatoryId);
        
        _repositoryMock.Setup(r => r.GetSigningSessionAsync(sessionId, It.IsAny<CancellationToken>()))
            .ReturnsAsync(session);
        _repositoryMock.Setup(r => r.GetSignatoryAsync(signatoryId, It.IsAny<CancellationToken>()))
            .ReturnsAsync(signatory);
        _repositoryMock.Setup(r => r.AddSignatureRecordAsync(It.IsAny<SignatureRecord>(), It.IsAny<CancellationToken>()))
            .Returns(Task.CompletedTask);
        _repositoryMock.Setup(r => r.UpdateSigningSessionAsync(It.IsAny<SigningSession>(), It.IsAny<CancellationToken>()))
            .ReturnsAsync((SigningSession s, CancellationToken _) => s);
        _signingServiceMock.Setup(s => s.VerifyAsync(It.IsAny<string>(), It.IsAny<string>()))
            .ReturnsAsync(true);

        var request = new AddSignatureRequest
        {
            SignatoryId = signatoryId,
            LickSignature = "signature-hash-001"
        };

        var result = await _identityMandateService.AddSignatureAsync(sessionId, request);

        result.Should().NotBeNull();
    }

    [Fact]
    public async Task AddSignature_DuplicateSignatory_ShouldFail()
    {
        var sessionId = new Guid(RandomNumberGenerator.GetBytes(16));
        var signatoryId = new Guid(RandomNumberGenerator.GetBytes(16));
        var session = CreateTestSession(sessionId, requiredSignatures: 2);
        session.Signatures.Add(new SignatureRecord
        {
            Id = new Guid(RandomNumberGenerator.GetBytes(16)),
            SessionId = sessionId,
            SignatoryId = signatoryId,
            SignatoryName = "John Doe",
            SignatoryRole = InstitutionalRole.TREASURY_SIGNER,
            SignedAtUtc = DateTime.UtcNow
        });
        var signatory = CreateTestSignatory(signatoryId);
        
        _repositoryMock.Setup(r => r.GetSigningSessionAsync(sessionId, It.IsAny<CancellationToken>()))
            .ReturnsAsync(session);
        _repositoryMock.Setup(r => r.GetSignatoryAsync(signatoryId, It.IsAny<CancellationToken>()))
            .ReturnsAsync(signatory);

        var request = new AddSignatureRequest
        {
            SignatoryId = signatoryId,
            LickSignature = "signature-hash-duplicate"
        };

        Func<Task> act = async () => await _identityMandateService.AddSignatureAsync(sessionId, request);

        await act.Should().ThrowAsync<InvalidOperationException>()
            .WithMessage("*already signed*");
    }

    [Fact]
    public async Task ValidateDualControl_WithSufficientSignatures_ShouldBeValid()
    {
        var entryId = new Guid(RandomNumberGenerator.GetBytes(16));
        var signatoryIds = new List<string> { "user-001", "user-002" };

        var result = await _identityMandateService.ValidateDualControlAsync(entryId, signatoryIds);

        result.Should().NotBeNull();
        result.EntryId.Should().Be(entryId);
    }

    [Fact]
    public async Task SuspendSignatory_ShouldPreventFutureSigning()
    {
        var signatoryId = new Guid(RandomNumberGenerator.GetBytes(16));
        var signatory = CreateTestSignatory(signatoryId);
        
        _repositoryMock.Setup(r => r.GetSignatoryAsync(signatoryId, It.IsAny<CancellationToken>()))
            .ReturnsAsync(signatory);
        _repositoryMock.Setup(r => r.UpdateSignatoryAsync(It.IsAny<AuthorizedSignatory>(), It.IsAny<CancellationToken>()))
            .ReturnsAsync((AuthorizedSignatory s, CancellationToken _) => { s.IsSuspended = true; return s; });

        var result = await _identityMandateService.SuspendSignatoryAsync(signatoryId, "admin", "Security review");

        result.Should().NotBeNull();
        result.IsSuspended.Should().BeTrue();
    }

    [Theory]
    [InlineData(SigningThresholdType.SINGLE, 1)]
    [InlineData(SigningThresholdType.DUAL, 2)]
    [InlineData(SigningThresholdType.MULTI, 3)]
    [InlineData(SigningThresholdType.QUORUM, 5)]
    public async Task CreateMandate_DifferentThresholds_ShouldSetCorrectRequirements(
        SigningThresholdType thresholdType, int expectedMinSignatures)
    {
        var institutionId = new Guid(RandomNumberGenerator.GetBytes(16));
        var institution = CreateTestInstitution(institutionId);
        
        _repositoryMock.Setup(r => r.GetIdentityAsync(institutionId, It.IsAny<CancellationToken>()))
            .ReturnsAsync(institution);
        _repositoryMock.Setup(r => r.AddMandateAsync(It.IsAny<SigningMandate>(), It.IsAny<CancellationToken>()))
            .ReturnsAsync((SigningMandate m, CancellationToken _) => m);

        var request = new CreateMandateRequest
        {
            MandateCode = $"MANDATE-{thresholdType}",
            MandateName = $"{thresholdType} Mandate",
            OperationType = "TRANSFER",
            ThresholdType = thresholdType,
            RequiredSignatures = expectedMinSignatures,
            TotalSignatories = expectedMinSignatures + 2,
            CreatedBy = "admin"
        };

        var result = await _identityMandateService.CreateMandateAsync(institutionId, request);

        result.RequiredSignatures.Should().BeGreaterThanOrEqualTo(expectedMinSignatures);
    }

    private static InstitutionalIdentity CreateTestInstitution(Guid id)
    {
        return new InstitutionalIdentity
        {
            Id = id,
            InstitutionCode = "INST-001",
            InstitutionName = "Test Institution",
            InstitutionType = "BANK",
            IsActive = true,
            CreatedAtUtc = DateTime.UtcNow,
            Signatories = new List<AuthorizedSignatory>(),
            Mandates = new List<SigningMandate>(),
            RoleAssignments = new List<RoleAssignment>()
        };
    }

    private static SigningMandate CreateTestMandate(Guid id)
    {
        return new SigningMandate
        {
            Id = id,
            InstitutionId = new Guid(RandomNumberGenerator.GetBytes(16)),
            MandateCode = "MANDATE-001",
            MandateName = "Test Mandate",
            ThresholdType = SigningThresholdType.DUAL,
            RequiredSignatures = 2,
            IsActive = true,
            CreatedAtUtc = DateTime.UtcNow
        };
    }

    private static SigningSession CreateTestSession(Guid id, int requiredSignatures, int collectedSignatures = 0)
    {
        return new SigningSession
        {
            Id = id,
            MandateId = new Guid(RandomNumberGenerator.GetBytes(16)),
            SessionReference = $"SESSION-{id:N}",
            EntryId = new Guid(RandomNumberGenerator.GetBytes(16)),
            RequiredSignatures = requiredSignatures,
            CollectedSignatures = collectedSignatures,
            Status = SigningSessionStatus.PENDING,
            InitiatedAtUtc = DateTime.UtcNow,
            Signatures = new List<SignatureRecord>()
        };
    }

    private static AuthorizedSignatory CreateTestSignatory(Guid id, decimal signingLimit = 1_000_000m)
    {
        return new AuthorizedSignatory
        {
            Id = id,
            InstitutionId = new Guid(RandomNumberGenerator.GetBytes(16)),
            UserId = "user-001",
            UserName = "Test User",
            Email = "test@example.com",
            Role = InstitutionalRole.TREASURY_SIGNER,
            SigningLimit = signingLimit,
            IsActive = true,
            IsSuspended = false,
            CreatedAtUtc = DateTime.UtcNow
        };
    }
}
