namespace Common.Fabric.Models;

public class ComplianceValidationResult
{
    public bool IsCompliant { get; set; }
    public string ProofHash { get; set; } = string.Empty;
    public List<string> Issues { get; set; } = new();
    public string Region { get; set; } = string.Empty;
    public List<ComplianceCheck> ComplianceChecks { get; set; } = new();
    public string ComplianceLevel { get; set; } = string.Empty;
    public DateTime ValidatedAt { get; set; }
    public DateTime NextValidationDate { get; set; }
}

public class ComplianceCheck
{
    public string CheckName { get; set; } = string.Empty;
    public bool Passed { get; set; }
    public string Details { get; set; } = string.Empty;
    public string RuleName { get; set; } = string.Empty;
    public string RuleType { get; set; } = string.Empty;
    public bool IsCompliant { get; set; }
    public string Description { get; set; } = string.Empty;
    public DateTime ValidatedAt { get; set; }
    public string CheckType { get; set; } = string.Empty;
    public string Status { get; set; } = string.Empty;
    public double Score { get; set; }
    public DateTime LastChecked { get; set; }
}
