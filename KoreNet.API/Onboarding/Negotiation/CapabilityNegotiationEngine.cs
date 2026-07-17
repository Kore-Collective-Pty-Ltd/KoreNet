using System;
using System.Collections.Generic;
using System.Linq;
using System.Text.Json;
using System.Threading.Tasks;
using Fabric.Data.Data;
using Fabric.Data.Entities.UnifiedOnboarding;
using KoreNet.API.Onboarding.Plugins;
using Microsoft.Extensions.Logging;
using global::Common.Fabric.Audit;
using global::Common.Fabric.Services;

namespace KoreNet.API.Onboarding.Negotiation
{
    public static class CapabilityTaxonomy
    {
        public static readonly Dictionary<string, CapabilityDefinition> All = new()
        {
            ["core.identity.sso"] = new("core.identity.sso", "Core", "Single Sign-On", new()),
            ["core.identity.mfa"] = new("core.identity.mfa", "Core", "Multi-Factor Authentication", new()),
            ["core.identity.device_trust"] = new("core.identity.device_trust", "Core", "Device Trust", new() { "core.identity.mfa" }),
            ["core.security.mtls"] = new("core.security.mtls", "Core", "Mutual TLS", new()),
            ["core.security.signing"] = new("core.security.signing", "Core", "Payload Signing", new() { "core.security.mtls" }),
            ["core.security.allowlists"] = new("core.security.allowlists", "Core", "IP Allowlists", new()),
            ["core.observability.slos"] = new("core.observability.slos", "Core", "SLO Monitoring", new()),
            ["core.observability.tracing"] = new("core.observability.tracing", "Core", "Distributed Tracing", new() { "core.observability.slos" }),
            ["korenet.rails.settlement"] = new("korenet.rails.settlement", "KoreNet", "Settlement Rails", new() { "core.security.mtls" }),
            ["korenet.rails.clearing"] = new("korenet.rails.clearing", "KoreNet", "Clearing Rails", new() { "korenet.rails.settlement" }),
            ["korenet.rails.wallet"] = new("korenet.rails.wallet", "KoreNet", "Wallet Operations", new() { "core.identity.mfa" }),
            ["korenet.rails.liquidity"] = new("korenet.rails.liquidity", "KoreNet", "Liquidity Management", new() { "korenet.rails.settlement" }),
            ["korenet.uip_support"] = new("korenet.uip_support", "KoreNet", "UIP Support", new() { "korenet.rails.settlement" }),
            ["korenet.uetr_propagation"] = new("korenet.uetr_propagation", "KoreNet", "UETR Propagation", new() { "korenet.uip_support" }),
            ["korenet.ledger_sync"] = new("korenet.ledger_sync", "KoreNet", "Ledger Synchronization", new() { "korenet.rails.settlement" }),
            ["korenet.universal_settlement"] = new("korenet.universal_settlement", "KoreNet", "Universal Settlement Mappings", new() { "korenet.ledger_sync" }),
            ["korenet.liquidity_sentinel"] = new("korenet.liquidity_sentinel", "KoreNet", "Liquidity Sentinel", new() { "korenet.rails.liquidity" }),
            ["korenet.treasury_ops"] = new("korenet.treasury_ops", "KoreNet", "Treasury Operations", new() { "korenet.rails.settlement", "core.security.signing" }),
            ["korenation.sovereign_identity"] = new("korenation.sovereign_identity", "KoreNation", "Sovereign Identity Federation", new() { "core.identity.sso" }),
            ["korenation.trust_registry"] = new("korenation.trust_registry", "KoreNation", "National Trust Registry", new() { "korenation.sovereign_identity" }),
            ["korenation.regulatory_reporting"] = new("korenation.regulatory_reporting", "KoreNation", "Regulatory Reporting Channels", new() { "core.observability.slos" }),
            ["korenation.sovereign_routing"] = new("korenation.sovereign_routing", "KoreNation", "Sovereign Routing Permissions", new() { "korenation.sovereign_identity" }),
            ["korenation.dual_control"] = new("korenation.dual_control", "KoreNation", "Dual Control Defaults", new() { "core.security.signing" }),
            ["korenation.royal_trust_root"] = new("korenation.royal_trust_root", "KoreNation", "Royal CA Trust Root", new() { "korenation.dual_control" }),
            ["reporting.dashboards"] = new("reporting.dashboards", "Reporting", "Dashboards", new()),
            ["reporting.api_feeds"] = new("reporting.api_feeds", "Reporting", "API Data Feeds", new() { "reporting.dashboards" }),
            ["reporting.scheduled_reports"] = new("reporting.scheduled_reports", "Reporting", "Scheduled Reports", new() { "reporting.dashboards" }),
            ["reporting.alert_subscriptions"] = new("reporting.alert_subscriptions", "Reporting", "Alert Subscriptions", new() { "reporting.dashboards" }),
            ["automation.auto_validation"] = new("automation.auto_validation", "Automation", "Automatic Validation", new()),
            ["automation.approval_routing"] = new("automation.approval_routing", "Automation", "Approval Routing", new()),
            ["automation.anomaly_detection"] = new("automation.anomaly_detection", "Automation", "Anomaly Detection", new() { "core.observability.slos" }),
            ["automation.ai_mapping"] = new("automation.ai_mapping", "Automation", "AI-Assisted Mapping", new() { "automation.anomaly_detection" })
        };
    }

    public record CapabilityDefinition(
        string Id, string Namespace, string DisplayName, List<string> Dependencies);

    public class CapabilityContract
    {
        public string ContractId { get; set; } = string.Empty;
        public string CaseId { get; set; } = string.Empty;
        public string Version { get; set; } = string.Empty;
        public List<string> AcceptedCapabilities { get; set; } = new();
        public List<CapabilityDenial> DeniedCapabilities { get; set; } = new();
        public List<string> RequiredUpgrades { get; set; } = new();
        public List<PhaseRolloutEntry> PhasedRollout { get; set; } = new();
        public bool IsSigned { get; set; }
        public string Signature { get; set; } = string.Empty;
        public DateTime CreatedAt { get; set; }
    }

    public class CapabilityDenial
    {
        public string Capability { get; set; } = string.Empty;
        public string Reason { get; set; } = string.Empty;
    }

    public class PhaseRolloutEntry
    {
        public int Phase { get; set; }
        public string PhaseName { get; set; } = string.Empty;
        public List<string> Capabilities { get; set; } = new();
        public int EstimatedDays { get; set; }
    }

    public class UpgradeRoadmap
    {
        public string CaseId { get; set; } = string.Empty;
        public List<UpgradeItem> Upgrades { get; set; } = new();
        public int TotalEstimatedDays { get; set; }
    }

    public class UpgradeItem
    {
        public string Capability { get; set; } = string.Empty;
        public string CurrentState { get; set; } = string.Empty;
        public string RequiredState { get; set; } = string.Empty;
        public int EstimatedDays { get; set; }
        public List<string> Prerequisites { get; set; } = new();
    }

    public class RiskImpactReport
    {
        public string CaseId { get; set; } = string.Empty;
        public decimal OverallRiskScore { get; set; }
        public List<RiskItem> Risks { get; set; } = new();
        public List<string> Mitigations { get; set; } = new();
    }

    public class RiskItem
    {
        public string Category { get; set; } = string.Empty;
        public string Description { get; set; } = string.Empty;
        public string Severity { get; set; } = string.Empty;
        public string Likelihood { get; set; } = string.Empty;
    }

    public interface ICapabilityNegotiationEngine
    {
        Task<CapabilityContract> NegotiateAsync(
            OnboardingCaseEntity caseEntity,
            List<string> requestedCapabilities,
            Dictionary<string, object> constraints);
        Task<UpgradeRoadmap> GenerateUpgradeRoadmapAsync(string caseId, CapabilityContract contract);
        Task<RiskImpactReport> GenerateRiskImpactReportAsync(string caseId, CapabilityContract contract);
    }

    public sealed class CapabilityNegotiationEngineImpl : ICapabilityNegotiationEngine
    {
        private readonly FabricDbContext _db;
        private readonly IEntityTypePluginResolver _pluginResolver;
        private readonly IKoreIdService _koreIdService;
        private readonly IAuditTrail _auditTrail;
        private readonly ILogger<CapabilityNegotiationEngineImpl> _logger;

        public CapabilityNegotiationEngineImpl(
            FabricDbContext db,
            IEntityTypePluginResolver pluginResolver,
            IKoreIdService koreIdService,
            IAuditTrail auditTrail,
            ILogger<CapabilityNegotiationEngineImpl> logger)
        {
            _db = db;
            _pluginResolver = pluginResolver;
            _koreIdService = koreIdService;
            _auditTrail = auditTrail;
            _logger = logger;
        }

        public async Task<CapabilityContract> NegotiateAsync(
            OnboardingCaseEntity caseEntity,
            List<string> requestedCapabilities,
            Dictionary<string, object> constraints)
        {
            var plugin = _pluginResolver.Resolve(caseEntity.EntityType);
            var defaultCapabilities = plugin.GetDefaultCapabilities();
            var allRequested = requestedCapabilities.Union(defaultCapabilities).Distinct().ToList();

            var accepted = new List<string>();
            var denied = new List<CapabilityDenial>();
            var upgrades = new List<string>();

            var targetPlatforms = new List<string>();
            try
            {
                targetPlatforms = JsonSerializer.Deserialize<List<string>>(caseEntity.TargetPlatforms)
                    ?? new List<string>();
            }
            catch { }

            foreach (var capId in allRequested)
            {
                if (!CapabilityTaxonomy.All.TryGetValue(capId, out var capDef))
                {
                    denied.Add(new CapabilityDenial
                    {
                        Capability = capId,
                        Reason = "Unknown capability"
                    });
                    continue;
                }

                if (capDef.Namespace == "KoreNet" && !targetPlatforms.Contains("KoreNet"))
                {
                    denied.Add(new CapabilityDenial
                    {
                        Capability = capId,
                        Reason = "Requires KoreNet platform"
                    });
                    continue;
                }

                if (capDef.Namespace == "KoreNation" && !targetPlatforms.Contains("KoreNation"))
                {
                    denied.Add(new CapabilityDenial
                    {
                        Capability = capId,
                        Reason = "Requires KoreNation platform"
                    });
                    continue;
                }

                var unmetDeps = capDef.Dependencies.Where(d => !allRequested.Contains(d)).ToList();
                if (unmetDeps.Count > 0)
                {
                    foreach (var dep in unmetDeps)
                    {
                        if (!accepted.Contains(dep) && CapabilityTaxonomy.All.ContainsKey(dep))
                        {
                            accepted.Add(dep);
                            upgrades.Add($"Auto-added dependency: {dep} for {capId}");
                        }
                    }
                }

                accepted.Add(capId);
            }

            accepted = accepted.Distinct().ToList();

            var phasedRollout = BuildPhasedRollout(accepted);

            var contractId = _koreIdService.GenerateEntityKoreId();
            var contract = new CapabilityContract
            {
                ContractId = contractId,
                CaseId = caseEntity.CaseId,
                Version = $"1.0.0-{contractId[..8]}",
                AcceptedCapabilities = accepted,
                DeniedCapabilities = denied,
                RequiredUpgrades = upgrades,
                PhasedRollout = phasedRollout,
                IsSigned = true,
                Signature = $"sig-{contractId}",
                CreatedAt = DateTime.UtcNow
            };

            var contractJson = JsonSerializer.Serialize(contract);
            var artifact = new OnboardingArtifactEntity
            {
                ArtifactId = _koreIdService.GenerateEntityKoreId(),
                CaseId = caseEntity.CaseId,
                ArtifactType = "capability_contract",
                FileName = $"capability_contract_{caseEntity.CaseId}.json",
                ContentType = "application/json",
                ContentJson = contractJson,
                IsSigned = true,
                Signature = contract.Signature,
                CreatedAt = DateTime.UtcNow
            };

            _db.OnboardingArtifacts.Add(artifact);
            caseEntity.NegotiatedCapabilitiesRef = JsonSerializer.Serialize(accepted);
            caseEntity.CapabilityContractRef = contractId;
            await _db.SaveChangesAsync();

            await _auditTrail.LogAsync("capability_negotiation_completed", new
            {
                caseId = caseEntity.CaseId,
                contractId,
                acceptedCount = accepted.Count,
                deniedCount = denied.Count,
                upgradeCount = upgrades.Count
            });

            return contract;
        }

        public async Task<UpgradeRoadmap> GenerateUpgradeRoadmapAsync(string caseId, CapabilityContract contract)
        {
            var roadmap = new UpgradeRoadmap
            {
                CaseId = caseId,
                Upgrades = new List<UpgradeItem>()
            };

            foreach (var denied in contract.DeniedCapabilities.Where(d => d.Reason != "Unknown capability"))
            {
                roadmap.Upgrades.Add(new UpgradeItem
                {
                    Capability = denied.Capability,
                    CurrentState = "not_available",
                    RequiredState = "enabled",
                    EstimatedDays = 30,
                    Prerequisites = CapabilityTaxonomy.All.TryGetValue(denied.Capability, out var def)
                        ? def.Dependencies : new List<string>()
                });
            }

            roadmap.TotalEstimatedDays = roadmap.Upgrades.Sum(u => u.EstimatedDays);

            var artifact = new OnboardingArtifactEntity
            {
                ArtifactId = _koreIdService.GenerateEntityKoreId(),
                CaseId = caseId,
                ArtifactType = "upgrade_roadmap",
                FileName = $"upgrade_roadmap_{caseId}.json",
                ContentType = "application/json",
                ContentJson = JsonSerializer.Serialize(roadmap),
                CreatedAt = DateTime.UtcNow
            };

            _db.OnboardingArtifacts.Add(artifact);
            await _db.SaveChangesAsync();

            return roadmap;
        }

        public async Task<RiskImpactReport> GenerateRiskImpactReportAsync(string caseId, CapabilityContract contract)
        {
            var report = new RiskImpactReport
            {
                CaseId = caseId,
                OverallRiskScore = 0,
                Risks = new List<RiskItem>(),
                Mitigations = new List<string>()
            };

            if (!contract.AcceptedCapabilities.Contains("core.security.mtls"))
            {
                report.Risks.Add(new RiskItem
                {
                    Category = "Security",
                    Description = "mTLS not enabled - API communications not mutually authenticated",
                    Severity = "HIGH",
                    Likelihood = "HIGH"
                });
                report.OverallRiskScore += 25;
            }

            if (!contract.AcceptedCapabilities.Contains("core.identity.mfa"))
            {
                report.Risks.Add(new RiskItem
                {
                    Category = "Identity",
                    Description = "MFA not enabled - single-factor authentication only",
                    Severity = "CRITICAL",
                    Likelihood = "MEDIUM"
                });
                report.OverallRiskScore += 30;
            }

            if (!contract.AcceptedCapabilities.Contains("core.observability.slos"))
            {
                report.Risks.Add(new RiskItem
                {
                    Category = "Operational",
                    Description = "SLO monitoring not configured - service degradation may go undetected",
                    Severity = "MEDIUM",
                    Likelihood = "HIGH"
                });
                report.OverallRiskScore += 15;
            }

            if (contract.DeniedCapabilities.Count > 0)
            {
                report.Mitigations.Add("Review denied capabilities and plan for future enablement");
                report.Mitigations.Add("Implement compensating controls for denied security capabilities");
            }

            report.Mitigations.Add("Regular security posture reviews scheduled");
            report.Mitigations.Add("Continuous monitoring and alerting enabled");

            var artifact = new OnboardingArtifactEntity
            {
                ArtifactId = _koreIdService.GenerateEntityKoreId(),
                CaseId = caseId,
                ArtifactType = "risk_impact_report",
                FileName = $"risk_impact_report_{caseId}.json",
                ContentType = "application/json",
                ContentJson = JsonSerializer.Serialize(report),
                CreatedAt = DateTime.UtcNow
            };

            _db.OnboardingArtifacts.Add(artifact);
            await _db.SaveChangesAsync();

            return report;
        }

        private static List<PhaseRolloutEntry> BuildPhasedRollout(List<string> accepted)
        {
            var phases = new List<PhaseRolloutEntry>();
            var coreCapabilities = accepted.Where(c => c.StartsWith("core.")).ToList();
            var platformCapabilities = accepted.Where(c => c.StartsWith("korenet.") || c.StartsWith("korenation.")).ToList();
            var reportingCapabilities = accepted.Where(c => c.StartsWith("reporting.")).ToList();
            var automationCapabilities = accepted.Where(c => c.StartsWith("automation.")).ToList();

            if (coreCapabilities.Count > 0)
            {
                phases.Add(new PhaseRolloutEntry
                {
                    Phase = 1,
                    PhaseName = "Foundation",
                    Capabilities = coreCapabilities,
                    EstimatedDays = 7
                });
            }

            if (platformCapabilities.Count > 0)
            {
                phases.Add(new PhaseRolloutEntry
                {
                    Phase = 2,
                    PhaseName = "Platform Integration",
                    Capabilities = platformCapabilities,
                    EstimatedDays = 14
                });
            }

            if (reportingCapabilities.Count > 0)
            {
                phases.Add(new PhaseRolloutEntry
                {
                    Phase = 3,
                    PhaseName = "Reporting & Observability",
                    Capabilities = reportingCapabilities,
                    EstimatedDays = 7
                });
            }

            if (automationCapabilities.Count > 0)
            {
                phases.Add(new PhaseRolloutEntry
                {
                    Phase = 4,
                    PhaseName = "Automation & AI",
                    Capabilities = automationCapabilities,
                    EstimatedDays = 14
                });
            }

            return phases;
        }
    }
}
