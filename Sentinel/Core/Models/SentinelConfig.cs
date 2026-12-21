namespace Sentinel.Core.Models;

public class SentinelConfig
{
    public string LICKVerifyUrl { get; set; } = string.Empty;
    public string KoreAIEndpoint { get; set; } = string.Empty;
    public string WatchdogEndpoint { get; set; } = string.Empty;
    public string ModelRouterEndpoint { get; set; } = string.Empty;
    public string SoraEndpoint { get; set; } = string.Empty;
    public string SniffSniffEndpoint { get; set; } = string.Empty;
    public string DalleEndpoint { get; set; } = string.Empty;
    public string OpenAIEndpoint { get; set; } = string.Empty;
    public string KoreNetApiEndpoint { get; set; } = string.Empty;
    public TimeSpan TelemetryInterval { get; set; } = TimeSpan.FromSeconds(5);
    public int MaxRetryAttempts { get; set; } = 3;
}
