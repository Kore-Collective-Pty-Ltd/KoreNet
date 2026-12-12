using System.Text.Json;
using Sentinel.OmniView.Console.Models;

namespace Sentinel.OmniView.Console.Services;

/// <summary>Read-only access to the SuperNode Command Center snapshot.</summary>
public interface ISuperNodeCommandCenterService
{
    SuperNodeSnapshotResult Load(string? correlationId = null);
}

/// <summary>
/// Loads the generated snapshot from disk (SuperNodes:SnapshotPath, default
/// Data/supernode-command-center.v1.json under the content root). Fails closed:
/// a missing, unreadable, malformed, wrong-schema or non-read-only snapshot is
/// reported as unavailable and nothing is rendered in its place. Each new failure
/// reason is also routed to korenet-infrastructure-errors.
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
    private readonly IInfrastructureErrorPublisher? _errors;
    private readonly object _gate = new();
    private string? _lastRoutedReason;
    private DateTime _loadedWriteTimeUtc;
    private SuperNodeSnapshotResult? _cached;

    public SuperNodeCommandCenterService(
        string path,
        ILogger<SuperNodeCommandCenterService> logger,
        IInfrastructureErrorPublisher? errors = null)
    {
        _path = path;
        _logger = logger;
        _errors = errors;
    }

    public string SnapshotPath => _path;

    public SuperNodeSnapshotResult Load(string? correlationId = null)
    {
        correlationId = string.IsNullOrWhiteSpace(correlationId) ? Guid.NewGuid().ToString("N") : correlationId;
        using var scope = _logger.BeginScope(new Dictionary<string, object>
        {
            ["correlationId"] = correlationId,
            ["source"] = ServiceBusInfrastructureErrorPublisher.Source,
        });
        lock (_gate)
        {
            if (!File.Exists(_path))
            {
                return Route(
                    Fail($"Snapshot not found at {_path}. Generate it with Scripts/build_supernode_command_center.py."),
                    "SUPERNODE_SNAPSHOT_MISSING",
                    correlationId);
            }

            var writeTime = File.GetLastWriteTimeUtc(_path);
            if (_cached is not null && writeTime == _loadedWriteTimeUtc)
            {
                return _cached;
            }

            SuperNodeSnapshotResult result;
            var code = "SUPERNODE_SNAPSHOT_INVALID";
            try
            {
                using var stream = File.OpenRead(_path);
                var snapshot = JsonSerializer.Deserialize<SuperNodeCommandCenterSnapshot>(stream, JsonOptions);
                result = Validate(snapshot);
            }
            catch (Exception ex) when (ex is JsonException or IOException or UnauthorizedAccessException)
            {
                _logger.LogError(ex, "SuperNode command-center snapshot at {Path} could not be read", _path);
                result = Fail($"Snapshot at {_path} could not be read: {ex.Message}");
                code = "SUPERNODE_SNAPSHOT_UNREADABLE";
            }

            if (result.Available)
            {
                _lastRoutedReason = null;
                _logger.LogInformation(
                    "SuperNode command-center snapshot loaded: {Nodes} nodes, registry sha256 {RegistrySha256}",
                    result.Snapshot!.Summary.Nodes,
                    result.Snapshot.Source.RegistrySha256);
            }

            _cached = result;
            _loadedWriteTimeUtc = writeTime;
            return result.Available ? result : Route(result, code, correlationId);
        }
    }

    private SuperNodeSnapshotResult Route(SuperNodeSnapshotResult result, string code, string correlationId)
    {
        if (_errors is null || result.Error is null || result.Error == _lastRoutedReason)
        {
            return result;
        }
        _lastRoutedReason = result.Error;
        var error = new InfrastructureError(
            code,
            result.Error,
            "HIGH",
            correlationId,
            new Dictionary<string, string> { ["component"] = "supernode-command-center", ["snapshotPath"] = _path });
        _ = _errors.PublishAsync(error);
        return result;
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
        if (snapshot.OmegaTopology is not null && snapshot.OmegaTopology.Schema != OmegaTopology.ExpectedSchema)
        {
            return Fail($"Unexpected Omega topology schema '{snapshot.OmegaTopology.Schema}'.");
        }
        return new SuperNodeSnapshotResult(snapshot, null);
    }

    private SuperNodeSnapshotResult Fail(string reason)
    {
        _logger.LogError("SuperNode command-center snapshot unavailable: {Reason}", reason);
        return new SuperNodeSnapshotResult(null, reason);
    }
}
