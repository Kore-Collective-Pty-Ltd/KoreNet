namespace KoreNet.Ops.Domain.Configuration;

public sealed class OrchestratorOptions
{
    public const string SectionName = "KoreOrchestrator";

    public bool Enabled { get; set; } = true;
    public bool RequireStepToken { get; set; } = true;
    public int TimeoutSeconds { get; set; } = 10;
    public string ApiBaseUrl { get; set; } = "https://orchestrator.korenet.cloud";
    public bool DegradedModeAllowedForMonitoring { get; set; } = true;
}
