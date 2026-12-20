using System.Globalization;
using System.Security.Cryptography;
using System.Text;
using FluentAssertions;
using Grpc.Core;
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

/// <summary>F01: unauthenticated certification/audit mutations are rejected; reads stay open.</summary>
public class CertificationBoundarySecurityTests
{
    private static readonly byte[] CallerKey = Enumerable.Range(0, 32).Select(i => (byte)(i + 20)).ToArray();
    private static readonly byte[] WrongKey = Enumerable.Range(0, 32).Select(i => (byte)(i + 90)).ToArray();

    private static CertificationBoundaryRoleMap Roles(
        IEnumerable<string>? certifiers = null,
        IEnumerable<string>? auditors = null) =>
        new(
            evidenceProducers: ["evidence-producer"],
            assessors: ["assessor"],
            certifiers: certifiers ?? ["certifier"],
            auditors: auditors ?? ["auditor"]);

    private static CertificationBoundarySecurity SecureSecurity(
        CertificationBoundaryRoleMap? roles = null,
        bool failClosed = false,
        byte[]? key = null) =>
        new(key ?? CallerKey, failClosed, roles ?? Roles());

    private static (KoreNetSqlDbContext Db, OmegaCertificationGrpcService Omega, MqsgaAuditGrpcService Mqsga)
        Services(CertificationBoundarySecurity security)
    {
        var options = new DbContextOptionsBuilder<KoreNetSqlDbContext>()
            .UseInMemoryDatabase($"boundary-{Guid.NewGuid()}")
            .Options;
        var db = new KoreNetSqlDbContext(options);
        return (db,
            new OmegaCertificationGrpcService(
                db,
                new HmacOmegaSealSigner(CallerKey, "certification-signer"),
                NullLogger<OmegaCertificationGrpcService>.Instance,
                security),
            new MqsgaAuditGrpcService(
                db,
                new HmacMqsgaSigner(CallerKey, "audit-signer"),
                NullLogger<MqsgaAuditGrpcService>.Instance,
                security));
    }

    private static ServerCallContext SignedContext(
        string caller,
        byte[]? key = null,
        string? timestamp = null,
        string nonce = "test-nonce-000000001")
    {
        timestamp ??= DateTimeOffset.UtcNow.ToString("O", CultureInfo.InvariantCulture);
        var payload = Encoding.UTF8.GetBytes(caller + timestamp + nonce);
        var proof = Convert.ToHexString(HMACSHA256.HashData(key ?? CallerKey, payload)).ToLowerInvariant();
        var metadata = new Metadata();
        metadata.Add(CertificationBoundarySecurity.CallerHeader, caller);
        metadata.Add(CertificationBoundarySecurity.TimestampHeader, timestamp);
        metadata.Add(CertificationBoundarySecurity.NonceHeader, nonce);
        metadata.Add(CertificationBoundarySecurity.ProofHeader, proof);
        return TestServerCallContext.Create(metadata);
    }

    private static async Task SeedCapabilityAsync(KoreNetSqlDbContext db)
    {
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
    }

    private static SubmitOmegaEvidenceRequest EvidenceRequest() => new()
    {
        CapabilityId = "OMEGA-99",
        EvidenceType = OmegaEvidenceType.TestResult,
        Dimension = OmegaDimension.FunctionalTesting,
        Provenance = "EXTERNAL_PROVIDER",
        Sha256 = new string('a', 64),
        Uri = "ci://evidence/1",
        Scope = "suite",
        Producer = "producer-service",
        RetentionPolicy = "RELEASE_SCOPED",
        IssuedAt = DateTimeOffset.UtcNow.ToString("O", CultureInfo.InvariantCulture),
    };

    [Fact]
    public async Task Unauthenticated_mutation_is_rejected()
    {
        var (db, omega, _) = Services(SecureSecurity());
        await SeedCapabilityAsync(db);

        var act = () => omega.SubmitOmegaEvidence(
            EvidenceRequest(), TestServerCallContext.Create());

        (await act.Should().ThrowAsync<RpcException>())
            .Which.StatusCode.Should().Be(StatusCode.Unauthenticated);
    }

    [Fact]
    public async Task Production_mutation_fails_closed_when_the_hmac_key_is_unset()
    {
        var security = new CertificationBoundarySecurity(
            callerHmacKey: null, failClosed: true, roleMap: Roles());
        var (db, omega, _) = Services(security);
        await SeedCapabilityAsync(db);

        var act = () => omega.SubmitOmegaEvidence(
            EvidenceRequest(), TestServerCallContext.Create());

        (await act.Should().ThrowAsync<RpcException>())
            .Which.StatusCode.Should().Be(StatusCode.Unauthenticated);
    }

    [Fact]
    public async Task A_valid_signed_evidence_producer_caller_is_accepted()
    {
        var (db, omega, _) = Services(SecureSecurity());
        await SeedCapabilityAsync(db);

        var response = await omega.SubmitOmegaEvidence(
            EvidenceRequest(), SignedContext("evidence-producer"));

        response.Success.Should().BeTrue();
        (await db.OmegaEvidenceItems.CountAsync()).Should().Be(1);
    }

    [Fact]
    public async Task A_proof_signed_with_the_wrong_key_is_rejected()
    {
        var (db, omega, _) = Services(SecureSecurity());
        await SeedCapabilityAsync(db);

        var act = () => omega.SubmitOmegaEvidence(
            EvidenceRequest(), SignedContext("evidence-producer", key: WrongKey));

        (await act.Should().ThrowAsync<RpcException>())
            .Which.StatusCode.Should().Be(StatusCode.Unauthenticated);
    }

    [Fact]
    public async Task A_stale_caller_timestamp_is_rejected()
    {
        var (db, omega, _) = Services(SecureSecurity());
        await SeedCapabilityAsync(db);
        var stale = DateTimeOffset.UtcNow.AddMinutes(-6).ToString("O", CultureInfo.InvariantCulture);

        var act = () => omega.SubmitOmegaEvidence(
            EvidenceRequest(), SignedContext("evidence-producer", timestamp: stale));

        (await act.Should().ThrowAsync<RpcException>())
            .Which.StatusCode.Should().Be(StatusCode.Unauthenticated);
    }

    [Fact]
    public async Task Certifier_and_auditor_roles_are_separate()
    {
        var (_, omega, mqsga) = Services(SecureSecurity());

        var certifierOpeningAudit = () => mqsga.OpenMqsgaEngagement(
            new OpenMqsgaEngagementRequest
            {
                CapabilityId = "OMEGA-99",
                Auditor = "certifier",
                Scope = "FULL_2026",
            }, SignedContext("certifier"));
        (await certifierOpeningAudit.Should().ThrowAsync<RpcException>())
            .Which.StatusCode.Should().Be(StatusCode.PermissionDenied);

        var auditorCertifying = () => omega.RecordOmegaDecision(
            new RecordOmegaDecisionRequest
            {
                CapabilityId = "OMEGA-99",
                Decision = OmegaDecision.Rejected,
                DecidedBy = "auditor",
            }, SignedContext("auditor"));
        (await auditorCertifying.Should().ThrowAsync<RpcException>())
            .Which.StatusCode.Should().Be(StatusCode.PermissionDenied);
    }

    [Fact]
    public async Task Overlapping_certifier_and_auditor_configuration_fails_closed()
    {
        var overlapping = Roles(certifiers: ["shared-authority"], auditors: ["shared-authority"]);
        var (_, omega, _) = Services(SecureSecurity(overlapping));

        var act = () => omega.RecordOmegaDecision(
            new RecordOmegaDecisionRequest
            {
                CapabilityId = "OMEGA-99",
                Decision = OmegaDecision.Rejected,
                DecidedBy = "shared-authority",
            }, SignedContext("shared-authority"));

        (await act.Should().ThrowAsync<RpcException>())
            .Which.StatusCode.Should().Be(StatusCode.PermissionDenied);
    }

    [Fact]
    public async Task A_certifier_cannot_assert_a_different_decider_identity()
    {
        var (db, omega, _) = Services(SecureSecurity());
        await SeedCapabilityAsync(db);

        var act = () => omega.RecordOmegaDecision(
            new RecordOmegaDecisionRequest
            {
                CapabilityId = "OMEGA-99",
                Decision = OmegaDecision.Rejected,
                DecidedBy = "somebody-else",
            }, SignedContext("certifier"));

        (await act.Should().ThrowAsync<RpcException>())
            .Which.StatusCode.Should().Be(StatusCode.PermissionDenied);
    }

    [Fact]
    public async Task Reads_remain_available_without_a_caller_proof()
    {
        var (_, omega, mqsga) = Services(SecureSecurity());

        var matrix = await omega.GetOmegaMatrix(new OmegaMatrixRequest(), TestServerCallContext.Create());
        var findings = await mqsga.ListMqsgaFindings(
            new ListMqsgaFindingsRequest(), TestServerCallContext.Create());

        matrix.TotalCount.Should().Be(0);
        findings.Items.Should().BeEmpty();
    }

    [Fact]
    public void A_self_asserted_caller_header_without_valid_proof_is_not_trusted()
    {
        var security = SecureSecurity();
        var metadata = new Metadata();
        metadata.Add(CertificationBoundarySecurity.CallerHeader, "forged-certifier");

        security.ResolveCaller(TestServerCallContext.Create(metadata))
            .Should().Be(new CertificationCaller("korenet-certification-service", false));
        security.ResolveCaller(SignedContext("certifier"))
            .Should().Be(new CertificationCaller("certifier", true));
    }

    [Fact]
    public void Role_configuration_loads_from_the_json_environment_contract()
    {
        var security = CertificationBoundarySecurity.FromEnvironment(
            "Production",
            name => name switch
            {
                CertificationBoundarySecurity.HmacKeyEnvironmentVariable =>
                    Convert.ToBase64String(CallerKey),
                CertificationBoundarySecurity.RoleMapEnvironmentVariable =>
                    "{\"evidenceProducers\":[\"evidence-producer\"],\"assessors\":[\"assessor\"],\"certifiers\":[\"certifier\"],\"auditors\":[\"auditor\"]}",
                _ => null,
            });

        security.HmacKeyConfigured.Should().BeTrue();
        security.RequireRole(SignedContext("certifier"), CertificationBoundaryRole.Certifier)
            .Identity.Should().Be("certifier");

        var act = () => security.RequireRole(
            SignedContext("auditor"), CertificationBoundaryRole.Certifier);
        act.Should().Throw<RpcException>().Which.StatusCode.Should().Be(StatusCode.PermissionDenied);
    }
}
