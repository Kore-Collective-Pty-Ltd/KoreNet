using System.Collections.Generic;
using Fabric.Data.Entities.UnifiedOnboarding;

namespace KoreNet.API.Onboarding.Plugins
{
    public interface IEntityTypePlugin
    {
        OnboardingEntityType EntityType { get; }
        List<string> GetRequiredSteps();
        List<string> GetRequiredFields();
        List<string> GetApprovalChains();
        List<string> GetProvisioningTargets();
        List<string> GetDefaultCapabilities();
        List<string> GetCredentialTemplates();
        Dictionary<string, object> GetMonitoringDefaults();
        string GetDirectoryEndpoint();
    }

    public interface IEntityTypePluginResolver
    {
        IEntityTypePlugin Resolve(OnboardingEntityType entityType);
    }

    public sealed class EntityTypePluginResolver : IEntityTypePluginResolver
    {
        private readonly Dictionary<OnboardingEntityType, IEntityTypePlugin> _plugins;

        public EntityTypePluginResolver(IEnumerable<IEntityTypePlugin> plugins)
        {
            _plugins = new Dictionary<OnboardingEntityType, IEntityTypePlugin>();
            foreach (var plugin in plugins)
                _plugins[plugin.EntityType] = plugin;
        }

        public IEntityTypePlugin Resolve(OnboardingEntityType entityType)
        {
            if (_plugins.TryGetValue(entityType, out var plugin))
                return plugin;
            throw new System.InvalidOperationException($"No plugin registered for entity type: {entityType}");
        }
    }

    public sealed class BankPlugin : IEntityTypePlugin
    {
        public OnboardingEntityType EntityType => OnboardingEntityType.BANK;

        public List<string> GetRequiredSteps() => new()
        {
            "ValidatePayload", "VerifyIdentityAndDomain", "RiskScoring", "DuplicateDetection",
            "ApprovalRouting", "CapabilityNegotiation", "ProvisionDomains", "IssueCredentials",
            "CreateAdminUser", "ProvisionConfigMaps", "EnableMonitoring",
            "ProvisionReportingAndSubscriptions", "IntegrateRailsOrIntegration",
            "GoLiveGateVerification", "ActivateTenant", "GenerateArtifacts"
        };

        public List<string> GetRequiredFields() => new()
        {
            "InstitutionName", "SwiftBic", "LegalEntityIdentifier", "RegistrationNumber",
            "JurisdictionCountry", "HeadquartersAddress", "ContactEmail", "RailsCapabilities"
        };

        public List<string> GetApprovalChains() => new()
        {
            "platform_security", "compliance_review", "executive_approval"
        };

        public List<string> GetProvisioningTargets() => new()
        {
            "{bank}.korenet.cloud", "admin.{bank}.korenet.cloud"
        };

        public List<string> GetDefaultCapabilities() => new()
        {
            "core.identity.sso", "core.identity.mfa", "core.security.mtls",
            "core.security.signing", "core.observability.slos",
            "korenet.rails.settlement", "korenet.rails.clearing",
            "korenet.rails.wallet", "korenet.uip_support",
            "korenet.uetr_propagation", "korenet.ledger_sync",
            "korenet.universal_settlement", "reporting.dashboards",
            "reporting.api_feeds", "reporting.scheduled_reports"
        };

        public List<string> GetCredentialTemplates() => new()
        {
            "jwt_short_1w", "jwt_long_1y", "mtls_certificate",
            "signing_key_ecdsa", "lick_hook_hmac"
        };

        public Dictionary<string, object> GetMonitoringDefaults() => new()
        {
            ["slo_availability"] = 99.99,
            ["slo_latency_p99_ms"] = 200,
            ["alert_channels"] = new[] { "email", "pagerduty", "teams" },
            ["dashboard_type"] = "bank_comprehensive"
        };

        public string GetDirectoryEndpoint() => "bank.korenet.cloud";
    }

    public sealed class PartnerPlugin : IEntityTypePlugin
    {
        public OnboardingEntityType EntityType => OnboardingEntityType.PARTNER;

        public List<string> GetRequiredSteps() => new()
        {
            "ValidatePayload", "VerifyIdentityAndDomain", "RiskScoring", "DuplicateDetection",
            "ApprovalRouting", "CapabilityNegotiation", "ProvisionDomains", "IssueCredentials",
            "CreateAdminUser", "ProvisionConfigMaps", "EnableMonitoring",
            "ProvisionReportingAndSubscriptions", "IntegrateRailsOrIntegration",
            "GoLiveGateVerification", "ActivateTenant", "GenerateArtifacts"
        };

        public List<string> GetRequiredFields() => new()
        {
            "OrganizationName", "IntegrationType", "TargetPlatforms",
            "ContactEmail", "JurisdictionCountry"
        };

        public List<string> GetApprovalChains() => new()
        {
            "platform_security", "integration_review"
        };

        public List<string> GetProvisioningTargets() => new()
        {
            "{partner}.partners.korenet.cloud"
        };

        public List<string> GetDefaultCapabilities() => new()
        {
            "core.identity.sso", "core.identity.mfa", "core.security.mtls",
            "core.observability.slos", "reporting.dashboards", "reporting.api_feeds"
        };

        public List<string> GetCredentialTemplates() => new()
        {
            "jwt_short_1w", "jwt_long_1y", "mtls_certificate", "lick_hook_hmac"
        };

        public Dictionary<string, object> GetMonitoringDefaults() => new()
        {
            ["slo_availability"] = 99.9,
            ["slo_latency_p99_ms"] = 500,
            ["alert_channels"] = new[] { "email", "webhook" },
            ["dashboard_type"] = "partner_standard"
        };

        public string GetDirectoryEndpoint() => "partners.korenet.cloud/directory";
    }

    public sealed class CountryPlugin : IEntityTypePlugin
    {
        public OnboardingEntityType EntityType => OnboardingEntityType.COUNTRY;

        public List<string> GetRequiredSteps() => new()
        {
            "ValidatePayload", "VerifyIdentityAndDomain", "RiskScoring", "DuplicateDetection",
            "ApprovalRouting", "CapabilityNegotiation", "ProvisionDomains", "IssueCredentials",
            "CreateAdminUser", "ProvisionConfigMaps", "EnableMonitoring",
            "ProvisionReportingAndSubscriptions", "IntegrateRailsOrIntegration",
            "GoLiveGateVerification", "ActivateTenant", "GenerateArtifacts"
        };

        public List<string> GetRequiredFields() => new()
        {
            "LegalName", "Jurisdiction", "Capital", "OfficialGovDomain",
            "CentralBankDomain", "ContactOpsEmail"
        };

        public List<string> GetApprovalChains() => new()
        {
            "platform_security", "sovereign_affairs", "executive_approval"
        };

        public List<string> GetProvisioningTargets() => new()
        {
            "{country}.korenation.cloud", "admin.{country}.korenation.cloud"
        };

        public List<string> GetDefaultCapabilities() => new()
        {
            "core.identity.sso", "core.identity.mfa", "core.identity.device_trust",
            "core.security.mtls", "core.security.signing", "core.security.allowlists",
            "core.observability.slos", "core.observability.tracing",
            "korenation.sovereign_identity", "korenation.trust_registry",
            "korenation.regulatory_reporting", "korenation.sovereign_routing",
            "reporting.dashboards", "reporting.api_feeds", "reporting.scheduled_reports"
        };

        public List<string> GetCredentialTemplates() => new()
        {
            "jwt_short_1w", "jwt_long_1y", "mtls_certificate",
            "signing_key_ecdsa", "lick_hook_hmac", "sovereign_trust_root"
        };

        public Dictionary<string, object> GetMonitoringDefaults() => new()
        {
            ["slo_availability"] = 99.999,
            ["slo_latency_p99_ms"] = 100,
            ["alert_channels"] = new[] { "email", "pagerduty", "teams", "sovereign_channel" },
            ["dashboard_type"] = "sovereign_comprehensive"
        };

        public string GetDirectoryEndpoint() => "nation.korenation.cloud";
    }

    public sealed class KingdomPlugin : IEntityTypePlugin
    {
        public OnboardingEntityType EntityType => OnboardingEntityType.KINGDOM;

        public List<string> GetRequiredSteps() => new()
        {
            "ValidatePayload", "VerifyIdentityAndDomain", "RiskScoring", "DuplicateDetection",
            "ApprovalRouting", "CapabilityNegotiation", "ProvisionDomains", "IssueCredentials",
            "CreateAdminUser", "ProvisionConfigMaps", "EnableMonitoring",
            "ProvisionReportingAndSubscriptions", "IntegrateRailsOrIntegration",
            "GoLiveGateVerification", "ActivateTenant", "GenerateArtifacts"
        };

        public List<string> GetRequiredFields() => new()
        {
            "LegalName", "Jurisdiction", "Capital", "OfficialGovDomain",
            "CentralBankDomain", "MonarchyType", "RoyalSigningAuthority",
            "ContactOpsEmail"
        };

        public List<string> GetApprovalChains() => new()
        {
            "platform_security", "sovereign_affairs", "royal_affairs", "executive_approval"
        };

        public List<string> GetProvisioningTargets() => new()
        {
            "{kingdom}.korenation.cloud", "admin.{kingdom}.korenation.cloud"
        };

        public List<string> GetDefaultCapabilities() => new()
        {
            "core.identity.sso", "core.identity.mfa", "core.identity.device_trust",
            "core.security.mtls", "core.security.signing", "core.security.allowlists",
            "core.observability.slos", "core.observability.tracing",
            "korenation.sovereign_identity", "korenation.trust_registry",
            "korenation.regulatory_reporting", "korenation.sovereign_routing",
            "korenation.dual_control", "korenation.royal_trust_root",
            "reporting.dashboards", "reporting.api_feeds", "reporting.scheduled_reports",
            "reporting.alert_subscriptions"
        };

        public List<string> GetCredentialTemplates() => new()
        {
            "jwt_short_1w", "jwt_long_1y", "mtls_certificate",
            "signing_key_ecdsa", "lick_hook_hmac",
            "sovereign_trust_root", "royal_trust_root"
        };

        public Dictionary<string, object> GetMonitoringDefaults() => new()
        {
            ["slo_availability"] = 99.999,
            ["slo_latency_p99_ms"] = 100,
            ["alert_channels"] = new[] { "email", "pagerduty", "teams", "sovereign_channel", "royal_channel" },
            ["dashboard_type"] = "kingdom_comprehensive",
            ["dual_control_defaults"] = true,
            ["separate_royal_audit_stream"] = true
        };

        public string GetDirectoryEndpoint() => "nation.korenation.cloud";
    }

    public sealed class EntityPlugin : IEntityTypePlugin
    {
        public OnboardingEntityType EntityType => OnboardingEntityType.ENTITY;

        public List<string> GetRequiredSteps() => new()
        {
            "ValidatePayload", "VerifyIdentityAndDomain", "RiskScoring", "DuplicateDetection",
            "ApprovalRouting", "CapabilityNegotiation", "ProvisionDomains", "IssueCredentials",
            "CreateAdminUser", "ProvisionConfigMaps", "EnableMonitoring",
            "ProvisionReportingAndSubscriptions", "IntegrateRailsOrIntegration",
            "GoLiveGateVerification", "ActivateTenant", "GenerateArtifacts"
        };

        public List<string> GetRequiredFields() => new()
        {
            "EntityName", "EntityClass", "ContactEmail", "JurisdictionCountry"
        };

        public List<string> GetApprovalChains() => new()
        {
            "platform_security"
        };

        public List<string> GetProvisioningTargets() => new()
        {
            "{entity}.kore.cloud", "admin.{entity}.kore.cloud"
        };

        public List<string> GetDefaultCapabilities() => new()
        {
            "core.identity.sso", "core.identity.mfa", "core.security.mtls",
            "core.observability.slos", "reporting.dashboards"
        };

        public List<string> GetCredentialTemplates() => new()
        {
            "jwt_short_1w", "jwt_long_1y", "mtls_certificate", "lick_hook_hmac"
        };

        public Dictionary<string, object> GetMonitoringDefaults() => new()
        {
            ["slo_availability"] = 99.9,
            ["slo_latency_p99_ms"] = 500,
            ["alert_channels"] = new[] { "email" },
            ["dashboard_type"] = "entity_standard"
        };

        public string GetDirectoryEndpoint() => "entities.kore.cloud/directory";
    }
}
