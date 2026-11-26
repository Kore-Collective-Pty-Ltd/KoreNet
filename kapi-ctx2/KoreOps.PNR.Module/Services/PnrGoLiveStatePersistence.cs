using System.Text.Json;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;

namespace KoreOps.PNR.Module.Services;

/// <summary>
/// Durable snapshot of the PNR GO-LIVE / kill-switch latch. Persisted so a pod
/// restart cannot silently disarm a sovereign GO-LIVE arming.
/// </summary>
public sealed record PnrGoLiveStateSnapshot
{
    public bool GoLiveArmed { get; init; }
    public bool KillSwitchArmed { get; init; }
    public DateTime? GoLiveArmedAtUtc { get; init; }
    public string? GoLiveArmedBy { get; init; }
    public DateTime? KillSwitchArmedAtUtc { get; init; }
    public Guid LastCorrelationId { get; init; }
}

/// <summary>
/// Persistence abstraction for the GO-LIVE latch. Implementations MUST be
/// fail-closed: any load failure returns null so the runtime starts NotArmed
/// and a sovereign re-arm ceremony is required.
/// </summary>
public interface IPnrGoLiveStatePersistence
{
    /// <summary>True when state is backed by durable storage (survives restart).</summary>
    bool IsDurable { get; }

    /// <summary>
    /// Cheap monotonic-ish change stamp for the backing store (e.g. file
    /// last-write ticks). 0 when no durable state exists. Used by the store to
    /// detect cross-replica writes and reload without deserializing on every read.
    /// </summary>
    long Version { get; }

    /// <summary>Load the persisted snapshot, or null when none exists / unreadable.</summary>
    PnrGoLiveStateSnapshot? Load();

    /// <summary>Persist the current snapshot. Best-effort; never throws to callers.</summary>
    void Save(PnrGoLiveStateSnapshot snapshot);
}

/// <summary>No-op persistence: in-memory only (dev / tests). Fail-closed by design.</summary>
public sealed class NullPnrGoLiveStatePersistence : IPnrGoLiveStatePersistence
{
    public static readonly NullPnrGoLiveStatePersistence Instance = new();
    public bool IsDurable => false;
    public long Version => 0;
    public PnrGoLiveStateSnapshot? Load() => null;
    public void Save(PnrGoLiveStateSnapshot snapshot) { /* intentionally no-op */ }
}

/// <summary>
/// File-backed persistence. Configure the path via env PNR_GOLIVE_STATE_PATH or
/// config PnrControlPlane:GoLiveStatePath, and mount a durable volume
/// (PVC / azureFile) at that location in production. Writes are atomic
/// (temp file + replace). When no path is configured it degrades to in-memory
/// only — i.e. fail-closed on restart, preserving prior dev behaviour.
/// </summary>
public sealed class FilePnrGoLiveStatePersistence : IPnrGoLiveStatePersistence
{
    private static readonly JsonSerializerOptions JsonOpts = new() { WriteIndented = false };

    private readonly string? _path;
    private readonly ILogger<FilePnrGoLiveStatePersistence> _logger;
    private readonly object _ioLock = new();

    public FilePnrGoLiveStatePersistence(
        IConfiguration configuration,
        ILogger<FilePnrGoLiveStatePersistence> logger)
    {
        _logger = logger;

        var path = Environment.GetEnvironmentVariable("PNR_GOLIVE_STATE_PATH");
        if (string.IsNullOrWhiteSpace(path))
        {
            path = configuration.GetValue<string?>("PnrControlPlane:GoLiveStatePath");
        }

        _path = string.IsNullOrWhiteSpace(path) ? null : path;

        if (_path is null)
        {
            _logger.LogWarning(
                "PNR GO-LIVE state persistence is NOT configured (PNR_GOLIVE_STATE_PATH unset). " +
                "Armed state will NOT survive a pod restart (fail-closed). Mount a durable volume " +
                "and set PNR_GOLIVE_STATE_PATH to persist sovereign arming.");
        }
        else
        {
            _logger.LogInformation("PNR GO-LIVE state persistence enabled at {Path}.", _path);
        }
    }

    public bool IsDurable => _path is not null;

    public long Version
    {
        get
        {
            if (_path is null)
            {
                return 0;
            }

            try
            {
                lock (_ioLock)
                {
                    return File.Exists(_path) ? File.GetLastWriteTimeUtc(_path).Ticks : 0;
                }
            }
            catch
            {
                return 0;
            }
        }
    }

    public PnrGoLiveStateSnapshot? Load()
    {
        if (_path is null)
        {
            return null;
        }

        try
        {
            lock (_ioLock)
            {
                if (!File.Exists(_path))
                {
                    return null;
                }

                var json = File.ReadAllText(_path);
                if (string.IsNullOrWhiteSpace(json))
                {
                    return null;
                }

                return JsonSerializer.Deserialize<PnrGoLiveStateSnapshot>(json, JsonOpts);
            }
        }
        catch (Exception ex)
        {
            // FAIL-CLOSED: never auto-arm from unreadable / corrupt state.
            _logger.LogError(
                ex,
                "PNR GO-LIVE state load failed from {Path}; starting FAIL-CLOSED (NotArmed). " +
                "A sovereign re-arm ceremony is required.",
                _path);
            return null;
        }
    }

    public void Save(PnrGoLiveStateSnapshot snapshot)
    {
        if (_path is null)
        {
            return;
        }

        try
        {
            lock (_ioLock)
            {
                var dir = Path.GetDirectoryName(_path);
                if (!string.IsNullOrEmpty(dir))
                {
                    Directory.CreateDirectory(dir);
                }

                var tmp = _path + ".tmp";
                File.WriteAllText(tmp, JsonSerializer.Serialize(snapshot, JsonOpts));
                File.Move(tmp, _path, overwrite: true); // atomic replace
            }
        }
        catch (Exception ex)
        {
            // Best-effort: a persist failure means the latch reverts to fail-closed
            // on the next restart, which is the safe direction.
            _logger.LogError(ex, "PNR GO-LIVE state persist failed to {Path}.", _path);
        }
    }
}
