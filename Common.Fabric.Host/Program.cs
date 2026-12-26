// Common.Fabric truthful host — owner repair 2026-12-25.
//
// Common.Fabric is a shared library consumed in-process by fleet services; this
// pod never had a real standalone API surface. The previous host was a
// Dockerfile-generated stub that heartbeated in a loop and served nothing, while
// an http-echo impostor container answered every request — including internet
// scanner probes for credential files — with a static {"status":"healthy"} lie.
// This host is deliberately small and honest: real health endpoints and a
// truthful 501 for everything else, pointing callers at korewf-fabric for
// workflow-fabric APIs.

var builder = WebApplication.CreateBuilder(args);
var app = builder.Build();
var started = DateTimeOffset.UtcNow;

void Log(string msg) => Console.WriteLine(System.Text.Json.JsonSerializer.Serialize(new
{
    timestamp = DateTimeOffset.UtcNow,
    severity = "INFO",
    source = "common-fabric",
    message = msg,
}));

Log("Common.Fabric truthful host started");

app.MapGet("/healthz", () => Results.Json(new
{
    status = "healthy",
    module = "Common.Fabric",
    truthful = true,
    uptimeSeconds = (DateTimeOffset.UtcNow - started).TotalSeconds,
}));

app.MapGet("/health", () => Results.Json(new
{
    status = "healthy",
    module = "Common.Fabric",
    truthful = true,
}));

app.MapGet("/", () => Results.Json(new
{
    service = "common-fabric",
    reality = "Common.Fabric is a shared library consumed in-process by fleet services; this host exposes no standalone API surface. Agent workflow-fabric communication is served by korewf-fabric.",
}));

app.MapFallback(() => Results.Json(new
{
    error = "no such endpoint on common-fabric",
    truthful = true,
    hint = "Common.Fabric functionality runs in-process inside consuming services; use korewf-fabric for workflow fabric APIs",
}, statusCode: 501));

_ = Task.Run(async () =>
{
    while (true)
    {
        await Task.Delay(TimeSpan.FromSeconds(300));
        Log("Common.Fabric host heartbeat");
    }
});

await app.RunAsync();
