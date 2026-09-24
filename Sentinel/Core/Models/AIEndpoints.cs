namespace Sentinel.Core.Models;

public class AIEndpoints
{
    public string GPT4OMini { get; set; } = "gpt-4o-mini";
    public string GPT4O { get; set; } = "gpt-4o";
    public string ModelRouter { get; set; } = "model-router";
    public string DALLE3 { get; set; } = "dalle-3";
    public string SoraVideo { get; set; } = "sora-1";
}

public class ApprovalResult
{
    public bool IsApproved { get; set; }
    public string Reason { get; set; } = string.Empty;
    public double RiskScore { get; set; }
    public double ConfidenceScore { get; set; }
    public List<string> Recommendations { get; set; } = new();
}
