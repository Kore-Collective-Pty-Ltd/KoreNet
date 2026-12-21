using System.Security.Cryptography;
using System.Text;
using System.Text.Json.Nodes;
using Azure.Core;
using UmbrellaSnapshotter;

if (args.Any(arg => string.Equals(arg, "--healthcheck", StringComparison.Ordinal)))
{
    using var handler = new HttpClientHandler { AllowAutoRedirect = false, UseProxy = false };
    using var client = new HttpClient(handler) { Timeout = TimeSpan.FromSeconds(5) };
    var healthUrl = Environment.GetEnvironmentVariable("SNAPSHOT_HEALTHCHECK_URL") ?? "http://127.0.0.1:8080/health/live";
    try
    {
        using var response = await client.GetAsync(healthUrl);
        return response.IsSuccessStatusCode ? 0 : 1;
    }
    catch (Exception error) when (error is HttpRequestException or TaskCanceledException)
    {
        return 1;
    }
}

var builder = WebApplication.CreateBuilder(args);
builder.Logging.AddJsonConsole();
builder.Services.AddHealthChecks();
builder.Services.AddHttpClient("snapshot-probes").ConfigurePrimaryHttpMessageHandler(() =>
    new HttpClientHandler { AllowAutoRedirect = false, UseCookies = false, UseProxy = false });
builder.Services.AddSingleton<TokenCredential>(_ => AzureCredentialFactory.Create());
builder.Services.AddSingleton<KubernetesSnapshotSource>();
builder.Services.AddSingleton<SqlSnapshotSource>();
builder.Services.AddSingleton<OperationalProbeSource>();
builder.Services.AddSingleton<KeyVaultSnapshotSigner>();
builder.Services.AddSingleton<SnapshotPersister>();
builder.Services.AddSingleton<ServiceBusAuditPublisher>();
builder.Services.AddSingleton<SnapshotRuntimeState>();
builder.Services.AddSingleton<SnapshotOrchestrator>();
builder.Services.AddHostedService<SnapshotWorker>();
builder.Services.AddSingleton<IAsyncDisposable>(provider => provider.GetRequiredService<ServiceBusAuditPublisher>());

var app = builder.Build();

if (args.Any(arg => string.Equals(arg, "--once", StringComparison.Ordinal)))
{
    var orchestrator = app.Services.GetRequiredService<SnapshotOrchestrator>();
    using var shutdown = new CancellationTokenSource(TimeSpan.FromMinutes(4));
    var result = await orchestrator.ExecuteAsync("cron-once", shutdown.Token);
    return result.Successful ? 0 : 1;
}

app.MapGet("/", () => Results.Json(new
{
    service = "umbrella-snapshotter",
    version = Environment.GetEnvironmentVariable("APP_VERSION") ?? "7.7.7-repair-20261218",
    status = "implemented",
    endpoints = new[] { "/health/live", "/health/ready", "/metrics", "/snapshot/latest" },
    snapshotSchema = "korenet.umbrella.snapshot/v1",
    signingAlgorithm = "RS256"
}));

app.MapGet("/health/live", () => Results.Json(new
{
    service = "umbrella-snapshotter",
    status = "LIVE",
    timestampUtc = DateTimeOffset.UtcNow
}));

app.MapGet("/health/ready", (SnapshotRuntimeState state, IConfiguration configuration) =>
{
    var status = state.GetStatus();
    var interval = ConfigurationHelper.PositiveInt(configuration, "SNAPSHOT_INTERVAL_SECONDS",
        ConfigurationHelper.PositiveInt(configuration, "UMBRELLA_DASHBOARD_SNAPSHOT_INTERVAL_SECONDS", 300, 30, 86400), 30, 86400);
    var maximumAge = TimeSpan.FromSeconds(Math.Max(interval * 2 + 90, 420));
    var fresh = status.LastSuccessUtc.HasValue && DateTimeOffset.UtcNow - status.LastSuccessUtc.Value <= maximumAge;
    var body = new
    {
        service = "umbrella-snapshotter",
        status = fresh ? "READY" : "NOT_READY",
        timestampUtc = DateTimeOffset.UtcNow,
        lastAttemptUtc = status.LastAttemptUtc,
        lastSuccessUtc = status.LastSuccessUtc,
        successCount = status.SuccessCount,
        failureCount = status.FailureCount,
        lastError = fresh ? null : status.LastError,
        latestSnapshotId = status.LatestEnvelope?["snapshotId"]?.GetValue<string>(),
        latestPayloadSha256 = status.LatestEnvelope?["canonicalPayloadSha256"]?.GetValue<string>()
    };
    return fresh ? Results.Json(body) : Results.Json(body, statusCode: 503);
});

app.MapGet("/metrics", (SnapshotRuntimeState state) =>
{
    var status = state.GetStatus();
    var text = string.Join('\n',
        "# TYPE umbrella_snapshotter_success_total counter",
        $"umbrella_snapshotter_success_total {status.SuccessCount}",
        "# TYPE umbrella_snapshotter_failure_total counter",
        $"umbrella_snapshotter_failure_total {status.FailureCount}",
        "# TYPE umbrella_snapshotter_last_success_unix gauge",
        $"umbrella_snapshotter_last_success_unix {(status.LastSuccessUtc?.ToUnixTimeSeconds() ?? 0)}",
        string.Empty);
    return Results.Text(text, "text/plain; version=0.0.4; charset=utf-8");
});

app.MapGet("/snapshot/latest", (HttpContext context, SnapshotRuntimeState state, IConfiguration configuration) =>
{
    var readToken = ConfigurationHelper.FirstNonEmpty(configuration, "SNAPSHOT_READ_TOKEN", "KORENET_SERVICE_SECRET");
    if (string.IsNullOrWhiteSpace(readToken))
        return Results.Json(new { service = "umbrella-snapshotter", status = "READ_TOKEN_NOT_CONFIGURED", executionPerformed = false }, statusCode: 503);

    var authorization = context.Request.Headers.Authorization.ToString();
    const string prefix = "Bearer ";
    if (!authorization.StartsWith(prefix, StringComparison.Ordinal))
        return Results.Json(new { service = "umbrella-snapshotter", status = "BEARER_REQUIRED", executionPerformed = false }, statusCode: 401);
    var supplied = authorization[prefix.Length..].Trim();
    var expectedBytes = Encoding.UTF8.GetBytes(readToken);
    var suppliedBytes = Encoding.UTF8.GetBytes(supplied);
    if (suppliedBytes.Length != expectedBytes.Length || !CryptographicOperations.FixedTimeEquals(suppliedBytes, expectedBytes))
        return Results.Json(new { service = "umbrella-snapshotter", status = "FORBIDDEN", executionPerformed = false }, statusCode: 403);

    var latest = state.GetStatus().LatestEnvelope;
    if (latest is null)
        return Results.Json(new { service = "umbrella-snapshotter", status = "NO_SNAPSHOT_YET", executionPerformed = false }, statusCode: 404);
    context.Response.Headers.CacheControl = "no-store";
    return Results.Content(latest.ToJsonString(), "application/json; charset=utf-8");
});

app.MapHealthChecks("/health");
app.Run();
return 0;
