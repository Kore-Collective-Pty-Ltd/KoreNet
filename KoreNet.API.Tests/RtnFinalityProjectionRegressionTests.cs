using Fabric.Data.Data;
using Fabric.Data.Data.Models;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging.Abstractions;
using Moq;
using PaymentFinality.Module.Models;
using PaymentFinality.Module.Services;
using Xunit;

namespace KoreNet.API.Tests;

public sealed class RtnFinalityProjectionRegressionTests : IDisposable
{
    private readonly FabricDbContext _db = new(new DbContextOptionsBuilder<FabricDbContext>()
        .UseInMemoryDatabase(Guid.NewGuid().ToString("N")).Options);
    private readonly Mock<IPaymentFinalityService> _finality = new(MockBehavior.Strict);
    private readonly Mock<IReconciliationEngineService> _reconciliation = new(MockBehavior.Strict);
    private readonly Mock<IBookingClassificationService> _booking = new(MockBehavior.Strict);

    private RtnFinalityProjectionService Service() => new(_db, _finality.Object,
        _reconciliation.Object, _booking.Object, NullLogger<RtnFinalityProjectionService>.Instance);

    private static RtnFinalityProjectionInput Evidence() => new()
    {
        KoreId = "SYNTHETIC-PROJECTION", InstructionId = "SYNTHETIC-INSTRUCTION",
        Amount = 100m, Currency = "USD", BankCode = "FIRNZAJJ",
        UpstreamDigest = "synthetic-payload-digest", RtnClass = "CREDIT_EVIDENCE",
        Attestation = new RtnInstitutionalAttestation
        {
            AttestedInstitution = "FIRNZAJJ", Method = RtnInstitutionalAuthMethod.InstitutionMessageSignature,
            CredentialFingerprint = "synthetic-test-credential", VerifiedAt = DateTimeOffset.UtcNow
        }
    };

    private async Task SeedAsync()
    {
        _db.PaymentFinalities.Add(new PaymentFinalityEntity
        {
            Id = Guid.NewGuid(), KoreId = "SYNTHETIC-PROJECTION", CorrelationId = Guid.NewGuid(),
            Amount = 100m, Currency = "USD", Rail = PaymentRails.USETTL,
            CurrentState = PaymentFinalityStates.INITIATED, StateEnteredAt = DateTime.UtcNow
        });
        await _db.SaveChangesAsync();
    }

    [Theory]
    [InlineData("attestation")]
    [InlineData("amount")]
    [InlineData("currency")]
    [InlineData("issuer")]
    [InlineData("digest")]
    [InlineData("wrongAmount")]
    [InlineData("wrongCurrency")]
    [InlineData("wrongIssuer")]
    public async Task CreditWithoutConsistentInstitutionalEvidence_DoesNotAdvance(string defect)
    {
        await SeedAsync();
        var input = Evidence();
        if (defect == "attestation") input.Attestation = null;
        if (defect == "amount") input.Amount = null;
        if (defect == "currency") input.Currency = null;
        if (defect == "issuer") input.BankCode = null;
        if (defect == "digest") input.UpstreamDigest = null;
        if (defect == "wrongAmount") input.Amount = 101m;
        if (defect == "wrongCurrency") input.Currency = "ZAR";
        if (defect == "wrongIssuer") input.BankCode = "OTHER";

        var result = await Service().ProjectBeneficiaryCreditAsync(input);

        Assert.False(result.Projected);
        Assert.NotNull(result.BlockReason);
        Assert.Equal(PaymentFinalityStates.INITIATED, (await _db.PaymentFinalities.SingleAsync()).CurrentState);
        _finality.VerifyNoOtherCalls();
        _reconciliation.VerifyNoOtherCalls();
        _booking.VerifyNoOtherCalls();
    }

    [Theory]
    [InlineData(null)]
    [InlineData("UNRECOGNIZED")]
    public async Task MissingOrUnknownTransport_DoesNotDefaultToSwift(string? rail)
    {
        var input = Evidence();
        input.Rail = rail;

        var result = await Service().EnsureTrackedAsync(input);

        Assert.False(result.Projected);
        Assert.NotNull(result.BlockReason);
        Assert.Empty(await _db.PaymentFinalities.ToListAsync());
        _finality.VerifyNoOtherCalls();
    }

    [Theory]
    [InlineData("amount")]
    [InlineData("currency")]
    public async Task MissingInstructionEconomics_DoesNotMintDefaults(string missing)
    {
        var input = Evidence();
        input.Rail = PaymentRails.USETTL;
        if (missing == "amount") input.Amount = null;
        else input.Currency = null;

        var result = await Service().EnsureTrackedAsync(input);

        Assert.False(result.Projected);
        Assert.NotNull(result.BlockReason);
        _finality.VerifyNoOtherCalls();
    }

    [Fact]
    public async Task PostingAcceptance_StopsBeforeSettlement()
    {
        await SeedAsync();
        _finality.Setup(s => s.RecordInstructionAcceptedAsync(It.IsAny<string>(),
            It.IsAny<InstructionAcceptedEvent>(), It.IsAny<CancellationToken>()))
            .Returns(async (string id, InstructionAcceptedEvent _, CancellationToken ct) =>
            {
                var entity = await _db.PaymentFinalities.SingleAsync(p => p.KoreId == id, ct);
                entity.CurrentState = PaymentFinalityStates.INSTRUCTION_ACCEPTED;
                await _db.SaveChangesAsync(ct);
                return new PaymentFinalityResult { Success = true };
            });
        var input = Evidence();
        input.RtnClass = "POSTING_ACCEPTED";

        var result = await Service().ProjectPostingAcceptanceAsync(input);

        Assert.Equal(PaymentFinalityStates.INSTRUCTION_ACCEPTED, result.FinalState);
        Assert.Single(result.Transitions);
        _finality.Verify(s => s.RecordInstructionAcceptedAsync(It.IsAny<string>(),
            It.IsAny<InstructionAcceptedEvent>(), It.IsAny<CancellationToken>()), Times.Once);
        _finality.VerifyNoOtherCalls();
        _reconciliation.VerifyNoOtherCalls();
        _booking.VerifyNoOtherCalls();
    }

    [Fact]
    public async Task ValidCredit_ReachesDownstreamAcceptance_WithVerifiedProvenance()
    {
        await SeedAsync();
        _finality.Setup(s => s.RecordInstructionAcceptedAsync(It.IsAny<string>(),
            It.IsAny<InstructionAcceptedEvent>(), It.IsAny<CancellationToken>()))
            .ReturnsAsync(new PaymentFinalityResult { Success = false, ErrorMessage = "synthetic downstream failure" });

        var result = await Service().ProjectBeneficiaryCreditAsync(Evidence());

        Assert.StartsWith("INSTRUCTION_ACCEPTED failed:", result.BlockReason);
        _finality.Verify(s => s.RecordInstructionAcceptedAsync("SYNTHETIC-PROJECTION",
            It.Is<InstructionAcceptedEvent>(e => e.Evidence != null && e.Evidence["credential_fingerprint"].ToString() == "synthetic-test-credential"),
            It.IsAny<CancellationToken>()), Times.Once);
        _finality.VerifyNoOtherCalls();
    }

    [Fact]
    public async Task Tracking_PreservesExplicitUsettlAndInstructionEconomics()
    {
        InitiatePaymentRequest? captured = null;
        _finality.Setup(s => s.InitiatePaymentAsync(It.IsAny<InitiatePaymentRequest>(), It.IsAny<CancellationToken>()))
            .Callback<InitiatePaymentRequest, CancellationToken>((request, _) => captured = request)
            .ReturnsAsync(new PaymentFinalityResult { Success = false, ErrorMessage = "synthetic initiation failure" });
        var input = Evidence();
        input.Amount = null;
        input.Currency = null;
        input.InstructionAmount = 100m;
        input.InstructionCurrency = "USD";
        input.Rail = PaymentRails.USETTL;

        await Service().EnsureTrackedAsync(input);

        Assert.NotNull(captured);
        Assert.Equal(PaymentRails.USETTL, captured.Rail);
        Assert.Equal(100m, captured.Amount);
        Assert.Equal("USD", captured.Currency);
        _finality.Verify(s => s.InitiatePaymentAsync(It.IsAny<InitiatePaymentRequest>(),
            It.IsAny<CancellationToken>()), Times.Once);
        _finality.VerifyNoOtherCalls();
    }

    [Theory]
    [InlineData(null)]
    [InlineData("LEGACY_REPORTED_RAIL")]
    public async Task UniversalProvider_RecordsUsettlWithoutRelabelingLegacyMetadata(string? declaredRail)
    {
        InitiatePaymentRequest? captured = null;
        _finality.Setup(s => s.GetPaymentFinalityAsync(It.IsAny<string>(), It.IsAny<CancellationToken>()))
            .ReturnsAsync((PaymentFinalityEntity?)null);
        _finality.Setup(s => s.InitiatePaymentAsync(It.IsAny<InitiatePaymentRequest>(), It.IsAny<CancellationToken>()))
            .Callback<InitiatePaymentRequest, CancellationToken>((request, _) => captured = request)
            .ReturnsAsync(new PaymentFinalityResult { Success = false, ErrorMessage = "synthetic initiation failure" });
        var provider = new KoreNet.API.Workers.Rails.UniversalSettlementRailProvider(_db,
            Mock.Of<KoreNet.API.Messaging.IEventPublisher>(), _finality.Object,
            Mock.Of<System.Net.Http.IHttpClientFactory>(),
            new Microsoft.Extensions.Configuration.ConfigurationBuilder().Build(),
            Mock.Of<KoreNet.API.Services.ISettlementLedgerPostingService>(),
            NullLogger<KoreNet.API.Workers.Rails.UniversalSettlementRailProvider>.Instance);
        var transfer = new TreasuryTransfer
        {
            TransferId = "SYNTHETIC-PROVIDER", Amount = 100m, Currency = "USD",
            Metadata = System.Text.Json.JsonSerializer.Serialize(new { koreId = "SYNTHETIC-PROJECTION", rail = declaredRail })
        };
        var method = typeof(KoreNet.API.Workers.Rails.UniversalSettlementRailProvider).GetMethod(
            "EnsureFinalityLifecycleAsync", System.Reflection.BindingFlags.NonPublic | System.Reflection.BindingFlags.Instance)!;

        await (Task)method.Invoke(provider, new object[]
        {
            transfer, new TreasuryRecipient(), "FIRNZAJJ", Guid.NewGuid().ToString("D"),
            "SYNTHETIC-INSTRUCTION", CancellationToken.None
        })!;

        Assert.NotNull(captured);
        Assert.Equal(PaymentRails.USETTL, captured.Rail);
        Assert.Equal(declaredRail ?? string.Empty, captured.Metadata!["declaredRail"]);
    }

    public static IEnumerable<object[]> CorrelationConflictCases =>
        from mode in new[] { "tracked", "credit" }
        from defect in new[] { "uetr", "malformed", "endToEnd", "instruction", "transfer", "duplicateUetr" }
        select new object[] { mode, defect };

    [Theory]
    [MemberData(nameof(CorrelationConflictCases))]
    public async Task ConflictingCorrelationDoesNotSelectTheFirstMatchingPayment(string mode, string defect)
    {
        await SeedAsync();
        var primary = await _db.PaymentFinalities.SingleAsync();
        primary.UETR = Guid.Parse("5be4de39-8130-4523-a2fa-46807e9bf608");
        var sibling = new PaymentFinalityEntity
        {
            Id = Guid.NewGuid(), KoreId = "SYNTHETIC-OTHER", CorrelationId = Guid.NewGuid(),
            UETR = Guid.Parse("e46ced04-c26d-451d-b45f-f19e08b04284"),
            Amount = 100m, Currency = "USD", Rail = PaymentRails.USETTL,
            CurrentState = PaymentFinalityStates.INITIATED, StateEnteredAt = DateTime.UtcNow,
            ProcessorReference = "SYNTHETIC-OTHER-TRANSFER"
        };
        _db.PaymentFinalities.Add(sibling);
        var input = Evidence();
        if (defect == "uetr") input.Uetr = sibling.UETR.ToString();
        if (defect == "malformed") input.Uetr = "SYNTHETIC-INVALID-UETR";
        if (defect == "endToEnd") input.EndToEndId = sibling.KoreId;
        if (defect == "instruction") input.InstructionId = sibling.KoreId;
        if (defect == "transfer") input.TransferId = sibling.ProcessorReference;
        if (defect == "duplicateUetr")
        {
            sibling.UETR = primary.UETR;
            input.Uetr = primary.UETR.ToString();
        }
        await _db.SaveChangesAsync();

        var result = mode == "tracked" ? await Service().EnsureTrackedAsync(input)
            : await Service().ProjectBeneficiaryCreditAsync(input);

        Assert.False(result.Projected);
        Assert.Contains("correlation", result.BlockReason, StringComparison.OrdinalIgnoreCase);
        Assert.Empty(result.Transitions);
        Assert.All(await _db.PaymentFinalities.ToListAsync(), p => Assert.Equal(PaymentFinalityStates.INITIATED, p.CurrentState));
        _finality.VerifyNoOtherCalls();
        _reconciliation.VerifyNoOtherCalls();
        _booking.VerifyNoOtherCalls();
    }

    [Theory]
    [InlineData("D")]
    [InlineData("N")]
    [InlineData("urn")]
    public async Task EquivalentUetrFormsCorrelateToTheExistingRecord(string format)
    {
        await SeedAsync();
        var entity = await _db.PaymentFinalities.SingleAsync();
        entity.UETR = Guid.Parse("5be4de39-8130-4523-a2fa-46807e9bf608");
        await _db.SaveChangesAsync();
        var input = Evidence();
        input.Uetr = format == "urn" ? "urn:uuid:" + entity.UETR.Value.ToString("D") : entity.UETR.Value.ToString(format);

        var result = await Service().EnsureTrackedAsync(input);

        Assert.True(result.EntityFound);
        Assert.Null(result.BlockReason);
        Assert.False(result.Projected);
        _finality.VerifyNoOtherCalls();
    }

    [Fact]
    public async Task MalformedUetrCannotMintTracking()
    {
        var input = Evidence();
        input.Uetr = "SYNTHETIC-INVALID-UETR";
        input.Rail = PaymentRails.USETTL;

        var result = await Service().EnsureTrackedAsync(input);

        Assert.Contains("correlation", result.BlockReason, StringComparison.OrdinalIgnoreCase);
        Assert.Empty(await _db.PaymentFinalities.ToListAsync());
        _finality.VerifyNoOtherCalls();
    }

    public static IEnumerable<object[]> AccountingEvidenceCases =>
        from stage in new[] { PaymentFinalityStates.NOSTRO_CONFIRMED, PaymentFinalityStates.TREASURY_BOOKED,
            PaymentFinalityStates.GL_POSTED, PaymentFinalityStates.SUBLEDGER_POSTED }
        from defect in new[] { "flag", "reference", "timestamp", "state" }
        select new object[] { stage, defect };

    private async Task<PaymentFinalityEntity> SeedAccountingAsync()
    {
        await SeedAsync();
        var entity = await _db.PaymentFinalities.SingleAsync();
        entity.CurrentState = PaymentFinalityStates.SUBLEDGER_POSTED;
        entity.NostroConfirmed = entity.TreasuryBooked = entity.GLPosted = entity.SubledgerPosted = true;
        entity.NostroConfirmedAt = entity.TreasuryBookedAt = entity.GLPostedAt = entity.SubledgerPostedAt = DateTime.UtcNow;
        entity.NostroAccountRef = "SYNTHETIC-NOSTRO";
        entity.NostroStatementRef = "SYNTHETIC-STATEMENT";
        entity.BookingInstructionId = Guid.NewGuid();
        entity.TreasuryBookingRef = "SYNTHETIC-BOOKING";
        entity.PostingGLAccount = "SYNTHETIC-GL-ACCOUNT";
        entity.GLPostingRef = "SYNTHETIC-GL-RECEIPT";
        entity.SubledgerTarget = "SYNTHETIC-SUBLEDGER";
        entity.SubledgerPostingRef = "SYNTHETIC-SUBLEDGER-RECEIPT";
        await _db.SaveChangesAsync();
        return entity;
    }

    [Theory]
    [MemberData(nameof(AccountingEvidenceCases))]
    public async Task CreditDoesNotManufactureIndependentAccountingEvidence(string stage, string defect)
    {
        var entity = await SeedAccountingAsync();
        if (defect == "state")
            entity.CurrentState = stage switch
            {
                PaymentFinalityStates.NOSTRO_CONFIRMED => PaymentFinalityStates.INTERBANK_SETTLED,
                PaymentFinalityStates.TREASURY_BOOKED => PaymentFinalityStates.NOSTRO_CONFIRMED,
                PaymentFinalityStates.GL_POSTED => PaymentFinalityStates.TREASURY_BOOKED,
                _ => PaymentFinalityStates.GL_POSTED
            };
        else if (stage == PaymentFinalityStates.NOSTRO_CONFIRMED)
        {
            if (defect == "flag") entity.NostroConfirmed = false;
            if (defect == "reference") entity.NostroStatementRef = null;
            if (defect == "timestamp") entity.NostroConfirmedAt = null;
        }
        else if (stage == PaymentFinalityStates.TREASURY_BOOKED)
        {
            if (defect == "flag") entity.TreasuryBooked = false;
            if (defect == "reference") entity.TreasuryBookingRef = null;
            if (defect == "timestamp") entity.TreasuryBookedAt = null;
        }
        else if (stage == PaymentFinalityStates.GL_POSTED)
        {
            if (defect == "flag") entity.GLPosted = false;
            if (defect == "reference") entity.GLPostingRef = null;
            if (defect == "timestamp") entity.GLPostedAt = null;
        }
        else
        {
            if (defect == "flag") entity.SubledgerPosted = false;
            if (defect == "reference") entity.SubledgerPostingRef = null;
            if (defect == "timestamp") entity.SubledgerPostedAt = null;
        }
        await _db.SaveChangesAsync();
        var initialState = entity.CurrentState;
        _booking.Setup(b => b.FlagForHumanReviewAsync(It.IsAny<string>(), It.IsAny<string>(), It.IsAny<CancellationToken>()))
            .ReturnsAsync(new BookingInstructionEntity());

        var result = await Service().ProjectBeneficiaryCreditAsync(Evidence());

        Assert.Contains(stage, result.BlockReason);
        Assert.Equal(initialState, result.FinalState);
        Assert.Empty(result.Transitions);
        _finality.VerifyNoOtherCalls();
        _reconciliation.VerifyNoOtherCalls();
        _booking.Verify(b => b.FlagForHumanReviewAsync("SYNTHETIC-PROJECTION",
            It.Is<string>(s => s.Contains(stage)), It.IsAny<CancellationToken>()), Times.Once);
        _booking.VerifyNoOtherCalls();
    }

    [Fact]
    public async Task IndependentAccountingReceiptsReachActualReconciliation()
    {
        await SeedAccountingAsync();
        _reconciliation.Setup(r => r.PerformFullChainReconciliationAsync("SYNTHETIC-PROJECTION", It.IsAny<CancellationToken>()))
            .ReturnsAsync(new ReconciliationRecordEntity
            {
                Id = Guid.NewGuid(), Status = ReconciliationStatus.IN_PROGRESS,
                ExceptionDescription = "synthetic comparison pending"
            });

        var result = await Service().ProjectBeneficiaryCreditAsync(Evidence());

        Assert.StartsWith("reconciliation IN_PROGRESS:", result.BlockReason);
        _reconciliation.Verify(r => r.PerformFullChainReconciliationAsync("SYNTHETIC-PROJECTION",
            It.IsAny<CancellationToken>()), Times.Once);
        _finality.VerifyNoOtherCalls();
        _booking.VerifyNoOtherCalls();
    }

    public void Dispose() => _db.Dispose();
}
