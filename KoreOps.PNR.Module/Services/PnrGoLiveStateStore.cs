using System.Text.Json;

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
    private readonly string? _statePath;
    private bool _goLiveArmed;
    private bool _killSwitchArmed;
    private DateTime? _goLiveArmedAtUtc;
    private string? _goLiveArmedBy;
    private DateTime? _killSwitchArmedAtUtc;
    private Guid _lastCorrelationId;

    public PnrGoLiveStateStore()
    {
        // Durability is opt-in: when PNR_STATE_PATH is configured the arm /
        // kill-switch state is persisted to disk and reloaded on startup, so a
        // pod restart does NOT silently lose an armed kill-switch (which would
        // re-open the gate) nor force operators to re-arm GO-LIVE after every
        // recycle. When unset, behaviour is the original volatile in-memory store.
        _statePath = Environment.GetEnvironmentVariable("PNR_STATE_PATH");
        LoadFromDisk();
    }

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
            PersistToDisk();
        }
    }

    public void RevokeGoLive(string revokedBy)
    {
        lock (_lock)
        {
            _goLiveArmed = false;
            _goLiveArmedAtUtc = null;
            _goLiveArmedBy = revokedBy;
            PersistToDisk();
        }
    }

    public void ArmKillSwitch(string reason)
    {
        lock (_lock)
        {
            _killSwitchArmed = true;
            _killSwitchArmedAtUtc = DateTime.UtcNow;
            _goLiveArmed = false;
            PersistToDisk();
        }
    }

    public void RevokeKillSwitch(string revokedBy)
    {
        lock (_lock)
        {
            _killSwitchArmed = false;
            _killSwitchArmedAtUtc = null;
            PersistToDisk();
        }
    }

    // -----------------------------------------------------------------
    // Durable persistence (fail-closed). Never throws into the caller: a
    // persistence failure must not crash the gate, and a load failure must
    // leave the store in its safe default (not armed).
    // -----------------------------------------------------------------

    private sealed class PersistedState
    {
        public bool GoLiveArmed { get; set; }
        public bool KillSwitchArmed { get; set; }
        public DateTime? GoLiveArmedAtUtc { get; set; }
        public string? GoLiveArmedBy { get; set; }
        public DateTime? KillSwitchArmedAtUtc { get; set; }
        public Guid LastCorrelationId { get; set; }
    }

    private void LoadFromDisk()
    {
        if (string.IsNullOrWhiteSpace(_statePath) || !File.Exists(_statePath))
            return;

        try
        {
            var json = File.ReadAllText(_statePath);
            var state = JsonSerializer.Deserialize<PersistedState>(json);
            if (state is null)
                return;

            _goLiveArmed = state.GoLiveArmed;
            _killSwitchArmed = state.KillSwitchArmed;
            _goLiveArmedAtUtc = state.GoLiveArmedAtUtc;
            _goLiveArmedBy = state.GoLiveArmedBy;
            _killSwitchArmedAtUtc = state.KillSwitchArmedAtUtc;
            _lastCorrelationId = state.LastCorrelationId;
        }
        catch
        {
            // Fail-closed: any corruption/read error leaves the safe default
            // (not armed, kill-switch disarmed). Do not propagate.
            _goLiveArmed = false;
        }
    }

    private void PersistToDisk()
    {
        if (string.IsNullOrWhiteSpace(_statePath))
            return;

        try
        {
            var dir = Path.GetDirectoryName(_statePath);
            if (!string.IsNullOrEmpty(dir))
                Directory.CreateDirectory(dir);

            var state = new PersistedState
            {
                GoLiveArmed = _goLiveArmed,
                KillSwitchArmed = _killSwitchArmed,
                GoLiveArmedAtUtc = _goLiveArmedAtUtc,
                GoLiveArmedBy = _goLiveArmedBy,
                KillSwitchArmedAtUtc = _killSwitchArmedAtUtc,
                LastCorrelationId = _lastCorrelationId,
            };

            var tmp = _statePath + ".tmp";
            File.WriteAllText(tmp, JsonSerializer.Serialize(state));
            File.Move(tmp, _statePath, overwrite: true);
        }
        catch
        {
            // Best-effort durability; never crash the gate on a write failure.
        }
    }
}
