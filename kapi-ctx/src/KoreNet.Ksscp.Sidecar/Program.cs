using KoreNet.Ksscp.Onboarding;

// KSSCP trusted-pairing sidecar (spec §51) — runs beside a bank/edge node as its
// external-authorization and attestation companion. Holds the node's pairing
// manifest, answers /authorize fail-closed, hot-reloads on manifest update, and
// emits heartbeat attestations so the trust plane can distinguish "alive and
// paired" from "silent".

var builder = WebApplication.CreateBuilder(args);
builder.Services.AddSingleton<SidecarState>();
builder.Services.AddHostedService<ManifestWatcher>();
builder.Services.AddHostedService<HeartbeatEmitter>();
var app = builder.Build();

var state = app.Services.GetRequiredService<SidecarState>();
state.Reload();

app.MapGet("/healthz", () => Results.Ok(new
{
    status = "ok",
    service = "ksscp-sidecar",
    pairing = state.Describe()
}));

app.MapGet("/status", () => Results.Ok(new
{
    service = "ksscp-sidecar",
    pairing = state.Describe(),
    manifestPath = state.ManifestPath,
    heartbeats = state.Heartbeats
}));

// ext-authz style decision point: the node/ingress calls this before acting on
// an inbound request that claims delegated authority.
app.MapPost("/authorize", (HttpRequest req) =>
{
    var nodeId = req.Headers["X-KoreNet-Node-Id"].FirstOrDefault() ?? "";
    var decision = ManifestPairingEvaluator.Check(
        state.Manifest, state.Invalid,
        nodeId,
        claimedPairingId: req.Headers["X-KoreNet-Pairing-Id"].FirstOrDefault(),
        operation: req.Headers["X-KoreNet-Operation"].FirstOrDefault(),
        messageClass: req.Headers["X-KoreNet-Message-Class"].FirstOrDefault());
    return decision.Allowed
        ? Results.Ok(new { allowed = true, trusted = decision.Trusted, reason = decision.Reason })
        : Results.Json(
            new { allowed = false, trusted = false, reason = decision.Reason },
            statusCode: StatusCodes.Status403Forbidden);
});

app.Run();

/// <summary>Mutable sidecar state — manifest + invalidity flag, reloadable.</summary>
public sealed class SidecarState
{
    public string ManifestPath { get; }
        = Environment.GetEnvironmentVariable("KORENET_PAIRING_MANIFEST") ?? "";
    public PairingManifest? Manifest { get; private set; }
    public bool Invalid { get; private set; }
    public string? InvalidReason { get; private set; }
    public int Heartbeats;

    private readonly object _gate = new();
    private readonly ILogger<SidecarState>? _log;

    public SidecarState(ILogger<SidecarState>? log = null) => _log = log;

    public void Reload()
    {
        lock (_gate)
        {
            if (string.IsNullOrWhiteSpace(ManifestPath) || !File.Exists(ManifestPath))
            {
                Manifest = null;
                Invalid = !string.IsNullOrWhiteSpace(ManifestPath);
                InvalidReason = Invalid ? "manifest path set but file unreadable" : null;
                return;
            }
            try
            {
                Manifest = PairingManifestExporter.Deserialize(File.ReadAllText(ManifestPath));
                Invalid = false;
                InvalidReason = null;
            }
            catch (Exception ex)
            {
                Manifest = null;
                Invalid = true;
                InvalidReason = $"{ex.GetType().Name}: {ex.Message}";
                _log?.LogError("pairing manifest invalid: {Reason}", InvalidReason);
            }
        }
    }

    public object Describe() => new
    {
        state = Invalid ? "invalid"
              : Manifest is null ? "unconfigured"
              : ManifestPairingEvaluator.IsActive(Manifest, DateTimeOffset.UtcNow) ? "active" : "expired",
        pairingId = Manifest?.PairingId,
        trustAnchorId = Manifest?.TrustAnchorId,
        invalidReason = InvalidReason
    };
}

/// <summary>Hot-reloads the manifest when the mounted file changes.</summary>
public sealed class ManifestWatcher : BackgroundService
{
    private readonly SidecarState _state;
    private readonly ILogger<ManifestWatcher> _log;

    public ManifestWatcher(SidecarState state, ILogger<ManifestWatcher> log)
    {
        _state = state;
        _log = log;
    }

    protected override Task ExecuteAsync(CancellationToken stoppingToken)
    {
        var path = _state.ManifestPath;
        if (string.IsNullOrWhiteSpace(path))
            return Task.CompletedTask;
        var dir = Path.GetDirectoryName(path);
        var file = Path.GetFileName(path);
        if (string.IsNullOrEmpty(dir) || string.IsNullOrEmpty(file))
            return Task.CompletedTask;

        var watcher = new FileSystemWatcher(dir, file)
        {
            NotifyFilter = NotifyFilters.LastWrite | NotifyFilters.CreationTime,
            EnableRaisingEvents = true
        };
        watcher.Changed += (_, _) =>
        {
            _log.LogInformation("pairing manifest changed — reloading");
            _state.Reload();
        };
        stoppingToken.Register(() => watcher.Dispose());
        return Task.CompletedTask;
    }
}

/// <summary>
/// Emits pairing-state attestations on a fixed cadence. Without an event bus the
/// attestations go to the structured log — the heartbeat is still real.
/// </summary>
public sealed class HeartbeatEmitter : BackgroundService
{
    private readonly SidecarState _state;
    private readonly ILogger<HeartbeatEmitter> _log;

    public HeartbeatEmitter(SidecarState state, ILogger<HeartbeatEmitter> log)
    {
        _state = state;
        _log = log;
    }

    protected override async Task ExecuteAsync(CancellationToken stoppingToken)
    {
        var interval = int.TryParse(
            Environment.GetEnvironmentVariable("KSSCP_SIDECAR_HEARTBEAT_SECONDS"),
            out var s) ? Math.Max(10, s) : 60;
        using var timer = new PeriodicTimer(TimeSpan.FromSeconds(interval));
        while (await timer.WaitForNextTickAsync(stoppingToken))
        {
            _state.Heartbeats++;
            _log.LogInformation("pairing heartbeat: {State}", System.Text.Json.JsonSerializer.Serialize(_state.Describe()));
        }
    }
}
