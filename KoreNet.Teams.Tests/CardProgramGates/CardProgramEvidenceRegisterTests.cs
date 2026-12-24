using Fabric.Data.Data;
using KoreNet.Shared.Teams.Interfaces;
using KoreNet.Teams.CardProgramGates;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging.Abstractions;
using Microsoft.Extensions.Options;
using Moq;
using Xunit;

namespace KoreNet.Teams.Tests.CardProgramGates;

public sealed class CardProgramEvidenceRegisterTests
{
    private const string Program = "KOREONE_GLOBAL_BLACK_WE";
    private static readonly string Sha = new('b', 64);

    private readonly FabricDbContext _db;
    private readonly CardProgramEvidenceRegister _register;
    private readonly CardProgramApprovalGateService _gates;

    public CardProgramEvidenceRegisterTests()
    {
        _db = new FabricDbContext(new DbContextOptionsBuilder<FabricDbContext>()
            .UseInMemoryDatabase(Guid.NewGuid().ToString())
            .ConfigureWarnings(w => w.Ignore(Microsoft.EntityFrameworkCore.Diagnostics.InMemoryEventId.TransactionIgnoredWarning))
            .Options);
        var store = new EfCardProgramGateStore(_db);
        _register = new CardProgramEvidenceRegister(_db, store);
        _gates = new CardProgramApprovalGateService(new Mock<IM365ApprovalService>().Object, store,
            new DbCardProgramEvidenceProvider(_db), new UnconfiguredBinProductionDeploymentRoute(),
            new UnconfiguredCardActivationProcessor(), new UnconfiguredCardLifecycleRegister(),
            Options.Create(new CardProgramGateOptions { AuthorizedApproverAadId = "22222222-2222-4222-8222-222222222222" }),
            NullLogger<CardProgramApprovalGateService>.Instance);
    }

    private static BinProductionConfiguration Configuration() => new()
    {
        ProgramId = Program, BinReference = "BIN-REF-01", IssuerReference = "ISSUER-01",
        SchemeNetwork = "MASTERCARD", ProcessorReference = "PROC-01", ConfigurationVersion = "1",
        Settings = new Dictionary<string, string> { ["limit"] = "100" },
    };

    private async Task RecordAllBinEvidenceAsync(string outcome = EvidenceRegisterCodes.Passed)
    {
        foreach (var (code, _) in GateRequirementCodes.BinEvidence)
            await _register.RecordEvidenceAsync(CardProgramGateKind.BinGoLive, Program, new RecordEvidenceCommand
            {
                RequirementCode = code, Outcome = outcome, EvidenceReference = $"DOC-{code}", EvidenceSha256 = Sha,
            }, "ops@kore", Guid.NewGuid());
    }

    [Fact]
    public async Task RecordedEvidenceAndConfiguration_MakeBinGateReady()
    {
        await RecordAllBinEvidenceAsync();
        await _register.RecordBinConfigurationAsync(Program, Configuration(), "DOC-BIN-CONFIG", "ops@kore", Guid.NewGuid());

        var report = await _gates.EvaluateReadinessAsync(CardProgramGateKind.BinGoLive, Program, Guid.NewGuid());

        Assert.Equal(GateReadinessStatuses.Ready, report.Status);
        Assert.Equal("BIN-REF-01", report.BinReference);
        Assert.Contains(_db.TeamsAuditLogs, a => a.Action == "CARD_PROGRAM_EVIDENCE_RECORDED");
    }

    [Fact]
    public async Task NewEntrySupersedesPrevious_AndHistoryIsRetained()
    {
        await RecordAllBinEvidenceAsync(EvidenceRegisterCodes.Failed);
        await RecordAllBinEvidenceAsync(EvidenceRegisterCodes.Passed);
        await _register.RecordBinConfigurationAsync(Program, Configuration(), "DOC-BIN-CONFIG", "ops@kore", Guid.NewGuid());

        var report = await _gates.EvaluateReadinessAsync(CardProgramGateKind.BinGoLive, Program, Guid.NewGuid());

        Assert.Equal(GateReadinessStatuses.Ready, report.Status);
        Assert.Equal(2 * GateRequirementCodes.BinEvidence.Count + 1, _db.TeamsCardProgramEvidence.Count());
        Assert.Equal(GateRequirementCodes.BinEvidence.Count + 1, (await _register.ListCurrentAsync(Program)).Count);
    }

    [Fact]
    public async Task InvalidEvidenceIsRejected()
    {
        await Assert.ThrowsAsync<ArgumentException>(() => _register.RecordEvidenceAsync(CardProgramGateKind.BinGoLive, Program,
            new RecordEvidenceCommand { RequirementCode = GateRequirementCodes.BinProductionDeploymentVerified, Outcome = "PASSED",
                EvidenceReference = "DOC", EvidenceSha256 = Sha }, "ops@kore", Guid.NewGuid()));
        await Assert.ThrowsAsync<ArgumentException>(() => _register.RecordEvidenceAsync(CardProgramGateKind.BinGoLive, Program,
            new RecordEvidenceCommand { RequirementCode = GateRequirementCodes.BinIinAllocation, Outcome = "PASSED",
                EvidenceReference = "DOC", EvidenceSha256 = "not-a-sha" }, "ops@kore", Guid.NewGuid()));
        await Assert.ThrowsAsync<ArgumentException>(() => _register.RecordActivationManifestAsync(Program,
            new CardActivationBatchManifest
            {
                BatchId = "B1", ProgramId = Program,
                Cards = new[] { new CardActivationCandidate { CardReference = "5555555555554444", Eligible = true } },
            }, "DOC-MANIFEST", "ops@kore", Guid.NewGuid()));
        Assert.Empty(_db.TeamsCardProgramEvidence);
    }

    [Fact]
    public async Task TamperedConfigurationDocument_IsTreatedAsMissing()
    {
        await RecordAllBinEvidenceAsync();
        await _register.RecordBinConfigurationAsync(Program, Configuration(), "DOC-BIN-CONFIG", "ops@kore", Guid.NewGuid());
        var document = _db.TeamsCardProgramEvidence.Single(e => e.RequirementCode == EvidenceRegisterCodes.BinConfiguration);
        document.DocumentJson = document.DocumentJson!.Replace("BIN-REF-01", "BIN-REF-99");
        await _db.SaveChangesAsync();

        var report = await _gates.EvaluateReadinessAsync(CardProgramGateKind.BinGoLive, Program, Guid.NewGuid());

        Assert.Equal(GateReadinessStatuses.Blocked, report.Status);
        Assert.Contains("BIN_CONFIGURATION_MISSING", report.Blockers);
    }
}
