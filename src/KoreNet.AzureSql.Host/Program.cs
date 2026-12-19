using System.Text.Json;
using KoreNet.AzureSql;
using KoreNet.AzureSql.Configuration;
using KoreNet.AzureSql.Host;
using KoreNet.AzureSql.Omega;
using KoreNet.AzureSql.Security;
using KoreNet.AzureSql.Services;
using KoreNet.OmegaEngine.Extensions;
using Microsoft.AspNetCore.Diagnostics.HealthChecks;
using Microsoft.EntityFrameworkCore;

var builder = WebApplication.CreateBuilder(args);

builder.Logging.ClearProviders();
builder.Logging.AddJsonConsole(o => o.IncludeScopes = true);

// Fails closed. A missing connection string throws here rather than letting the
// service start and retain nothing - the §0.6 defect this store replaces.
var connectionString = KoreNetSqlConnection.Resolve();

foreach (var key in KoreNetSqlConnection.DetectSupersededKeys(
             k => Environment.GetEnvironmentVariable(k)))
{
    // Loud at startup, not discovered at cutover.
    Console.Error.WriteLine(
        $"{{\"severity\":\"WARNING\",\"source\":\"korenet-azuresql-host\"," +
        $"\"message\":\"superseded connection key {key} is set and is not read\"}}");
}

builder.Services.AddDbContext<KoreNetSqlDbContext>(o =>
    o.UseSqlServer(connectionString, sql =>
    {
        sql.MigrationsHistoryTable(
            KoreNetSqlDbContext.MigrationsHistoryTable,
            KoreNetSqlDbContext.MigrationsHistorySchema);
        sql.EnableRetryOnFailure(3, TimeSpan.FromSeconds(5), null);
    }));

// F01 remediation: authenticated caller identity for the Omega/MQSGA mutation
// boundary. Reads remain open; writes require the signed caller proof whenever
// the HMAC key is configured, and always fail closed in Production when it is not.
var certificationBoundarySecurity = CertificationBoundarySecurity.FromEnvironment(
    builder.Environment.EnvironmentName);
builder.Services.AddSingleton(certificationBoundarySecurity);
if (!certificationBoundarySecurity.HmacKeyConfigured)
{
    Console.Error.WriteLine(
        "{\"severity\":\"WARNING\",\"source\":\"korenet-azuresql-host\"," +
        "\"message\":\"KORENET_CERT_CALLER_HMAC_KEY_B64 unset or invalid — " +
        "Omega/MQSGA mutations fail closed in Production\"}");
}

builder.Services.AddGrpc(o =>
{
    o.EnableDetailedErrors = builder.Environment.IsDevelopment();
    o.Interceptors.Add<CertificationBoundaryGrpcInterceptor>();
});
builder.Services.AddGrpcReflection();
builder.Services.AddHealthChecks()
    .AddDbContextCheck<KoreNetSqlDbContext>("azure-sql");

// Omega certification. The seal signer resolves from configuration; with no key
// configured the service still runs but certification decisions fail closed —
// an unsigned certification cannot be issued.
var sealSignerId = Environment.GetEnvironmentVariable("OMEGA_SEAL_SIGNER_ID");
var sealKeyB64 = Environment.GetEnvironmentVariable("OMEGA_SEAL_KEY_B64");
if (!string.IsNullOrWhiteSpace(sealSignerId) && !string.IsNullOrWhiteSpace(sealKeyB64))
{
    builder.Services.AddSingleton<IOmegaSealSigner>(
        new HmacOmegaSealSigner(Convert.FromBase64String(sealKeyB64), sealSignerId));
}
else
{
    Console.Error.WriteLine(
        "{\"severity\":\"WARNING\",\"source\":\"korenet-azuresql-host\"," +
        "\"message\":\"OMEGA_SEAL_SIGNER_ID/OMEGA_SEAL_KEY_B64 unset — " +
        "certification decisions will fail closed\"}");
    // Still resolvable: every RPC except the certification decision works; the
    // decision path throws rather than issuing an unsigned seal.
    builder.Services.AddSingleton<IOmegaSealSigner>(new UnavailableOmegaSealSigner());
}

// MQSGA attestation signer — a distinct key identity from the certification
// seal signer so the party issuing certification can never also sign the audit
// that verifies it (directive §11).
var mqsgaSignerId = Environment.GetEnvironmentVariable("MQSGA_SIGNER_ID");
var mqsgaKeyB64 = Environment.GetEnvironmentVariable("MQSGA_SEAL_KEY_B64");
if (!string.IsNullOrWhiteSpace(mqsgaSignerId) && !string.IsNullOrWhiteSpace(mqsgaKeyB64))
{
    builder.Services.AddSingleton<KoreNet.AzureSql.Mqsga.IMqsgaSigner>(
        new KoreNet.AzureSql.Mqsga.HmacMqsgaSigner(
            Convert.FromBase64String(mqsgaKeyB64), mqsgaSignerId));
}
else
{
    builder.Services.AddSingleton<KoreNet.AzureSql.Mqsga.IMqsgaSigner>(
        new KoreNet.AzureSql.Mqsga.UnavailableMqsgaSigner());
}

// The twenty certifiable Omega capability services. Registering them gives
// the continuous worker a probe source — their self-verification results are
// ingested as evidence each sweep. OMEGA_CAPABILITY_PROBING=false leaves the
// services registered but keeps probes out of the certification store.
builder.Services.AddOmegaCapabilities();

// Continuous certification (directive §8): expiry and due-date re-evaluation
// run inside the host, not inside a session. OMEGA_CONTINUOUS_EVALUATION=false
// disables for environments that run evaluation out-of-band.
if (!string.Equals(
        Environment.GetEnvironmentVariable("OMEGA_CONTINUOUS_EVALUATION"),
        "false", StringComparison.OrdinalIgnoreCase))
{
    builder.Services.AddHostedService<KoreNet.AzureSql.Host.OmegaCertificationWorker>();
}

var app = builder.Build();

// Profile seeding registers the twenty Omega profiles and the OMEGA scorecard
// weights. It only inserts missing identities; it never moves a status.
// Disable with OMEGA_CERTIFICATION_SEED=false.
if (!string.Equals(
        Environment.GetEnvironmentVariable("OMEGA_CERTIFICATION_SEED"),
        "false", StringComparison.OrdinalIgnoreCase))
{
    try
    {
        using var scope = app.Services.CreateScope();
        var seedDb = scope.ServiceProvider.GetRequiredService<KoreNetSqlDbContext>();
        var seeded = await new OmegaEvaluationRunner(seedDb)
            .EnsureSeededAsync("korenet-azuresql-host", CancellationToken.None);
        await seedDb.SaveChangesAsync();
        app.Logger.LogInformation(
            "omega certification seeding complete: {Added} profiles added", seeded);
    }
    catch (Exception ex)
    {
        // The certification schema may not be migrated yet. The host still
        // serves the rest of the store; the gap is loud, not silent.
        app.Logger.LogError(ex, "omega certification seeding failed — schema not migrated?");
    }
}

app.MapGrpcService<KoreNetDataGrpcService>();
app.MapGrpcService<OmegaCertificationGrpcService>();
app.MapGrpcService<MqsgaAuditGrpcService>();

if (app.Environment.IsDevelopment())
{
    app.MapGrpcReflectionService();
}

app.MapHealthChecks("/healthz", new HealthCheckOptions { Predicate = _ => false });

app.MapGet("/readyz", async (
    KoreNetSqlDbContext db, ILoggerFactory logs, CancellationToken ct) =>
{
    try
    {
        await db.Database.OpenConnectionAsync(ct);
        await db.Database.CloseConnectionAsync();
        return Results.Ok(new { status = "READY", store = "azure-sql" });
    }
    catch (Exception ex)
    {
        // CanConnectAsync swallows the cause, which makes a NOT_READY pod
        // undiagnosable. Name the failure instead.
        logs.CreateLogger("readyz").LogError(ex, "azure-sql not reachable");
        return Results.Json(
            new
            {
                status = "NOT_READY",
                store = "azure-sql",
                reason = ex.GetType().Name,
                detail = ex.Message,
            },
            statusCode: 503);
    }
});

// Names the domains still served elsewhere. Empty means every RPC has a table.
app.MapGet("/api/v1/pending-migrations", () =>
    Results.Json(KoreNetDataGrpcService.PendingMigration,
        new JsonSerializerOptions { WriteIndented = true }));

// The 20/20 certification matrix feed for dashboards that cannot hold a gRPC
// client (directive §9). Reports derived state only — the same rows the
// OmegaCertificationService.GetOmegaMatrix RPC returns.
app.MapGet("/api/v1/omega-matrix", async (
    KoreNetSqlDbContext db, string? scope, CancellationToken ct) =>
{
    var rows = await OmegaMatrixQuery.BuildAsync(
        db, string.IsNullOrWhiteSpace(scope) ? "OMEGA" : scope, ct);
    return Results.Json(new
    {
        scope = string.IsNullOrWhiteSpace(scope) ? "OMEGA" : scope,
        certifiedCount = rows.Count(r => r.CurrentStatus == "CERTIFIED_PRODUCTION"),
        totalCount = rows.Count,
        generatedAtUtc = DateTimeOffset.UtcNow,
        rows,
    }, new JsonSerializerOptions { WriteIndented = true });
});

app.Run();

/// <summary>Exposed so tests can assert the host wiring.</summary>
public partial class Program;
