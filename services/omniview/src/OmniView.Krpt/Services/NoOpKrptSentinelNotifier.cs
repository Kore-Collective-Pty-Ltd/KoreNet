using OmniView.Krpt.Models;

namespace OmniView.Krpt.Services;

/// <summary>
/// No-op implementation of IKrptSentinelNotifier.
/// Used when Sentinel HTTP notification is not configured.
/// </summary>
public sealed class NoOpKrptSentinelNotifier : IKrptSentinelNotifier
{
    public Task NotifyAsync(KrptTrigger trigger, CancellationToken ct = default)
    {
        return Task.CompletedTask;
    }
}
