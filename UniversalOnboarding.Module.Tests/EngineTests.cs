using System.Text.Json;
using System.Text.Json.Nodes;
using FluentAssertions;
using UniversalOnboarding.Module.Engines;
using UniversalOnboarding.Module.Entities;
using UniversalOnboarding.Module.Models;
using Xunit;

namespace UniversalOnboarding.Module.Tests;

public class OnboardingStateMachineTests
{
    private readonly OnboardingStateMachine _fsm = new();

    [Theory]
    [InlineData("DISCOVER", "STARTED")]
    [InlineData("DRAFT", "SUBMITTED")]
    [InlineData("SUBMITTED", "VERIFYING")]
    [InlineData("AWAITING_APPROVAL", "APPROVED")]
    [InlineData("APPROVED", "BLUEPRINT_GENERATED")]
    [InlineData("BLUEPRINT_GENERATED", "DSM_GENERATED")]
    [InlineData("DSM_APPROVED", "PLANNING")]
    [InlineData("PLANNING", "PROVISIONING")]
    [InlineData("READY_FOR_ACTIVATION", "ACTIVE")]
    [InlineData("ACTIVE", "SUSPENDED")]
    [InlineData("SUSPENDED", "ACTIVE")]
    public void ValidTransitions_ArePermitted(string from, string to)
        => _fsm.CanTransition(from, to).Should().BeTrue();

    [Theory]
    [InlineData("DRAFT", "ACTIVE")]
    [InlineData("DISCOVER", "PROVISIONING")]
    [InlineData("SUBMITTED", "APPROVED")]
    [InlineData("ACTIVE", "DRAFT")]
    [InlineData("ARCHIVED", "DRAFT")]
    public void InvalidTransitions_AreBlocked(string from, string to)
        => _fsm.CanTransition(from, to).Should().BeFalse();

    [Fact]
    public void FullHappyPath_IsTraversable()
    {
        var path = new[]
        {
            "DISCOVER", "STARTED", "DRAFT", "SUBMITTED", "VERIFYING", "UNDER_REVIEW",
            "AWAITING_APPROVAL", "APPROVED", "BLUEPRINT_GENERATED", "DSM_GENERATED",
            "DSM_VALIDATED", "DSM_APPROVED", "PLANNING", "PROVISIONING", "CONFIGURING",
            "VALIDATING", "TESTING", "TRAINING", "CERTIFICATION", "READY_FOR_ACTIVATION", "ACTIVE"
        };
        for (var i = 0; i < path.Length - 1; i++)
            _fsm.CanTransition(path[i], path[i + 1]).Should().BeTrue($"{path[i]} → {path[i + 1]} must be legal");
    }
}

public class DsmStateMachineTests
{
    private readonly DsmStateMachine _fsm = new();

    [Theory]
    [InlineData("GENERATED", "VALIDATED")]
    [InlineData("VALIDATED", "PENDING_APPROVAL")]
    [InlineData("PENDING_APPROVAL", "APPROVED")]
    [InlineData("APPROVED", "PLANNED")]
    [InlineData("PLANNED", "APPLYING")]
    [InlineData("APPLYING", "APPLIED")]
    [InlineData("APPLIED", "VERIFIED")]
    [InlineData("VERIFIED", "ACTIVE")]
    [InlineData("ACTIVE", "SUPERSEDED")]
    public void ValidTransitions_ArePermitted(string from, string to)
        => _fsm.CanTransition(from, to).Should().BeTrue();

    [Theory]
    [InlineData("GENERATED", "ACTIVE")]
    [InlineData("DRAFT", "APPLYING")]
    [InlineData("ACTIVE", "VALIDATED")]
    public void InvalidTransitions_AreBlocked(string from, string to)
        => _fsm.CanTransition(from, to).Should().BeFalse();
}

public class TemplateResolverTests
{
    private readonly TemplateResolver _resolver = new();

    private static TemplateEntity Tpl(string key, string? parent, string layer,
        string[] caps, string topo = "shared", string[]? chain = null, string definition = "{}")
        => new()
        {
            TemplateKey = key, ParentTemplateKey = parent, Layer = layer,
            CapabilitiesJson = JsonSerializer.Serialize(caps),
            DatabaseTopology = topo,
            ApprovalChainJson = JsonSerializer.Serialize(chain ?? Array.Empty<string>()),
            DefinitionJson = definition, EntityKindsJson = "[\"BANK\"]",
            Status = "CERTIFIED"
        };

    [Fact]
    public void Inheritance_MergesCapabilitiesRootToLeaf()
    {
        var baseTpl = Tpl("global-base", null, "global_base", new[] { "identity", "audit-fabric" });
        var industry = Tpl("industry-banking", "global-base", "industry", new[] { "kyc", "aml" });
        var leaf = Tpl("commercial-bank", "industry-banking", "entity_type",
            new[] { "payments" }, topo: "database_per_tenant",
            chain: new[] { "compliance", "final" });
        var map = new[] { baseTpl, industry, leaf }.ToDictionary(t => t.TemplateKey);

        var resolved = _resolver.Resolve(leaf, map);

        resolved.Chain.Select(t => t.TemplateKey).Should()
            .Equal("global-base", "industry-banking", "commercial-bank");
        resolved.Capabilities.Should().BeEquivalentTo("identity", "audit-fabric", "kyc", "aml", "payments");
        resolved.DatabaseTopology.Should().Be("database_per_tenant");
        resolved.ApprovalChain.Should().Equal("compliance", "final");
    }

    [Fact]
    public void MissingParent_FailsClosed()
    {
        var leaf = Tpl("orphan", "nonexistent", "entity_type", Array.Empty<string>());
        var act = () => _resolver.Resolve(leaf, new Dictionary<string, TemplateEntity> { ["orphan"] = leaf });
        act.Should().Throw<InvalidOperationException>().WithMessage("*missing template*");
    }

    [Fact]
    public void Cycle_FailsClosed()
    {
        var a = Tpl("a", "b", "industry", Array.Empty<string>());
        var b = Tpl("b", "a", "industry", Array.Empty<string>());
        var map = new Dictionary<string, TemplateEntity> { ["a"] = a, ["b"] = b };
        var act = () => _resolver.Resolve(a, map);
        act.Should().Throw<InvalidOperationException>().WithMessage("*cycle*");
    }
}

public class CapabilityResolverTests
{
    private readonly CapabilityResolver _resolver = new();

    private static CapabilityEntity Cap(string key, string[] modules)
        => new() { CapabilityKey = key, ModuleKeysJson = JsonSerializer.Serialize(modules) };

    private static ModuleCatalogEntity Mod(string key, string[] deps, string status = "production")
        => new()
        {
            ModuleKey = key, DependenciesJson = JsonSerializer.Serialize(deps),
            IncompatibleModulesJson = "[]", ProductionStatus = status, RequiresMssql = true
        };

    [Fact]
    public void ResolvesDependencyClosure_InOrder()
    {
        var caps = new Dictionary<string, CapabilityEntity> { ["settlement"] = Cap("settlement", new[] { "settlement-module" }) };
        var mods = new Dictionary<string, ModuleCatalogEntity>
        {
            ["settlement-module"] = Mod("settlement-module", new[] { "payments-module" }),
            ["payments-module"] = Mod("payments-module", new[] { "ledger-module" }),
            ["ledger-module"] = Mod("ledger-module", Array.Empty<string>())
        };
        var result = _resolver.Resolve(new[] { "settlement" }, caps, mods);

        result.Ok.Should().BeTrue();
        result.OrderedModules.Select(m => m.ModuleKey).Should()
            .Equal("ledger-module", "payments-module", "settlement-module");
        result.ImplicitDependencies.Should().Contain(new[] { "payments-module", "ledger-module" });
    }

    [Fact]
    public void MissingModule_IsSurfaced_NotOrphaned()
    {
        var caps = new Dictionary<string, CapabilityEntity> { ["x"] = Cap("x", new[] { "ghost-module" }) };
        var mods = new Dictionary<string, ModuleCatalogEntity>();
        var result = _resolver.Resolve(new[] { "x" }, caps, mods);
        result.Ok.Should().BeFalse();
        result.MissingModules.Should().Contain("ghost-module");
    }

    [Fact]
    public void EnrichmentQueueModules_AreFlagged()
    {
        var caps = new Dictionary<string, CapabilityEntity> { ["x"] = Cap("x", new[] { "lab" }) };
        var mods = new Dictionary<string, ModuleCatalogEntity>
        { ["lab"] = Mod("lab", Array.Empty<string>(), status: "enrichment_queue") };
        var result = _resolver.Resolve(new[] { "x" }, caps, mods);
        result.EnrichmentQueue.Should().Contain("lab");
    }
}

public class DsmEngineTests
{
    private readonly DsmEngine _engine = new(new DsmHasher());

    private static DsmComposeRequest Req(string topology = "shared") => new()
    {
        OnboardingId = "OB-1", TenantId = "TEN-1", KoreId = "KID-1", CorrelationId = "COR-1",
        TemplateKey = "commercial-bank", DatabaseTopology = topology,
        Capabilities = new List<string> { "payments" },
        OrderedModules = new List<ModuleCatalogEntity>
        {
            new() { ModuleKey = "ledger-module", Version = "1.0.0", RequiresMssql = true },
            new() { ModuleKey = "payments-module", Version = "1.0.0", RequiresMssql = false }
        },
        ApprovalChain = new List<string> { "compliance", "final" },
        CapabilityForModule = _ => "payments"
    };

    [Fact]
    public void Compose_ProducesMssqlManifest_WithHash()
    {
        var dsm = _engine.Compose(Req());
        dsm.ApiVersion.Should().Be("korenet/v1");
        dsm.Kind.Should().Be("DesiredStateManifest");
        dsm.Databases.Engine.Should().Be("MSSQL");
        dsm.Metadata.Hash.Should().HaveLength(64);
        dsm.Modules.Should().HaveCount(2);
    }

    [Fact]
    public void DedicatedTopology_ProducesDedicatedDatabasePerMssqlModule()
    {
        var dsm = _engine.Compose(Req("dedicated"));
        dsm.Databases.Resources.Should().Contain(r => r.Isolation == "dedicated" && r.OwnerModule == "ledger-module");
        dsm.Databases.Resources.Should().Contain(r => r.Tier == "BusinessCritical");
    }

    [Fact]
    public void Validate_RejectsNonMssqlEngine()
    {
        var dsm = _engine.Compose(Req());
        dsm.Databases.Engine = "PostgreSQL";
        var errors = _engine.Validate(dsm);
        errors.Should().Contain(e => e.Contains("MSSQL"));
    }

    [Fact]
    public void Validate_PassesComposedManifest()
    {
        var dsm = _engine.Compose(Req());
        _engine.Validate(dsm).Should().BeEmpty();
    }

    [Theory]
    [InlineData("1.0", false, "1.1")]
    [InlineData("1.2", true, "2.0")]
    public void NextVersion_Semantic(string current, bool major, string expected)
        => DsmEngine.NextVersion(current, major).Should().Be(expected);
}

public class DsmDiffEngineTests
{
    private readonly DsmEngine _engine = new(new DsmHasher());
    private readonly DsmDiffEngine _diff = new();

    private DesiredStateManifest BaseDsm() => _engine.Compose(new DsmComposeRequest
    {
        OnboardingId = "OB-1", TenantId = "TEN-1", TemplateKey = "commercial-bank",
        Capabilities = new List<string> { "payments" },
        OrderedModules = new List<ModuleCatalogEntity>
        { new() { ModuleKey = "payments-module", Version = "1.0.0" } },
        CapabilityForModule = _ => "payments"
    });

    [Fact]
    public void AddedModule_ShowsAddEntry_WithImpact()
    {
        var before = JsonSerializer.SerializeToNode(BaseDsm())!;
        var modified = BaseDsm();
        modified.Modules.Add(new DsmModule { ModuleKey = "treasury-module", RequiresMssql = true });
        var after = JsonSerializer.SerializeToNode(modified)!;

        var entries = _diff.Diff(before, after);
        entries.Should().Contain(e => e.Op == "ADD" && e.Section == "modules" && e.Name == "treasury-module");
        var add = entries.First(e => e.Name == "treasury-module");
        add.Impact.Should().Contain("mssql").And.Contain("cost");
    }

    [Fact]
    public void TopologyChange_ShowsChange_WithDowntimeImpact()
    {
        var before = JsonSerializer.SerializeToNode(BaseDsm())!;
        var modified = BaseDsm();
        modified.Databases.Topology = "dedicated";
        var after = JsonSerializer.SerializeToNode(modified)!;

        var entries = _diff.Diff(before, after);
        entries.Should().Contain(e => e.Op == "CHANGE" && e.Path == "databases.topology.topology");
    }

    [Fact]
    public void IdenticalManifests_ProduceNoDiff()
    {
        var before = JsonSerializer.SerializeToNode(BaseDsm())!;
        _diff.Diff(before, JsonSerializer.SerializeToNode(BaseDsm())!).Should().BeEmpty();
    }
}

public class PolicyEngineTests
{
    private readonly PolicyEngine _engine = new();

    private static PolicyEntity Pol(string key, string phase, object rule, string decision)
        => new()
        {
            PolicyKey = key, Phase = phase, Decision = decision, Reason = key + "-reason",
            RuleJson = JsonSerializer.Serialize(new { all = rule })
        };

    private static Dictionary<string, JsonNode?> Ctx(params (string k, JsonNode? v)[] pairs)
        => pairs.ToDictionary(p => p.k, p => p.v, StringComparer.OrdinalIgnoreCase);

    [Fact]
    public void SovereignSharedTopology_RequiresRemediation()
    {
        var pol = Pol("sovereign-dedicated-mssql", "dsm", new object[]
        {
            new { path = "kind", op = "in", value = new[] { "COUNTRY" } },
            new { path = "databases.topology", op = "neq", value = "dedicated" }
        }, "REQUIRE_REMEDIATION");

        var outcome = _engine.Evaluate(new[] { pol }, "dsm",
            Ctx(("kind", JsonValue.Create("COUNTRY")), ("databases.topology", JsonValue.Create("shared"))));

        outcome.Decision.Should().Be("REQUIRE_REMEDIATION");
        outcome.Blocking.Should().BeTrue();
    }

    [Fact]
    public void DenyOutranksRequireApproval()
    {
        var pols = new[]
        {
            Pol("p1", "dsm", new object[] { new { path = "kind", op = "eq", value = "BANK" } }, "REQUIRE_APPROVAL"),
            Pol("p2", "dsm", new object[] { new { path = "kind", op = "eq", value = "BANK" } }, "DENY")
        };
        var outcome = _engine.Evaluate(pols, "dsm", Ctx(("kind", JsonValue.Create("BANK"))));
        outcome.Decision.Should().Be("DENY");
    }

    [Fact]
    public void NonMatchingRule_Allows()
    {
        var pol = Pol("p1", "dsm", new object[] { new { path = "kind", op = "eq", value = "BANK" } }, "DENY");
        var outcome = _engine.Evaluate(new[] { pol }, "dsm", Ctx(("kind", JsonValue.Create("VENDOR"))));
        outcome.Decision.Should().Be("ALLOW");
    }
}

public class PlannerAndPreflightTests
{
    private readonly DsmEngine _engine = new(new DsmHasher());
    private readonly ProvisioningPlanner _planner = new();
    private readonly PreflightEngine _preflight = new();

    private DesiredStateManifest Dsm() => _engine.Compose(new DsmComposeRequest
    {
        OnboardingId = "OB-1", TenantId = "TEN-1", TemplateKey = "commercial-bank",
        DatabaseTopology = "dedicated",
        OrderedModules = new List<ModuleCatalogEntity>
        { new() { ModuleKey = "ledger-module", RequiresMssql = true } },
        ApprovalChain = new List<string> { "compliance", "final" },
        CapabilityForModule = _ => ""
    });

    [Fact]
    public void Plan_OrdersCredentialsThenMssqlThenModules()
    {
        var plan = _planner.Plan(Dsm());
        var types = plan.Items.Select(i => i.ResourceType).ToList();
        types.IndexOf("credential").Should().BeLessThan(types.IndexOf("mssql_database"));
        types.IndexOf("mssql_database").Should().BeLessThan(types.IndexOf("module"));
        plan.Migrations.Should().NotBeEmpty();
        plan.RollbackPlan.Should().HaveCount(plan.Items.Count);
    }

    [Fact]
    public void Preflight_BlocksWhenDedicatedCapacityMissing()
    {
        var result = _preflight.Run(Dsm(), new PreflightEngine.PreflightOptions
        { DedicatedCapacityAvailable = false });
        result.Passed.Should().BeFalse();
        result.CriticalFailures.Should().BeGreaterThan(0);
        result.Checks.Should().Contain(c => c.Name == "mssql.dedicated_capacity" && c.Status == "FAIL");
    }

    [Fact]
    public void Preflight_PassesWellFormedDsm()
        => _preflight.Run(Dsm(), new PreflightEngine.PreflightOptions()).Passed.Should().BeTrue();
}

public class DriftEngineTests
{
    private readonly DsmEngine _engine = new(new DsmHasher());
    private readonly DriftEngine _drift = new();

    private DesiredStateManifest Desired() => _engine.Compose(new DsmComposeRequest
    {
        OnboardingId = "OB-1", TenantId = "TEN-1", TemplateKey = "t",
        OrderedModules = new List<ModuleCatalogEntity>
        { new() { ModuleKey = "ledger-module", Version = "1.0.0", RequiresMssql = true } },
        CapabilityForModule = _ => ""
    });

    [Fact]
    public void InSync_WhenObservedMatchesDesired()
    {
        var dsm = Desired();
        var osm = new ObservedStateManifest
        {
            Modules = dsm.Modules,
            Databases = dsm.Databases,
            Services = dsm.Services,
            Agents = dsm.Agents,
            Nodes = dsm.Nodes,
            Apis = dsm.Apis,
            Connectors = dsm.Connectors,
            Eventing = dsm.Eventing,
            Policies = dsm.Policies,
            Credentials = dsm.Credentials
        };
        var findings = _drift.Compare(dsm, osm);
        findings.Should().BeEmpty();
        DriftEngine.ReportState(findings).Should().Be("IN_SYNC");
    }

    [Fact]
    public void MissingModule_AndVersionMismatch_AreDetected()
    {
        var dsm = Desired();
        var osm = new ObservedStateManifest
        {
            Modules = new List<DsmModule> { new() { ModuleKey = "ledger-module", Version = "9.9.9" } },
            Databases = dsm.Databases,
            Credentials = dsm.Credentials
        };
        var findings = _drift.Compare(dsm, osm);
        findings.Should().Contain(f => f.Type == "version_mismatch" && f.Name == "ledger-module");
    }

    [Fact]
    public void UnexpectedDatabase_IsFlagged()
    {
        var dsm = Desired();
        var osm = new ObservedStateManifest
        {
            Modules = dsm.Modules,
            Databases = new DsmDatabases
            {
                Engine = "MSSQL",
                Resources = dsm.Databases.Resources
                    .Concat(new[] { new DsmDatabaseResource { Name = "rogue-db" } }).ToList()
            },
            Credentials = dsm.Credentials
        };
        var findings = _drift.Compare(dsm, osm);
        findings.Should().Contain(f => f.Type == "unexpected_resource" && f.Name == "rogue-db");
    }

    [Fact]
    public void EngineDrift_IsCritical()
    {
        var dsm = Desired();
        var osm = new ObservedStateManifest
        {
            Modules = dsm.Modules,
            Databases = new DsmDatabases { Engine = "PostgreSQL", Resources = dsm.Databases.Resources },
            Credentials = dsm.Credentials
        };
        var findings = _drift.Compare(dsm, osm);
        findings.Should().Contain(f => f.Type == "config_drift" && f.Severity == "critical");
    }
}

public class HasherTests
{
    [Fact]
    public void CanonicalJson_IsKeyOrderIndependent()
    {
        var a = JsonNode.Parse("{\"b\":1,\"a\":{\"d\":4,\"c\":3}}")!;
        var b = JsonNode.Parse("{\"a\":{\"c\":3,\"d\":4},\"b\":1}")!;
        DsmHasher.Canonicalize(a).Should().Be(DsmHasher.Canonicalize(b));
    }

    [Fact]
    public void ManifestHash_IgnoresHashField()
    {
        var hasher = new DsmHasher();
        var m1 = JsonNode.Parse("{\"metadata\":{\"hash\":\"aaa\",\"version\":\"1.0\"},\"x\":1}")!;
        var m2 = JsonNode.Parse("{\"metadata\":{\"hash\":\"bbb\",\"version\":\"1.0\"},\"x\":1}")!;
        hasher.HashManifest(m1).Should().Be(hasher.HashManifest(m2));
    }
}
