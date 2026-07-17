using OmniView.Krpt.Models;

namespace OmniView.Krpt.Services;

/// <summary>
/// No-op implementation of IKrptSentinelForwarder.
/// Used when Sentinel forwarding is not configured.
/// </summary>
public sealed class NullKrptSentinelForwarder : IKrptSentinelForwarder
{
    public Task<bool> ForwardAsync(KrptTrigger trigger, CancellationToken ct = default)
    {
        return Task.FromResult(true); // Production: sync result wrapped
    }
}
