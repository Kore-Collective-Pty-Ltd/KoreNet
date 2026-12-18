using UniversalOnboarding.Module.Models;

namespace UniversalOnboarding.Module.Engines;

/// <summary>
/// Provisioning Planner — PLAN before APPLY (§34). Translates an approved DSM
/// into an ordered, dependency-aware execution plan with MSSQL impact, cost /
/// capacity class (§45) and a rollback plan (§41).
/// </summary>
public class ProvisioningPlanner
{
    public ProvisioningPlan Plan(DesiredStateManifest dsm)
    {
        var plan = new ProvisioningPlan
        {
            PlanId = $"PLAN-{Guid.NewGuid():N}",
            DsmId = dsm.Metadata.ManifestId,
            Version = dsm.Metadata.Version
        };
        var order = 0;

        // 1. Identity & credentials first — everything else authenticates through them.
        foreach (var cred in dsm.Credentials)
            Add(plan, ++order, "create", "credential", cred.Name,
                rollback: $"revoke credential {cred.Name}");

        // 2. MSSQL estate — databases/schemas before any module persists to them.
        foreach (var db in dsm.Databases.Resources)
        {
            Add(plan, ++order, "create", "mssql_database", db.Name,
                mssqlImpact: $"provision {db.Isolation} database '{db.Name}' tier {db.Tier} " +
                             $"schemas [{string.Join(",", db.Schemas)}]",
                minutes: db.Isolation == "dedicated" ? 20 : 10,
                rollback: $"backup + drop database {db.Name} (PITR safety retained)");
            plan.Migrations.Add($"apply schema migrations to {db.Name}");
        }

        // 3. Eventing backbone before modules publish/consume.
        foreach (var sb in dsm.Eventing.ServiceBus)
            Add(plan, ++order, "create", $"service_bus.{sb.Type}", sb.Name,
                rollback: $"delete {sb.Type} {sb.Name}");
        foreach (var eg in dsm.Eventing.EventGrid)
            Add(plan, ++order, "create", $"event_grid.{eg.Type}", eg.Name,
                rollback: $"delete {eg.Type} {eg.Name}");
        foreach (var eh in dsm.Eventing.EventHubs)
            Add(plan, ++order, "create", $"event_hub.{eh.Type}", eh.Name,
                rollback: $"delete {eh.Type} {eh.Name}");

        // 4. Modules in resolved dependency order.
        var mssqlModuleNames = dsm.Modules.Where(m => m.RequiresMssql).Select(m => m.ModuleKey).ToHashSet();
        foreach (var module in dsm.Modules)
        {
            var item = Add(plan, ++order, "create", "module", module.ModuleKey,
                mssqlImpact: module.RequiresMssql
                    ? $"run migrations for module {module.ModuleKey}" : null,
                minutes: 8,
                rollback: $"scale-to-zero and remove module {module.ModuleKey}");
            if (module.RequiresMssql)
                item.DependsOn.AddRange(dsm.Databases.Resources
                    .Where(r => r.OwnerModule == module.ModuleKey || r.OwnerModule is null)
                    .Select(r => $"mssql_database:{r.Name}"));
        }

        // 5. Connectors, APIs, ledgers, vaults, agents, nodes.
        foreach (var c in dsm.Connectors)
            Add(plan, ++order, "create", "connector", c.Name, rollback: $"remove connector {c.Name}");
        foreach (var a in dsm.Apis)
            Add(plan, ++order, "create", "api", a.Name, rollback: $"unpublish api {a.Name}");
        foreach (var l in dsm.Ledgers)
            Add(plan, ++order, "create", "ledger", l.Name,
                mssqlImpact: $"initialise ledger schema for {l.Name}",
                rollback: $"freeze + archive ledger {l.Name}");
        foreach (var v in dsm.Vaults)
            Add(plan, ++order, "create", "vault", v.Name, rollback: $"seal vault {v.Name}");
        foreach (var a in dsm.Agents)
            Add(plan, ++order, "create", "agent", a.Name, rollback: $"deregister agent {a.Name}");
        foreach (var n in dsm.Nodes)
            Add(plan, ++order, "create", "node", n.Name, rollback: $"decommission node {n.Name}");

        // 6. Policies, roles, compliance, observability.
        foreach (var p in dsm.Policies)
            Add(plan, ++order, "create", "policy", p.Name, rollback: $"disable policy {p.Name}");
        foreach (var r in dsm.Roles)
            Add(plan, ++order, "create", "role", r.Name, rollback: $"remove role {r.Name}");
        foreach (var o in dsm.Observability)
            Add(plan, ++order, "create", "observability", o.Name, rollback: $"remove {o.Name}");

        // Cost / capacity classes (§45) — coarse deterministic model.
        var dbCount = dsm.Databases.Resources.Count;
        var dedicated = dsm.Databases.Resources.Count(r => r.Isolation == "dedicated");
        plan.CostClass = (dedicated * 3 + dbCount + dsm.Modules.Count) switch
        {
            <= 4 => "S", <= 10 => "M", <= 20 => "L", _ => "XL"
        };
        plan.CapacityClass = (dsm.Modules.Count + dsm.Eventing.ServiceBus.Count) switch
        {
            <= 4 => "S", <= 10 => "M", <= 20 => "L", _ => "XL"
        };
        plan.ExpectedDowntimeMinutes = 0; // blue/green default (§43): no downtime on new provision

        plan.RollbackPlan = plan.Items
            .OrderByDescending(i => i.Order)
            .Select(i => i.Rollback)
            .ToList();
        return plan;
    }

    /// <summary>Change plan (§40): derive create/change/remove items from a DSM diff.</summary>
    public ProvisioningPlan PlanFromDiff(DesiredStateManifest dsm, List<DsmDiffEntry> diff)
    {
        var plan = new ProvisioningPlan
        {
            PlanId = $"PLAN-{Guid.NewGuid():N}",
            DsmId = dsm.Metadata.ManifestId,
            Version = dsm.Metadata.Version
        };
        var order = 0;
        foreach (var entry in diff.OrderBy(e => e.Section.StartsWith("databases") ? 0 : 1))
        {
            var action = entry.Op switch { "ADD" => "create", "REMOVE" => "remove", _ => "change" };
            var item = Add(plan, ++order, action, entry.Section, entry.Name,
                mssqlImpact: entry.Impact.Contains("mssql") ? $"mssql impact: {entry.Path}" : null,
                rollback: $"restore prior state of {entry.Path} from superseded DSM");
            if (entry.Impact.Contains("downtime"))
                plan.ExpectedDowntimeMinutes += 5;
            if (entry.Impact.Contains("mssql") && entry.Op != "REMOVE")
                plan.Migrations.Add($"migration plan required for {entry.Path}");
        }
        plan.CostClass = "M";
        plan.CapacityClass = "M";
        plan.RollbackPlan = plan.Items.OrderByDescending(i => i.Order).Select(i => i.Rollback).ToList();
        return plan;
    }

    private static ProvisioningPlanItem Add(ProvisioningPlan plan, int order, string action,
        string resourceType, string name, string? mssqlImpact = null, int minutes = 3,
        string rollback = "")
    {
        var item = new ProvisioningPlanItem
        {
            Action = action, ResourceType = resourceType, Name = name, Order = order,
            MssqlImpact = mssqlImpact, EstimatedMinutes = minutes, Rollback = rollback
        };
        plan.Items.Add(item);
        return item;
    }
}
