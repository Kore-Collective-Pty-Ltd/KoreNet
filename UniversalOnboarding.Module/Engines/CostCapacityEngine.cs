using UniversalOnboarding.Module.Models;

namespace UniversalOnboarding.Module.Engines;

/// <summary>
/// Cost / Capacity model (§45) + deployment strategy selection (§43).
/// Pure and deterministic — same manifest in, same report out. The report is a
/// coarse capacity/cost classification (never a price quote) used by planners,
/// the reconstruction bundle (§42) and dashboards.
/// </summary>
public class CostCapacityEngine
{
    private static readonly string[] SovereignKinds = { "COUNTRY", "KINGDOM", "REGULATOR", "KORENATION_ENTITY" };
    private static readonly string[] BlueGreenKinds = { "BANK", "COUNTRY", "KINGDOM", "REGULATOR" };
    private static readonly string[] FinancialCapabilities = { "settlement", "treasury", "payments", "custody", "digital-assets" };

    /// <summary>§45 report — deterministic classification over the DSM.</summary>
    public CostCapacityReport Compute(DesiredStateManifest dsm, string? kind = null)
    {
        kind ??= dsm.Identity["kind"]?.GetValue<string>();
        var topology = dsm.Databases.Topology;
        var dedicatedResources = dsm.Databases.Resources.Count(r => r.Isolation == "dedicated");
        var dedicated = topology == "dedicated" || dedicatedResources > 0;
        var sovereign = dedicated || SovereignKinds.Contains(kind);
        var dbCount = dsm.Databases.Resources.Count;
        var moduleCount = dsm.Modules.Count;
        var mssqlModules = dsm.Modules.Count(m => m.RequiresMssql);
        var score = dedicatedResources * 3 + dbCount + moduleCount;
        var financial = FinancialCapabilities.Count(dsm.Capabilities.Contains);

        // MSSQL tier ladder (S0 → GP_Gen5 → BC_Gen5 → HS_Gen5 → P-series).
        var mssqlTier = dedicated
            ? moduleCount switch { <= 8 => "BC_Gen5_8", <= 20 => "HS_Gen5_8", _ => "P15" }
            : topology switch
            {
                "database_per_tenant" => score switch { <= 8 => "GP_Gen5_4", <= 16 => "GP_Gen5_8", _ => "HS_Gen5_8" },
                "tenant_schema" => score <= 10 ? "S2" : "S3",
                _ => score switch { <= 4 => "S0", <= 10 => "S1", <= 20 => "S2", _ => "S3" }
            };

        var drClass = sovereign || dedicated
            ? "geo"
            : topology != "shared" || financial > 0 || !string.IsNullOrEmpty(dsm.Metadata.Jurisdiction)
                ? "zone"
                : "none";

        var costClass = sovereign
            ? "SOVEREIGN"
            : score switch { <= 4 => "LOW", <= 10 => "MEDIUM", _ => "HIGH" };

        var capacityClass = sovereign
            ? "SOVEREIGN"
            : (moduleCount + dsm.Eventing.ServiceBus.Count) switch { <= 4 => "SMALL", <= 10 => "MEDIUM", _ => "LARGE" };

        return new CostCapacityReport
        {
            MssqlTier = mssqlTier,
            ComputeClass = sovereign ? "sovereign" : topology == "shared" ? "shared" : "standard",
            StorageGbEstimate = Math.Max(100, dbCount * 250 + mssqlModules * 50 + (dedicated ? 512 : 0)),
            BackupClass = sovereign ? "pitr-35d-geo"
                : topology switch
                {
                    "database_per_tenant" => "pitr-35d",
                    "tenant_schema" => "pitr-14d",
                    _ => "basic-7d"
                },
            DrClass = drClass,
            ServiceBusTier = sovereign || moduleCount > 10 ? "Premium" : "Standard",
            NetworkingClass = sovereign ? "sovereign-isolated" : topology == "shared" ? "standard" : "private-endpoints",
            MonitoringClass = sovereign ? "sovereign" : moduleCount > 10 ? "enhanced" : topology == "shared" ? "basic" : "standard",
            SupportClass = sovereign ? "sovereign" : score > 10 ? "premier" : "standard",
            CostClass = costClass,
            CapacityClass = capacityClass,
            EstimatedMonthlyClass = costClass switch
            {
                "SOVEREIGN" => "10000+",
                "HIGH" => "2000-10000",
                "MEDIUM" => "500-2000",
                _ => "under-500"
            },
            GrowthModel = new GrowthModel
            {
                ExpectedUsersFactor = Math.Round(1.0 + moduleCount * 0.10 + (sovereign ? 1.0 : 0), 1),
                ExpectedTxnFactor = Math.Round(1.0 + moduleCount * 0.15 + financial * 0.5 + (dedicated ? 1.5 : 0), 1)
            }
        };
    }

    /// <summary>
    /// §43 deployment strategy. Blue/green is mandatory where a rolling update
    /// could interrupt regulated or settlement traffic: dedicated MSSQL
    /// topology, sovereign/bank kinds, or settlement/treasury capabilities.
    /// </summary>
    public DeploymentStrategyResult DeploymentStrategy(DesiredStateManifest dsm, string? kind = null)
    {
        kind ??= dsm.Identity["kind"]?.GetValue<string>();
        var dedicated = dsm.Databases.Topology == "dedicated"
                        || dsm.Databases.Resources.Any(r => r.Isolation == "dedicated");
        var settlementOrTreasury = dsm.Capabilities.Any(c =>
            c.Contains("settlement", StringComparison.OrdinalIgnoreCase)
            || c.Contains("treasury", StringComparison.OrdinalIgnoreCase));

        string reason;
        if (dedicated)
            reason = "dedicated MSSQL topology mandates zero-downtime cutover";
        else if (BlueGreenKinds.Contains(kind))
            reason = $"onboarding kind {kind} mandates zero-downtime cutover";
        else if (settlementOrTreasury)
            reason = "settlement/treasury capabilities require atomic traffic switch";
        else
            return new DeploymentStrategyResult
            {
                Strategy = "rolling",
                Reason = "shared non-regulated workload — batched rolling update is sufficient",
                SwitchCriteria = new List<string>
                {
                    "preflight.critical_failures == 0",
                    "batch.health == healthy",
                    "max_unavailable <= 1"
                }
            };

        return new DeploymentStrategyResult
        {
            Strategy = "blue_green",
            Reason = reason,
            SwitchCriteria = new List<string>
            {
                "green_environment.provisioned == true",
                "green.health_checks == pass",
                "smoke_tests == pass",
                "preflight.critical_failures == 0",
                "approval.cutover_authorized == true",
                "traffic_shift.ramped == true"
            }
        };
    }
}

/// <summary>§45 cost / capacity classification report.</summary>
public class CostCapacityReport
{
    public string MssqlTier { get; set; } = "S0";
    public string ComputeClass { get; set; } = "shared";
    public int StorageGbEstimate { get; set; }
    public string BackupClass { get; set; } = "basic-7d";
    /// <summary>none | zone | geo — driven by jurisdiction + sovereignty.</summary>
    public string DrClass { get; set; } = "none";
    public string ServiceBusTier { get; set; } = "Standard";
    public string NetworkingClass { get; set; } = "standard";
    public string MonitoringClass { get; set; } = "basic";
    public string SupportClass { get; set; } = "standard";
    /// <summary>LOW | MEDIUM | HIGH | SOVEREIGN.</summary>
    public string CostClass { get; set; } = "LOW";
    /// <summary>SMALL | MEDIUM | LARGE | SOVEREIGN.</summary>
    public string CapacityClass { get; set; } = "SMALL";
    public string EstimatedMonthlyClass { get; set; } = "under-500";
    public GrowthModel GrowthModel { get; set; } = new();
}

public class GrowthModel
{
    public double ExpectedUsersFactor { get; set; } = 1.0;
    public double ExpectedTxnFactor { get; set; } = 1.0;
}

public class DeploymentStrategyResult
{
    /// <summary>rolling | blue_green (§43).</summary>
    public string Strategy { get; set; } = "rolling";
    public string Reason { get; set; } = string.Empty;
    public List<string> SwitchCriteria { get; set; } = new();
}
