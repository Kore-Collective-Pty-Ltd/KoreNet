using System.Text.Json;
using System.Text.Json.Nodes;
using UniversalOnboarding.Module.Entities;
using UniversalOnboarding.Module.Models;

namespace UniversalOnboarding.Module.Engines;

/// <summary>
/// DSM Engine — builds, validates, versions and hash-chains Desired State
/// Manifests (§5, §24–§26). databases.engine is locked to MSSQL.
/// </summary>
public class DsmEngine
{
    private readonly DsmHasher _hasher;
    private static readonly JsonSerializerOptions JsonOpts = new(JsonSerializerDefaults.Web)
    {
        DefaultIgnoreCondition = System.Text.Json.Serialization.JsonIgnoreCondition.WhenWritingNull
    };

    public DsmEngine(DsmHasher hasher) => _hasher = hasher;

    /// <summary>Compose a DSM from the resolved onboarding context.</summary>
    public DesiredStateManifest Compose(DsmComposeRequest req)
    {
        var dsm = new DesiredStateManifest
        {
            Metadata = new DsmMetadata
            {
                ManifestId = $"DSM-{Guid.NewGuid():N}",
                OnboardingId = req.OnboardingId,
                TenantId = req.TenantId,
                KoreId = req.KoreId,
                CorrelationId = req.CorrelationId,
                TemplateId = req.TemplateKey,
                TemplateVersion = req.TemplateVersion,
                Environment = req.Environment,
                Jurisdiction = req.Jurisdiction,
                Version = req.Version,
                CreatedAt = DateTime.UtcNow.ToString("O"),
                PreviousHash = req.PreviousHash
            },
            Identity = req.Identity,
            Hierarchy = req.Hierarchy,
            Capabilities = req.Capabilities.ToList(),
            Modules = req.OrderedModules.Select(m => new DsmModule
            {
                ModuleKey = m.ModuleKey,
                Version = m.Version,
                Capability = req.CapabilityForModule(m.ModuleKey),
                RequiresMssql = m.RequiresMssql,
                Config = ModuleConfigOverride(req.ModuleOverrides, m.ModuleKey)
            }).ToList(),
            Databases = BuildDatabases(req),
            Eventing = BuildEventing(req),
            ActivationCriteria = ActivationCriteria(req)
        };

        PopulateSections(dsm, req);
        var node = JsonSerializer.SerializeToNode(dsm, JsonOpts)!;
        var hash = _hasher.HashManifest(node);
        dsm.Metadata.Hash = hash;
        return dsm;
    }

    /// <summary>Structural + contractual validation (§24–§25).</summary>
    public List<string> Validate(DesiredStateManifest dsm)
    {
        var errors = new List<string>();
        var m = dsm.Metadata;
        if (dsm.ApiVersion != "korenet/v1") errors.Add("apiVersion must be korenet/v1");
        if (dsm.Kind != "DesiredStateManifest") errors.Add("kind must be DesiredStateManifest");
        if (string.IsNullOrWhiteSpace(m.OnboardingId)) errors.Add("metadata.onboardingId required");
        if (string.IsNullOrWhiteSpace(m.TemplateId)) errors.Add("metadata.templateId required");
        if (string.IsNullOrWhiteSpace(m.Version)) errors.Add("metadata.version required");

        // ABSOLUTE DATABASE STANDARD — databases.engine must be MSSQL (§1, §24).
        if (!string.Equals(dsm.Databases.Engine, "MSSQL", StringComparison.OrdinalIgnoreCase))
            errors.Add($"databases.engine '{dsm.Databases.Engine}' is not permitted — MSSQL/Azure SQL only.");

        // Every module requiring MSSQL must have a database resource that owns it.
        var mssqlModules = dsm.Modules.Where(x => x.RequiresMssql).Select(x => x.ModuleKey).ToHashSet();
        var owned = dsm.Databases.Resources
            .SelectMany(r => (r.OwnerModule is null ? Enumerable.Empty<string>() : new[] { r.OwnerModule }))
            .ToHashSet();
        var sharedOk = dsm.Databases.Resources.Any(r => r.OwnerModule is null);
        foreach (var mk in mssqlModules)
            if (!owned.Contains(mk) && !sharedOk)
                errors.Add($"module '{mk}' requiresMssql but no databases.resources entry covers it.");

        if (dsm.Modules.Count == 0) errors.Add("modules must not be empty — resolve capabilities first.");
        return errors;
    }

    /// <summary>Next semantic version per §26 (v1.0 → v1.1 additive, v2.0 major).</summary>
    public static string NextVersion(string current, bool major)
    {
        var parts = current.Split('.');
        var maj = parts.Length > 0 && int.TryParse(parts[0], out var a) ? a : 1;
        var min = parts.Length > 1 && int.TryParse(parts[1], out var b) ? b : 0;
        return major ? $"{maj + 1}.0" : $"{maj}.{min + 1}";
    }

    public string Serialize(DesiredStateManifest dsm) => JsonSerializer.Serialize(dsm, JsonOpts);

    public DesiredStateManifest Deserialize(string json)
        => JsonSerializer.Deserialize<DesiredStateManifest>(json, JsonOpts)
           ?? throw new InvalidOperationException("Manifest deserialisation failed.");

    private static DsmDatabases BuildDatabases(DsmComposeRequest req)
    {
        var db = new DsmDatabases { Engine = "MSSQL", Topology = req.DatabaseTopology };
        // A shared operational store always exists; dedicated resources are added
        // per topology and per MSSQL-requiring module.
        db.Resources.Add(new DsmDatabaseResource
        {
            Name = $"korenet-{req.TenantId}-core",
            Purpose = "onboarding_operational",
            Isolation = TopologyToIsolation(req.DatabaseTopology),
            Tier = Dedicated(req.DatabaseTopology) ? "BusinessCritical" : "GeneralPurpose",
            Schemas = new List<string> { "onboarding", "registry", "policy", "audit" }
        });
        if (Dedicated(req.DatabaseTopology))
        {
            foreach (var module in req.OrderedModules.Where(m => m.RequiresMssql))
            {
                db.Resources.Add(new DsmDatabaseResource
                {
                    Name = $"korenet-{req.TenantId}-{module.ModuleKey.Replace('_', '-')}",
                    Purpose = $"module:{module.ModuleKey}",
                    Isolation = "dedicated",
                    Tier = "BusinessCritical",
                    Schemas = new List<string> { module.ModuleKey.ToLowerInvariant() },
                    OwnerModule = module.ModuleKey
                });
            }
        }
        return db;
    }

    private static DsmEventing BuildEventing(DsmComposeRequest req)
    {
        var ev = new DsmEventing();
        ev.ServiceBus.Add(new DsmResource
        {
            Name = $"sb-korenet-{req.Environment}",
            Type = "namespace",
            Properties = new JsonObject { ["sku"] = "Standard" }
        });
        // Canonical onboarding lifecycle events (§51) ride the onboarding topic.
        ev.ServiceBus.Add(new DsmResource
        {
            Name = "onboarding.lifecycle.v1",
            Type = "topic",
            Properties = new JsonObject
            {
                ["events"] = new JsonArray(
                    "OnboardingStarted", "TemplateSelected", "CapabilityResolved", "ModulesResolved",
                    "BlueprintGenerated", "DSMGenerated", "DSMValidated", "DSMApproved",
                    "ProvisioningPlanned", "ProvisioningStarted", "DatabaseProvisioned",
                    "ModuleProvisioned", "ValidationPassed", "TrainingAssigned", "TrainingCompleted",
                    "ActivationApproved", "TenantActivated", "DriftDetected", "DriftResolved")
            }
        });
        return ev;
    }

    private void PopulateSections(DesiredStateManifest dsm, DsmComposeRequest req)
    {
        var def = req.TemplateDefinition;
        dsm.Roles = ResourceList(def["roles"]);
        dsm.Policies = ResourceList(def["policies"]);
        dsm.Compliance = ResourceList(def["compliance"]);
        dsm.RiskControls = ResourceList(def["riskControls"]);
        dsm.Documents = ResourceList(def["documents"]);
        dsm.Security = ResourceList(def["security"]);
        dsm.Observability = ResourceList(def["observability"]);
        dsm.BusinessContinuity = ResourceList(def["businessContinuity"]);
        dsm.Connectors = ResourceList(def["connectors"]);
        dsm.Apis = ResourceList(def["apis"]);
        dsm.Ledgers = ResourceList(def["ledgers"]);
        dsm.Vaults = ResourceList(def["vaults"]);
        dsm.Agents = ResourceList(def["agents"]);
        dsm.Nodes = ResourceList(def["nodes"]);
        dsm.Infrastructure = ResourceList(def["infrastructure"]);
        dsm.Services = req.OrderedModules
            .Select(m => new DsmResource { Name = m.ModuleKey, Type = "module_service", Version = m.Version })
            .ToList();
        dsm.Training = req.Training
            .Select(kv => new DsmResource
            {
                Name = kv.Key, Type = "role_training",
                Properties = new JsonObject
                {
                    ["courses"] = new JsonArray(kv.Value.Select(s => (JsonNode?)JsonValue.Create(s)).ToArray())
                }
            }).ToList();
        dsm.Approvals = req.ApprovalChain
            .Select((stage, i) => new DsmResource
            {
                Name = stage, Type = "approval_stage",
                Properties = new JsonObject { ["order"] = i }
            }).ToList();
        dsm.Credentials = new List<DsmResource>
        {
            new() { Name = "koreid", Type = "identity", Properties = new JsonObject { ["issuer"] = "koreid.korenet.cloud" } },
            new() { Name = "workload-identity", Type = "managed_identity", Properties = new JsonObject { ["provider"] = "azure" } },
            new() { Name = "mtls-client", Type = "certificate", Properties = new JsonObject { ["keyVaultRef"] = true } }
        };
    }

    private static List<string> ActivationCriteria(DsmComposeRequest req) => new()
    {
        "dsm.approved == true",
        "preflight.critical_failures == 0",
        "training.required_completed == true",
        "drift.state == IN_SYNC",
        $"approvals.chain == '{string.Join(">", req.ApprovalChain)}'"
    };

    private static JsonObject ModuleConfigOverride(JsonObject overrides, string moduleKey)
        => overrides[moduleKey] as JsonObject ?? new JsonObject();

    private static List<DsmResource> ResourceList(JsonNode? node)
    {
        var list = new List<DsmResource>();
        if (node is not JsonArray arr) return list;
        foreach (var item in arr)
        {
            if (item is JsonObject o)
                list.Add(new DsmResource
                {
                    Name = o["name"]?.GetValue<string>() ?? string.Empty,
                    Type = o["type"]?.GetValue<string>() ?? string.Empty,
                    Version = o["version"]?.GetValue<string>(),
                    Properties = o["properties"] as JsonObject ?? new JsonObject()
                });
            else if (item is JsonValue v && v.TryGetValue<string>(out var s))
                list.Add(new DsmResource { Name = s, Type = "entry" });
        }
        return list;
    }

    public static bool Dedicated(string topology)
        => topology is "dedicated" or "database_per_tenant";

    public static string TopologyToIsolation(string topology) => topology switch
    {
        "tenant_schema" => "shared_database_tenant_schema",
        "database_per_tenant" => "database_per_tenant",
        "dedicated" => "dedicated",
        _ => "shared_database_shared_schema"
    };
}

/// <summary>Everything the DSM engine needs to compose a manifest.</summary>
public class DsmComposeRequest
{
    public string OnboardingId { get; set; } = string.Empty;
    public string TenantId { get; set; } = string.Empty;
    public string KoreId { get; set; } = string.Empty;
    public string CorrelationId { get; set; } = string.Empty;
    public string TemplateKey { get; set; } = string.Empty;
    public string TemplateVersion { get; set; } = "1.0.0";
    public string Environment { get; set; } = "production";
    public string Jurisdiction { get; set; } = string.Empty;
    public string Version { get; set; } = "1.0";
    public string PreviousHash { get; set; } = string.Empty;
    public string DatabaseTopology { get; set; } = "shared";
    public JsonObject Identity { get; set; } = new();
    public JsonObject Hierarchy { get; set; } = new();
    public JsonObject TemplateDefinition { get; set; } = new();
    public JsonObject ModuleOverrides { get; set; } = new();
    public Dictionary<string, List<string>> Training { get; set; } = new();
    public List<string> ApprovalChain { get; set; } = new();
    public List<string> Capabilities { get; set; } = new();
    public List<ModuleCatalogEntity> OrderedModules { get; set; } = new();
    public Func<string, string> CapabilityForModule { get; set; } = _ => string.Empty;
}
