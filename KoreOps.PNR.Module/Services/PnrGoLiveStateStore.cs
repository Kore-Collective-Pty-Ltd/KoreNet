namespace KoreOps.PNR.Module.Services;

/// <summary>
/// In-process authoritative GO-LIVE / kill-switch state. Fail-closed until armed.
/// </summary>
public interface IPnrGoLiveStateStore
{
    bool IsGoLiveArmed { get; }
    bool IsKillSwitchArmed { get; }
    DateTime? GoLiveArmedAtUtc { get; }
    string? GoLiveArmedBy { get; }
    DateTime? KillSwitchArmedAtUtc { get; }

    void ArmGoLive(string armedBy, Guid correlationId);
    void RevokeGoLive(string revokedBy);
    void ArmKillSwitch(string reason);
    void RevokeKillSwitch(string revokedBy);
}

public sealed class PnrGoLiveStateStore : IPnrGoLiveStateStore
{
    private readonly object _lock = new();
    private bool _goLiveArmed;
    private bool _killSwitchArmed;
    private DateTime? _goLiveArmedAtUtc;
    private string? _goLiveArmedBy;
    private DateTime? _killSwitchArmedAtUtc;
    private Guid _lastCorrelationId;

    public bool IsGoLiveArmed { get { lock (_lock) return _goLiveArmed; } }
    public bool IsKillSwitchArmed { get { lock (_lock) return _killSwitchArmed; } }
    public DateTime? GoLiveArmedAtUtc { get { lock (_lock) return _goLiveArmedAtUtc; } }
    public string? GoLiveArmedBy { get { lock (_lock) return _goLiveArmedBy; } }
    public DateTime? KillSwitchArmedAtUtc { get { lock (_lock) return _killSwitchArmedAtUtc; } }

    public Guid LastCorrelationId { get { lock (_lock) return _lastCorrelationId; } }

    public void ArmGoLive(string armedBy, Guid correlationId)
    {
        lock (_lock)
        {
            _goLiveArmed = true;
            _goLiveArmedAtUtc = DateTime.UtcNow;
            _goLiveArmedBy = armedBy;
            _lastCorrelationId = correlationId;
        }
    }

    public void RevokeGoLive(string revokedBy)
    {
        lock (_lock)
        {
            _goLiveArmed = false;
            _goLiveArmedAtUtc = null;
            _goLiveArmedBy = revokedBy;
        }
    }

    public void ArmKillSwitch(string reason)
    {
        lock (_lock)
        {
            _killSwitchArmed = true;
            _killSwitchArmedAtUtc = DateTime.UtcNow;
            _goLiveArmed = false;
        }
    }

    public void RevokeKillSwitch(string revokedBy)
    {
        lock (_lock)
        {
            _killSwitchArmed = false;
            _killSwitchArmedAtUtc = null;
        }
    }
}
