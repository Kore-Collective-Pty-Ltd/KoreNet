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
    Guid LastCorrelationId { get; }

    void ArmGoLive(string armedBy, Guid correlationId);
    void RevokeGoLive(string revokedBy);
    void ArmKillSwitch(string reason);
    void RevokeKillSwitch(string revokedBy);
}

public sealed class PnrGoLiveStateStore : IPnrGoLiveStateStore
{
    private readonly object _lock = new();
    private readonly IPnrGoLiveStatePersistence _persistence;
    private bool _goLiveArmed;
    private bool _killSwitchArmed;
    private DateTime? _goLiveArmedAtUtc;
    private string? _goLiveArmedBy;
    private DateTime? _killSwitchArmedAtUtc;
    private Guid _lastCorrelationId;
    private long _loadedVersion;

    /// <summary>Parameterless ctor for tests: in-memory only, fail-closed.</summary>
    public PnrGoLiveStateStore()
        : this(NullPnrGoLiveStatePersistence.Instance)
    {
    }

    public PnrGoLiveStateStore(IPnrGoLiveStatePersistence persistence)
    {
        _persistence = persistence;

        // Hydrate from durable storage so a pod restart does not silently disarm a
        // sovereign GO-LIVE. A null snapshot (no file / unreadable) leaves the
        // runtime fail-closed (NotArmed).
        lock (_lock)
        {
            ApplyLocked(_persistence.Load());
            _loadedVersion = _persistence.Version;
        }
    }

    public bool IsGoLiveArmed { get { lock (_lock) { RefreshLocked(); return _goLiveArmed; } } }
    public bool IsKillSwitchArmed { get { lock (_lock) { RefreshLocked(); return _killSwitchArmed; } } }
    public DateTime? GoLiveArmedAtUtc { get { lock (_lock) { RefreshLocked(); return _goLiveArmedAtUtc; } } }
    public string? GoLiveArmedBy { get { lock (_lock) { RefreshLocked(); return _goLiveArmedBy; } } }
    public DateTime? KillSwitchArmedAtUtc { get { lock (_lock) { RefreshLocked(); return _killSwitchArmedAtUtc; } } }

    public Guid LastCorrelationId { get { lock (_lock) { RefreshLocked(); return _lastCorrelationId; } } }

    public void ArmGoLive(string armedBy, Guid correlationId)
    {
        lock (_lock)
        {
            RefreshLocked();
            _goLiveArmed = true;
            _goLiveArmedAtUtc = DateTime.UtcNow;
            _goLiveArmedBy = armedBy;
            _lastCorrelationId = correlationId;
            PersistLocked();
        }
    }

    public void RevokeGoLive(string revokedBy)
    {
        lock (_lock)
        {
            RefreshLocked();
            _goLiveArmed = false;
            _goLiveArmedAtUtc = null;
            _goLiveArmedBy = revokedBy;
            PersistLocked();
        }
    }

    public void ArmKillSwitch(string reason)
    {
        lock (_lock)
        {
            RefreshLocked();
            _killSwitchArmed = true;
            _killSwitchArmedAtUtc = DateTime.UtcNow;
            _goLiveArmed = false;
            PersistLocked();
        }
    }

    public void RevokeKillSwitch(string revokedBy)
    {
        lock (_lock)
        {
            RefreshLocked();
            _killSwitchArmed = false;
            _killSwitchArmedAtUtc = null;
            PersistLocked();
        }
    }

    /// <summary>Apply a loaded snapshot to the in-memory fields. Caller holds <see cref="_lock"/>.</summary>
    private void ApplyLocked(PnrGoLiveStateSnapshot? snapshot)
    {
        if (snapshot is null)
        {
            return;
        }

        _goLiveArmed = snapshot.GoLiveArmed;
        _killSwitchArmed = snapshot.KillSwitchArmed;
        _goLiveArmedAtUtc = snapshot.GoLiveArmedAtUtc;
        _goLiveArmedBy = snapshot.GoLiveArmedBy;
        _killSwitchArmedAtUtc = snapshot.KillSwitchArmedAtUtc;
        _lastCorrelationId = snapshot.LastCorrelationId;
    }

    /// <summary>
    /// Reload from durable storage when another replica has written a newer
    /// snapshot, so all replicas converge on the shared GO-LIVE latch. Cheap:
    /// only deserializes when the persistence Version stamp changes.
    /// Caller MUST hold <see cref="_lock"/>.
    /// </summary>
    private void RefreshLocked()
    {
        var current = _persistence.Version;
        if (current == _loadedVersion)
        {
            return;
        }

        ApplyLocked(_persistence.Load());
        _loadedVersion = current;
    }

    /// <summary>Persist the current snapshot. Caller MUST hold <see cref="_lock"/>.</summary>
    private void PersistLocked()
    {
        _persistence.Save(new PnrGoLiveStateSnapshot
        {
            GoLiveArmed = _goLiveArmed,
            KillSwitchArmed = _killSwitchArmed,
            GoLiveArmedAtUtc = _goLiveArmedAtUtc,
            GoLiveArmedBy = _goLiveArmedBy,
            KillSwitchArmedAtUtc = _killSwitchArmedAtUtc,
            LastCorrelationId = _lastCorrelationId,
        });

        // Adopt our own write's version so we don't immediately reload it.
        _loadedVersion = _persistence.Version;
    }
}
