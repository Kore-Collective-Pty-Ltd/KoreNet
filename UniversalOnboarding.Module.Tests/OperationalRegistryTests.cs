using System.Text.Json.Nodes;
using FluentAssertions;
using Microsoft.EntityFrameworkCore;
using UniversalOnboarding.Module.Data;
using UniversalOnboarding.Module.Engines;
using UniversalOnboarding.Module.Entities;
using UniversalOnboarding.Module.Services;
using Xunit;

namespace UniversalOnboarding.Module.Tests;

/// <summary>
/// §2 operational registries: dispatcher fail-closed behaviour, credential
/// keyvault_ref enforcement + guarded transitions, certificate expiry sweep,
/// configuration append-versioning and notification delivery. InMemory EF
/// store verifies persistence logic only — production store is MSSQL.
/// </summary>
public class OperationalRegistryTests : IDisposable
{
    private readonly OnboardingDbContext _db;
    private readonly OperationalRegistryService _svc;

    public OperationalRegistryTests()
    {
        var options = new DbContextOptionsBuilder<OnboardingDbContext>()
            .UseInMemoryDatabase($"opsreg-test-{Guid.NewGuid()}")
            .Options;
        _db = new OnboardingDbContext(options);
        _svc = new OperationalRegistryService(_db, new AuditFabric(_db, new DsmHasher()));
    }

    public void Dispose() => _db.Dispose();

    // ---------- unknown registry names fail closed ----------

    [Fact]
    public async Task UnknownRegistry_FailsClosed_OnAllEntryPoints()
    {
        var upsert = () => _svc.UpsertAsync("bogus", new JsonObject(), "tester");
        await upsert.Should().ThrowAsync<ArgumentException>().WithMessage("*unknown operational registry*");

        var list = () => _svc.ListAsync("bogus");
        await list.Should().ThrowAsync<ArgumentException>();

        var get = () => _svc.GetAsync("bogus", Guid.NewGuid());
        await get.Should().ThrowAsync<ArgumentException>();
    }

    // ---------- credentials: keyvault_ref enforced, transitions guarded ----------

    [Fact]
    public async Task Credential_RequiresKeyVaultRef_AndKvShape()
    {
        // Missing keyvault_ref — fail closed.
        var missing = new JsonObject
        {
            ["tenantId"] = "TEN-1",
            ["credType"] = "service_principal",
            ["subject"] = "ledger-module"
        };
        var act = () => _svc.UpsertAsync("credentials", missing, "tester");
        await act.Should().ThrowAsync<ArgumentException>().WithMessage("*keyvault_ref*");

        // Present but not a kv:// reference — secret material rejected.
        var secret = new JsonObject
        {
            ["tenantId"] = "TEN-1",
            ["credType"] = "service_principal",
            ["subject"] = "ledger-module",
            ["keyVaultRef"] = "super-secret-client-secret"
        };
        var act2 = () => _svc.UpsertAsync("credentials", secret, "tester");
        await act2.Should().ThrowAsync<ArgumentException>().WithMessage("*kv://*");

        (await _db.Set<CredentialMetadataEntity>().CountAsync()).Should().Be(0);
    }

    [Fact]
    public async Task Credential_Upsert_WithKvRef_Persists_AndAudits()
    {
        var result = await _svc.UpsertAsync("credentials", new JsonObject
        {
            ["tenantId"] = "TEN-1",
            ["credType"] = "managed_identity",
            ["subject"] = "payments-module",
            ["keyVaultRef"] = "kv://korenet-prod/credentials/payments/mi/v1",
            ["expiresAt"] = DateTime.UtcNow.AddDays(90).ToString("O")
        }, "tester");

        result.Created.Should().BeTrue();
        var cred = await _db.Set<CredentialMetadataEntity>().FirstAsync();
        cred.State.Should().Be(CredentialMetadataState.Active);
        cred.KeyVaultRef.Should().StartWith("kv://");
        (await _db.AuditEvents.AnyAsync(e => e.Action == "OperationalRegistryCreated"))
            .Should().BeTrue();
    }

    [Fact]
    public async Task Credential_Transitions_AreGuarded()
    {
        var created = await _svc.UpsertAsync("credentials", new JsonObject
        {
            ["tenantId"] = "TEN-1",
            ["credType"] = "client_cert",
            ["subject"] = "edge-gateway",
            ["keyVaultRef"] = "kv://korenet-prod/credentials/edge/cert/v1"
        }, "tester");

        // ACTIVE → ROTATING allowed.
        var rotating = await _svc.UpsertAsync("credentials", new JsonObject
        {
            ["credMetaId"] = created.Id,
            ["state"] = "ROTATING"
        }, "rotator");
        rotating.Created.Should().BeFalse();

        // ROTATING → REVOKED allowed.
        await _svc.UpsertAsync("credentials", new JsonObject
        {
            ["credMetaId"] = created.Id,
            ["state"] = "REVOKED"
        }, "rotator");

        var cred = await _db.Set<CredentialMetadataEntity>().FirstAsync(c => c.CredMetaId == created.Id);
        cred.State.Should().Be(CredentialMetadataState.Revoked);

        // REVOKED → ACTIVE rejected (terminal).
        var act = () => _svc.UpsertAsync("credentials", new JsonObject
        {
            ["credMetaId"] = created.Id,
            ["state"] = "ACTIVE"
        }, "rotator");
        await act.Should().ThrowAsync<ArgumentException>().WithMessage("*cannot transition*");

        // EXPIRED → ROTATING rejected (terminal).
        var expired = await _svc.UpsertAsync("credentials", new JsonObject
        {
            ["tenantId"] = "TEN-1",
            ["credType"] = "mtls",
            ["subject"] = "old-cert",
            ["keyVaultRef"] = "kv://korenet-prod/credentials/old/mtls/v1",
            ["state"] = "EXPIRED"
        }, "tester");
        var act2 = () => _svc.UpsertAsync("credentials", new JsonObject
        {
            ["credMetaId"] = expired.Id,
            ["state"] = "ROTATING"
        }, "rotator");
        await act2.Should().ThrowAsync<ArgumentException>().WithMessage("*cannot transition*");
    }

    // ---------- certificates: expiry sweep ----------

    [Fact]
    public async Task CertificateSweep_MarksExpired_AndExpiring()
    {
        var now = DateTime.UtcNow;
        var past = new CertificateRegistryEntity
        {
            TenantId = "TEN-1", Thumbprint = "AAA", Subject = "expired.example",
            NotBefore = now.AddDays(-400), NotAfter = now.AddDays(-1)
        };
        var soon = new CertificateRegistryEntity
        {
            TenantId = "TEN-1", Thumbprint = "BBB", Subject = "expiring.example",
            NotBefore = now.AddDays(-300), NotAfter = now.AddDays(10)
        };
        var far = new CertificateRegistryEntity
        {
            TenantId = "TEN-1", Thumbprint = "CCC", Subject = "valid.example",
            NotBefore = now.AddDays(-300), NotAfter = now.AddDays(90)
        };
        var revoked = new CertificateRegistryEntity
        {
            TenantId = "TEN-1", Thumbprint = "DDD", Subject = "revoked.example",
            NotBefore = now.AddDays(-300), NotAfter = now.AddDays(-1),
            State = CertificateState.Revoked
        };
        _db.Set<CertificateRegistryEntity>().AddRange(past, soon, far, revoked);
        await _db.SaveChangesAsync();

        var result = await _svc.MarkExpiredSweepAsync("sweeper");

        result.Evaluated.Should().Be(3);      // REVOKED never touched
        result.Expired.Should().Be(1);
        result.Expiring.Should().Be(1);

        var certs = await _db.Set<CertificateRegistryEntity>().ToListAsync();
        certs.Single(c => c.Thumbprint == "AAA").State.Should().Be(CertificateState.Expired);
        certs.Single(c => c.Thumbprint == "BBB").State.Should().Be(CertificateState.Expiring);
        certs.Single(c => c.Thumbprint == "CCC").State.Should().Be(CertificateState.Valid);
        certs.Single(c => c.Thumbprint == "DDD").State.Should().Be(CertificateState.Revoked);

        (await _db.AuditEvents.AnyAsync(e => e.Action == "CertificateExpirySweep"))
            .Should().BeTrue();
    }

    [Fact]
    public async Task Certificate_RenewedExpiring_ReturnsToValid()
    {
        var now = DateTime.UtcNow;
        _db.Set<CertificateRegistryEntity>().Add(new CertificateRegistryEntity
        {
            TenantId = "TEN-1", Thumbprint = "EEE", Subject = "renewed.example",
            NotBefore = now.AddDays(-300), NotAfter = now.AddDays(10),
            State = CertificateState.Expiring
        });
        await _db.SaveChangesAsync();

        // Renewal pushes not_after beyond the 30-day horizon.
        var cert = await _db.Set<CertificateRegistryEntity>().FirstAsync();
        cert.NotAfter = now.AddDays(400);
        await _db.SaveChangesAsync();

        var result = await _svc.MarkExpiredSweepAsync("sweeper");
        result.Renewed.Should().Be(1);
        (await _db.Set<CertificateRegistryEntity>().FirstAsync()).State
            .Should().Be(CertificateState.Valid);
    }

    // ---------- configuration: append-only versioning ----------

    [Fact]
    public async Task Configuration_Upsert_NeverOverwrites_VersionsMonotonic()
    {
        var v1 = await _svc.UpsertAsync("configuration", new JsonObject
        {
            ["scope"] = "tenant",
            ["scopeRef"] = "TEN-1",
            ["configKey"] = "feature.flags",
            ["configJson"] = """{"darkMode":false}"""
        }, "admin");

        var v2 = await _svc.UpsertAsync("configuration", new JsonObject
        {
            ["scope"] = "tenant",
            ["scopeRef"] = "TEN-1",
            ["configKey"] = "feature.flags",
            ["configJson"] = """{"darkMode":true}"""
        }, "admin");

        v1.Created.Should().BeTrue();
        v2.Created.Should().BeTrue();          // always an insert, never an update
        v2.Id.Should().NotBe(v1.Id);

        var rows = await _db.Set<ConfigurationItemEntity>()
            .Where(c => c.ConfigKey == "feature.flags")
            .OrderBy(c => c.Version).ToListAsync();
        rows.Should().HaveCount(2);
        rows[0].Version.Should().Be(1);
        rows[0].ConfigJson.Should().Contain("false");   // v1 untouched
        rows[1].Version.Should().Be(2);
        rows[1].ConfigJson.Should().Contain("true");
        rows[1].UpdatedBy.Should().Be("admin");
    }

    [Fact]
    public async Task Configuration_TenantScope_RequiresScopeRef()
    {
        var act = () => _svc.UpsertAsync("configuration", new JsonObject
        {
            ["scope"] = "tenant",
            ["configKey"] = "limits.daily"
        }, "admin");
        await act.Should().ThrowAsync<ArgumentException>().WithMessage("*scope_ref*");

        var badScope = () => _svc.UpsertAsync("configuration", new JsonObject
        {
            ["scope"] = "universe",
            ["configKey"] = "x"
        }, "admin");
        await badScope.Should().ThrowAsync<ArgumentException>().WithMessage("*scope*");
    }

    // ---------- notifications: delivery state machine ----------

    [Fact]
    public async Task Notification_Send_Succeeds_Fails_AndRetries()
    {
        var created = await _svc.UpsertAsync("notifications", new JsonObject
        {
            ["recipientRef"] = "ops@korenet.cloud",
            ["channel"] = "email",
            ["templateKey"] = "onboarding.approved",
            ["correlationId"] = "COR-1"
        }, "tester");

        // QUEUED → FAILED (attempts++)
        var failed = await _svc.SendAsync(created.Id, false, "smtp 451", "sender");
        failed.State.Should().Be(NotificationState.Failed);
        failed.Attempts.Should().Be(1);

        // FAILED → QUEUED retry via upsert (attempts preserved, not incremented
        // until the next failure).
        await _svc.UpsertAsync("notifications", new JsonObject
        {
            ["notificationId"] = created.Id,
            ["state"] = "QUEUED"
        }, "tester");

        // QUEUED → SENT
        var sent = await _svc.SendAsync(created.Id, true, null, "sender");
        sent.State.Should().Be(NotificationState.Sent);
        sent.SentAt.Should().NotBeNull();
        sent.Attempts.Should().Be(1);

        // Non-QUEUED cannot be sent again — fail closed.
        var act = () => _svc.SendAsync(created.Id, true, null, "sender");
        await act.Should().ThrowAsync<InvalidOperationException>().WithMessage("*QUEUED*");
    }

    [Fact]
    public async Task Notification_Suppressed_IsTerminal()
    {
        var created = await _svc.UpsertAsync("notifications", new JsonObject
        {
            ["recipientRef"] = "user@example.com",
            ["channel"] = "sms",
            ["templateKey"] = "otp"
        }, "tester");

        // QUEUED → SUPPRESSED is a legal edge.
        await _svc.UpsertAsync("notifications", new JsonObject
        {
            ["notificationId"] = created.Id,
            ["state"] = "SUPPRESSED"
        }, "tester");

        // Terminal: neither send nor re-queue may proceed.
        var send = () => _svc.SendAsync(created.Id, true, null, "sender");
        await send.Should().ThrowAsync<InvalidOperationException>().WithMessage("*SUPPRESSED*");

        var requeue = () => _svc.UpsertAsync("notifications", new JsonObject
        {
            ["notificationId"] = created.Id,
            ["state"] = "QUEUED"
        }, "tester");
        await requeue.Should().ThrowAsync<ArgumentException>().WithMessage("*cannot transition*");
    }

    // ---------- generic surface ----------

    [Fact]
    public async Task List_FiltersByTenant_WhenRegistryIsTenantScoped()
    {
        await _svc.UpsertAsync("support-cases", new JsonObject
        {
            ["tenantId"] = "TEN-1", ["subject"] = "cannot sign in", ["openedBy"] = "u1"
        }, "u1");
        await _svc.UpsertAsync("support-cases", new JsonObject
        {
            ["tenantId"] = "TEN-2", ["subject"] = "invoice question", ["openedBy"] = "u2"
        }, "u2");

        var ten1 = await _svc.ListAsync("support-cases", "TEN-1");
        ten1.Should().ContainSingle();
        ((SupportCaseEntity)ten1[0]).TenantId.Should().Be("TEN-1");

        var all = await _svc.ListAsync("support-cases");
        all.Should().HaveCount(2);

        var fetched = (SupportCaseEntity?)(await _svc.GetAsync(
            "support-cases", ((SupportCaseEntity)all[0]).CaseId));
        fetched.Should().NotBeNull();
    }

    [Fact]
    public async Task Upsert_PatchesOnlyPresentFields()
    {
        var created = await _svc.UpsertAsync("roles", new JsonObject
        {
            ["roleKey"] = "registry.admin",
            ["name"] = "Registry Admin",
            ["scope"] = "platform",
            ["permissionsJson"] = """["registries:write"]"""
        }, "admin");

        // Patch only the name — role_key/permissions must survive.
        await _svc.UpsertAsync("roles", new JsonObject
        {
            ["roleId"] = created.Id,
            ["name"] = "Registry Administrator"
        }, "admin");

        var role = await _db.Set<RoleDefinitionEntity>().FirstAsync();
        role.Name.Should().Be("Registry Administrator");
        role.RoleKey.Should().Be("registry.admin");
        role.PermissionsJson.Should().Contain("registries:write");
    }

    [Fact]
    public async Task Summaries_ListsAllTenRegistries_WithCounts()
    {
        await _svc.UpsertAsync("permissions", new JsonObject
        {
            ["permissionKey"] = "registries:read",
            ["name"] = "Read registries",
            ["resource"] = "registries",
            ["action"] = "read"
        }, "admin");

        var summaries = await _svc.SummariesAsync();
        summaries.Should().HaveCount(10);
        summaries.Select(s => s.Name).Should().BeEquivalentTo(new[]
        {
            "notifications", "sla-definitions", "support-cases", "integrations",
            "configuration", "documents", "credentials", "certificates",
            "roles", "permissions"
        });
        summaries.Single(s => s.Name == "permissions").Count.Should().Be(1);
        var certs = summaries.Single(s => s.Name == "certificates");
        certs.Entity.Should().Be("CertificateRegistryEntity");
        certs.TenantScoped.Should().BeTrue();
        summaries.Where(s => s.TenantScoped).Select(s => s.Name).Should().BeEquivalentTo(new[]
        {
            "sla-definitions", "support-cases", "integrations",
            "documents", "credentials", "certificates"
        });
    }
}
