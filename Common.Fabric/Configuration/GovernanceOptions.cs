using System.ComponentModel.DataAnnotations;

namespace Common.Fabric.Configuration
{
    public class GovernanceOptions
    {
        public const string SectionName = "Governance";

        public EmergencyOptions Emergency { get; set; } = new();
        public RiskOptions Risk { get; set; } = new();
        public Dictionary<string, CurrencyLimits> AmountCeilings { get; set; } = new();
        public OptionalFeaturesOptions Optional { get; set; } = new();
    }

    public class EmergencyOptions
    {
        public bool KillSwitchEnabled { get; set; } = true;
        public bool QuarantineEnabled { get; set; } = true;
    }

    public class RiskOptions
    {
        public bool AIRiskGates { get; set; } = true;
        public List<VelocityRule> VelocityRules { get; set; } = new();
        public List<string> Geofencing { get; set; } = new();
    }

    public class VelocityRule
    {
        public string Currency { get; set; } = string.Empty;
        public int WindowMinutes { get; set; }
        public int MaxCount { get; set; }
        public decimal MaxSum { get; set; }
    }

    public class OptionalFeaturesOptions
    {
        public bool ESGEnabled { get; set; } = true;
        public bool TokenizedAssetsEnabled { get; set; } = true;
        public bool AIDashboardsEnabled { get; set; } = true;
    }
}
