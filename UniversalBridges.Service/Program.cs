using System.Diagnostics;
using System.Globalization;
using System.Reflection;
using System.Text;
using Microsoft.AspNetCore.Server.Kestrel.Core;

var builder = WebApplication.CreateBuilder(args);

builder.Services.AddControllers();
builder.Services.AddEndpointsApiExplorer();
builder.Services.AddSwaggerGen(c =>
{
// Include XML documentation comments for Swagger
    var xmlFile = $"{System.Reflection.Assembly.GetExecutingAssembly().GetName().Name}.xml";
    var xmlPath = Path.Combine(AppContext.BaseDirectory, xmlFile);
    if (File.Exists(xmlPath))
    {
        c.IncludeXmlComments(xmlPath, includeControllerXmlComments: true);
    }
});

builder.Services.AddGrpc();

// Only configure Kestrel explicitly if ASPNETCORE_URLS is not set (to avoid port conflicts)
var aspnetCoreUrls = Environment.GetEnvironmentVariable("ASPNETCORE_URLS");
if (string.IsNullOrEmpty(aspnetCoreUrls))
{
    builder.WebHost.ConfigureKestrel(options =>
    {
        options.ListenAnyIP(8080, listenOptions =>
        {
            listenOptions.Protocols = HttpProtocols.Http1AndHttp2;
        });
        
        options.ListenAnyIP(50051, listenOptions =>
        {
            listenOptions.Protocols = HttpProtocols.Http2;
        });
        
        options.ListenAnyIP(9090, listenOptions =>
        {
            listenOptions.Protocols = HttpProtocols.Http1AndHttp2;
        });
    });
}
else
{
    // When ASPNETCORE_URLS is set, only configure gRPC port
    builder.WebHost.ConfigureKestrel(options =>
    {
        options.ListenAnyIP(50051, listenOptions =>
        {
            listenOptions.Protocols = HttpProtocols.Http2;
        });
    });
}

var app = builder.Build();

if (app.Environment.IsDevelopment())
{
    app.UseSwagger();
    app.UseSwaggerUI();
}

app.UseRouting();
app.UseAuthorization();
app.MapControllers();

// Nothing below asserts a condition this process has not observed. Configuration
// presence is reported as configuration presence, never as verified connectivity.
static string? ConfiguredEnv(params string[] keys)
{
    foreach (var key in keys)
    {
        var value = Environment.GetEnvironmentVariable(key);
        if (!string.IsNullOrWhiteSpace(value))
        {
            return value;
        }
    }

    return null;
}

static string[] DeclaredList(string key) =>
    ConfiguredEnv(key)?.Split(',', StringSplitOptions.RemoveEmptyEntries | StringSplitOptions.TrimEntries)
    ?? Array.Empty<string>();

static string StateFromConfig(bool configured) => configured ? "CONFIGURED" : "UNCONFIGURED";

static string EscapeLabel(string? value) =>
    (value ?? "unknown").Replace("\\", "\\\\").Replace("\"", "\\\"").Replace("\n", " ");

var serviceName = ConfiguredEnv("BRIDGE_TYPE") ?? "universal-bridge";
var assemblyVersion = Assembly.GetExecutingAssembly()
        .GetCustomAttribute<AssemblyInformationalVersionAttribute>()?.InformationalVersion
    ?? Assembly.GetExecutingAssembly().GetName().Version?.ToString();
var processStartedAt = Process.GetCurrentProcess().StartTime.ToUniversalTime();

app.MapGet("/health/live", () => Results.Ok(new
{
    status = "healthy",
    evidence_basis = "this process is running and its HTTP listener produced this response; no dependency is checked",
    service = serviceName,
    timestamp = DateTime.UtcNow
}));

app.MapGet("/health/ready", () => Results.Ok(new
{
    status = "listening",
    evidence_basis = "HTTP listener responsiveness only; this service performs no downstream, chain-RPC, bridge-state or liquidity check",
    dependency_checks_performed = 0,
    configuration_state = StateFromConfig(ConfiguredEnv("BRIDGE_TYPE") is not null),
    service = serviceName,
    timestamp = DateTime.UtcNow
}));

// Prometheus exposition format, carrying only values this process can itself observe.
// No transfer, reserve or liquidity metric is published because none is measured here.
app.MapGet("/metrics", () =>
{
    var uptimeSeconds = (DateTimeOffset.UtcNow - processStartedAt).TotalSeconds;
    var body = new StringBuilder()
        .Append("# HELP universal_bridges_build_info Build and identity labels for this process.\n")
        .Append("# TYPE universal_bridges_build_info gauge\n")
        .Append($"universal_bridges_build_info{{service=\"{EscapeLabel(serviceName)}\",version=\"{EscapeLabel(assemblyVersion)}\"}} 1\n")
        .Append("# HELP universal_bridges_process_uptime_seconds Seconds since this process started.\n")
        .Append("# TYPE universal_bridges_process_uptime_seconds gauge\n")
        .Append($"universal_bridges_process_uptime_seconds {uptimeSeconds.ToString("F3", CultureInfo.InvariantCulture)}\n")
        .Append("# HELP universal_bridges_declared_chains Chains named in SUPPORTED_CHAINS. Declared only; reachability is not verified.\n")
        .Append("# TYPE universal_bridges_declared_chains gauge\n")
        .Append($"universal_bridges_declared_chains {DeclaredList("SUPPORTED_CHAINS").Length}\n")
        .ToString();

    return Results.Text(body, "text/plain; version=0.0.4", Encoding.UTF8);
});

app.MapGet("/bridge/status", () => Results.Ok(new
{
    service = serviceName,
    version = assemblyVersion,
    configuration_state = StateFromConfig(ConfiguredEnv("BRIDGE_TYPE") is not null),
    evidence_basis = "environment configuration presence only; no chain RPC, bridge contract, validator set, reserve or liquidity state is queried by this service",
    declared_chains = DeclaredList("SUPPORTED_CHAINS"),
    declared_banking_partners = DeclaredList("BANKING_PARTNERS"),
    declared_payment_rails = DeclaredList("PAYMENT_RAILS"),
    declared_cbdc_networks = DeclaredList("CBDC_NETWORKS"),
    declared_stablecoins = DeclaredList("STABLECOINS"),
    declared_domains = DeclaredList("DOMAINS"),
    verified_chain_connectivity = (int?)null,
    locked_value = (decimal?)null,
    minted_supply = (decimal?)null,
    active_transfers = (long?)null,
    timestamp = DateTime.UtcNow
}));

// This service calculates no routes. Routing lives in UniversalBridges.Module, which reads
// the live link set and fails closed per hop. Returning a calculated route here would be an
// unbacked claim, so the request is refused rather than answered.
app.MapPost("/bridge/route", () => Results.Json(new
{
    error = "not_implemented",
    detail = "This service does not calculate bridge routes. No route was produced.",
    evidence_basis = "no topology, link set, fee source or liquidity source is wired into this service",
    implemented_by = "UniversalBridges.Module POST /api/v1/universal-bridges/routes",
    timestamp = DateTime.UtcNow
}, statusCode: StatusCodes.Status501NotImplemented));

// This service executes no transfer. It holds no signer, no chain client and no workflow
// client, and verifies neither the source-chain lock nor the destination-chain release.
// Reporting an execution as started would be a fund-loss-class false confirmation.
app.MapPost("/bridge/execute", () => Results.Json(new
{
    error = "not_implemented",
    detail = "This service does not execute bridge transfers. Nothing was locked, minted, released or settled.",
    evidence_basis = "no signer, chain client, workflow hand-off or two-sided settlement verification exists in this service",
    implemented_by = "UniversalBridges.Module POST /api/v1/universal-bridges/routes/execute",
    timestamp = DateTime.UtcNow
}, statusCode: StatusCodes.Status501NotImplemented));

app.Run();
