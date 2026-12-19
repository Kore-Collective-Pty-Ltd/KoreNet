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
/// The Omega 20/20 acceptance surface that is verifiable in code (directive §17):
/// all twenty profiles, evidence-backed gates, no self-certification, drift
/// suspension, seal integrity, and the derived-status pipeline.
/// </summary>
public class OmegaCertificationTests
{
    private static readonly byte[] SignerKey =
        Enumerable.Range(0, 32).Select(i => (byte)(i + 1)).ToArray();

    private static (KoreNetSqlDbContext Db, OmegaCertificationGrpcService Svc) Service(
        string signerId = "mqsga-auditor")
    {
        var options = new DbContextOptionsBuilder<KoreNetSqlDbContext>()
            .UseInMemoryDatabase($"omega-{Guid.NewGuid()}")
            .Options;
        var db = new KoreNetSqlDbContext(options);
        var signer = new HmacOmegaSealSigner(SignerKey, signerId);
        return (db, new OmegaCertificationGrpcService(
            db, signer, NullLogger<OmegaCertificationGrpcService>.Instance,
            new CertificationBoundarySecurity(null, failClosed: false)));
    }

    private static string Sha256Of(int i) => i.ToString("x64");

    private static OmegaCapability Capability(
        string id = "OMEGA-99", string implementedBy = "kore-engineering",
        string sources = "[\"src/Foo\"]", string status = OmegaStatus.Discovered)
        => new()
        {
            CapabilityId = id,
            Name = "Test Capability",
            Scope = OmegaScope.Omega,
            CertificationScope = "test scope",
            Version = "1.0.0",
            ImplementationOwner = implementedBy,
            ImplementedBy = implementedBy,
            SourceRepositories = sources,
            CurrentStatus = status,
        };

    private static OmegaCertificationEngine.EvaluationInput Input(
        OmegaCapability cap,
        List<OmegaDimensionAssessment>? assessments = null,
        List<OmegaEvidenceItem>? evidence = null,
        List<OmegaDriftSignal>? drift = null,
        OmegaCertificationRecord? decision = null,
        OmegaSeal? seal = null)
        => new(cap,
            assessments ?? [],
            evidence ?? [],
            drift ?? [],
            decision,
            seal);

    private static List<OmegaDimensionAssessment> AllPass(string root) =>
        OmegaDimension.All.Select(d => new OmegaDimensionAssessment
        {
            Dimension = d,
            Outcome = OmegaOutcome.Pass,
            EvidenceRootSha256 = root,
            EvaluatedBy = "suite",
        }).ToList();

    // ---------- profiles ----------

    [Fact]
    public void All_twenty_omega_profiles_exist_and_are_distinct()
    {
        var profiles = OmegaSeedProfiles.Build();
        profiles.Should().HaveCount(20);
        profiles.Select(p => p.CapabilityId).Should().OnlyHaveUniqueItems();
        profiles.Select(p => p.Name).Should().OnlyHaveUniqueItems();
        // Seeded statuses are honest: discovered only where a source artefact was found.
        profiles.Should().OnlyContain(p =>
            p.CurrentStatus == OmegaStatus.Discovered
            || p.CurrentStatus == OmegaStatus.NotDiscovered);
    }

    [Fact]
    public void The_catalogue_seed_covers_all_ninety_four_entries()
    {
        var catalogue = OmegaSeedProfiles.BuildCatalogue();
        catalogue.Should().HaveCount(94,
            "the canonical OmegaCapabilityCatalogue.All() is the registry source of truth");
        catalogue.Select(p => p.CapabilityId).Should().OnlyHaveUniqueItems();
        catalogue.Should().OnlyContain(p => p.Scope == OmegaScope.Omega);
        catalogue.Should().OnlyContain(p =>
            p.CurrentStatus == OmegaStatus.Discovered
            || p.CurrentStatus == OmegaStatus.NotDiscovered);
    }

    [Fact]
    public void Default_scorecard_weights_match_the_directive_and_sum_to_one()
    {
        OmegaScorecard.Defaults.Values.Sum(v => v.Weight).Should().Be(1.0m);
        OmegaScorecard.Defaults.Keys.Should().BeEquivalentTo(
            ["IMPLEMENTATION", "INTEGRATION", "SECURITY", "FUNCTIONAL",
             "PRODUCTION_RUNTIME", "RESILIENCE", "OPERATIONAL_READINESS",
             "INDEPENDENT_AUDIT"]);
    }

    // ---------- evidence root ----------

    [Fact]
    public void Evidence_root_is_order_independent_and_empty_means_no_evidence()
    {
        var a = Sha256Of(1);
        var b = Sha256Of(2);
        OmegaEvidenceRoot.Compute([a, b]).Should().Be(OmegaEvidenceRoot.Compute([b, a]));
        OmegaEvidenceRoot.Compute([]).Should().BeNull(
            "an empty evidence set must produce no root, not an empty-pass digest");
    }

    // ---------- engine ----------

    [Fact]
    public void A_capability_with_no_assessments_is_not_certified()
    {
        var cap = Capability();
        var result = new OmegaCertificationEngine().Evaluate(
            Input(cap), new OmegaScorecard(null), "test", DateTimeOffset.UtcNow, "corr");

        result.DerivedStatus.Should().Be(OmegaStatus.Discovered);
        result.GatesPassing.Should().Be(0);
        result.Gates.Should().OnlyContain(g => g.Outcome != OmegaOutcome.Pass);
    }

    [Fact]
    public void A_pass_without_an_evidence_root_does_not_count()
    {
        var cap = Capability();
        var assessments = AllPass("root-value");
        assessments[0].EvidenceRootSha256 = null; // asserted pass over nothing
        cap.SourceRepositories = "[\"src/Foo\"]";

        var result = new OmegaCertificationEngine().Evaluate(
            Input(cap, assessments), new OmegaScorecard(null),
            "test", DateTimeOffset.UtcNow, "corr");

        result.DimensionsPassing.Should().Be(15);
        result.Gates.First(g => g.Gate == OmegaGate.Implementation)
            .Outcome.Should().Be(OmegaOutcome.Fail);
    }

    [Fact]
    public void Gates_evaluate_in_order_and_a_later_gate_is_not_evaluated_early()
    {
        var cap = Capability();
        var assessments = AllPass("root-value");
        assessments.RemoveAll(a => a.Dimension == OmegaDimension.ImplementationCompleteness);

        var result = new OmegaCertificationEngine().Evaluate(
            Input(cap, assessments), new OmegaScorecard(null),
            "test", DateTimeOffset.UtcNow, "corr");

        result.Gates.First(g => g.Gate == OmegaGate.Implementation)
            .Outcome.Should().Be(OmegaOutcome.Fail);
        result.Gates.First(g => g.Gate == OmegaGate.Integration)
            .Outcome.Should().Be(OmegaOutcome.NotEvaluated,
                "a later gate cannot pass while an earlier one has not");
    }

    [Fact]
    public void All_dimensions_passing_leaves_the_capability_pending_certification()
    {
        var cap = Capability();
        var result = new OmegaCertificationEngine().Evaluate(
            Input(cap, AllPass("root")), new OmegaScorecard(null),
            "test", DateTimeOffset.UtcNow, "corr");

        result.DimensionsPassing.Should().Be(16);
        result.GatesPassing.Should().Be(7);
        result.DerivedStatus.Should().Be(OmegaStatus.CertificationPending,
            "passing every control gate is not itself a certification — gate 8 "
            + "still requires the signed, independent decision");
    }

    [Fact]
    public void A_signed_non_self_decision_certifies()
    {
        var cap = Capability();
        cap.CapabilityPk = 5;
        var seal = new OmegaSeal
        {
            SealPk = 9,
            CapabilityPk = 5,
            Payload = "{}",
            PayloadSha256 = new string('a', 64),
            Signature = "sig",
            Algorithm = "HS256",
            Signer = "mqsga-auditor",
            IssuedAt = DateTimeOffset.UtcNow,
        };
        var record = new OmegaCertificationRecord
        {
            RecordPk = 7,
            CapabilityPk = 5,
            Decision = OmegaDecision.Certified,
            DecidedBy = "mqsga-auditor",
            ImplementedBy = "kore-engineering",
            EvidenceRootSha256 = "root",
            SealPk = 9,
            DecidedAt = DateTimeOffset.UtcNow,
        };

        var result = new OmegaCertificationEngine().Evaluate(
            Input(cap, AllPass("root"), decision: record, seal: seal),
            new OmegaScorecard(null), "test", DateTimeOffset.UtcNow, "corr");

        result.DerivedStatus.Should().Be(OmegaStatus.CertifiedProduction);
        result.GatesPassing.Should().Be(8);
    }

    [Fact]
    public void A_self_issued_certification_fails_gate_eight()
    {
        var cap = Capability();
        cap.CapabilityPk = 5;
        var record = new OmegaCertificationRecord
        {
            RecordPk = 7,
            CapabilityPk = 5,
            Decision = OmegaDecision.Certified,
            DecidedBy = "kore-engineering",
            ImplementedBy = "kore-engineering",
            EvidenceRootSha256 = "root",
            SealPk = 9,
            DecidedAt = DateTimeOffset.UtcNow,
        };
        var seal = new OmegaSeal { SealPk = 9, CapabilityPk = 5, Payload = "{}", Signer = "kore-engineering" };

        var result = new OmegaCertificationEngine().Evaluate(
            Input(cap, AllPass("root"), decision: record, seal: seal),
            new OmegaScorecard(null), "test", DateTimeOffset.UtcNow, "corr");

        result.Gates.First(g => g.Gate == OmegaGate.ProductionCertification)
            .Outcome.Should().Be(OmegaOutcome.Fail,
                "certification cannot be self-approved by the implementing agent");
        result.DerivedStatus.Should().NotBe(OmegaStatus.CertifiedProduction);
    }

    [Fact]
    public void Critical_drift_suspends_a_certified_capability()
    {
        var cap = Capability(status: OmegaStatus.CertifiedProduction);
        var drift = new OmegaDriftSignal
        {
            SignalType = OmegaDriftType.SecurityVulnerability,
            Severity = "CRITICAL",
            Source = "scanner",
        };
        var record = new OmegaCertificationRecord
        {
            Decision = OmegaDecision.Certified,
            DecidedBy = "mqsga-auditor",
            ImplementedBy = "kore-engineering",
            EvidenceRootSha256 = "root",
        };

        var result = new OmegaCertificationEngine().Evaluate(
            Input(cap, AllPass("root"), drift: [drift], decision: record),
            new OmegaScorecard(null), "test", DateTimeOffset.UtcNow, "corr");

        result.DerivedStatus.Should().Be(OmegaStatus.CertificationSuspended,
            "a certified capability loses its verified status when critical "
            + "evidence becomes invalid");
    }

    [Fact]
    public void A_revoked_decision_stands_regardless_of_passing_gates()
    {
        var cap = Capability(status: OmegaStatus.CertifiedProduction);
        var record = new OmegaCertificationRecord
        {
            Decision = OmegaDecision.Revoked,
            DecidedBy = "mqsga-auditor",
            ImplementedBy = "kore-engineering",
            EvidenceRootSha256 = "root",
        };

        var result = new OmegaCertificationEngine().Evaluate(
            Input(cap, AllPass("root"), decision: record),
            new OmegaScorecard(null), "test", DateTimeOffset.UtcNow, "corr");

        result.DerivedStatus.Should().Be(OmegaStatus.CertificationRevoked);
    }

    // ---------- seal ----------

    [Fact]
    public void A_seal_verifies_and_a_tampered_payload_does_not()
    {
        var signer = new HmacOmegaSealSigner(SignerKey, "mqsga-auditor");
        var service = new OmegaSealService(signer);
        var cap = Capability();

        var seal = service.Issue(cap,
            new Dictionary<string, string> { ["G1"] = "PASS" },
            new string('b', 64), OmegaDecision.Certified,
            "GB07:abc123", DateTimeOffset.UtcNow, null, "corr");

        service.Verify(seal).Should().BeNull();

        seal.Payload = seal.Payload.Replace("PASS", "FAIL");
        service.Verify(seal).Should().Contain("digest mismatch",
            "the seal proves the recorded package was not altered");
    }

    [Fact]
    public void The_unavailable_signer_fails_closed()
    {
        var signer = new UnavailableOmegaSealSigner();
        var act = () => signer.Sign(new string('a', 64));
        act.Should().Throw<InvalidOperationException>()
            .WithMessage("*signing key*");
        signer.Verify("x", "y").Should().BeFalse();
    }

    [Fact]
    public void A_short_signing_key_is_refused()
    {
        var act = () => new HmacOmegaSealSigner(new byte[16], "weak");
        act.Should().Throw<ArgumentException>();
    }

    // ---------- service boundary ----------

    [Fact]
    public async Task Seeding_registers_all_catalogue_profiles_and_the_matrix_shows_zero_certified()
    {
        var (db, svc) = Service();
        var runner = new OmegaEvaluationRunner(db);
        (await runner.EnsureSeededAsync("test-seed", CancellationToken.None))
            .Should().Be(95,
                "twenty hand-seeded Omega profiles, the ABIF connector and the " +
                "74 catalogue entries not already covered by the profiles " +
                "(OMEGA-01..OMEGA-20 overlap and are skipped)");
        await db.SaveChangesAsync();

        var matrix = await svc.GetOmegaMatrix(new OmegaMatrixRequest(), TestServerCallContext.Create());
        matrix.TotalCount.Should().Be(94,
            "the OMEGA matrix counts the full canonical catalogue — " +
            "the twenty profiles plus the directive-numbered, functional and " +
            "advanced entries; ABIF connectors live under their own scope");
        var abif = await svc.GetOmegaMatrix(
            new OmegaMatrixRequest { Scope = OmegaScope.Abif }, TestServerCallContext.Create());
        abif.TotalCount.Should().Be(1);
        abif.Rows.Single().CapabilityId.Should().Be("ABIF-FNB");
        matrix.CertifiedCount.Should().Be(0,
            "the global count cannot show 20/20 unless all 20 qualify");
        matrix.Rows.Should().OnlyContain(r =>
            r.CurrentStatus == OmegaStatus.Discovered
            || r.CurrentStatus == OmegaStatus.NotDiscovered);
    }

    [Fact]
    public async Task Evidence_without_a_location_is_rejected()
    {
        var (_, svc) = Service();
        await svc.RegisterOmegaCapability(Registration(), TestServerCallContext.Create());

        var act = () => svc.SubmitOmegaEvidence(new SubmitOmegaEvidenceRequest
        {
            CapabilityId = "OMEGA-99",
            EvidenceType = OmegaEvidenceType.TestResult,
            Provenance = "INTERNAL_GENERATED",
            Sha256 = Sha256Of(1),
            Scope = "suite",
            Producer = "ci",
            RetentionPolicy = "RETAIN_7Y",
            IssuedAt = DateTimeOffset.UtcNow.ToString("O"),
        }, TestServerCallContext.Create());

        (await act.Should().ThrowAsync<RpcException>())
            .Which.StatusCode.Should().Be(StatusCode.InvalidArgument);
    }

    [Fact]
    public async Task A_pass_assessment_without_an_evidence_root_is_rejected()
    {
        var (_, svc) = Service();
        await svc.RegisterOmegaCapability(Registration(), TestServerCallContext.Create());

        var act = () => svc.RecordOmegaAssessment(new RecordOmegaAssessmentRequest
        {
            CapabilityId = "OMEGA-99",
            Dimension = OmegaDimension.FunctionalTesting,
            Outcome = OmegaOutcome.Pass,
            EvaluatedBy = "ci",
        }, TestServerCallContext.Create());

        (await act.Should().ThrowAsync<RpcException>())
            .Which.StatusCode.Should().Be(StatusCode.InvalidArgument);
    }

    [Fact]
    public async Task Evaluation_records_missing_requirements_as_remediation_work_items()
    {
        var (db, svc) = Service();
        await svc.RegisterOmegaCapability(Registration(), TestServerCallContext.Create());

        var eval = await svc.EvaluateOmegaCapability(new EvaluateOmegaRequest
        {
            CapabilityId = "OMEGA-99",
            EvaluatedBy = "ci",
        }, TestServerCallContext.Create());

        // A registered capability with sources but no assessments stays at
        // DISCOVERED — nothing has demonstrated it is implemented.
        eval.PreviousStatus.Should().Be(OmegaStatus.Discovered);
        eval.DerivedStatus.Should().Be(OmegaStatus.Discovered);
        eval.FailedRequirements.Should().HaveCount(17,
            "the sixteen unassessed dimensions plus the first gate that fails on them");
        eval.Gates.Should().HaveCount(8);

        var items = await db.OmegaRemediationWorkItems.ToListAsync();
        items.Should().HaveCount(17,
            "every failed requirement becomes a work item");
        items.Should().OnlyContain(i => i.Status == OmegaWorkItemStatus.Open);

        // Re-evaluation does not duplicate open items.
        await svc.EvaluateOmegaCapability(new EvaluateOmegaRequest
        {
            CapabilityId = "OMEGA-99",
        }, TestServerCallContext.Create());
        (await db.OmegaRemediationWorkItems.CountAsync())
            .Should().Be(items.Count);
    }

    [Fact]
    public async Task Reevaluation_marks_work_items_verified_once_their_requirement_passes()
    {
        var (db, svc) = Service();
        await svc.RegisterOmegaCapability(Registration(), TestServerCallContext.Create());
        await svc.EvaluateOmegaCapability(new EvaluateOmegaRequest
        {
            CapabilityId = "OMEGA-99",
        }, TestServerCallContext.Create());

        (await db.OmegaRemediationWorkItems.CountAsync()).Should().Be(17);

        var digest = Sha256Of(7);
        await svc.SubmitOmegaEvidence(new SubmitOmegaEvidenceRequest
        {
            CapabilityId = "OMEGA-99",
            EvidenceType = OmegaEvidenceType.TestResult,
            Provenance = "EXTERNAL_PROVIDER",
            Sha256 = digest,
            Uri = "ci://run/verify",
            Scope = "implementation suite",
            Producer = "ci-pipeline",
            RetentionPolicy = "RELEASE_SCOPED",
            IssuedAt = DateTimeOffset.UtcNow.ToString("O"),
        }, TestServerCallContext.Create());

        var root = OmegaEvidenceRoot.Compute([digest])!;
        foreach (var d in new[] { OmegaDimension.ImplementationCompleteness, OmegaDimension.SourceCodeIntegrity })
        {
            await svc.RecordOmegaAssessment(new RecordOmegaAssessmentRequest
            {
                CapabilityId = "OMEGA-99",
                Dimension = d,
                Outcome = OmegaOutcome.Pass,
                EvidenceRootSha256 = root,
                EvaluatedBy = "ci",
            }, TestServerCallContext.Create());
        }

        await svc.EvaluateOmegaCapability(new EvaluateOmegaRequest
        {
            CapabilityId = "OMEGA-99",
        }, TestServerCallContext.Create());

        var items = await db.OmegaRemediationWorkItems.ToListAsync();
        var verified = items.Where(i => i.Status == OmegaWorkItemStatus.Verified).ToList();
        verified.Should().NotBeEmpty("requirements that now pass resolve their work items");
        verified.Should().OnlyContain(i =>
            i.FailureRef == OmegaDimension.ImplementationCompleteness
            || i.FailureRef == OmegaDimension.SourceCodeIntegrity
            || i.FailureRef == "G1",
            "only requirements that started passing may be auto-verified — "
            + "C01/C02 directly, and gate G1 whose required dimensions they satisfy");
        verified.Should().OnlyContain(i => i.Detail != null && i.Detail.Contains("auto-verified"));
        items.Count(i => i.Status == OmegaWorkItemStatus.Open)
            .Should().BeLessThan(17, "verified items leave the OPEN backlog");

        // No duplicates are created for requirements that remain open.
        var openRefs = items.Where(i => i.Status == OmegaWorkItemStatus.Open)
            .Select(i => (i.FailureRef, i.Component)).ToList();
        openRefs.Should().OnlyHaveUniqueItems();
    }

    [Fact]
    public async Task The_full_pipeline_certifies_only_through_gates_and_a_signed_decision()
    {
        var (db, svc) = Service();
        await svc.RegisterOmegaCapability(Registration(), TestServerCallContext.Create());

        var digest = Sha256Of(1);
        await svc.SubmitOmegaEvidence(new SubmitOmegaEvidenceRequest
        {
            CapabilityId = "OMEGA-99",
            EvidenceType = OmegaEvidenceType.TestResult,
            Provenance = "EXTERNAL_PROVIDER",
            Sha256 = digest,
            Uri = "ci://run/123",
            Scope = "functional suite",
            Producer = "ci-pipeline",
            RetentionPolicy = "RELEASE_SCOPED",
            IssuedAt = DateTimeOffset.UtcNow.ToString("O"),
        }, TestServerCallContext.Create());

        var root = OmegaEvidenceRoot.Compute([digest])!;
        var registered = await db.OmegaCapabilities.SingleAsync();
        foreach (var d in OmegaDimension.All.Where(d => d != OmegaDimension.IndependentAudit))
        {
            await svc.RecordOmegaAssessment(new RecordOmegaAssessmentRequest
            {
                CapabilityId = "OMEGA-99",
                Dimension = d,
                Outcome = OmegaOutcome.Pass,
                EvidenceRootSha256 = root,
                EvaluatedBy = "ci",
            }, TestServerCallContext.Create());
        }

        // C16 is writable only by the MQSGA conclusion path — the boundary
        // correctly refuses it on RecordOmegaAssessment. This models what
        // ConcludeMqsgaEngagement persists after an assured audit.
        db.OmegaDimensionAssessments.Add(new OmegaDimensionAssessment
        {
            CapabilityPk = registered.CapabilityPk,
            Dimension = OmegaDimension.IndependentAudit,
            Outcome = OmegaOutcome.Pass,
            EvidenceRootSha256 = root,
            EvaluatedBy = "mqsga-authority",
            EvaluatedAt = DateTimeOffset.UtcNow,
            CorrelationId = "mqsga-engagement",
        });
        await db.SaveChangesAsync();

        var eval = await svc.EvaluateOmegaCapability(new EvaluateOmegaRequest
        {
            CapabilityId = "OMEGA-99",
        }, TestServerCallContext.Create());
        eval.DerivedStatus.Should().Be(OmegaStatus.CertificationPending);
        eval.GatesPassing.Should().Be(7);

        // Self-certification is refused outright.
        var selfCert = () => svc.RecordOmegaDecision(new RecordOmegaDecisionRequest
        {
            CapabilityId = "OMEGA-99",
            Decision = OmegaDecision.Certified,
            DecidedBy = "kore-engineering",
        }, TestServerCallContext.Create());
        (await selfCert.Should().ThrowAsync<RpcException>())
            .Which.StatusCode.Should().Be(StatusCode.InvalidArgument);

        // The authorised, independent signer certifies.
        var decision = await svc.RecordOmegaDecision(new RecordOmegaDecisionRequest
        {
            CapabilityId = "OMEGA-99",
            Decision = OmegaDecision.Certified,
            DecidedBy = "mqsga-auditor",
            AnchorReference = "GB07:test-anchor",
        }, TestServerCallContext.Create());

        decision.Success.Should().BeTrue();
        decision.SealPk.Should().BeGreaterThan(0);

        var cap = await db.OmegaCapabilities.SingleAsync();
        cap.CurrentStatus.Should().Be(OmegaStatus.CertifiedProduction);

        var seal = await svc.GetOmegaSeal(
            new GetOmegaSealRequest { CapabilityId = "OMEGA-99" },
            TestServerCallContext.Create());
        seal.Signer.Should().Be("mqsga-auditor");
        seal.PayloadSha256.Should().HaveLength(64);
        new OmegaSealService(new HmacOmegaSealSigner(SignerKey, "mqsga-auditor"))
            .Verify(await db.OmegaSeals.SingleAsync()).Should().BeNull();

        var matrix = await svc.GetOmegaMatrix(new OmegaMatrixRequest(), TestServerCallContext.Create());
        matrix.CertifiedCount.Should().Be(1);
    }

    [Fact]
    public async Task Certification_is_refused_when_a_mandatory_gate_has_not_passed()
    {
        var (_, svc) = Service();
        await svc.RegisterOmegaCapability(Registration(), TestServerCallContext.Create());

        var decision = await svc.RecordOmegaDecision(new RecordOmegaDecisionRequest
        {
            CapabilityId = "OMEGA-99",
            Decision = OmegaDecision.Certified,
            DecidedBy = "mqsga-auditor",
        }, TestServerCallContext.Create());

        decision.Success.Should().BeFalse(
            "a certification decision cannot outrun its evidence");
        decision.Message.Should().Contain("G1");
    }

    [Fact]
    public async Task Critical_drift_suspends_certification_through_the_boundary()
    {
        var (db, svc) = Service();
        await svc.RegisterOmegaCapability(Registration(), TestServerCallContext.Create());

        var cap = await db.OmegaCapabilities.SingleAsync();
        cap.CurrentStatus = OmegaStatus.CertifiedProduction;
        db.OmegaCertificationRecords.Add(new OmegaCertificationRecord
        {
            CapabilityPk = cap.CapabilityPk,
            Decision = OmegaDecision.Certified,
            DecidedBy = "mqsga-auditor",
            ImplementedBy = cap.ImplementedBy,
            EvidenceRootSha256 = new string('e', 64),
            DecidedAt = DateTimeOffset.UtcNow,
            CorrelationId = "setup",
        });
        await db.SaveChangesAsync();

        var res = await svc.ReportOmegaDrift(new ReportOmegaDriftRequest
        {
            CapabilityId = "OMEGA-99",
            SignalType = OmegaDriftType.SecurityVulnerability,
            Severity = "CRITICAL",
            Source = "sentinel",
        }, TestServerCallContext.Create());

        res.Success.Should().BeTrue();
        (await db.OmegaCapabilities.SingleAsync())
            .CurrentStatus.Should().Be(OmegaStatus.CertificationSuspended);
    }

    // ---------- probe ingestion (the capability self-verification bridge) ----------

    [Fact]
    public async Task A_passing_probe_records_committed_evidence_and_advances_the_capability()
    {
        var (db, svc) = Service();
        await svc.RegisterOmegaCapability(Registration(), TestServerCallContext.Create());

        var digest = Sha256Of(7);
        var eval = await svc.SubmitOmegaProbe(new SubmitOmegaProbeRequest
        {
            CapabilityId = "OMEGA-99",
            Operational = true,
            EvidenceDigest = digest,
            Producer = "omega-engine:OMEGA-99",
            IssuedAt = DateTimeOffset.UtcNow.ToString("O"),
            DataPoints = { ["probe_case"] = "admit" },
        }, TestServerCallContext.Create());

        // The probe's digest becomes one committed evidence item, provenance
        // honestly marked INTERNAL_GENERATED with self-probe scope.
        var evidence = await db.OmegaEvidenceItems.SingleAsync();
        evidence.EvidenceType.Should().Be(OmegaEvidenceType.TestResult);
        evidence.Provenance.Should().Be("INTERNAL_GENERATED");
        evidence.Sha256.Should().Be(digest);
        evidence.Uri.Should().Be("omega-engine://probe/OMEGA-99");
        evidence.Scope.Should().Be("self-probe");

        // C01 and C09 stand on the probe digest.
        var assessments = await db.OmegaDimensionAssessments.ToListAsync();
        assessments.Should().HaveCount(2);
        assessments.Should().OnlyContain(a =>
            a.Outcome == OmegaOutcome.Pass && a.EvidenceRootSha256 == digest);

        // Two dimensions of sixteen pass: partially implemented, and nothing
        // more — probe evidence cannot move a capability to production.
        eval.DimensionsPassing.Should().Be(2);
        eval.DerivedStatus.Should().Be(OmegaStatus.PartiallyImplemented);
        eval.DerivedStatus.Should().NotBe(OmegaStatus.CertifiedProduction);
    }

    [Fact]
    public async Task A_failing_probe_marks_the_capability_for_remediation()
    {
        var (db, svc) = Service();
        await svc.RegisterOmegaCapability(Registration(), TestServerCallContext.Create());

        var eval = await svc.SubmitOmegaProbe(new SubmitOmegaProbeRequest
        {
            CapabilityId = "OMEGA-99",
            Operational = false,
            EvidenceDigest = Sha256Of(9),
            Producer = "omega-engine:OMEGA-99",
            IssuedAt = DateTimeOffset.UtcNow.ToString("O"),
            Findings = { "invariant violated: delegation overreach admitted" },
        }, TestServerCallContext.Create());

        eval.DerivedStatus.Should().Be(OmegaStatus.RemediationRequired);
        var assessments = await db.OmegaDimensionAssessments.ToListAsync();
        assessments.Should().OnlyContain(a => a.Outcome == OmegaOutcome.Fail);
        (await db.OmegaRemediationWorkItems.CountAsync())
            .Should().BeGreaterThan(0, "a failed probe produces remediation work");
    }

    [Fact]
    public async Task A_probe_without_a_committed_digest_is_rejected()
    {
        var (_, svc) = Service();
        await svc.RegisterOmegaCapability(Registration(), TestServerCallContext.Create());

        var act = () => svc.SubmitOmegaProbe(new SubmitOmegaProbeRequest
        {
            CapabilityId = "OMEGA-99",
            Operational = true,
            Producer = "omega-engine:OMEGA-99",
            IssuedAt = DateTimeOffset.UtcNow.ToString("O"),
        }, TestServerCallContext.Create());

        (await act.Should().ThrowAsync<RpcException>())
            .Which.StatusCode.Should().Be(StatusCode.InvalidArgument);
    }

    // ---------- ABIF connector certification (directive §14) ----------

    [Fact]
    public void Abif_profiles_seed_only_discovered_connectors()
    {
        var profiles = OmegaSeedProfiles.BuildAbif();
        profiles.Should().OnlyContain(p => p.Scope == OmegaScope.Abif,
            "ABIF connectors must not inflate the OMEGA 20/20 count");
        profiles.Select(p => p.CapabilityId).Should().Contain("ABIF-FNB");
        profiles.Should().OnlyContain(p => p.CurrentStatus == OmegaStatus.Discovered);
    }

    [Fact]
    public async Task Abif_evidence_without_a_declared_scope_is_rejected()
    {
        var (_, svc) = Service();
        await svc.RegisterOmegaCapability(AbifRegistration(), TestServerCallContext.Create());

        var act = () => svc.SubmitOmegaEvidence(new SubmitOmegaEvidenceRequest
        {
            CapabilityId = "ABIF-TEST",
            EvidenceType = OmegaEvidenceType.IntegrationTest,
            Provenance = "EXTERNAL_PROVIDER",
            Sha256 = Sha256Of(3),
            Uri = "ci://adapter/1",
            Scope = "staging",
            Producer = "ci",
            RetentionPolicy = "RELEASE_SCOPED",
            IssuedAt = DateTimeOffset.UtcNow.ToString("O"),
        }, TestServerCallContext.Create());

        (await act.Should().ThrowAsync<RpcException>())
            .Which.StatusCode.Should().Be(StatusCode.InvalidArgument);
    }

    [Fact]
    public async Task Sandbox_evidence_cannot_verify_a_live_abif_connector()
    {
        var (_, svc) = Service();
        await svc.RegisterOmegaCapability(AbifRegistration(), TestServerCallContext.Create());

        // Sandbox adapter success is real evidence — just never production.
        await svc.SubmitOmegaEvidence(new SubmitOmegaEvidenceRequest
        {
            CapabilityId = "ABIF-TEST",
            EvidenceType = OmegaEvidenceType.IntegrationTest,
            Provenance = "EXTERNAL_PROVIDER",
            Sha256 = Sha256Of(4),
            Uri = "sandbox://fnb/adapter-run",
            Scope = "SANDBOX",
            Producer = "fnb-adapter",
            RetentionPolicy = "RELEASE_SCOPED",
            IssuedAt = DateTimeOffset.UtcNow.ToString("O"),
        }, TestServerCallContext.Create());

        var act = () => svc.RecordOmegaAssessment(new RecordOmegaAssessmentRequest
        {
            CapabilityId = "ABIF-TEST",
            Dimension = OmegaDimension.RuntimeVerification,
            Outcome = OmegaOutcome.Pass,
            EvidenceRootSha256 = OmegaEvidenceRoot.Compute([Sha256Of(4)]),
            EvaluatedBy = "ci",
        }, TestServerCallContext.Create());

        (await act.Should().ThrowAsync<RpcException>())
            .Which.StatusCode.Should().Be(StatusCode.InvalidArgument);
    }

    [Fact]
    public async Task Production_scoped_external_evidence_can_verify_abif_runtime()
    {
        var (_, svc) = Service();
        await svc.RegisterOmegaCapability(AbifRegistration(), TestServerCallContext.Create());

        await svc.SubmitOmegaEvidence(new SubmitOmegaEvidenceRequest
        {
            CapabilityId = "ABIF-TEST",
            EvidenceType = OmegaEvidenceType.RuntimeHealth,
            Provenance = "EXTERNAL_BANK",
            Sha256 = Sha256Of(5),
            Uri = "prod://fnb/connectivity-check",
            Scope = "PRODUCTION",
            Producer = "fnb-connectivity-probe",
            RetentionPolicy = "RETAIN_7Y",
            IssuedAt = DateTimeOffset.UtcNow.ToString("O"),
        }, TestServerCallContext.Create());

        var res = await svc.RecordOmegaAssessment(new RecordOmegaAssessmentRequest
        {
            CapabilityId = "ABIF-TEST",
            Dimension = OmegaDimension.RuntimeVerification,
            Outcome = OmegaOutcome.Pass,
            EvidenceRootSha256 = OmegaEvidenceRoot.Compute([Sha256Of(5)]),
            EvaluatedBy = "ops",
        }, TestServerCallContext.Create());

        res.Success.Should().BeTrue();
    }

    [Fact]
    public async Task Internally_generated_production_evidence_does_not_verify_abif_runtime()
    {
        var (_, svc) = Service();
        await svc.RegisterOmegaCapability(AbifRegistration(), TestServerCallContext.Create());

        // Even PRODUCTION-scoped, internally generated evidence cannot prove a
        // live external bank connection — the §14 rule, directly.
        await svc.SubmitOmegaEvidence(new SubmitOmegaEvidenceRequest
        {
            CapabilityId = "ABIF-TEST",
            EvidenceType = OmegaEvidenceType.RuntimeHealth,
            Provenance = "INTERNAL_GENERATED",
            Sha256 = Sha256Of(6),
            Uri = "omega://self-check",
            Scope = "PRODUCTION",
            Producer = "self-check",
            RetentionPolicy = "RETAIN_7Y",
            IssuedAt = DateTimeOffset.UtcNow.ToString("O"),
        }, TestServerCallContext.Create());

        var act = () => svc.RecordOmegaAssessment(new RecordOmegaAssessmentRequest
        {
            CapabilityId = "ABIF-TEST",
            Dimension = OmegaDimension.RuntimeVerification,
            Outcome = OmegaOutcome.Pass,
            EvidenceRootSha256 = OmegaEvidenceRoot.Compute([Sha256Of(6)]),
            EvaluatedBy = "ops",
        }, TestServerCallContext.Create());

        (await act.Should().ThrowAsync<RpcException>())
            .Which.StatusCode.Should().Be(StatusCode.InvalidArgument);
    }

    private static RegisterOmegaCapabilityRequest AbifRegistration() => new()
    {
        CapabilityId = "ABIF-TEST",
        Name = "Test Connector",
        Scope = OmegaScope.Abif,
        CertificationScope = "connector",
        Version = "1.0.0",
        ImplementationOwner = "kore-payments",
        ImplementedBy = "kore-payments",
        SourceRepositories = "[\"src/KoreNet.Banking.FNB\"]",
    };

    private static RegisterOmegaCapabilityRequest Registration() => new()
    {
        CapabilityId = "OMEGA-99",
        Name = "Test Capability",
        Scope = OmegaScope.Omega,
        CertificationScope = "test scope",
        Version = "1.0.0",
        ImplementationOwner = "kore-engineering",
        ImplementedBy = "kore-engineering",
        SourceRepositories = "[\"src/Foo\"]",
    };
}
