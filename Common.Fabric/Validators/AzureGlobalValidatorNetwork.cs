using System;
using System.Collections.Generic;
using System.Linq;
using System.Net.Http;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using Common.Fabric.Services;
using Common.Fabric.Models;

namespace Common.Fabric.Validators
{
    public interface IAzureGlobalValidatorNetwork
    {
        Task<ValidatorNetworkStatus> GetNetworkStatusAsync(CancellationToken ct = default);
        Task<List<ValidatorNode>> GetActiveValidatorsAsync(string? region = null, CancellationToken ct = default);
        Task<ValidatorDeploymentResult> DeployValidatorToRegionAsync(string region, ValidatorConfig config, CancellationToken ct = default);
        Task<DisasterRecoveryResult> ExecuteDisasterRecoveryAsync(string failedRegion, CancellationToken ct = default);
        Task<ComplianceValidationResult> ValidateDataResidencyComplianceAsync(string region, CancellationToken ct = default);
    }

    /// <summary>
    /// ULL validator network backed by the shared ULL state store. A validator is either a
    /// SELF validator (a running ULL host replica that heartbeats into the store and processes
    /// core-ledger ingestion) or a REMOTE validator (an external ULL node registered by
    /// endpoint and only counted ACTIVE while its HTTPS health probe succeeds). Nothing is
    /// counted that has not proven itself alive.
    /// </summary>
    public class AzureGlobalValidatorNetwork : IAzureGlobalValidatorNetwork
    {
        public static readonly TimeSpan SelfHeartbeatTtl = TimeSpan.FromSeconds(90);
        public static readonly TimeSpan RemoteProbeFreshness = TimeSpan.FromMinutes(3);

        private static readonly HttpClient Probe = new() { Timeout = TimeSpan.FromSeconds(8) };

        // Azure published region pairs.
        public static readonly IReadOnlyDictionary<string, string> RegionPairs = new Dictionary<string, string>(StringComparer.OrdinalIgnoreCase)
        {
            ["eastus"] = "westus", ["westus"] = "eastus",
            ["eastus2"] = "centralus", ["centralus"] = "eastus2",
            ["westus2"] = "westcentralus", ["westcentralus"] = "westus2",
            ["westus3"] = "eastus", ["northcentralus"] = "southcentralus", ["southcentralus"] = "northcentralus",
            ["canadacentral"] = "canadaeast", ["canadaeast"] = "canadacentral",
            ["brazilsouth"] = "southcentralus",
            ["northeurope"] = "westeurope", ["westeurope"] = "northeurope",
            ["uksouth"] = "ukwest", ["ukwest"] = "uksouth",
            ["francecentral"] = "francesouth", ["francesouth"] = "francecentral",
            ["germanywestcentral"] = "germanynorth", ["germanynorth"] = "germanywestcentral",
            ["norwayeast"] = "norwaywest", ["norwaywest"] = "norwayeast",
            ["switzerlandnorth"] = "switzerlandwest", ["switzerlandwest"] = "switzerlandnorth",
            ["swedencentral"] = "swedensouth",
            ["uaenorth"] = "uaecentral", ["uaecentral"] = "uaenorth",
            ["southafricanorth"] = "southafricawest", ["southafricawest"] = "southafricanorth",
            ["eastasia"] = "southeastasia", ["southeastasia"] = "eastasia",
            ["japaneast"] = "japanwest", ["japanwest"] = "japaneast",
            ["koreacentral"] = "koreasouth", ["koreasouth"] = "koreacentral",
            ["centralindia"] = "southindia", ["southindia"] = "centralindia",
            ["australiaeast"] = "australiasoutheast", ["australiasoutheast"] = "australiaeast"
        };

        private readonly ILogger<AzureGlobalValidatorNetwork> _logger;
        private readonly Common.Fabric.ULL.IULLStateStore _store;
        private readonly string _hostRegion;

        public AzureGlobalValidatorNetwork(
            ILogger<AzureGlobalValidatorNetwork> logger,
            Common.Fabric.ULL.IULLStateStore store,
            Microsoft.Extensions.Configuration.IConfiguration configuration)
        {
            _logger = logger;
            _store = store;
            _hostRegion = ResolveHostRegion(configuration);
        }

        public static string ResolveHostRegion(Microsoft.Extensions.Configuration.IConfiguration configuration) =>
            (configuration["ULL:Region"] ?? configuration["AZURE_REGION"] ?? Environment.GetEnvironmentVariable("AZURE_REGION") ?? "eastus")
                .Trim().ToLowerInvariant();

        public string HostRegion => _hostRegion;

        private async Task<(Common.Fabric.ULL.ULLValidatorRecord Record, bool Active)> EvaluateAsync(Common.Fabric.ULL.ULLValidatorRecord v)
        {
            if (v.Kind == "SELF")
                return (v, await _store.IsValidatorAliveAsync(v.ValidatorId));
            var fresh = v.LastProbeAt.HasValue && DateTime.UtcNow - v.LastProbeAt.Value <= RemoteProbeFreshness;
            var ok = v.LastProbeStatus is >= 200 and < 300;
            return (v, fresh && ok);
        }

        public async Task<ValidatorNetworkStatus> GetNetworkStatusAsync(CancellationToken ct = default)
        {
            var evaluated = new List<(Common.Fabric.ULL.ULLValidatorRecord Record, bool Active)>();
            foreach (var v in await _store.GetValidatorsAsync())
                evaluated.Add(await EvaluateAsync(v));

            var stats = await _store.GetIngestionStatsAsync();
            var networkTps = stats.AppliedLastMinute / 60.0;

            var regionStatuses = evaluated
                .GroupBy(e => e.Record.Region)
                .Select(g => new RegionStatus
                {
                    Region = g.Key,
                    TotalValidators = g.Count(),
                    ActiveValidators = g.Count(e => e.Active),
                    AverageLatency = g.Where(e => e.Record.LastProbeLatencyMs.HasValue).Select(e => e.Record.LastProbeLatencyMs!.Value).DefaultIfEmpty(0).Average(),
                    ThroughputTPS = g.Any(e => e.Active && e.Record.Kind == "SELF") ? networkTps : 0,
                    LastHealthCheck = g.Select(e => e.Record.LastProbeAt ?? e.Record.RegisteredAt).Max(),
                    ComplianceStatus = GetRegionComplianceLevel(g.Key)
                })
                .OrderBy(r => r.Region)
                .ToList();

            var total = evaluated.Count;
            var active = evaluated.Count(e => e.Active);
            return new ValidatorNetworkStatus
            {
                TotalRegions = regionStatuses.Count,
                TotalValidators = total,
                ActiveValidators = active,
                NetworkLatency = regionStatuses.Where(r => r.AverageLatency > 0).Select(r => r.AverageLatency).DefaultIfEmpty(0).Average(),
                NetworkThroughput = networkTps,
                RegionStatuses = regionStatuses,
                LastUpdated = DateTime.UtcNow,
                OverallHealth = total == 0 ? "NO_VALIDATORS" : active == total ? "HEALTHY" : active == 0 ? "DOWN" : "DEGRADED"
            };
        }

        public async Task<List<ValidatorNode>> GetActiveValidatorsAsync(string? region = null, CancellationToken ct = default)
        {
            var nodes = new List<ValidatorNode>();
            foreach (var v in await _store.GetValidatorsAsync())
            {
                if (region != null && !string.Equals(v.Region, region, StringComparison.OrdinalIgnoreCase))
                    continue;
                var (rec, active) = await EvaluateAsync(v);
                if (active)
                    nodes.Add(ToNode(rec, "ACTIVE"));
            }
            return nodes;
        }

        private static ValidatorNode ToNode(Common.Fabric.ULL.ULLValidatorRecord v, string status) => new()
        {
            Id = v.ValidatorId,
            Region = v.Region,
            Endpoint = v.Endpoint,
            Tier = v.Tier,
            Status = status,
            DeployedAt = v.RegisteredAt,
            LastHealthCheck = v.LastProbeAt ?? v.RegisteredAt,
            Capabilities = v.Capabilities,
            ComplianceLevel = v.ComplianceLevel
        };

        /// <summary>
        /// Registers a REMOTE validator. Requires config.Settings["endpoint"] (absolute HTTPS URL
        /// of a running ULL node). The node is probed at {endpoint}/health and registered only if
        /// the probe returns 2xx. Infrastructure itself is provisioned through the gated runbook
        /// RB-ULL-VALIDATOR-DEPLOY-001; this call admits a provisioned node to the network.
        /// </summary>
        public async Task<ValidatorDeploymentResult> DeployValidatorToRegionAsync(string region, ValidatorConfig config, CancellationToken ct = default)
        {
            var started = DateTime.UtcNow;
            region = (region ?? string.Empty).Trim().ToLowerInvariant();
            ValidatorDeploymentResult Fail(string msg) => new() { Region = region, IsSuccess = false, ErrorMessage = msg, DeployedAt = DateTime.UtcNow };

            if (!RegionPairs.ContainsKey(region))
                return Fail($"unsupported Azure region '{region}'");
            if (string.IsNullOrWhiteSpace(config.Tier))
                return Fail("validator tier is required");
            if (config.Capabilities.Count == 0)
                return Fail("validator capabilities must be declared");
            if (!config.Settings.TryGetValue("endpoint", out var endpointRaw) ||
                !Uri.TryCreate(endpointRaw, UriKind.Absolute, out var endpoint) || endpoint.Scheme != Uri.UriSchemeHttps)
                return Fail("settings.endpoint must be the absolute HTTPS URL of a running ULL validator node — provision it via RB-ULL-VALIDATOR-DEPLOY-001 first");

            var (status, latency, detail) = await ProbeAsync(endpoint, ct);
            if (status is not (>= 200 and < 300))
                return Fail($"validator endpoint probe failed: {detail}");

            var id = $"ull-val-{region}-{Convert.ToHexString(System.Security.Cryptography.SHA256.HashData(System.Text.Encoding.UTF8.GetBytes(endpoint.AbsoluteUri)))[..12].ToLowerInvariant()}";
            var record = new Common.Fabric.ULL.ULLValidatorRecord
            {
                ValidatorId = id,
                Region = region,
                Endpoint = endpoint.AbsoluteUri.TrimEnd('/'),
                Tier = config.Tier,
                Kind = "REMOTE",
                Capabilities = config.Capabilities.Append($"paired:{RegionPairs[region]}").Distinct(StringComparer.OrdinalIgnoreCase).ToList(),
                ComplianceLevel = GetRegionComplianceLevel(region),
                RegisteredAt = DateTime.UtcNow,
                LastProbeAt = DateTime.UtcNow,
                LastProbeStatus = status,
                LastProbeLatencyMs = latency,
                LastProbeDetail = detail
            };
            await _store.UpsertValidatorAsync(record);
            _logger.LogInformation("ULL: registered REMOTE validator {ValidatorId} in {Region} at {Endpoint} (probe {Status} in {Latency}ms)", id, region, record.Endpoint, status, latency);

            return new ValidatorDeploymentResult
            {
                ValidatorId = id,
                Region = region,
                IsSuccess = true,
                Endpoint = record.Endpoint,
                DeploymentTime = DateTime.UtcNow - started,
                ComplianceValidation = !string.IsNullOrEmpty(record.ComplianceLevel),
                PairedRegion = RegionPairs[region],
                DeployedAt = DateTime.UtcNow
            };
        }

        public static async Task<(int? Status, double LatencyMs, string Detail)> ProbeAsync(Uri endpoint, CancellationToken ct)
        {
            var sw = System.Diagnostics.Stopwatch.StartNew();
            try
            {
                using var resp = await Probe.GetAsync(new Uri(endpoint, endpoint.AbsolutePath.TrimEnd('/') + "/health"), ct);
                sw.Stop();
                return ((int)resp.StatusCode, sw.Elapsed.TotalMilliseconds, $"{(int)resp.StatusCode} {resp.ReasonPhrase}");
            }
            catch (Exception ex) when (ex is not OperationCanceledException || !ct.IsCancellationRequested)
            {
                sw.Stop();
                return (null, sw.Elapsed.TotalMilliseconds, ex.Message);
            }
        }

        /// <summary>
        /// Fails a region over to its Azure pair. ULL state lives in the shared store, so no
        /// ledger data is lost (RPO zero against the store). Failover succeeds only if the paired
        /// region has at least one ACTIVE validator to carry load; failed-region validators that
        /// no longer prove liveness are deregistered.
        /// </summary>
        public async Task<DisasterRecoveryResult> ExecuteDisasterRecoveryAsync(string failedRegion, CancellationToken ct = default)
        {
            failedRegion = (failedRegion ?? string.Empty).Trim().ToLowerInvariant();
            var result = new DisasterRecoveryResult { FailedRegion = failedRegion, RecoveredAt = DateTime.UtcNow, DataReplicationStatus = "SHARED_STATE_STORE" };
            if (!RegionPairs.TryGetValue(failedRegion, out var paired))
            {
                result.ErrorMessage = $"no Azure pair for region '{failedRegion}'";
                return result;
            }
            result.RecoveryRegion = paired;

            var pairedActive = await GetActiveValidatorsAsync(paired, ct);
            if (pairedActive.Count == 0)
            {
                result.ErrorMessage = $"paired region {paired} has no ACTIVE validator to assume load — register one before failing over";
                return result;
            }

            var migrated = 0;
            foreach (var v in (await _store.GetValidatorsAsync()).Where(v => v.Region == failedRegion))
            {
                var (_, active) = await EvaluateAsync(v);
                if (active)
                {
                    result.RecoveryActions.Add($"{v.ValidatorId} still ACTIVE — left registered");
                    continue;
                }
                await _store.RemoveValidatorAsync(v.ValidatorId);
                migrated++;
                result.RecoveryActions.Add($"deregistered failed validator {v.ValidatorId}; load carried by {pairedActive.Count} ACTIVE validator(s) in {paired}");
            }

            result.IsSuccess = true;
            result.ValidatorsMigrated = migrated;
            result.RecoveryPointObjective = TimeSpan.Zero;
            result.RecoveryTimeObjective = SelfHeartbeatTtl;
            return result;
        }

        /// <summary>
        /// Data-residency checks computed from real ULL state: each institution whose jurisdiction
        /// requires in-country processing is checked against the regions of the validators that
        /// are actually processing ledger entries.
        /// </summary>
        public async Task<ComplianceValidationResult> ValidateDataResidencyComplianceAsync(string region, CancellationToken ct = default)
        {
            region = (region ?? string.Empty).Trim().ToLowerInvariant();
            var checks = new List<ComplianceCheck>();
            var now = DateTime.UtcNow;

            var supported = RegionPairs.ContainsKey(region);
            checks.Add(Check("REGION_SUPPORTED", "INFRASTRUCTURE", supported,
                supported ? $"{region} is a supported Azure region (pair {RegionPairs[region]})" : $"{region} is not a supported Azure region", now));

            var all = await _store.GetValidatorsAsync();
            var inRegion = all.Where(v => v.Region == region).ToList();
            var insecure = inRegion.Where(v => v.Kind == "REMOTE" && !v.Endpoint.StartsWith("https://", StringComparison.OrdinalIgnoreCase)).Select(v => v.ValidatorId).ToList();
            checks.Add(Check("TRANSPORT_TLS", "SECURITY", insecure.Count == 0,
                insecure.Count == 0 ? $"{inRegion.Count} validator(s) in {region}; all remote endpoints HTTPS" : $"non-HTTPS validators: {string.Join(",", insecure)}", now));

            var processingRegions = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
            foreach (var v in all)
                if (v.Kind == "SELF" && await _store.IsValidatorAliveAsync(v.ValidatorId))
                    processingRegions.Add(v.Region);

            foreach (var group in (await _store.GetInstitutionsAsync()).GroupBy(i => i.Jurisdiction))
            {
                var required = ResidencyRegions(group.Key);
                if (required == null || !required.Contains(region))
                    continue;
                var outside = processingRegions.Where(r => !required.Contains(r)).ToList();
                checks.Add(Check($"RESIDENCY_{group.Key}", "DATA_RESIDENCY", outside.Count == 0,
                    outside.Count == 0
                        ? $"{group.Count()} {group.Key} institution(s) processed only in {string.Join(",", processingRegions)}"
                        : $"{group.Count()} {group.Key} institution(s) ({string.Join(",", group.Select(i => i.InstitutionId))}) have ledger data processed in {string.Join(",", outside)} — outside {group.Key} residency regions {string.Join(",", required)}",
                    now));
            }

            return new ComplianceValidationResult
            {
                Region = region,
                IsCompliant = checks.All(c => c.IsCompliant),
                ComplianceChecks = checks,
                Issues = checks.Where(c => !c.IsCompliant).Select(c => c.Details).ToList(),
                ComplianceLevel = GetRegionComplianceLevel(region),
                ProofHash = Convert.ToHexString(System.Security.Cryptography.SHA256.HashData(System.Text.Encoding.UTF8.GetBytes(
                    System.Text.Json.JsonSerializer.Serialize(checks.Select(c => new { c.RuleName, c.IsCompliant, c.Details }))))).ToLowerInvariant(),
                ValidatedAt = now,
                NextValidationDate = now.AddDays(1)
            };
        }

        private static ComplianceCheck Check(string name, string type, bool ok, string details, DateTime at) => new()
        {
            CheckName = name, RuleName = name, RuleType = type, CheckType = type,
            IsCompliant = ok, Passed = ok, Status = ok ? "PASS" : "FAIL", Score = ok ? 100 : 0,
            Details = details, Description = details, ValidatedAt = at, LastChecked = at
        };

        /// <summary>Jurisdictions whose regulation requires in-country processing of payment data.</summary>
        public static HashSet<string>? ResidencyRegions(string jurisdiction) => (jurisdiction ?? string.Empty).ToUpperInvariant() switch
        {
            "ZA" => new HashSet<string>(StringComparer.OrdinalIgnoreCase) { "southafricanorth", "southafricawest" },
            "IN" => new HashSet<string>(StringComparer.OrdinalIgnoreCase) { "centralindia", "southindia" },
            "AE" => new HashSet<string>(StringComparer.OrdinalIgnoreCase) { "uaenorth", "uaecentral" },
            "CH" => new HashSet<string>(StringComparer.OrdinalIgnoreCase) { "switzerlandnorth", "switzerlandwest" },
            _ => null
        };

        public static string GetRegionComplianceLevel(string region)
        {
            var r = (region ?? string.Empty).ToLowerInvariant();
            if (r.StartsWith("southafrica")) return "POPIA";
            if (r.StartsWith("uk")) return "UK_GDPR";
            if (r.Contains("europe") || r.StartsWith("france") || r.StartsWith("germany") || r.StartsWith("norway") || r.StartsWith("sweden")) return "GDPR";
            if (r.StartsWith("switzerland")) return "FADP";
            if (r.StartsWith("canada")) return "PIPEDA";
            if (r.StartsWith("australia")) return "PRIVACY_ACT_AU";
            if (r.StartsWith("brazil")) return "LGPD";
            if (r.StartsWith("japan")) return "APPI";
            if (r.StartsWith("korea")) return "PIPA";
            if (r.Contains("india")) return "DPDP";
            if (r.StartsWith("uae")) return "UAE_PDPL";
            if (r.Contains("asia")) return "PDPA";
            if (r is "eastus" or "eastus2" or "westus" or "westus2" or "westus3" or "centralus" or "northcentralus" or "southcentralus" or "westcentralus") return "US_FEDERAL";
            return "UNCLASSIFIED";
        }
    }

    public class ValidatorNetworkStatus
    {
        public int TotalRegions { get; set; }
        public int TotalValidators { get; set; }
        public int ActiveValidators { get; set; }
        public double NetworkLatency { get; set; }
        public double NetworkThroughput { get; set; }
        public List<RegionStatus> RegionStatuses { get; set; } = new();
        public DateTime LastUpdated { get; set; }
        public string OverallHealth { get; set; } = string.Empty;
    }

    public class RegionStatus
    {
        public string Region { get; set; } = string.Empty;
        public int TotalValidators { get; set; }
        public int ActiveValidators { get; set; }
        public double AverageLatency { get; set; }
        public double ThroughputTPS { get; set; }
        public DateTime LastHealthCheck { get; set; }
        public string ComplianceStatus { get; set; } = string.Empty;
    }

    public class ValidatorNode
    {
        public string Id { get; set; } = string.Empty;
        public string Region { get; set; } = string.Empty;
        public string Endpoint { get; set; } = string.Empty;
        public string Tier { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public DateTime DeployedAt { get; set; }
        public DateTime LastHealthCheck { get; set; }
        public List<string> Capabilities { get; set; } = new();
        public string ComplianceLevel { get; set; } = string.Empty;
    }

    public class ValidatorConfig
    {
        public string Tier { get; set; } = string.Empty;
        public List<string> Capabilities { get; set; } = new();
        public Dictionary<string, string> Settings { get; set; } = new();
    }

    public class ValidatorDeploymentResult
    {
        public string ValidatorId { get; set; } = string.Empty;
        public string Region { get; set; } = string.Empty;
        public bool IsSuccess { get; set; }
        public string Endpoint { get; set; } = string.Empty;
        public TimeSpan DeploymentTime { get; set; }
        public bool ComplianceValidation { get; set; }
        public string? PairedRegion { get; set; }
        public string ErrorMessage { get; set; } = string.Empty;
        public DateTime DeployedAt { get; set; }
    }

    public class DisasterRecoveryResult
    {
        public string FailedRegion { get; set; } = string.Empty;
        public string RecoveryRegion { get; set; } = string.Empty;
        public bool IsSuccess { get; set; }
        public TimeSpan RecoveryTimeObjective { get; set; }
        public TimeSpan RecoveryPointObjective { get; set; }
        public int ValidatorsMigrated { get; set; }
        public string DataReplicationStatus { get; set; } = string.Empty;
        public List<string> RecoveryActions { get; set; } = new();
        public string ErrorMessage { get; set; } = string.Empty;
        public DateTime RecoveredAt { get; set; }
    }

    public class ComplianceRule
    {
        public string Name { get; set; } = string.Empty;
        public string Type { get; set; } = string.Empty;
        public string Description { get; set; } = string.Empty;
    }
}
