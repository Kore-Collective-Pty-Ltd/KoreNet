namespace KoreNet.API.Services.Ecosystem;

public sealed class EcosystemSitrepPostResult
{
    public string CorrelationId { get; set; } = string.Empty;
    public bool Posted { get; set; }
    public string Channel { get; set; } = "Ops";
    public string? MessageId { get; set; }
    public string DeliveryMode { get; set; } = "none";
    public EcosystemHealthReport? Health { get; set; }
    public string? Error { get; set; }
}

public interface IEcosystemSitrepNotifier
{
    Task<EcosystemSitrepPostResult> PostFleetSitrepAsync(string correlationId, CancellationToken ct = default);
    string BuildSitrepHtml(EcosystemHealthReport health, string correlationId);
}
