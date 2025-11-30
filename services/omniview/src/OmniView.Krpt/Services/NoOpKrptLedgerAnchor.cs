using Microsoft.Extensions.Logging;
using OmniView.Krpt.Models;

namespace OmniView.Krpt.Services;

/// <summary>
/// No-op implementation of IKrptLedgerAnchor for use when KoreLedger is not configured.
/// </summary>
public sealed class NoOpKrptLedgerAnchor : IKrptLedgerAnchor
{
    private readonly ILogger<NoOpKrptLedgerAnchor>? _logger;

    public NoOpKrptLedgerAnchor(ILogger<NoOpKrptLedgerAnchor>? logger = null)
    {
        _logger = logger;
        _logger?.LogInformation("NoOpKrptLedgerAnchor initialized - KoreLedger anchoring is disabled");
    }

    public Task<string?> AnchorAsync(KrptTrigger trigger, CancellationToken ct = default)
    {
        _logger?.LogDebug(
            "NoOp: Would anchor KRPT trigger '{TriggerName}' to KoreLedger (disabled)",
            trigger.Name);
        return Task.FromResult<string?>(null);
    }
}
