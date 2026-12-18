namespace KoreNet.Shared.Core.HealthGate;

public sealed class HealthGateOptions
{
    public bool FailClosed { get; set; } = true;
    public TimeSpan Timeout { get; set; } = TimeSpan.FromSeconds(10);
    public int MaxRetries { get; set; } = 3;
    public TimeSpan RetryDelay { get; set; } = TimeSpan.FromSeconds(2);
}
