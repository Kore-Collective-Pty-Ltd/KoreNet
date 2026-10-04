using System.Text.Json;
using System.Text.Json.Nodes;
using FluentAssertions;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Configuration;
using UniversalOnboarding.Module.Data;
using UniversalOnboarding.Module.Engines;
using UniversalOnboarding.Module.Entities;
using UniversalOnboarding.Module.Models;
using UniversalOnboarding.Module.Seeding;
using UniversalOnboarding.Module.Services;
using Xunit;

namespace UniversalOnboarding.Module.Tests;

/// <summary>
/// Evidence Pack Generator (§58) + Document Factory (§46) + Digital Signing (§47).
/// InMemory EF store verifies persistence logic only — production store is MSSQL.
/// </summary>
public class EvidencePackTests : IDisposable
{
    private readonly OnboardingDbContext _db;
    private readonly OnboardingService _onboarding;
    private readonly DsmService _dsm;
    private readonly ObservedStateService _osm;
    private readonly EvidencePackService _packs;
    private readonly DocumentFactoryService _docs;
    private readonly DsmEngine _engine = new(new DsmHasher());
    private readonly DsmHasher _hasher = new();
    private static readonly IConfiguration Config = new ConfigurationBuilder().Build();

    private static readonly string[] BankChain = { "compliance", "risk", "security", "operations", "final" };

    public EvidencePackTests()
    {
        var options = new DbContextOptionsBuilder<OnboardingDbContext>()
            .UseInMemoryDatabase($"evidence-test-{Guid.NewGuid()}")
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
        var audit = new AuditFabric(_db, _hasher);
        var registry = new RegistryQueryService(_db);

        _onboarding = new OnboardingService(_db, fsm, templates, capabilities, policy, audit, registry);
        _dsm = new DsmService(_db, _onboarding, registry, templates, capabilities, _engine,
            _hasher, new DsmStateMachine(), new DsmDiffEngine(), policy,
            new ProvisioningPlanner(), new PreflightEngine(), audit);
        _osm = new ObservedStateService(_db, _dsm, _engine, _hasher, new DriftEngine(),
            new ResourceGraphBuilder(), _onboarding, audit);
        _packs = new EvidencePackService(_db, _onboarding, _dsm, _osm, registry, _hasher, audit, Config);
        _docs = new DocumentFactoryService(_db, _onboarding, _dsm, _hasher, audit, Config);
    }

    public void Dispose() => _db.Dispose();

    /// <summary>Drive a BANK onboarding the whole way to ACTIVE so every §58 section has content.</summary>
    private async Task<(OnboardingApplicationEntity App, DesiredStateManifestEntity Dsm)> ActivateBankAsync()
    {
        var app = await _onboarding.InitiateAsync(new OnboardingService.InitiateRequest(
            Kind: "BANK", Subtype: "commercial-bank", EntityName: "Evidence Bank",
            Jurisdiction: "ZA", EntryChannel: "admin", TemplateKey: null,
            Payload: new JsonObject
            {
                ["legalIdentity"] = new JsonObject
                {
                    ["registeredName"] = "Evidence Bank (Pty) Ltd",
                    ["registrationNumber"] = "2026/123456/07",
                    ["country"] = "ZA"
                },
                ["training"] = new JsonObject { ["completed"] = new JsonArray("kore-academy-onboarding") }
            },
            ParentOnboardingId: null, IdempotencyKey: null, Actor: "tester"));

        await _onboarding.PatchAsync(app.OnboardingId,
            new JsonObject { ["templateKey"] = "commercial-bank" }, "tester");
        await _onboarding.SubmitAsync(app.OnboardingId, "tester");
        await _onboarding.SelectTemplateAsync(app.OnboardingId, "commercial-bank", "tester");
        foreach (var stage in BankChain)
            await _onboarding.ApproveAsync(app.OnboardingId, stage, "approver", "APPROVED", null);

        await _onboarding.GenerateBlueprintAsync(app.OnboardingId, "tester");
        var dsm = await _dsm.GenerateAsync(app.OnboardingId, "tester");
        await _dsm.ValidateAsync(dsm.DsmId, "tester");
        foreach (var stage in BankChain)
            await _dsm.ApproveAsync(dsm.DsmId, stage, "approver", "APPROVED", null, "sig");
        var plan = await _dsm.PlanAsync(dsm.DsmId, "tester");
        await _dsm.ApplyAsync(plan.PlanId, "tester");
        await _dsm.CompleteApplyAsync(plan.PlanId, "tester");

        var desired = _engine.Deserialize(dsm.ManifestJson);
        await _osm.IngestAsync(app.OnboardingId, new ObservedStateManifest
        {
            Modules = desired.Modules, Databases = desired.Databases, Services = desired.Services,
            Agents = desired.Agents, Nodes = desired.Nodes, Apis = desired.Apis,
            Connectors = desired.Connectors, Eventing = desired.Eventing,
            Policies = desired.Policies, Credentials = desired.Credentials
        }, "control_plane", "tester");
        await _osm.ReconcileAsync(dsm.DsmId, "tester");

        app = await _onboarding.RequireAsync(app.OnboardingId);
        app.State.Should().Be("ACTIVE");
        return (app, await _dsm.RequireDsmAsync(dsm.DsmId));
    }

    [Fact]
    public async Task Pack_ContainsAllSections()
    {
        var (app, dsm) = await ActivateBankAsync();
        var pack = await _packs.GenerateAsync(app.OnboardingId, "tester");

        var doc = JsonDocument.Parse(pack.PackJson).RootElement;
        foreach (var section in new[]
        {
            "application", "legalIdentity", "approvals", "template", "capabilities",
            "modules", "blueprint", "dsm", "provisioningPlan", "deploymentEvidence",
            "validationEvidence", "trainingEvidence", "activationApproval", "osm",
            "auditReferences", "generatedAt", "correlationId"
        })
            doc.TryGetProperty(section, out _).Should().BeTrue($"§58 section '{section}' must be present");

        doc.GetProperty("application").GetProperty("entityName").GetString().Should().Be("Evidence Bank");
        doc.GetProperty("legalIdentity").GetProperty("registrationNumber").GetString()
            .Should().Be("2026/123456/07");
        doc.GetProperty("approvals").GetProperty("submission").GetArrayLength().Should().Be(BankChain.Length);
        doc.GetProperty("approvals").GetProperty("dsm").GetArrayLength().Should().Be(BankChain.Length);
        doc.GetProperty("dsm").GetProperty("hash").GetString().Should().Be(dsm.Hash);
        doc.GetProperty("provisioningPlan").GetProperty("state").GetString().Should().Be("APPLIED");
        doc.GetProperty("deploymentEvidence").GetArrayLength().Should().BeGreaterThan(0);
        doc.GetProperty("validationEvidence").GetArrayLength().Should().BeGreaterThan(0);
        doc.GetProperty("osm").GetProperty("source").GetString().Should().Be("control_plane");
        doc.GetProperty("auditReferences").GetArrayLength().Should().BeGreaterThan(0);
        doc.GetProperty("correlationId").GetString().Should().Be(app.CorrelationId);

        (await _db.AuditEvents.AnyAsync(e =>
            e.OnboardingId == app.OnboardingId && e.Action == "EvidencePackGenerated")).Should().BeTrue();
    }

    [Fact]
    public async Task Pack_HashVerifies_AndVerifyDetectsTamper()
    {
        var (app, _) = await ActivateBankAsync();
        var pack = await _packs.GenerateAsync(app.OnboardingId, "tester");

        pack.Hash.Should().Be(_hasher.HashJson(pack.PackJson));
        var ok = await _packs.VerifyAsync(pack.PackId);
        ok.Valid.Should().BeTrue();
        ok.Actual.Should().Be(ok.Expected);

        // Tamper with the persisted body — verification must fail closed.
        pack.PackJson = pack.PackJson.Replace("Evidence Bank", "Forged Bank");
        await _db.SaveChangesAsync();
        var bad = await _packs.VerifyAsync(pack.PackId);
        bad.Valid.Should().BeFalse();
        bad.Expected.Should().Be(pack.Hash);
        bad.Actual.Should().NotBe(bad.Expected);
    }

    [Fact]
    public async Task Pack_VersionIncrements_AndLatestTracked()
    {
        var (app, _) = await ActivateBankAsync();
        var v1 = await _packs.GenerateAsync(app.OnboardingId, "tester");
        var v2 = await _packs.GenerateAsync(app.OnboardingId, "tester");

        v1.Version.Should().Be(1);
        v2.Version.Should().Be(2);
        v2.Hash.Should().NotBe(v1.Hash);

        var latest = await _packs.LatestAsync(app.OnboardingId);
        latest!.PackId.Should().Be(v2.PackId);
        (await _packs.ListAsync(app.OnboardingId)).Select(p => p.Version)
            .Should().Equal(2, 1);

        // The evidence pack is mirrored into the signed document store.
        var docs = await _docs.ListAsync(app.OnboardingId, "evidence_pack");
        docs.Should().HaveCount(2);
        docs.All(d => d.Format == "json" && d.Signature.StartsWith("SHA256:")).Should().BeTrue();
    }

    [Fact]
    public async Task DocumentTypes_Render_Signed_AndVersioned()
    {
        var (app, _) = await ActivateBankAsync();

        foreach (var docType in DocumentFactoryService.DocTypes)
        {
            var docs = await _docs.GenerateAsync(app.OnboardingId, docType, "tester");
            docs.Should().HaveCount(2);
            docs.Select(d => d.Format).Should().BeEquivalentTo("json", "markdown");

            var json = docs.Single(d => d.Format == "json");
            json.Hash.Should().Be(_hasher.HashJson(json.Content));
            json.Signature.Should().StartWith("SHA256:").And.HaveLength(7 + 64);
            json.Version.Should().Be(1);

            var body = JsonDocument.Parse(json.Content).RootElement;
            body.GetProperty("documentType").GetString().Should().Be(docType);
            body.GetProperty("onboardingId").GetString().Should().Be(app.OnboardingId);

            var md = docs.Single(d => d.Format == "markdown");
            md.Content.Should().StartWith("# ");
            md.Hash.Should().HaveLength(64);
        }

        // Second generation of one type bumps its version only.
        var again = await _docs.GenerateAsync(app.OnboardingId, "application_summary", "tester");
        again.All(d => d.Version == 2).Should().BeTrue();

        (await _db.AuditEvents.AnyAsync(e =>
            e.OnboardingId == app.OnboardingId && e.Action == "DocumentGenerated")).Should().BeTrue();
    }

    [Fact]
    public async Task Certificates_FailClosed_WhenPrerequisitesMissing()
    {
        var app = await _onboarding.InitiateAsync(new OnboardingService.InitiateRequest(
            "BANK", "commercial-bank", "Early Bank", "ZA", "admin", null, null, null, null, "tester"));

        var act = () => _docs.GenerateAsync(app.OnboardingId, "go_live_certificate", "tester");
        await act.Should().ThrowAsync<InvalidOperationException>();

        var act2 = () => _docs.GenerateAsync(app.OnboardingId, "acceptance_certificate", "tester");
        await act2.Should().ThrowAsync<InvalidOperationException>();

        var act3 = () => _docs.GenerateAsync(app.OnboardingId, "nonsense", "tester");
        await act3.Should().ThrowAsync<ArgumentException>();
    }
}
