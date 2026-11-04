using System.Text.Json;
using System.Text.Json.Nodes;
using FluentAssertions;
using UniversalOnboarding.Module.Engines;
using UniversalOnboarding.Module.Entities;
using UniversalOnboarding.Module.Models;
using Xunit;

namespace UniversalOnboarding.Module.Tests;

/// <summary>
/// §27 impact enrichment: every DSM diff entry is scored across mssql, data,
/// security, compliance, training, infrastructure, cost, downtime and the
/// module dependency closure — deterministic path-prefix rules.
/// </summary>
public class ImpactAnalysisTests
{
    private readonly DsmEngine _engine = new(new DsmHasher());
    private readonly DsmDiffEngine _diff = new();
    private readonly ImpactAnalysisEngine _impact = new();

    private DesiredStateManifest BaseDsm() => _engine.Compose(new DsmComposeRequest
    {
        OnboardingId = "OB-1", TenantId = "TEN-1", TemplateKey = "commercial-bank",
        DatabaseTopology = "shared",
        Capabilities = new List<string> { "payments" },
        OrderedModules = new List<ModuleCatalogEntity>
        {
            new() { ModuleKey = "payments-module", Version = "1.0.0" }
        },
        CapabilityForModule = _ => "payments"
    });

    private List<ImpactEntry> Analyze(DesiredStateManifest before, DesiredStateManifest after)
    {
        var diffs = _diff.Diff(
            JsonSerializer.SerializeToNode(before)!,
            JsonSerializer.SerializeToNode(after)!);
        return _impact.Analyze(diffs, before, after);
    }

    private static void Requires(DsmModule module, params string[] keys)
        => module.Config["requires"] = new JsonArray(keys.Select(k => (JsonNode?)JsonValue.Create(k)).ToArray());

    [Fact]
    public void DatabaseTopologyChange_IsCritical_BlueGreenRequired()
    {
        var before = BaseDsm();
        var after = BaseDsm();
        after.Databases.Topology = "dedicated";

        var entries = Analyze(before, after);

        var entry = entries.Should().ContainSingle(e => e.Path == "databases.topology.topology").Which;
        entry.Severity.Should().Be("critical");
        entry.Impact.Mssql.Should().Be("topology_change");
        entry.Impact.Data.Should().Be("migration_required");
        entry.Impact.Downtime.Should().Be("blue_green_required");
        entry.RollbackRisk.Should().Be("critical");

        var summary = ImpactAnalysisEngine.Summarize(entries);
        summary.BlueGreenRecommended.Should().BeTrue();
        summary.RequiresMaintenanceWindow.Should().BeTrue();
        summary.ApprovalRequired.Should().BeTrue();
        summary.Critical.Should().Be(1);
    }

    [Fact]
    public void ModuleAdd_HasCostAndDependencyClosure()
    {
        // payments-module declares requires → treasury-module in BOTH manifests;
        // only the after manifest contains the new module.
        var before = BaseDsm();
        Requires(before.Modules.Single(m => m.ModuleKey == "payments-module"), "treasury-module");
        var after = BaseDsm();
        Requires(after.Modules.Single(m => m.ModuleKey == "payments-module"), "treasury-module");
        after.Modules.Add(new DsmModule
        {
            ModuleKey = "treasury-module", Version = "1.0.0",
            Capability = "treasury", RequiresMssql = true
        });

        var entries = Analyze(before, after);

        var entry = entries.Should().ContainSingle(
            e => e.Op == "ADD" && e.Section == "modules" && e.Name == "treasury-module").Which;
        entry.Action.Should().Be("create");
        entry.Impact.Infrastructure.Should().Be("new_resource");
        entry.Impact.Cost.Should().Be("increase");
        entry.Impact.Mssql.Should().Be("new_database");
        entry.Impact.Dependencies.Should().Contain("payments-module");
    }

    [Fact]
    public void RoleChange_HasSecurityImpact()
    {
        var before = BaseDsm();
        before.Roles.Add(new DsmResource { Name = "teller", Type = "role" });
        var after = BaseDsm();
        after.Roles.Add(new DsmResource
        {
            Name = "teller", Type = "role",
            Properties = new JsonObject { ["scope"] = "branch" }
        });

        var entries = Analyze(before, after);

        var entry = entries.Should().ContainSingle(
            e => e.Op == "CHANGE" && e.Section == "roles" && e.Name == "teller").Which;
        entry.Impact.Security.Should().Be("role_change");
        entry.Impact.Compliance.Should().Be("policy_change");
    }

    [Fact]
    public void PolicyChange_HasComplianceImpact()
    {
        var before = BaseDsm();
        before.Policies.Add(new DsmResource { Name = "aml-threshold", Type = "policy" });
        var after = BaseDsm();
        after.Policies.Add(new DsmResource
        {
            Name = "aml-threshold", Type = "policy",
            Properties = new JsonObject { ["threshold"] = 10000 }
        });

        var entries = Analyze(before, after);

        var entry = entries.Should().ContainSingle(
            e => e.Op == "CHANGE" && e.Section == "policies" && e.Name == "aml-threshold").Which;
        entry.Impact.Compliance.Should().Be("policy_change");
        entry.Impact.Security.Should().Be("permission_change");
    }

    [Fact]
    public void Summary_CountsSeverities_AndFlagsWindows()
    {
        var before = BaseDsm();
        before.Roles.Add(new DsmResource { Name = "auditor", Type = "role" });
        var after = BaseDsm();
        after.Databases.Topology = "dedicated";                          // critical + blue/green
        after.Roles.RemoveAll(r => r.Name == "auditor");                 // high (role remove)
        after.Modules.Add(new DsmModule { ModuleKey = "fx-module", Version = "1.0.0" }); // medium
        after.Training.Add(new DsmResource { Name = "teller-academy", Type = "role_training" }); // low

        var entries = Analyze(before, after);
        entries.Should().HaveCount(4);

        var summary = ImpactAnalysisEngine.Summarize(entries);
        summary.Total.Should().Be(4);
        summary.Critical.Should().Be(1);
        summary.High.Should().Be(1);
        summary.Medium.Should().Be(1);
        summary.Low.Should().Be(1);
        summary.BlueGreenRecommended.Should().BeTrue();
        summary.RequiresMaintenanceWindow.Should().BeTrue();
        summary.ApprovalRequired.Should().BeTrue();
    }

    [Fact]
    public void EveryDiffEntry_GetsImpactSeverityAndRationale()
    {
        var before = BaseDsm();
        var after = BaseDsm();
        after.Credentials.Add(new DsmResource { Name = "hsm-key", Type = "key" });
        after.Eventing.ServiceBus.Add(new DsmResource { Name = "sb-extra", Type = "namespace" });

        var entries = Analyze(before, after);

        entries.Should().NotBeEmpty();
        var ok = new HashSet<string> { "low", "medium", "high", "critical" };
        entries.Should().OnlyContain(e =>
            ok.Contains(e.Severity) && ok.Contains(e.RollbackRisk) && e.Rationale.Length > 0);
    }
}
