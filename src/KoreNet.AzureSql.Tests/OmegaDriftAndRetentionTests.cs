using FluentAssertions;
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
/// Drift-detector completion surface (directive §8): evidence and attestations
/// carry expiry so certification can decay, drift intake is idempotent per open
/// signal, and producers can resolve the signals they opened.
/// </summary>
public class OmegaDriftAndRetentionTests
{
    private static readonly byte[] SignerKey =
        Enumerable.Range(0, 32).Select(i => (byte)(i + 1)).ToArray();

    private static (KoreNetSqlDbContext Db, OmegaCertificationGrpcService Svc) Service()
    {
        var options = new DbContextOptionsBuilder<KoreNetSqlDbContext>()
            .UseInMemoryDatabase($"omega-drift-{Guid.NewGuid()}")
            .Options;
        var db = new KoreNetSqlDbContext(options);
        var signer = new HmacOmegaSealSigner(SignerKey, "mqsga-auditor");
        return (db, new OmegaCertificationGrpcService(
            db, signer, NullLogger<OmegaCertificationGrpcService>.Instance,
            CertificationBoundarySecurity.AllowUnauthenticated));
    }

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

    private static SubmitOmegaEvidenceRequest Evidence(
        string evidenceType = OmegaEvidenceType.TestResult,
        string scope = "suite",
        string provenance = "EXTERNAL_PROVIDER",
        string? expiresAt = null,
        string? sha256 = null) => new()
    {
        CapabilityId = "OMEGA-99",
        EvidenceType = evidenceType,
        Provenance = provenance,
        Sha256 = sha256 ?? 1.ToString("x64"),
        Uri = "ci://run/1",
        Scope = scope,
        Producer = "ci",
        RetentionPolicy = "RELEASE_SCOPED",
        IssuedAt = DateTimeOffset.UtcNow.ToString("O"),
        ExpiresAt = expiresAt ?? string.Empty,
    };

    private static ReportOmegaDriftRequest Drift(string severity = "HIGH") => new()
    {
        CapabilityId = "OMEGA-99",
        SignalType = OmegaDriftType.SecurityVulnerability,
        Severity = severity,
        Source = "trivy-scan:repo/image",
        Detail = "CVE-0000-0001 in openssl",
    };

    [Fact]
    public async Task Evidence_without_declared_expiry_inherits_its_retention_class()
    {
        var (db, svc) = Service();
        await svc.RegisterOmegaCapability(Registration(), TestServerCallContext.Create());

        await svc.SubmitOmegaEvidence(Evidence(), TestServerCallContext.Create());
        var testResult = await db.OmegaEvidenceItems.SingleAsync();
        testResult.ExpiresAt.Should().NotBeNull("undeclared expiry can never decay");
        (testResult.ExpiresAt!.Value - testResult.IssuedAt).Should().Be(
            OmegaEvidenceRetention.CertificationHorizon);

        await svc.SubmitOmegaEvidence(
            Evidence(OmegaEvidenceType.SecurityScan, sha256: 2.ToString("x64")),
            TestServerCallContext.Create());
        var scan = await db.OmegaEvidenceItems
            .SingleAsync(e => e.EvidenceType == OmegaEvidenceType.SecurityScan);
        (scan.ExpiresAt!.Value - scan.IssuedAt).Should().Be(
            OmegaEvidenceRetention.ScanFreshness);

        await svc.SubmitOmegaEvidence(
            Evidence(OmegaEvidenceType.RuntimeHealth, sha256: 3.ToString("x64")),
            TestServerCallContext.Create());
        var health = await db.OmegaEvidenceItems
            .SingleAsync(e => e.EvidenceType == OmegaEvidenceType.RuntimeHealth);
        (health.ExpiresAt!.Value - health.IssuedAt).Should().Be(
            OmegaEvidenceRetention.ContinuousSignal);
    }

    [Fact]
    public async Task A_caller_declared_expiry_is_honoured_over_the_class_default()
    {
        var (db, svc) = Service();
        await svc.RegisterOmegaCapability(Registration(), TestServerCallContext.Create());

        var declared = DateTimeOffset.UtcNow.AddDays(7).ToString("O");
        await svc.SubmitOmegaEvidence(
            Evidence(OmegaEvidenceType.TestResult, expiresAt: declared),
            TestServerCallContext.Create());

        var item = await db.OmegaEvidenceItems.SingleAsync();
        (item.ExpiresAt!.Value - item.IssuedAt).Should().BeLessThan(
            TimeSpan.FromDays(8), "the producer attested to one week, not the 90-day default");
    }

    [Fact]
    public async Task Self_probe_evidence_expires_as_a_continuous_signal()
    {
        var options = new DbContextOptionsBuilder<KoreNetSqlDbContext>()
            .UseInMemoryDatabase($"omega-probe-retention-{Guid.NewGuid()}")
            .Options;
        await using var db = new KoreNetSqlDbContext(options);
        var cap = new OmegaCapability
        {
            CapabilityId = "OMEGA-99",
            Name = "Test Capability",
            Scope = OmegaScope.Omega,
            CertificationScope = "test scope",
            Version = "1.0.0",
            ImplementationOwner = "kore-engineering",
            ImplementedBy = "kore-engineering",
            SourceRepositories = "[\"src/Foo\"]",
            CurrentStatus = OmegaStatus.Discovered,
        };
        db.OmegaCapabilities.Add(cap);
        await db.SaveChangesAsync();

        var now = DateTimeOffset.UtcNow;
        await new OmegaProbeIngestion(db).IngestAsync(
            cap,
            new OmegaProbeIngestion.ProbeInput(
                true, new Dictionary<string, string>(), [],
                9.ToString("x64"), "omega-engine:OMEGA-99", now, "corr"),
            now, CancellationToken.None);

        var probes = await db.OmegaEvidenceItems.ToListAsync();
        probes.Should().NotBeEmpty();
        probes.Should().OnlyContain(e =>
            e.ExpiresAt == e.IssuedAt + OmegaEvidenceRetention.ContinuousSignal,
            "probe rows are superseded within hours — a day of validity is already generous");
    }

    [Fact]
    public async Task Re_reporting_an_open_signal_refreshes_instead_of_duplicating()
    {
        var (db, svc) = Service();
        await svc.RegisterOmegaCapability(Registration(), TestServerCallContext.Create());

        await svc.ReportOmegaDrift(Drift(), TestServerCallContext.Create());
        var second = await svc.ReportOmegaDrift(Drift(), TestServerCallContext.Create());

        second.Message.Should().Contain("already open");
        (await db.OmegaDriftSignals.CountAsync()).Should().Be(1,
            "a scan re-reporting the same condition must not stack duplicate rows");
    }

    [Fact]
    public async Task A_refreshed_signal_takes_the_latest_severity_and_detail()
    {
        var (db, svc) = Service();
        await svc.RegisterOmegaCapability(Registration(), TestServerCallContext.Create());

        await svc.ReportOmegaDrift(Drift("HIGH"), TestServerCallContext.Create());
        var escalated = Drift("CRITICAL");
        escalated.Detail = "now 4 unfixed critical CVEs";
        await svc.ReportOmegaDrift(escalated, TestServerCallContext.Create());

        var row = await db.OmegaDriftSignals.SingleAsync();
        row.Severity.Should().Be("CRITICAL");
        row.Detail.Should().Contain("4 unfixed");
    }

    [Fact]
    public async Task Resolution_closes_only_the_claiming_sources_signals()
    {
        var (db, svc) = Service();
        await svc.RegisterOmegaCapability(Registration(), TestServerCallContext.Create());

        await svc.ReportOmegaDrift(Drift(), TestServerCallContext.Create());
        var foreign = Drift();
        foreign.Source = "other-scanner";
        await svc.ReportOmegaDrift(foreign, TestServerCallContext.Create());

        var result = await svc.ResolveOmegaDrift(new ResolveOmegaDriftRequest
        {
            CapabilityId = "OMEGA-99",
            SignalType = OmegaDriftType.SecurityVulnerability,
            Source = "trivy-scan:repo/image",
            Resolution = "scan clean",
        }, TestServerCallContext.Create());

        result.Message.Should().Contain("resolved 1");
        var rows = await db.OmegaDriftSignals.ToListAsync();
        rows.Single(d => d.Source == "trivy-scan:repo/image").ResolvedAt.Should().NotBeNull();
        rows.Single(d => d.Source == "other-scanner").ResolvedAt.Should().BeNull(
            "one producer must never silently dismiss another producer's observations");
    }

    [Fact]
    public async Task Resolving_nothing_is_a_harmless_noop()
    {
        var (_, svc) = Service();
        await svc.RegisterOmegaCapability(Registration(), TestServerCallContext.Create());

        var result = await svc.ResolveOmegaDrift(new ResolveOmegaDriftRequest
        {
            CapabilityId = "OMEGA-99",
            Source = "trivy-scan:repo/image",
            Resolution = "scan clean",
        }, TestServerCallContext.Create());

        result.Message.Should().Contain("no open drift");
    }

    [Fact]
    public async Task An_attestation_without_declared_expiry_gets_the_reassessment_horizon()
    {
        var options = new DbContextOptionsBuilder<KoreNetSqlDbContext>()
            .UseInMemoryDatabase($"mqsga-expiry-{Guid.NewGuid()}")
            .Options;
        await using var db = new KoreNetSqlDbContext(options);
        var signer = new HmacMqsgaSigner(SignerKey, "mqsga-authority");
        var svc = new MqsgaAuditGrpcService(
            db, signer, NullLogger<MqsgaAuditGrpcService>.Instance,
            CertificationBoundarySecurity.AllowUnauthenticated);

        db.OmegaCapabilities.Add(new OmegaCapability
        {
            CapabilityId = "OMEGA-99",
            Name = "Test Capability",
            Scope = OmegaScope.Omega,
            CertificationScope = "test scope",
            Version = "1.0.0",
            ImplementationOwner = "kore-engineering",
            ImplementedBy = "kore-engineering",
            SourceRepositories = "[\"src/Foo\"]",
            CurrentStatus = OmegaStatus.Discovered,
        });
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

        var attestation = await db.MqsgaAttestations.SingleAsync();
        attestation.ExpiresAt.Should().NotBeNull(
            "immortal assurance is not assurance — an audit verdict must lapse");
        (attestation.ExpiresAt!.Value - attestation.IssuedAt).Should().Be(
            TimeSpan.FromDays(90));
    }
}
