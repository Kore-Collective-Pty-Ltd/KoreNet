using System.Text.Json;
using Sentinel.OmniView.Console.Models;

namespace Sentinel.OmniView.Console.Services;

/// <summary>Read-only access to the SuperNode Command Center snapshot.</summary>
public interface ISuperNodeCommandCenterService
{
    SuperNodeSnapshotResult Load();
}

/// <summary>
/// Loads the generated snapshot from disk (SuperNodes:SnapshotPath, default
/// Data/supernode-command-center.v1.json under the content root). Fails closed:
/// a missing, unreadable, malformed, wrong-schema or non-read-only snapshot is
/// reported as unavailable and nothing is rendered in its place.
/// </summary>
public sealed class SuperNodeCommandCenterService : ISuperNodeCommandCenterService
{
    public const string DefaultRelativePath = "Data/supernode-command-center.v1.json";

    private static readonly JsonSerializerOptions JsonOptions = new()
    {
        PropertyNameCaseInsensitive = true,
    };

    private readonly string _path;
    private readonly ILogger<SuperNodeCommandCenterService> _logger;
    private readonly object _gate = new();
    private DateTime _loadedWriteTimeUtc;
    private SuperNodeSnapshotResult? _cached;

    public SuperNodeCommandCenterService(string path, ILogger<SuperNodeCommandCenterService> logger)
    {
        _path = path;
        _logger = logger;
    }

    public string SnapshotPath => _path;

    public SuperNodeSnapshotResult Load()
    {
        lock (_gate)
        {
            if (!File.Exists(_path))
            {
                return Fail($"Snapshot not found at {_path}. Generate it with Scripts/build_supernode_command_center.py.");
            }

            var writeTime = File.GetLastWriteTimeUtc(_path);
            if (_cached is not null && writeTime == _loadedWriteTimeUtc)
            {
                return _cached;
            }

            SuperNodeSnapshotResult result;
            try
            {
                using var stream = File.OpenRead(_path);
                var snapshot = JsonSerializer.Deserialize<SuperNodeCommandCenterSnapshot>(stream, JsonOptions);
                result = Validate(snapshot);
            }
            catch (Exception ex) when (ex is JsonException or IOException or UnauthorizedAccessException)
            {
                result = Fail($"Snapshot at {_path} could not be read: {ex.Message}");
            }

            if (result.Available)
            {
                _logger.LogInformation(
                    "SuperNode command-center snapshot loaded: {Nodes} nodes, registry sha256 {RegistrySha256}",
                    result.Snapshot!.Summary.Nodes,
                    result.Snapshot.Source.RegistrySha256);
            }

            _cached = result;
            _loadedWriteTimeUtc = writeTime;
            return result;
        }
    }

    private SuperNodeSnapshotResult Validate(SuperNodeCommandCenterSnapshot? snapshot)
    {
        if (snapshot is null)
        {
            return Fail("Snapshot is empty.");
        }
        if (snapshot.Schema != SuperNodeCommandCenterSnapshot.ExpectedSchema)
        {
            return Fail($"Unexpected snapshot schema '{snapshot.Schema}'.");
        }
        if (snapshot.Mode != "READ_ONLY" || snapshot.Controls is not { MutatingControls: { Count: 0 }, ApprovalsRecordedInConsole: false })
        {
            return Fail("Snapshot does not declare a read-only console; refusing to render it.");
        }
        if (snapshot.Nodes is null || snapshot.Summary is null || snapshot.Nodes.Count == 0 || snapshot.Nodes.Count != snapshot.Summary.Nodes || snapshot.Nodes.Any(n => n is null))
        {
            return Fail("Snapshot node list is empty or disagrees with its summary.");
        }
        if (string.IsNullOrWhiteSpace(snapshot.Source?.RegistrySha256))
        {
            return Fail("Snapshot does not record the registry digest it was built from.");
        }
        return new SuperNodeSnapshotResult(snapshot, null);
    }

    private SuperNodeSnapshotResult Fail(string reason)
    {
        _logger.LogError("SuperNode command-center snapshot unavailable: {Reason}", reason);
        return new SuperNodeSnapshotResult(null, reason);
    }
}
