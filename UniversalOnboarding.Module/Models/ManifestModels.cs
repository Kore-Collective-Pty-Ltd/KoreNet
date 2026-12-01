using System.Text.Json.Nodes;
using System.Text.Json.Serialization;

namespace UniversalOnboarding.Module.Models;

/// <summary>
/// Desired State Manifest — apiVersion korenet/v1 (§24).
/// The authoritative machine-readable statement of intended tenant/institution state.
/// Serialised to canonical JSON for storage and hashing.
/// </summary>
public class DesiredStateManifest
{
    [JsonPropertyName("apiVersion")] public string ApiVersion { get; set; } = "korenet/v1";
    [JsonPropertyName("kind")] public string Kind { get; set; } = "DesiredStateManifest";
    [JsonPropertyName("metadata")] public DsmMetadata Metadata { get; set; } = new();
    [JsonPropertyName("identity")] public JsonObject Identity { get; set; } = new();
    [JsonPropertyName("hierarchy")] public JsonObject Hierarchy { get; set; } = new();
    [JsonPropertyName("capabilities")] public List<string> Capabilities { get; set; } = new();
    [JsonPropertyName("modules")] public List<DsmModule> Modules { get; set; } = new();
    [JsonPropertyName("databases")] public DsmDatabases Databases { get; set; } = new();
    [JsonPropertyName("services")] public List<DsmResource> Services { get; set; } = new();
    [JsonPropertyName("ledgers")] public List<DsmResource> Ledgers { get; set; } = new();
    [JsonPropertyName("vaults")] public List<DsmResource> Vaults { get; set; } = new();
    [JsonPropertyName("agents")] public List<DsmResource> Agents { get; set; } = new();
    [JsonPropertyName("nodes")] public List<DsmResource> Nodes { get; set; } = new();
    [JsonPropertyName("apis")] public List<DsmResource> Apis { get; set; } = new();
    [JsonPropertyName("connectors")] public List<DsmResource> Connectors { get; set; } = new();
    [JsonPropertyName("eventing")] public DsmEventing Eventing { get; set; } = new();
    [JsonPropertyName("roles")] public List<DsmResource> Roles { get; set; } = new();
    [JsonPropertyName("policies")] public List<DsmResource> Policies { get; set; } = new();
    [JsonPropertyName("compliance")] public List<DsmResource> Compliance { get; set; } = new();
    [JsonPropertyName("riskControls")] public List<DsmResource> RiskControls { get; set; } = new();
    [JsonPropertyName("training")] public List<DsmResource> Training { get; set; } = new();
    [JsonPropertyName("documents")] public List<DsmResource> Documents { get; set; } = new();
    [JsonPropertyName("credentials")] public List<DsmResource> Credentials { get; set; } = new();
    [JsonPropertyName("infrastructure")] public List<DsmResource> Infrastructure { get; set; } = new();
    [JsonPropertyName("security")] public List<DsmResource> Security { get; set; } = new();
    [JsonPropertyName("observability")] public List<DsmResource> Observability { get; set; } = new();
    [JsonPropertyName("businessContinuity")] public List<DsmResource> BusinessContinuity { get; set; } = new();
    [JsonPropertyName("activationCriteria")] public List<string> ActivationCriteria { get; set; } = new();
    [JsonPropertyName("approvals")] public List<DsmResource> Approvals { get; set; } = new();
}

public class DsmMetadata
{
    [JsonPropertyName("manifestId")] public string ManifestId { get; set; } = string.Empty;
    [JsonPropertyName("onboardingId")] public string OnboardingId { get; set; } = string.Empty;
    [JsonPropertyName("tenantId")] public string TenantId { get; set; } = string.Empty;
    [JsonPropertyName("koreId")] public string KoreId { get; set; } = string.Empty;
    [JsonPropertyName("correlationId")] public string CorrelationId { get; set; } = string.Empty;
    [JsonPropertyName("templateId")] public string TemplateId { get; set; } = string.Empty;
    [JsonPropertyName("templateVersion")] public string TemplateVersion { get; set; } = string.Empty;
    [JsonPropertyName("environment")] public string Environment { get; set; } = "production";
    [JsonPropertyName("jurisdiction")] public string Jurisdiction { get; set; } = string.Empty;
    [JsonPropertyName("version")] public string Version { get; set; } = "1.0.0";
    [JsonPropertyName("createdAt")] public string CreatedAt { get; set; } = string.Empty;
    [JsonPropertyName("approvedAt")] public string? ApprovedAt { get; set; }
    [JsonPropertyName("hash")] public string Hash { get; set; } = string.Empty;
    [JsonPropertyName("previousHash")] public string PreviousHash { get; set; } = string.Empty;
}

/// <summary>Generic named+typed resource entry used across DSM sections.</summary>
public class DsmResource
{
    [JsonPropertyName("name")] public string Name { get; set; } = string.Empty;
    [JsonPropertyName("type")] public string Type { get; set; } = string.Empty;
    [JsonPropertyName("version")] public string? Version { get; set; }
    [JsonPropertyName("properties")] public JsonObject Properties { get; set; } = new();
}

public class DsmModule
{
    [JsonPropertyName("moduleKey")] public string ModuleKey { get; set; } = string.Empty;
    [JsonPropertyName("version")] public string Version { get; set; } = string.Empty;
    [JsonPropertyName("capability")] public string Capability { get; set; } = string.Empty;
    [JsonPropertyName("requiresMssql")] public bool RequiresMssql { get; set; }
    [JsonPropertyName("config")] public JsonObject Config { get; set; } = new();
}

public class DsmDatabases
{
    /// <summary>MUST resolve to MSSQL — no other engine permitted (§1, §24).</summary>
    [JsonPropertyName("engine")] public string Engine { get; set; } = "MSSQL";
    /// <summary>shared | tenant_schema | database_per_tenant | dedicated</summary>
    [JsonPropertyName("topology")] public string Topology { get; set; } = "shared";
    [JsonPropertyName("resources")] public List<DsmDatabaseResource> Resources { get; set; } = new();
}

public class DsmDatabaseResource
{
    [JsonPropertyName("name")] public string Name { get; set; } = string.Empty;
    [JsonPropertyName("purpose")] public string Purpose { get; set; } = string.Empty;
    /// <summary>shared_database_shared_schema | shared_database_tenant_schema |
    /// database_per_tenant | dedicated (§4).</summary>
    [JsonPropertyName("isolation")] public string Isolation { get; set; } = "shared_database_shared_schema";
    [JsonPropertyName("tier")] public string Tier { get; set; } = "GeneralPurpose";
    [JsonPropertyName("schemas")] public List<string> Schemas { get; set; } = new();
    [JsonPropertyName("ownerModule")] public string? OwnerModule { get; set; }
}

public class DsmEventing
{
    [JsonPropertyName("serviceBus")] public List<DsmResource> ServiceBus { get; set; } = new();
    [JsonPropertyName("eventGrid")] public List<DsmResource> EventGrid { get; set; } = new();
    [JsonPropertyName("eventHubs")] public List<DsmResource> EventHubs { get; set; } = new();
}

/// <summary>Observed State Manifest — actual deployed state (§28).</summary>
public class ObservedStateManifest
{
    [JsonPropertyName("apiVersion")] public string ApiVersion { get; set; } = "korenet/v1";
    [JsonPropertyName("kind")] public string Kind { get; set; } = "ObservedStateManifest";
    [JsonPropertyName("metadata")] public JsonObject Metadata { get; set; } = new();
    [JsonPropertyName("modules")] public List<DsmModule> Modules { get; set; } = new();
    [JsonPropertyName("databases")] public DsmDatabases Databases { get; set; } = new();
    [JsonPropertyName("services")] public List<DsmResource> Services { get; set; } = new();
    [JsonPropertyName("agents")] public List<DsmResource> Agents { get; set; } = new();
    [JsonPropertyName("nodes")] public List<DsmResource> Nodes { get; set; } = new();
    [JsonPropertyName("apis")] public List<DsmResource> Apis { get; set; } = new();
    [JsonPropertyName("connectors")] public List<DsmResource> Connectors { get; set; } = new();
    [JsonPropertyName("eventing")] public DsmEventing Eventing { get; set; } = new();
    [JsonPropertyName("policies")] public List<DsmResource> Policies { get; set; } = new();
    [JsonPropertyName("credentials")] public List<DsmResource> Credentials { get; set; } = new();
    [JsonPropertyName("health")] public JsonObject Health { get; set; } = new();
}

/// <summary>DSM diff entry (§27): ADD | CHANGE | REMOVE with impact dimensions.</summary>
public class DsmDiffEntry
{
    [JsonPropertyName("op")] public string Op { get; set; } = string.Empty;
    [JsonPropertyName("section")] public string Section { get; set; } = string.Empty;
    [JsonPropertyName("path")] public string Path { get; set; } = string.Empty;
    [JsonPropertyName("name")] public string Name { get; set; } = string.Empty;
    [JsonPropertyName("before")] public JsonNode? Before { get; set; }
    [JsonPropertyName("after")] public JsonNode? After { get; set; }
    [JsonPropertyName("impact")] public List<string> Impact { get; set; } = new();
}

/// <summary>Provisioning plan item and plan (§34).</summary>
public class ProvisioningPlanItem
{
    [JsonPropertyName("action")] public string Action { get; set; } = string.Empty; // create | change | remove
    [JsonPropertyName("resourceType")] public string ResourceType { get; set; } = string.Empty;
    [JsonPropertyName("name")] public string Name { get; set; } = string.Empty;
    [JsonPropertyName("order")] public int Order { get; set; }
    [JsonPropertyName("dependsOn")] public List<string> DependsOn { get; set; } = new();
    [JsonPropertyName("mssqlImpact")] public string? MssqlImpact { get; set; }
    [JsonPropertyName("estimatedMinutes")] public int EstimatedMinutes { get; set; }
    [JsonPropertyName("rollback")] public string Rollback { get; set; } = string.Empty;
}

public class ProvisioningPlan
{
    [JsonPropertyName("planId")] public string PlanId { get; set; } = string.Empty;
    [JsonPropertyName("dsmId")] public string DsmId { get; set; } = string.Empty;
    [JsonPropertyName("dsmVersion")] public string Version { get; set; } = string.Empty;
    [JsonPropertyName("items")] public List<ProvisioningPlanItem> Items { get; set; } = new();
    [JsonPropertyName("migrations")] public List<string> Migrations { get; set; } = new();
    [JsonPropertyName("expectedDowntimeMinutes")] public int ExpectedDowntimeMinutes { get; set; }
    [JsonPropertyName("costClass")] public string CostClass { get; set; } = "S";
    [JsonPropertyName("capacityClass")] public string CapacityClass { get; set; } = "S";
    [JsonPropertyName("rollbackPlan")] public List<string> RollbackPlan { get; set; } = new();
}

/// <summary>Drift finding (§29).</summary>
public class DriftFinding
{
    /// <summary>missing_resource | unexpected_resource | version_mismatch | schema_drift |
    /// config_drift | permission_drift | policy_drift | integration_drift |
    /// expired_certificate | missing_control | unexpected_endpoint</summary>
    [JsonPropertyName("type")] public string Type { get; set; } = string.Empty;
    [JsonPropertyName("severity")] public string Severity { get; set; } = "medium";
    [JsonPropertyName("section")] public string Section { get; set; } = string.Empty;
    [JsonPropertyName("name")] public string Name { get; set; } = string.Empty;
    [JsonPropertyName("desired")] public JsonNode? Desired { get; set; }
    [JsonPropertyName("observed")] public JsonNode? Observed { get; set; }
    [JsonPropertyName("impact")] public string Impact { get; set; } = string.Empty;
}

/// <summary>Policy evaluation result.</summary>
public class PolicyOutcome
{
    [JsonPropertyName("decision")] public string Decision { get; set; } = "ALLOW";
    [JsonPropertyName("matchedPolicies")] public List<PolicyMatch> MatchedPolicies { get; set; } = new();
    [JsonPropertyName("blocking")] public bool Blocking { get; set; }
}

public class PolicyMatch
{
    [JsonPropertyName("policyKey")] public string PolicyKey { get; set; } = string.Empty;
    [JsonPropertyName("decision")] public string Decision { get; set; } = string.Empty;
    [JsonPropertyName("reason")] public string Reason { get; set; } = string.Empty;
    [JsonPropertyName("severity")] public string Severity { get; set; } = string.Empty;
}

/// <summary>Blueprint — human-readable pre-DSM architecture narrative (§23).</summary>
public class OnboardingBlueprint
{
    [JsonPropertyName("onboardingId")] public string OnboardingId { get; set; } = string.Empty;
    [JsonPropertyName("identity")] public JsonObject Identity { get; set; } = new();
    [JsonPropertyName("hierarchy")] public JsonObject Hierarchy { get; set; } = new();
    [JsonPropertyName("template")] public string Template { get; set; } = string.Empty;
    [JsonPropertyName("capabilities")] public List<string> Capabilities { get; set; } = new();
    [JsonPropertyName("modules")] public List<string> Modules { get; set; } = new();
    [JsonPropertyName("mssqlArchitecture")] public JsonObject MssqlArchitecture { get; set; } = new();
    [JsonPropertyName("infrastructure")] public List<string> Infrastructure { get; set; } = new();
    [JsonPropertyName("integrations")] public List<string> Integrations { get; set; } = new();
    [JsonPropertyName("security")] public List<string> Security { get; set; } = new();
    [JsonPropertyName("compliance")] public List<string> Compliance { get; set; } = new();
    [JsonPropertyName("risk")] public List<string> Risk { get; set; } = new();
    [JsonPropertyName("training")] public JsonObject Training { get; set; } = new();
    [JsonPropertyName("implementationSequence")] public List<string> ImplementationSequence { get; set; } = new();
    [JsonPropertyName("activationCriteria")] public List<string> ActivationCriteria { get; set; } = new();
}
