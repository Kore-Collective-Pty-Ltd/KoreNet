namespace KoreNet.API.Services.OperatorConsole;

public sealed class OperatorConsoleOptions
{
    public const string SectionName = "OperatorConsole";

    public string PnrStatusUrl { get; set; } = string.Empty;
    public string RunbookCatalogUrl { get; set; } = string.Empty;
    public string ServiceBusNamespaceFqdn { get; set; } = string.Empty;
    public string? ManagedIdentityClientId { get; set; }
    public List<OperatorDlqEntityOptions> DlqEntities { get; set; } = [];
}

public sealed class OperatorDlqEntityOptions
{
    public string Queue { get; set; } = string.Empty;
    public string Topic { get; set; } = string.Empty;
    public string Subscription { get; set; } = string.Empty;

    public string DisplayName => !string.IsNullOrWhiteSpace(Queue)
        ? Queue
        : $"{Topic}/{Subscription}";
}