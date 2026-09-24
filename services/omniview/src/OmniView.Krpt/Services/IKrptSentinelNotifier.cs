using OmniView.Krpt.Models;

namespace OmniView.Krpt.Services;

/// <summary>
/// Interface for notifying Sentinel about KRPT triggers via HTTP.
/// </summary>
public interface IKrptSentinelNotifier
{
    /// <summary>
    /// Notifies Sentinel about a KRPT trigger.
    /// This is best-effort - failures are logged but not thrown.
    /// </summary>
    Task NotifyAsync(KrptTrigger trigger, CancellationToken ct = default);
}
