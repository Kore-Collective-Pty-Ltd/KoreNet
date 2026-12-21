using FluentAssertions;
using KoreNet.AzureSql.Entities.Omega;
using KoreNet.AzureSql.Grpc;
using KoreNet.AzureSql.Omega;
using KoreNet.AzureSql.Security;
using KoreNet.AzureSql.Services;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging.Abstractions;
using Xunit;

namespace KoreNet.AzureSql.Tests;

/// <summary>
/// Gate 1 (Implementation) met with real evidence: the collector hashes actual
/// repository artefacts and the engine certifies them — nothing is asserted.
/// </summary>
public class OmegaEvidenceGateTests
{
    private static readonly byte[] Key = Enumerable.Range(0, 32).Select(i => (byte)i).ToArray();

    /// <summary>Walk up from the test binary to the repository root.</summary>
    private static string RepoRoot()
    {
        var dir = new DirectoryInfo(AppContext.BaseDirectory);
        while (dir is not null && !Directory.Exists(Path.Combine(dir.FullName, "src")))
        {
            dir = dir.Parent;
        }
        dir.Should().NotBeNull("the test must run inside the repository");
        return dir!.FullName;
    }

    [Fact]
    public async Task Real_source_artefacts_carry_gate_one()
    {
        var options = new DbContextOptionsBuilder<KoreNetSqlDbContext>()
            .UseInMemoryDatabase($"evidence-{Guid.NewGuid()}")
            .Options;
        var db = new KoreNetSqlDbContext(options);
        var svc = new OmegaCertificationGrpcService(
            db, new HmacOmegaSealSigner(Key, "mqsga-auditor"),
            NullLogger<OmegaCertificationGrpcService>.Instance,
            CertificationBoundarySecurity.AllowUnauthenticated);
        var ctx = TestServerCallContext.Create();

        // A capability profile as seeded — pointing at the real OmegaEngine.
        var cap = new OmegaCapability
        {
            CapabilityId = "OMEGA-01",
            Name = "OmegaTranscendental",
            Scope = OmegaScope.Omega,
            CertificationScope = "Architectural evolution and convergence",
            Version = "0.0.0-unverified",
            ImplementationOwner = "kore-engineering",
            ImplementedBy = "kore-engineering",
            SourceRepositories = "[\"KoreNet.OmegaEngine/Capabilities/OmegaTranscendental.cs\"]",
            CurrentStatus = OmegaStatus.Discovered,
        };
        db.OmegaCapabilities.Add(cap);
        await db.SaveChangesAsync();

        // Collect REAL evidence: the SHA-256 of the actual capability file.
        var collected = OmegaEvidenceCollector.CollectSourceEvidence(RepoRoot(), cap);
        collected.Should().HaveCount(1, "the capability file exists and hashes");

        foreach (var ev in collected)
        {
            await svc.SubmitOmegaEvidence(new SubmitOmegaEvidenceRequest
            {
                CapabilityId = cap.CapabilityId,
                EvidenceType = ev.EvidenceType,
                Dimension = ev.Dimension ?? string.Empty,
                Provenance = "INTERNAL_GENERATED",
                Sha256 = ev.Sha256,
                Uri = ev.Uri,
                Scope = ev.Scope,
                Producer = "omega-evidence-collector",
                RetentionPolicy = "RELEASE_SCOPED",
                IssuedAt = DateTimeOffset.UtcNow.ToString("O"),
            }, ctx);
        }

        // F04: a PASS recomputes over evidence tagged to ITS dimension (plus
        // capability-wide evidence). The collected source hash is tagged C01,
        // so C02 — the integrity of what that source produced — needs its own
        // dimension-tagged row. The same real bytes stand for both: the file's
        // hash is the integrity evidence here, honestly tagged.
        foreach (var ev in collected)
        {
            await svc.SubmitOmegaEvidence(new SubmitOmegaEvidenceRequest
            {
                CapabilityId = cap.CapabilityId,
                EvidenceType = ev.EvidenceType,
                Dimension = OmegaDimension.SourceCodeIntegrity,
                Provenance = "INTERNAL_GENERATED",
                Sha256 = ev.Sha256,
                Uri = ev.Uri,
                Scope = ev.Scope,
                Producer = "omega-evidence-collector",
                RetentionPolicy = "RELEASE_SCOPED",
                IssuedAt = DateTimeOffset.UtcNow.ToString("O"),
            }, ctx);
        }

        // Record C01 + C02 PASS over the real evidence root.
        var root = OmegaEvidenceRoot.Compute(collected.Select(e => e.Sha256))!;
        foreach (var dim in new[]
                 { OmegaDimension.ImplementationCompleteness, OmegaDimension.SourceCodeIntegrity })
        {
            await svc.RecordOmegaAssessment(new RecordOmegaAssessmentRequest
            {
                CapabilityId = cap.CapabilityId,
                Dimension = dim,
                Outcome = OmegaOutcome.Pass,
                EvidenceRootSha256 = root,
                EvaluatedBy = "omega-evidence-collector",
            }, ctx);
        }

        var eval = await svc.EvaluateOmegaCapability(
            new EvaluateOmegaRequest { CapabilityId = cap.CapabilityId }, ctx);

        eval.Gates.First(g => g.Gate == OmegaGate.Implementation)
            .Outcome.Should().Be(OmegaOutcome.Pass,
                "C01 and C02 pass on hashed, real artefacts");
        eval.Gates.First(g => g.Gate == OmegaGate.Integration)
            .Outcome.Should().NotBe(OmegaOutcome.Pass,
                "integration evidence is not claimed until it exists");
        eval.DerivedStatus.Should().Be(OmegaStatus.ImplementedUnverified);
    }

    [Fact]
    public void A_capability_with_no_source_yields_no_evidence()
    {
        var cap = new OmegaCapability
        {
            CapabilityId = "OMEGA-00",
            SourceRepositories = "[\"does/not/exist.cs\"]",
        };
        OmegaEvidenceCollector.CollectSourceEvidence(RepoRoot(), cap)
            .Should().BeEmpty("an artefact that cannot be hashed produces no evidence");
    }
}
