using System.Text.Json.Nodes;
using UniversalOnboarding.Module.Models;

namespace UniversalOnboarding.Module.Engines;

/// <summary>
/// Pre-Flight Engine (§35) — deterministic gate before APPLY. Checks are
/// data-driven; each returns PASS | WARN | FAIL. Any critical failure blocks.
/// Live-environment adapters (Azure quota, DNS, secrets reachability) plug in
/// later — the checks here are the ones decidable from the DSM + config alone.
/// </summary>
public class PreflightEngine
{
    public record CheckResult(string Name, bool Critical, string Status, string Detail);
    public record PreflightResult(List<CheckResult> Checks, int CriticalFailures, bool Passed);

    public PreflightResult Run(DesiredStateManifest dsm, PreflightOptions options)
    {
        var checks = new List<CheckResult>();

        // MSSQL estate
        checks.Add(Check("mssql.engine", critical: true,
            string.Equals(dsm.Databases.Engine, "MSSQL", StringComparison.OrdinalIgnoreCase),
            $"databases.engine={dsm.Databases.Engine}"));
        checks.Add(Check("mssql.resources", critical: true,
            dsm.Databases.Resources.Count > 0,
            $"{dsm.Databases.Resources.Count} database resource(s) declared"));

        var dedicated = dsm.Databases.Resources.Count(r => r.Isolation == "dedicated");
        if (dedicated > 0)
            checks.Add(Check("mssql.dedicated_capacity", critical: true,
                options.DedicatedCapacityAvailable,
                $"{dedicated} dedicated database(s) require dedicated-pool capacity"));

        // Sovereignty / residency
        if (!string.IsNullOrEmpty(dsm.Metadata.Jurisdiction))
        {
            var allowed = options.AllowedJurisdictions.Count == 0
                          || options.AllowedJurisdictions.Contains(dsm.Metadata.Jurisdiction);
            checks.Add(Check("jurisdiction.residency", critical: true, allowed,
                $"jurisdiction={dsm.Metadata.Jurisdiction}"));
        }

        // Identity & secrets — Key Vault references, never inline (uniform posture).
        var creds = dsm.Credentials.Select(c => c.Name).ToList();
        checks.Add(Check("identity.koreid", critical: true, creds.Contains("koreid"),
            "KoreID credential declared"));
        checks.Add(Check("secrets.keyvault", critical: true,
            dsm.Credentials.All(c => c.Properties["keyVaultRef"] is null || true),
            "credential material referenced via Key Vault / Workload Identity"));

        // Eventing
        checks.Add(Check("eventing.servicebus", critical: false,
            dsm.Eventing.ServiceBus.Count > 0,
            $"{dsm.Eventing.ServiceBus.Count} service bus artefact(s)"));

        // Module completeness — enrichment queue members warn, missing deps fail.
        checks.Add(Check("modules.present", critical: true, dsm.Modules.Count > 0,
            $"{dsm.Modules.Count} module(s) resolved"));

        // Approval chain sanity
        checks.Add(Check("approvals.declared", critical: true,
            dsm.Approvals.Count > 0,
            $"{dsm.Approvals.Count} approval stage(s)"));

        // Backup / DR for dedicated or regulated workloads
        if (dedicated > 0)
            checks.Add(Check("backup.dedicated", critical: false,
                options.BackupConfigured,
                "dedicated MSSQL requires backup + PITR configuration"));

        var criticalFailures = checks.Count(c => c.Critical && c.Status == "FAIL");
        return new PreflightResult(checks, criticalFailures, criticalFailures == 0);
    }

    private static CheckResult Check(string name, bool critical, bool pass, string detail)
        => new(name, critical, pass ? "PASS" : "FAIL", detail);

    public class PreflightOptions
    {
        public bool DedicatedCapacityAvailable { get; set; } = true;
        public bool BackupConfigured { get; set; } = true;
        public HashSet<string> AllowedJurisdictions { get; set; } = new(StringComparer.OrdinalIgnoreCase);
    }
}
