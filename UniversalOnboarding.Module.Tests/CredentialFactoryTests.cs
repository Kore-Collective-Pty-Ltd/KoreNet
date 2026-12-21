using System.Text.Json;
using System.Text.Json.Nodes;
using FluentAssertions;
using Microsoft.EntityFrameworkCore;
using UniversalOnboarding.Module.Data;
using UniversalOnboarding.Module.Engines;
using UniversalOnboarding.Module.Entities;
using UniversalOnboarding.Module.Seeding;
using UniversalOnboarding.Module.Services;
using Xunit;

namespace UniversalOnboarding.Module.Tests;

/// <summary>
/// §48 Credential Factory: issuance emits env-scoped kv:// references only
/// (never secret material), gated types park as REQUESTED until approved,
/// issue-all derives the credential set from a generated DSM, rotation mints
/// a new reference version, and the sweep drives EXPIRED / ROTATING / REVOKED
/// transitions. InMemory EF store verifies persistence logic only — the
/// production store is MSSQL.
/// </summary>
public class CredentialFactoryTests : IDisposable
{
    private readonly OnboardingDbContext _db;
    private readonly OnboardingService _onboarding;
    private readonly DsmService _dsm;
    private readonly CredentialFactoryService _factory;
    private readonly AuditFabric _audit;

    public CredentialFactoryTests()
    {
        var options = new DbContextOptionsBuilder<OnboardingDbContext>()
            .UseInMemoryDatabase($"credential-factory-test-{Guid.NewGuid()}")
            .Options;
        _db = new OnboardingDbContext(options);

        _db.Capabilities.AddRange(CatalogueSeed.Capabilities());
        _db.ModuleCatalog.AddRange(CatalogueSeed.Modules());
        _db.Templates.AddRange(CatalogueSeed.Templates());
        _db.JurisdictionPacks.AddRange(CatalogueSeed.Jurisdictions());
        _db.Policies.AddRange(CatalogueSeed.Policies());
        _db.SaveChanges();

        var fsm = new OnboardingStateMachine();
        var templates = new TemplateResolver();
        var capabilities = new CapabilityResolver();
        var policy = new PolicyEngine();
        var hasher = new DsmHasher();
        _audit = new AuditFabric(_db, hasher);
        var registry = new RegistryQueryService(_db);

        _onboarding = new OnboardingService(_db, fsm, templates, capabilities, policy, _audit, registry);
        _dsm = new DsmService(_db, _onboarding, registry, templates, capabilities,
            new DsmEngine(hasher), hasher, new DsmStateMachine(), new DsmDiffEngine(), policy,
            new ProvisioningPlanner(), new PreflightEngine(), _audit);
        _factory = new CredentialFactoryService(_db, _onboarding, _audit);
    }

    public void Dispose() => _db.Dispose();

    private async Task<OnboardingApplicationEntity> InitiateBankAsync()
        => await _onboarding.InitiateAsync(new OnboardingService.InitiateRequest(
            Kind: "BANK", Subtype: "commercial-bank", EntityName: "Credential Test Bank",
            Jurisdiction: "ZA", EntryChannel: "public_portal", TemplateKey: null,
            Payload: null, ParentOnboardingId: null, IdempotencyKey: null, Actor: "tester"));

    private async Task<DesiredStateManifestEntity> ApprovedDsmAsync(OnboardingApplicationEntity app)
    {
        await _onboarding.PatchAsync(app.OnboardingId,
            new JsonObject { ["templateKey"] = "commercial-bank" }, "tester");
        await _onboarding.SubmitAsync(app.OnboardingId, "tester");
        await _onboarding.SelectTemplateAsync(app.OnboardingId, "commercial-bank", "tester");
        foreach (var stage in new[] { "compliance", "risk", "security", "operations", "final" })
            await _onboarding.ApproveAsync(app.OnboardingId, stage, "a", "APPROVED", null);
        return await _dsm.GenerateAsync(app.OnboardingId, "tester");
    }

    [Fact]
    public async Task Issue_ProducesKvReference_AndNoSecretMaterial()
    {
        var app = await InitiateBankAsync();

        var outcome = await _factory.IssueAsync(
            app.OnboardingId, "workload_identity", "ledger-module",
            "module workload identity", "production", "tester");

        outcome.NeedsApproval.Should().BeFalse();
        var req = outcome.Request;
        req.State.Should().Be("ISSUED");
        req.KeyVaultRef.Should().StartWith(
            $"kv://korenet-production/credentials/{app.OnboardingId}/workload_identity/");
        // The trailing version segment is an opaque guid — a reference, never material.
        var version = req.KeyVaultRef.Split('/').Last();
        Guid.TryParseExact(version, "N", out _).Should().BeTrue();
        req.IssuedAt.Should().NotBeNull();
        // Identity types are platform-managed — no expiry policy.
        req.ExpiresAt.Should().BeNull();
        req.RotationDue.Should().BeNull();

        // NEVER-STORE-SECRETS: no persisted or returned member may carry secret material.
        var persisted = await _db.Set<CredentialRequestEntity>()
            .SingleAsync(r => r.RequestId == req.RequestId);
        persisted.KeyVaultRef.Should().Be(req.KeyVaultRef);
        var members = JsonSerializer.SerializeToNode(persisted)!.AsObject()
            .Select(p => p.Key).ToList();
        members.Should().NotContain(k =>
            k.Contains("secret", StringComparison.OrdinalIgnoreCase)
            || k.Contains("password", StringComparison.OrdinalIgnoreCase)
            || k.Contains("privatekey", StringComparison.OrdinalIgnoreCase)
            || k.Contains("material", StringComparison.OrdinalIgnoreCase));
        // Audit detail carries references/metadata only.
        var issuedEvent = await _db.AuditEvents
            .SingleAsync(e => e.Action == "CredentialIssued" && e.EntityRef == req.RequestId.ToString());
        issuedEvent.DetailJson.Should().Contain("kv://");
        issuedEvent.DetailJson.Should().NotContain("BEGIN");
    }

    [Fact]
    public async Task Issue_ApprovalGatedType_StaysRequested_UntilApprove()
    {
        var app = await InitiateBankAsync();

        // signing_cert is approval-gated in every environment (§48).
        var outcome = await _factory.IssueAsync(
            app.OnboardingId, "signing_cert", "contract-signer",
            "document signing", "production", "tester");

        outcome.NeedsApproval.Should().BeTrue();
        var req = outcome.Request;
        req.State.Should().Be("REQUESTED");
        req.KeyVaultRef.Should().BeEmpty();      // nothing minted before approval
        req.IssuedAt.Should().BeNull();
        req.ApprovedBy.Should().BeNull();

        // Rotation is not legal on a gated request.
        await ((Func<Task>)(() => _factory.RotateAsync(req.RequestId, "tester")))
            .Should().ThrowAsync<InvalidOperationException>();

        var approved = await _factory.ApproveAsync(req.RequestId, "approver-1");
        approved.State.Should().Be("ISSUED");
        approved.ApprovedBy.Should().Be("approver-1");
        approved.KeyVaultRef.Should().StartWith(
            $"kv://korenet-production/credentials/{app.OnboardingId}/signing_cert/");
        approved.ExpiresAt.Should().NotBeNull();
        approved.RotationDue.Should().NotBeNull();
        approved.RotationDue.Should().BeBefore(approved.ExpiresAt!.Value);

        // Double-approval fails closed.
        await ((Func<Task>)(() => _factory.ApproveAsync(req.RequestId, "approver-2")))
            .Should().ThrowAsync<InvalidOperationException>();
    }

    [Fact]
    public async Task IssueForDsm_DerivesCredentials_FromGeneratedManifest()
    {
        var app = await InitiateBankAsync();
        var dsm = await ApprovedDsmAsync(app);

        var manifest = await _factory.IssueForDsmAsync(dsm.DsmId, "tester");

        // Independently derive the expected credential set from the stored DSM.
        var expected = CredentialPolicyEngine.RequiredCredentials(
            JsonNode.Parse(dsm.ManifestJson));
        expected.Should().NotBeEmpty("the commercial-bank DSM declares modules/apis/credentials");

        var all = manifest.Issued.Concat(manifest.PendingApproval).ToList();
        all.Should().HaveCount(expected.Count);
        foreach (var req in expected)
            all.Should().Contain(r => r.CredType == req.CredType && r.Subject == req.Subject);

        // Non-gated requirements are ISSUED with env-scoped kv:// references;
        // gated requirements park as REQUESTED with no reference minted.
        manifest.Issued.Should().OnlyContain(r =>
            r.State == "ISSUED" && r.KeyVaultRef.StartsWith("kv://korenet-"));
        manifest.PendingApproval.Should().OnlyContain(r =>
            r.State == "REQUESTED" && r.KeyVaultRef == string.Empty);
        manifest.KeyVaultRefs.Should().HaveCount(manifest.Issued.Count);
        manifest.KeyVaultRefs.Should().OnlyContain(r => r.StartsWith("kv://korenet-"));

        var issuedEvent = await _db.AuditEvents
            .SingleAsync(e => e.Action == "CredentialManifestIssued" && e.DsmId == dsm.DsmId);
        issuedEvent.DsmHash.Should().Be(dsm.Hash);

        // Idempotent: a second pass creates no duplicates.
        var again = await _factory.IssueForDsmAsync(dsm.DsmId, "tester");
        again.Issued.Should().BeEmpty();
        again.PendingApproval.Should().BeEmpty();
    }

    [Fact]
    public async Task Rotate_ProducesNewRef_AndPushesRotationDue()
    {
        var app = await InitiateBankAsync();
        var issued = (await _factory.IssueAsync(
            app.OnboardingId, "mtls_cert", "api-gateway",
            "inbound mTLS termination", "production", "tester")).Request;
        var previousRef = issued.KeyVaultRef;
        var previousRotationDue = issued.RotationDue;

        var rotated = await _factory.RotateAsync(issued.RequestId, "rotator");

        rotated.State.Should().Be("ISSUED");
        rotated.KeyVaultRef.Should().NotBe(previousRef);
        rotated.KeyVaultRef.Should().StartWith(
            $"kv://korenet-production/credentials/{app.OnboardingId}/mtls_cert/");
        rotated.RotationDue.Should().NotBeNull();
        // Post-rotation lifetime mirrors issuance: rotation leads expiry by 30d.
        rotated.ExpiresAt.Should().BeAfter(DateTime.UtcNow
            .AddDays(CredentialPolicyEngine.MaterialValidityDays - 5));
        rotated.RotationDue.Should().Be(rotated.ExpiresAt!.Value
            .AddDays(-CredentialPolicyEngine.RotationLeadDays));
        (previousRotationDue is null || rotated.RotationDue > previousRotationDue)
            .Should().BeTrue();

        var rotatedEvent = await _db.AuditEvents
            .SingleAsync(e => e.Action == "CredentialRotated" && e.EntityRef == rotated.RequestId.ToString());
        rotatedEvent.DetailJson.Should().Contain(previousRef);
    }

    [Fact]
    public async Task Revoke_AndExpirySweep_DriveTerminalTransitions()
    {
        var app = await InitiateBankAsync();
        var req = (string type, string subject) => _factory.IssueAsync(
            app.OnboardingId, type, subject, "sweep test", "production", "tester");

        var revokeTarget = (await req("client_cert", "connector-erp")).Request;
        var expireTarget = (await req("client_cert", "connector-crm")).Request;
        var rotateTarget = (await req("encryption_cert", "ledger-db")).Request;

        var revoked = await _factory.RevokeAsync(revokeTarget.RequestId, "secops", "key compromise suspected");
        revoked.State.Should().Be("REVOKED");
        revoked.RevokedAt.Should().NotBeNull();
        revoked.RevokeReason.Should().Be("key compromise suspected");
        await ((Func<Task>)(() => _factory.RotateAsync(revoked.RequestId, "secops")))
            .Should().ThrowAsync<InvalidOperationException>();

        // Force expiry / rotation deadlines into the past, then sweep.
        var now = DateTime.UtcNow;
        var expiring = await _factory.RequireAsync(expireTarget.RequestId);
        expiring.ExpiresAt = now.AddMinutes(-1);
        var due = await _factory.RequireAsync(rotateTarget.RequestId);
        due.RotationDue = now.AddMinutes(-1);
        await _db.SaveChangesAsync();

        var sweep = await _factory.ExpirySweepAsync("sweeper");
        sweep.Expired.Should().Be(1);
        sweep.RotationFlagged.Should().Be(1);

        (await _factory.RequireAsync(expireTarget.RequestId)).State.Should().Be("EXPIRED");
        (await _factory.RequireAsync(rotateTarget.RequestId)).State.Should().Be("ROTATING");
        // REVOKED is terminal — the sweep must not resurrect or expire it.
        (await _factory.RequireAsync(revoked.RequestId)).State.Should().Be("REVOKED");

        var actions = await _db.AuditEvents
            .Where(e => e.OnboardingId == app.OnboardingId)
            .Select(e => e.Action).ToListAsync();
        actions.Should().Contain(new[]
            { "CredentialRevoked", "CredentialExpired", "CredentialRotationDue" });
    }
}
