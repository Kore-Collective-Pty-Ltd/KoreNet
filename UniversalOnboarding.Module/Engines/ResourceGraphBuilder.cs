using System.Text.Json.Nodes;
using UniversalOnboarding.Module.Models;

namespace UniversalOnboarding.Module.Engines;

/// <summary>
/// Resource Graph (§30) — Tenant → Capability → Module → Service → MSSQL
/// Database → API → Topic/Queue → Connector → Identity → Policy.
/// Used for impact analysis, troubleshooting, upgrades, audit, change management.
/// </summary>
public class ResourceGraphBuilder
{
    public JsonObject Build(DesiredStateManifest dsm)
    {
        var nodes = new JsonArray();
        var edges = new JsonArray();
        var tenant = $"tenant:{dsm.Metadata.TenantId}";
        Node(nodes, tenant, "Tenant");

        foreach (var cap in dsm.Capabilities)
        {
            var id = $"capability:{cap}";
            Node(nodes, id, "Capability");
            Edge(edges, tenant, id, "GRANTS");
        }

        var dbByModule = dsm.Databases.Resources
            .Where(r => r.OwnerModule is not null)
            .ToDictionary(r => r.OwnerModule!, r => r.Name);
        var sharedDb = dsm.Databases.Resources.FirstOrDefault(r => r.OwnerModule is null)?.Name;

        foreach (var module in dsm.Modules)
        {
            var id = $"module:{module.ModuleKey}";
            Node(nodes, id, "Module");
            if (!string.IsNullOrEmpty(module.Capability))
                Edge(edges, $"capability:{module.Capability}", id, "RESOLVES_TO");
            else
                Edge(edges, tenant, id, "CONTAINS");

            var svc = $"service:{module.ModuleKey}";
            Node(nodes, svc, "Service");
            Edge(edges, id, svc, "DEPLOYS");

            var dbName = dbByModule.GetValueOrDefault(module.ModuleKey) ?? sharedDb;
            if (dbName is not null)
            {
                var db = $"mssql:{dbName}";
                Node(nodes, db, "MssqlDatabase");
                Edge(edges, svc, db, "PERSISTS_TO");
                Edge(edges, tenant, db, "OWNS");
            }
        }

        foreach (var r in dsm.Databases.Resources)
            Node(nodes, $"mssql:{r.Name}", "MssqlDatabase");

        foreach (var api in dsm.Apis)
        {
            var id = $"api:{api.Name}";
            Node(nodes, id, "Api");
            Edge(edges, tenant, id, "EXPOSES");
        }
        foreach (var sb in dsm.Eventing.ServiceBus)
        {
            var id = $"{(sb.Type == "topic" ? "topic" : "servicebus")}:{sb.Name}";
            Node(nodes, id, sb.Type == "topic" ? "Topic" : "ServiceBus");
            Edge(edges, tenant, id, "OWNS");
        }
        foreach (var c in dsm.Connectors)
        {
            var id = $"connector:{c.Name}";
            Node(nodes, id, "Connector");
            Edge(edges, tenant, id, "INTEGRATES");
        }
        foreach (var cred in dsm.Credentials)
        {
            var id = $"identity:{cred.Name}";
            Node(nodes, id, "Identity");
            Edge(edges, tenant, id, "ISSUES");
        }
        foreach (var p in dsm.Policies)
        {
            var id = $"policy:{p.Name}";
            Node(nodes, id, "Policy");
            Edge(edges, tenant, id, "GOVERNED_BY");
        }

        return new JsonObject
        {
            ["apiVersion"] = "korenet/v1",
            ["kind"] = "ResourceGraph",
            ["tenantId"] = dsm.Metadata.TenantId,
            ["manifestId"] = dsm.Metadata.ManifestId,
            ["nodes"] = nodes,
            ["edges"] = edges
        };
    }

    private static void Node(JsonArray nodes, string id, string type)
        => nodes.Add(new JsonObject { ["id"] = id, ["type"] = type });

    private static void Edge(JsonArray edges, string from, string to, string rel)
        => edges.Add(new JsonObject { ["from"] = from, ["to"] = to, ["rel"] = rel });
}
