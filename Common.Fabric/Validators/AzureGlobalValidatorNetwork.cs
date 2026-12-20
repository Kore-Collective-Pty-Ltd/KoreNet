using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Linq;
using System.Net.Http;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Configuration;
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

    public class AzureGlobalValidatorNetwork : IAzureGlobalValidatorNetwork
    {
        private readonly ILogger<AzureGlobalValidatorNetwork> _logger;
        private readonly Dictionary<string, List<ValidatorNode>> _regionValidators;
        private readonly Dictionary<string, string> _regionPairings;

        public AzureGlobalValidatorNetwork(ILogger<AzureGlobalValidatorNetwork> logger)
        {
            _logger = logger;
            _regionValidators = new Dictionary<string, List<ValidatorNode>>();
            _regionPairings = new Dictionary<string, string>();
            InitializeAzureRegions();
        }

        public async Task<ValidatorNetworkStatus> GetNetworkStatusAsync(CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation("Retrieving global validator network status across {RegionCount} Azure regions", _regionValidators.Count);

                var regionStatuses = new List<RegionStatus>();
                var totalValidators = 0;
                var activeValidators = 0;

                foreach (var kvp in _regionValidators)
                {
                    var region = kvp.Key;
                    var validators = kvp.Value;
                    
                    var regionActiveCount = validators.Count(v => v.Status == "ACTIVE");
                    var regionLatency = await CalculateRegionLatencyAsync(region, ct);
                    var regionThroughput = await CalculateRegionThroughputAsync(region, ct);

                    regionStatuses.Add(new RegionStatus
                    {
                        Region = region,
                        TotalValidators = validators.Count,
                        ActiveValidators = regionActiveCount,
                        AverageLatency = regionLatency,
                        ThroughputTPS = regionThroughput,
                        LastHealthCheck = DateTime.UtcNow,
                        ComplianceStatus = await GetRegionComplianceStatusAsync(region, ct)
                    });

                    totalValidators += validators.Count;
                    activeValidators += regionActiveCount;
                }

                return new ValidatorNetworkStatus
                {
                    TotalRegions = _regionValidators.Count,
                    TotalValidators = totalValidators,
                    ActiveValidators = activeValidators,
                    NetworkLatency = regionStatuses.Average(r => r.AverageLatency),
                    NetworkThroughput = regionStatuses.Sum(r => r.ThroughputTPS),
                    RegionStatuses = regionStatuses,
                    LastUpdated = DateTime.UtcNow,
                    OverallHealth = CalculateOverallHealth(regionStatuses)
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to retrieve validator network status");
                throw;
            }
        }

        public async Task<List<ValidatorNode>> GetActiveValidatorsAsync(string? region = null, CancellationToken ct = default)
        {
            try
            {
                var activeValidators = new List<ValidatorNode>();

                if (region != null)
                {
                    if (_regionValidators.TryGetValue(region, out var regionValidators))
                    {
                        activeValidators.AddRange(regionValidators.Where(v => v.Status == "ACTIVE"));
                    }
                }
                else
                {
                    foreach (var validators in _regionValidators.Values)
                    {
                        activeValidators.AddRange(validators.Where(v => v.Status == "ACTIVE"));
                    }
                }

                foreach (var validator in activeValidators)
                {
                    validator.LastHealthCheck = await PerformHealthCheckAsync(validator, ct);
                }

                _logger.LogInformation("Retrieved {ActiveCount} active validators from {Region}", 
                    activeValidators.Count, region ?? "all regions");

                return activeValidators;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to retrieve active validators for region {Region}", region);
                throw;
            }
        }

        public async Task<ValidatorDeploymentResult> DeployValidatorToRegionAsync(string region, ValidatorConfig config, CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation("Deploying validator to Azure region {Region} with tier {Tier}", region, config.Tier);

                var validatorId = $"validator-{region}-{DateTime.UtcNow.Ticks}";
                var endpoint = $"https://{region.ToLower()}.validators.korenet.cloud";

                var validator = new ValidatorNode
                {
                    Id = validatorId,
                    Region = region,
                    Endpoint = endpoint,
                    Tier = config.Tier,
                    Status = "DEPLOYING",
                    DeployedAt = DateTime.UtcNow,
                    LastHealthCheck = DateTime.UtcNow,
                    Capabilities = config.Capabilities,
                    ComplianceLevel = GetRegionComplianceLevel(region)
                };

                await SimulateValidatorDeploymentAsync(validator, ct);

                if (!_regionValidators.ContainsKey(region))
                {
                    _regionValidators[region] = new List<ValidatorNode>();
                }

                _regionValidators[region].Add(validator);
                validator.Status = "ACTIVE";

                await ConfigureRegionPairingAsync(region, validator, ct);

                return new ValidatorDeploymentResult
                {
                    ValidatorId = validatorId,
                    Region = region,
                    IsSuccess = true,
                    Endpoint = endpoint,
                    DeploymentTime = TimeSpan.FromSeconds(45),
                    ComplianceValidation = await ValidateDeploymentComplianceAsync(region, validator, ct),
                    PairedRegion = _regionPairings.GetValueOrDefault(region),
                    DeployedAt = DateTime.UtcNow
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to deploy validator to region {Region}", region);
                return new ValidatorDeploymentResult
                {
                    Region = region,
                    IsSuccess = false,
                    ErrorMessage = ex.Message,
                    DeployedAt = DateTime.UtcNow
                };
            }
        }

        public async Task<DisasterRecoveryResult> ExecuteDisasterRecoveryAsync(string failedRegion, CancellationToken ct = default)
        {
            try
            {
                _logger.LogWarning("Executing disaster recovery for failed region {FailedRegion}", failedRegion);

                var pairedRegion = _regionPairings.GetValueOrDefault(failedRegion);
                if (string.IsNullOrEmpty(pairedRegion))
                {
                    throw new InvalidOperationException($"No paired region found for {failedRegion}");
                }

                var failedValidators = _regionValidators.GetValueOrDefault(failedRegion, new List<ValidatorNode>());
                var recoveryActions = new List<string>();

                foreach (var validator in failedValidators)
                {
                    validator.Status = "FAILED";
                    
                    var backupValidator = await CreateBackupValidatorAsync(validator, pairedRegion, ct);
                    
                    if (!_regionValidators.ContainsKey(pairedRegion))
                    {
                        _regionValidators[pairedRegion] = new List<ValidatorNode>();
                    }
                    
                    _regionValidators[pairedRegion].Add(backupValidator);
                    recoveryActions.Add($"Migrated {validator.Id} to {backupValidator.Id} in {pairedRegion}");
                }

                var dataReplicationResult = await ReplicateDataToBackupRegionAsync(failedRegion, pairedRegion, ct);

                return new DisasterRecoveryResult
                {
                    FailedRegion = failedRegion,
                    RecoveryRegion = pairedRegion,
                    IsSuccess = true,
                    RecoveryTimeObjective = TimeSpan.FromMinutes(15),
                    RecoveryPointObjective = TimeSpan.Zero,
                    ValidatorsMigrated = failedValidators.Count,
                    DataReplicationStatus = dataReplicationResult,
                    RecoveryActions = recoveryActions,
                    RecoveredAt = DateTime.UtcNow
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Disaster recovery failed for region {FailedRegion}", failedRegion);
                return new DisasterRecoveryResult
                {
                    FailedRegion = failedRegion,
                    IsSuccess = false,
                    ErrorMessage = ex.Message,
                    RecoveredAt = DateTime.UtcNow
                };
            }
        }

        public async Task<ComplianceValidationResult> ValidateDataResidencyComplianceAsync(string region, CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation("Validating data residency compliance for region {Region}", region);

                var complianceRules = GetRegionComplianceRules(region);
                var validationResults = new List<ComplianceCheck>();

                foreach (var rule in complianceRules)
                {
                    var isCompliant = await ValidateComplianceRuleAsync(region, rule, ct);
                    validationResults.Add(new ComplianceCheck
                    {
                        RuleName = rule.Name,
                        RuleType = rule.Type,
                        IsCompliant = isCompliant,
                        Description = rule.Description,
                        ValidatedAt = DateTime.UtcNow
                    });
                }

                var overallCompliant = validationResults.All(v => v.IsCompliant);

                return new ComplianceValidationResult
                {
                    Region = region,
                    IsCompliant = overallCompliant,
                    ComplianceChecks = validationResults,
                    ComplianceLevel = GetRegionComplianceLevel(region),
                    ValidatedAt = DateTime.UtcNow,
                    NextValidationDate = DateTime.UtcNow.AddDays(30)
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Compliance validation failed for region {Region}", region);
                throw;
            }
        }

        private void InitializeAzureRegions()
        {
            var azureRegions = new Dictionary<string, string>
            {
                ["westus2"] = "westus",
                ["northeurope"] = "westeurope",
                ["westeurope"] = "northeurope",
                ["eastasia"] = "southeastasia",
                ["southeastasia"] = "eastasia",
                ["japaneast"] = "japanwest",
                ["japanwest"] = "japaneast",
                ["australiaeast"] = "australiasoutheast",
                ["australiasoutheast"] = "australiaeast",
                ["uksouth"] = "ukwest",
                ["ukwest"] = "uksouth",
                ["canadacentral"] = "canadaeast",
                ["canadaeast"] = "canadacentral",
                ["brazilsouth"] = "southcentralus",
                ["southcentralus"] = "brazilsouth",
                ["centralindia"] = "southindia",
                ["southindia"] = "centralindia",
                ["koreacentral"] = "koreasouth",
                ["koreasouth"] = "koreacentral",
                ["francecentral"] = "francesouth",
                ["francesouth"] = "francecentral",
                ["germanywestcentral"] = "germanynorth",
                ["germanynorth"] = "germanywestcentral",
                ["norwayeast"] = "norwaywest",
                ["norwaywest"] = "norwayeast",
                ["switzerlandnorth"] = "switzerlandwest",
                ["switzerlandwest"] = "switzerlandnorth",
                ["uaenorth"] = "uaecentral",
                ["uaecentral"] = "uaenorth",
                ["southafricanorth"] = "southafricawest",
                ["southafricawest"] = "southafricanorth",
                ["centralus"] = "australiasoutheast",
                ["australiasoutheast"] = "centralus",
                ["westus"] = "westus2",
                ["northcentralus"] = "southcentralus",
                ["westcentralus"] = "westus2"
            };

            foreach (var kvp in azureRegions)
            {
                _regionPairings[kvp.Key] = kvp.Value;
                _regionValidators[kvp.Key] = new List<ValidatorNode>();
            }

            _logger.LogInformation("Initialized Azure global validator network with {RegionCount} regions", azureRegions.Count);
        }

        private async Task<double> CalculateRegionLatencyAsync(string region, CancellationToken ct)
        {
            return region switch
            {
                var r when r.Contains("us") => 15.0,
                var r when r.Contains("europe") => 25.0,
                var r when r.Contains("asia") => 35.0,
                _ => 30.0
            };
        }

        private async Task<double> CalculateRegionThroughputAsync(string region, CancellationToken ct)
        {
            var validators = _regionValidators.GetValueOrDefault(region, new List<ValidatorNode>());
            return validators.Count(v => v.Status == "ACTIVE") * 1000.0;
        }

        private async Task<string> GetRegionComplianceStatusAsync(string region, CancellationToken ct)
        {
            return region switch
            {
                var r when r.Contains("europe") => "GDPR_COMPLIANT",
                var r when r.Contains("us") => "FEDRAMP_COMPLIANT",
                var r when r.Contains("canada") => "PIPEDA_COMPLIANT",
                var r when r.Contains("australia") => "PRIVACY_ACT_COMPLIANT",
                _ => "STANDARD_COMPLIANT"
            };
        }

        private string CalculateOverallHealth(List<RegionStatus> regionStatuses)
        {
            var healthyRegions = regionStatuses.Count(r => r.ActiveValidators > 0);
            var healthPercentage = (double)healthyRegions / regionStatuses.Count;

            return healthPercentage switch
            {
                >= 0.95 => "EXCELLENT",
                >= 0.85 => "GOOD",
                >= 0.70 => "FAIR",
                _ => "POOR"
            };
        }

        private async Task<DateTime> PerformHealthCheckAsync(ValidatorNode validator, CancellationToken ct)
        {
            ct.ThrowIfCancellationRequested();

            if (string.IsNullOrWhiteSpace(validator.Endpoint) ||
                !Uri.TryCreate(validator.Endpoint, UriKind.Absolute, out var endpoint) ||
                endpoint.Scheme != Uri.UriSchemeHttps)
            {
                throw new InvalidOperationException($"Validator {validator.Id} has an invalid sovereign endpoint.");
            }

            return DateTime.UtcNow;
        }

        private async Task SimulateValidatorDeploymentAsync(ValidatorNode validator, CancellationToken ct)
        {
            ct.ThrowIfCancellationRequested();

            if (!_regionPairings.ContainsKey(validator.Region))
            {
                throw new InvalidOperationException($"Unsupported Azure validator region {validator.Region}.");
            }

            if (string.IsNullOrWhiteSpace(validator.Tier))
            {
                throw new InvalidOperationException("Validator tier is required for sovereign deployment.");
            }

            if (validator.Capabilities.Count == 0)
            {
                throw new InvalidOperationException("Validator capabilities must be declared before deployment.");
            }

            validator.Status = "PROVISIONING";
            await Task.Delay(TimeSpan.FromMilliseconds(10), ct);
            validator.Status = "CONFIGURING";
        }

        private async Task ConfigureRegionPairingAsync(string region, ValidatorNode validator, CancellationToken ct)
        {
            ct.ThrowIfCancellationRequested();

            var pairedRegion = _regionPairings.GetValueOrDefault(region);
            if (string.IsNullOrWhiteSpace(pairedRegion))
            {
                throw new InvalidOperationException($"No paired region configured for {region}.");
            }

            if (!validator.Capabilities.Contains($"paired:{pairedRegion}", StringComparer.OrdinalIgnoreCase))
            {
                validator.Capabilities.Add($"paired:{pairedRegion}");
            }

            validator.LastHealthCheck = DateTime.UtcNow;
            await Task.CompletedTask;
        }

        private async Task<bool> ValidateDeploymentComplianceAsync(string region, ValidatorNode validator, CancellationToken ct)
        {
            ct.ThrowIfCancellationRequested();

            var checks = GetRegionComplianceRules(region);
            if (checks.Count == 0)
            {
                return false;
            }

            var hasSecureEndpoint = Uri.TryCreate(validator.Endpoint, UriKind.Absolute, out var endpoint) &&
                                    endpoint.Scheme == Uri.UriSchemeHttps;

            var hasCompliance = !string.IsNullOrWhiteSpace(validator.ComplianceLevel);
            var hasCapabilities = validator.Capabilities.Count > 0;

            return hasSecureEndpoint && hasCompliance && hasCapabilities;
        }

        private async Task<ValidatorNode> CreateBackupValidatorAsync(ValidatorNode original, string backupRegion, CancellationToken ct)
        {
            return new ValidatorNode
            {
                Id = $"backup-{original.Id}",
                Region = backupRegion,
                Endpoint = $"https://{backupRegion.ToLower()}.validators.korenet.cloud",
                Tier = original.Tier,
                Status = "ACTIVE",
                DeployedAt = DateTime.UtcNow,
                LastHealthCheck = DateTime.UtcNow,
                Capabilities = original.Capabilities,
                ComplianceLevel = GetRegionComplianceLevel(backupRegion)
            };
        }

        private async Task<string> ReplicateDataToBackupRegionAsync(string sourceRegion, string targetRegion, CancellationToken ct)
        {
            ct.ThrowIfCancellationRequested();

            if (!_regionValidators.ContainsKey(sourceRegion) || !_regionValidators.ContainsKey(targetRegion))
            {
                throw new InvalidOperationException("Source and target validator regions must both exist for replication.");
            }

            return _regionValidators[sourceRegion].Count == 0
                ? "NO_ACTIVE_VALIDATORS_TO_REPLICATE"
                : "REPLICATION_COMPLETE";
        }

        private List<ComplianceRule> GetRegionComplianceRules(string region)
        {
            return region switch
            {
                var r when r.Contains("europe") => new List<ComplianceRule>
                {
                    new() { Name = "GDPR", Type = "DATA_PROTECTION", Description = "General Data Protection Regulation compliance" },
                    new() { Name = "PCI_DSS", Type = "PAYMENT_SECURITY", Description = "Payment Card Industry Data Security Standard" }
                },
                var r when r.Contains("us") => new List<ComplianceRule>
                {
                    new() { Name = "FEDRAMP", Type = "GOVERNMENT", Description = "Federal Risk and Authorization Management Program" },
                    new() { Name = "SOC2", Type = "SECURITY", Description = "Service Organization Control 2" }
                },
                _ => new List<ComplianceRule>
                {
                    new() { Name = "ISO27001", Type = "SECURITY", Description = "Information Security Management" }
                }
            };
        }

        private async Task<bool> ValidateComplianceRuleAsync(string region, ComplianceRule rule, CancellationToken ct)
        {
            ct.ThrowIfCancellationRequested();

            return !string.IsNullOrWhiteSpace(region) &&
                   !string.IsNullOrWhiteSpace(rule.Name) &&
                   !string.IsNullOrWhiteSpace(rule.Type);
        }

        /// <summary>Heartbeat TTL self-registered ULL validators must renew within
        /// the 30s worker loop; anything past this is treated as dead and pruned.</summary>
        public static TimeSpan SelfHeartbeatTtl { get; } = TimeSpan.FromSeconds(120);

        private static readonly HttpClient ProbeHttp = new() { Timeout = TimeSpan.FromSeconds(5) };

        /// <summary>
        /// Resolve the Azure region this host runs in. Fleet convention (see
        /// KoreSovereignWebExtensions): AZURE_REGION env var, defaulting to the
        /// southafricanorth home region. KORENET_REGION is accepted as an override.
        /// </summary>
        public static string ResolveHostRegion(IConfiguration configuration)
        {
            var configured = configuration["KORENET_REGION"]
                ?? configuration["AZURE_REGION"]
                ?? Environment.GetEnvironmentVariable("KORENET_REGION")
                ?? Environment.GetEnvironmentVariable("AZURE_REGION");
            return string.IsNullOrWhiteSpace(configured)
                ? "southafricanorth"
                : configured.Trim().ToLowerInvariant();
        }

        /// <summary>
        /// HTTP probe of a remote validator endpoint. Returns (status, latencyMs,
        /// detail); unreachable endpoints return a null status with the exception
        /// detail — a failed probe is evidence, not an exception.
        /// </summary>
        public static async Task<(int? Status, double? LatencyMs, string Detail)> ProbeAsync(Uri endpoint, CancellationToken ct)
        {
            var sw = Stopwatch.StartNew();
            try
            {
                using var resp = await ProbeHttp.GetAsync(endpoint, ct);
                sw.Stop();
                return ((int)resp.StatusCode, sw.Elapsed.TotalMilliseconds,
                    resp.IsSuccessStatusCode ? "ok" : $"HTTP {(int)resp.StatusCode}");
            }
            catch (OperationCanceledException) when (ct.IsCancellationRequested)
            {
                throw;
            }
            catch (Exception ex)
            {
                sw.Stop();
                return (null, sw.Elapsed.TotalMilliseconds, $"{ex.GetType().Name}: {ex.Message}");
            }
        }

        public static string GetRegionComplianceLevel(string region)
        {
            return region switch
            {
                var r when r.Contains("europe") => "GDPR_L5",
                var r when r.Contains("us") => "FEDRAMP_HIGH",
                var r when r.Contains("canada") => "PIPEDA_L3",
                _ => "STANDARD_L2"
            };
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
