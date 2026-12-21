using FluentAssertions;
using Grpc.Core;
using KoreNet.AzureSql.Entities.Mqsga;
using KoreNet.AzureSql.Entities.Omega;
using KoreNet.AzureSql.Grpc;
using KoreNet.AzureSql.Mqsga;
using KoreNet.AzureSql.Omega;
using KoreNet.AzureSql.Security;
using KoreNet.AzureSql.Services;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging.Abstractions;
using Xunit;

namespace KoreNet.AzureSql.Tests;

/// <summary>
/// MQSGA acceptance surface (directive §11, §17): independence is structural,
/// C16 is writable only through the audit conclusion, and an adverse verdict
/// drifts a certified capability rather than leaving it standing.
/// </summary>
public class MqsgaAuditTests
{
    private static readonly byte[] SignerKey =
        Enumerable.Range(0, 32).Select(i => (byte)(i + 7)).ToArray();

    private static (KoreNetSqlDbContext Db, MqsgaAuditGrpcService Svc) Service(
        string signerId = "mqsga-authority")
    {
        var options = new DbContextOptionsBuilder<KoreNetSqlDbContext>()
            .UseInMemoryDatabase($"mqsga-{Guid.NewGuid()}")
            .Options;
        var db = new KoreNetSqlDbContext(options);
        var signer = new HmacMqsgaSigner(SignerKey, signerId);
        return (db, new MqsgaAuditGrpcService(
            db, signer, NullLogger<MqsgaAuditGrpcService>.Instance,
            CertificationBoundarySecurity.AllowUnauthenticated));
    }

    private static OmegaCapability Cap(string implementedBy = "kore-engineering") =>
        new()
        {
            CapabilityId = "OMEGA-99",
            Name = "Test Capability",
            Scope = OmegaScope.Omega,
            CertificationScope = "test scope",
            Version = "1.0.0",
            ImplementationOwner = implementedBy,
            ImplementedBy = implementedBy,
            SourceRepositories = "[\"src/Foo\"]",
            CurrentStatus = OmegaStatus.Discovered,
        };

    private static string Sha(int i) => i.ToString("x64");

    [Fact]
    public async Task The_implementer_cannot_open_its_own_audit()
    {
        var (db, svc) = Service();
        db.OmegaCapabilities.Add(Cap("kore-engineering"));
        await db.SaveChangesAsync();

        var act = () => svc.OpenMqsgaEngagement(new OpenMqsgaEngagementRequest
        {
            CapabilityId = "OMEGA-99",
            Auditor = "kore-engineering",
            Scope = "FULL_2026",
        }, TestServerCallContext.Create());

        (await act.Should().ThrowAsync<RpcException>())
            .Which.StatusCode.Should().Be(StatusCode.InvalidArgument);
    }

    [Fact]
    public async Task An_engagement_with_no_verified_dimensions_disclaims()
    {
        var (db, svc) = Service();
        db.OmegaCapabilities.Add(Cap());
        await db.SaveChangesAsync();

        var engagement = await svc.OpenMqsgaEngagement(new OpenMqsgaEngagementRequest
        {
            CapabilityId = "OMEGA-99",
            Auditor = "mqsga-authority",
            Scope = "FULL_2026",
        }, TestServerCallContext.Create());

        var conclusion = await svc.ConcludeMqsgaEngagement(
            new ConcludeMqsgaEngagementRequest { EngagementId = engagement.EngagementId },
            TestServerCallContext.Create());

        conclusion.Verdict.Should().Be(MqsgaVerdict.Disclaimed);
        conclusion.PackageSha256.Should().HaveLength(64);
        conclusion.Signature.Should().NotBeNullOrWhiteSpace();

        // C16 exists and is BLOCKED — written by the audit path, not by assertion.
        var c16 = await db.OmegaDimensionAssessments
            .SingleAsync(a => a.Dimension == OmegaDimension.IndependentAudit);
        c16.Outcome.Should().Be(OmegaOutcome.Blocked);
        c16.EvaluatedBy.Should().Be("mqsga-authority");
    }

    [Fact]
    public async Task A_fully_verified_engagement_assures_and_writes_c16_pass()
    {
        var (db, svc) = Service();
        var cap = Cap();
        db.OmegaCapabilities.Add(cap);
        await db.SaveChangesAsync();
        cap = await db.OmegaCapabilities.FirstAsync();

        // Dimension-tagged evidence + VERIFIED review + a PASS committing to
        // the recomputed root for each of the 15 audited dimensions (C16 is
        // written by this very path). F04: a PASS over evidence tagged to a
        // different dimension — or over none — cannot verify a dimension.
        var auditedDimensions = OmegaDimension.All
            .Where(d => d != OmegaDimension.IndependentAudit).ToList();
        var evidenceByDim = new Dictionary<string, OmegaEvidenceItem>();
        var seed = 0;
        foreach (var d in auditedDimensions)
        {
            seed++;
            var ev = new OmegaEvidenceItem
            {
                CapabilityPk = cap.CapabilityPk,
                EvidenceType = OmegaEvidenceType.TestResult,
                Dimension = d,
                Provenance = "EXTERNAL_PROVIDER",
                Sha256 = Sha(seed),
                Uri = $"ci://run/{seed}",
                Scope = "suite",
                Producer = "ci",
                RetentionPolicy = "RELEASE_SCOPED",
                IssuedAt = DateTimeOffset.UtcNow,
                Valid = true,
                CorrelationId = "seed",
            };
            db.OmegaEvidenceItems.Add(ev);
            evidenceByDim[d] = ev;
        }
        await db.SaveChangesAsync();

        foreach (var d in auditedDimensions)
        {
            db.OmegaDimensionAssessments.Add(new OmegaDimensionAssessment
            {
                CapabilityPk = cap.CapabilityPk,
                Dimension = d,
                Outcome = OmegaOutcome.Pass,
                EvidenceRootSha256 = OmegaEvidenceRoot.Compute([evidenceByDim[d].Sha256])!,
                EvaluatedBy = "ci",
                EvaluatedAt = DateTimeOffset.UtcNow,
                CorrelationId = "seed",
            });
        }
        await db.SaveChangesAsync();

        var engagement = await svc.OpenMqsgaEngagement(new OpenMqsgaEngagementRequest
        {
            CapabilityId = "OMEGA-99",
            Auditor = "mqsga-authority",
            Scope = "FULL_2026",
        }, TestServerCallContext.Create());

        foreach (var ev in evidenceByDim.Values)
        {
            await svc.SubmitMqsgaReview(new SubmitMqsgaReviewRequest
            {
                EngagementId = engagement.EngagementId,
                EvidencePk = ev.EvidencePk,
                Outcome = MqsgaReviewOutcome.Verified,
                ReviewerSha256 = ev.Sha256,
            }, TestServerCallContext.Create());
        }

        var conclusion = await svc.ConcludeMqsgaEngagement(
            new ConcludeMqsgaEngagementRequest { EngagementId = engagement.EngagementId },
            TestServerCallContext.Create());

        conclusion.Verdict.Should().Be(MqsgaVerdict.Assured);
        conclusion.C16Recorded.Should().BeTrue();

        var c16 = await db.OmegaDimensionAssessments
            .SingleAsync(a => a.Dimension == OmegaDimension.IndependentAudit);
        c16.Outcome.Should().Be(OmegaOutcome.Pass);
        c16.EvidenceRootSha256.Should().Be(conclusion.PackageSha256);

        // The attestation verifies cryptographically; a tampered package does not.
        var attestation = await db.MqsgaAttestations.SingleAsync();
        new HmacMqsgaSigner(SignerKey, "mqsga-authority")
            .Verify(attestation.PackageSha256, attestation.Signature).Should().BeTrue();
        new HmacMqsgaSigner(SignerKey, "mqsga-authority")
            .Verify(new string('f', 64), attestation.Signature).Should().BeFalse();
    }

    [Fact]
    public async Task An_adverse_verdict_writes_c16_fail_and_drifts_a_certified_capability()
    {
        var (db, svc) = Service();
        var cap = Cap();
        cap.CurrentStatus = OmegaStatus.CertifiedProduction;
        db.OmegaCapabilities.Add(cap);
        await db.SaveChangesAsync();

        var engagement = await svc.OpenMqsgaEngagement(new OpenMqsgaEngagementRequest
        {
            CapabilityId = "OMEGA-99",
            Auditor = "mqsga-authority",
            Scope = "DRIFT_REVIEW",
        }, TestServerCallContext.Create());

        await svc.RecordMqsgaFinding(new RecordMqsgaFindingRequest
        {
            EngagementId = engagement.EngagementId,
            SubjectRef = "C07",
            Severity = MqsgaFindingSeverity.Blocker,
            Title = "Signing key stored outside HSM",
        }, TestServerCallContext.Create());

        var conclusion = await svc.ConcludeMqsgaEngagement(
            new ConcludeMqsgaEngagementRequest { EngagementId = engagement.EngagementId },
            TestServerCallContext.Create());

        conclusion.Verdict.Should().Be(MqsgaVerdict.Adverse);

        var c16 = await db.OmegaDimensionAssessments
            .SingleAsync(a => a.Dimension == OmegaDimension.IndependentAudit);
        c16.Outcome.Should().Be(OmegaOutcome.Fail);

        var drift = await db.OmegaDriftSignals
            .SingleAsync(d => d.SignalType == OmegaDriftType.AuditControlFailure);
        drift.Severity.Should().Be("CRITICAL");

        (await db.OmegaCapabilities.FirstAsync())
            .CurrentStatus.Should().Be(OmegaStatus.CertificationSuspended);
    }

    [Fact]
    public async Task C16_cannot_be_written_through_the_assessment_intake()
    {
        var (db, _) = Service();
        var omegaSvc = new OmegaCertificationGrpcService(
            db,
            new HmacOmegaSealSigner(Enumerable.Range(0, 32).Select(i => (byte)i).ToArray(), "other"),
            NullLogger<OmegaCertificationGrpcService>.Instance,
            CertificationBoundarySecurity.AllowUnauthenticated);
        db.OmegaCapabilities.Add(Cap());
        await db.SaveChangesAsync();

        var act = () => omegaSvc.RecordOmegaAssessment(new RecordOmegaAssessmentRequest
        {
            CapabilityId = "OMEGA-99",
            Dimension = OmegaDimension.IndependentAudit,
            Outcome = OmegaOutcome.Pass,
            EvidenceRootSha256 = Sha(1),
            EvaluatedBy = "ci",
        }, TestServerCallContext.Create());

        (await act.Should().ThrowAsync<RpcException>())
            .Which.Status.Detail.Should().Contain("MQSGA",
                "the assessed party may not grade its own audit");
    }

    [Fact]
    public void The_unavailable_mqsga_signer_fails_closed()
    {
        var signer = new UnavailableMqsgaSigner();
        var act = () => signer.Sign(new string('a', 64));
        act.Should().Throw<InvalidOperationException>().WithMessage("*MQSGA*");
    }

    [Fact]
    public async Task A_concluded_engagement_cannot_be_rewritten()
    {
        var (db, svc) = Service();
        db.OmegaCapabilities.Add(Cap());
        await db.SaveChangesAsync();

        var engagement = await svc.OpenMqsgaEngagement(new OpenMqsgaEngagementRequest
        {
            CapabilityId = "OMEGA-99",
            Auditor = "mqsga-authority",
            Scope = "FULL_2026",
        }, TestServerCallContext.Create());
        await svc.ConcludeMqsgaEngagement(
            new ConcludeMqsgaEngagementRequest { EngagementId = engagement.EngagementId },
            TestServerCallContext.Create());

        var act = () => svc.SubmitMqsgaReview(new SubmitMqsgaReviewRequest
        {
            EngagementId = engagement.EngagementId,
            EvidencePk = 1,
            Outcome = MqsgaReviewOutcome.Verified,
        }, TestServerCallContext.Create());

        (await act.Should().ThrowAsync<RpcException>())
            .Which.StatusCode.Should().Be(StatusCode.InvalidArgument);
    }
}
