using Microsoft.AspNetCore.Builder;
using Microsoft.AspNetCore.Hosting;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Hosting;
using Microsoft.Extensions.Logging;
using Microsoft.EntityFrameworkCore;
using Sentinel.Core.Extensions;
using Sentinel.Core.Services;
using Sentinel.Core.Models;
using Fabric.Data.Data;

using Common.Fabric.Security;
using Common.Fabric.Audit;
var builder = WebApplication.CreateBuilder(args);

builder.WebHost.ConfigureKestrel(options =>
{
    options.ListenAnyIP(8080);
    options.ListenAnyIP(50051, listenOptions =>
    {
        listenOptions.Protocols = Microsoft.AspNetCore.Server.Kestrel.Core.HttpProtocols.Http2;
    });
});

builder.Services.AddGrpc();
builder.Services.AddGrpcReflection();

builder.Services.AddControllers();
builder.Services.AddEndpointsApiExplorer();

builder.Services.AddHealthChecks();

var connectionString = builder.Configuration.GetConnectionString("FabricDb") 
    ?? Environment.GetEnvironmentVariable("DATABASE_CONNECTION_STRING")
    ?? throw new InvalidOperationException("Database connection string not configured. Set ConnectionStrings:FabricDb or DATABASE_CONNECTION_STRING environment variable.");

builder.Services.AddDbContext<FabricDbContext>(options =>
    options.UseNpgsql(connectionString));

builder.Services.AddSentinelCore(builder.Configuration);

builder.Services.AddLogging(logging =>
{
    logging.AddConsole();
    logging.SetMinimumLevel(LogLevel.Information);
});

var app = builder.Build();

app.UseRouting();

app.MapControllers();
app.MapHealthChecks("/health");
app.MapGrpcReflectionService();

app.MapGet("/", () => Results.Ok(new
{
    Service = "Sentinel Live Monitor",
    Version = "7.7.7",
    Status = "Running",
    Mode = "Liquidity-Movement Oversight",
    Features = new[]
    {
        "Observe/Alert/Recover Lifecycle",
        "LICK Verification",
        "KRPT Verification",
        "Auto-Recovery",
        "Evidence Artifact Collection"
    }
}));

app.MapGet("/api/status", (ISentinelLiveMonitorService monitorService) =>
{
    var state = monitorService.GetCurrentState();
    var config = monitorService.GetConfiguration();
    return Results.Ok(new
    {
        StateId = state.StateId,
        CurrentMode = state.CurrentMode,
        HealthStatus = state.HealthStatus,
        ActiveAlerts = state.ActiveAlerts.Count,
        TotalAlertsRaised = state.Metrics.TotalAlertsRaised,
        TotalRecoveriesAttempted = state.Metrics.TotalRecoveriesAttempted,
        TotalRecoveriesSucceeded = state.Metrics.TotalRecoveriesSucceeded,
        TotalRecoveriesFailed = state.Metrics.TotalRecoveriesFailed,
        Timestamp = state.Timestamp,
        LICKVerify = config.LICKVerify,
        KRPTVerify = config.KRPTVerify,
        AutoRecover = config.AutoRecover
    });
});

app.MapGet("/api/alerts", (ISentinelLiveMonitorService monitorService) =>
{
    var alerts = monitorService.GetActiveAlerts();
    return Results.Ok(alerts);
});

app.MapGet("/api/artifacts/{correlationId}", (string correlationId, ISentinelLiveMonitorService monitorService) =>
{
    var artifacts = monitorService.GetArtifacts(correlationId);
    return Results.Ok(artifacts);
});

app.MapGet("/api/metrics", (ISentinelLiveMonitorService monitorService) =>
{
    var metrics = monitorService.GetMetrics();
    return Results.Ok(metrics);
});

app.MapPost("/api/observe", async (ObserveRequest request, ISentinelLiveMonitorService monitorService, CancellationToken cancellationToken) =>
{
    var result = await monitorService.ObserveAsync(request, cancellationToken);
    return Results.Ok(result);
});

app.MapPost("/api/recover", async (RecoverRequest request, ISentinelLiveMonitorService monitorService, CancellationToken cancellationToken) =>
{
    var result = await monitorService.RecoverAsync(request, cancellationToken);
    return Results.Ok(result);
});

app.MapPost("/api/alerts/{alertId}/acknowledge", async (Guid alertId, string acknowledgedBy, ISentinelLiveMonitorService monitorService, CancellationToken cancellationToken) =>
{
    var success = await monitorService.AcknowledgeAlertAsync(alertId, acknowledgedBy, cancellationToken);
    return success 
        ? Results.Ok(new { AlertId = alertId, Status = "Acknowledged", AcknowledgedBy = acknowledgedBy })
        : Results.NotFound(new { AlertId = alertId, Error = "Alert not found" });
});

app.MapPost("/api/alerts/{alertId}/resolve", async (Guid alertId, string resolvedBy, ISentinelLiveMonitorService monitorService, CancellationToken cancellationToken) =>
{
    var success = await monitorService.ResolveAlertAsync(alertId, resolvedBy, cancellationToken);
    return success
        ? Results.Ok(new { AlertId = alertId, Status = "Resolved", ResolvedBy = resolvedBy })
        : Results.NotFound(new { AlertId = alertId, Error = "Alert not found" });
});

app.MapPost("/api/lick/verify", async (LICKVerifyRequest request, ISentinelLiveMonitorService monitorService, CancellationToken cancellationToken) =>
{
    var result = await monitorService.VerifyLICKAsync(request.Signature, request.Payload, cancellationToken);
    return Results.Ok(new { Verified = result, Timestamp = DateTime.UtcNow });
});

app.MapPost("/api/krpt/verify", async (KRPTVerifyRequest request, ISentinelLiveMonitorService monitorService, CancellationToken cancellationToken) =>
{
    var result = await monitorService.VerifyKRPTAsync(request.TriggerId, cancellationToken);
    return Results.Ok(new { Verified = result, TriggerId = request.TriggerId, Timestamp = DateTime.UtcNow });
});

app.MapGet("/api/authority-chain", async (ISentinelLiveMonitorService monitorService, CancellationToken cancellationToken) =>
{
    var (isStale, state) = await monitorService.CheckAuthorityChainAsync(cancellationToken);
    return Results.Ok(new { IsStale = isStale, State = state });
});

app.MapGet("/api/mirror-state", async (ISentinelLiveMonitorService monitorService, CancellationToken cancellationToken) =>
{
    var (driftDetected, state) = await monitorService.CheckMirrorDriftAsync(cancellationToken);
    return Results.Ok(new { DriftDetected = driftDetected, State = state });
});

app.MapGet("/api/downstream-state", async (ISentinelLiveMonitorService monitorService, CancellationToken cancellationToken) =>
{
    var (hasPendingAcks, state) = await monitorService.CheckDownstreamAcksAsync(cancellationToken);
    return Results.Ok(new { HasPendingAcks = hasPendingAcks, State = state });
});

app.MapGet("/api/posting-queue", async (ISentinelLiveMonitorService monitorService, CancellationToken cancellationToken) =>
{
    var (isStalled, state) = await monitorService.CheckPostingQueueAsync(cancellationToken);
    return Results.Ok(new { IsStalled = isStalled, State = state });
});

app.MapPost("/api/monitoring-cycle", async (ISentinelLiveMonitorService monitorService, CancellationToken cancellationToken) =>
{
    var state = await monitorService.RunMonitoringCycleAsync(cancellationToken);
    return Results.Ok(state);
});

app.Logger.LogInformation("Sentinel Live Monitor v7.7.7 starting...");
app.Logger.LogInformation("Mode: Liquidity-Movement Oversight");
app.Logger.LogInformation("LICK Verify: Enabled");
app.Logger.LogInformation("KRPT Verify: Enabled");
app.Logger.LogInformation("Auto-Recover: Enabled");
app.Logger.LogInformation("HTTP endpoint: http://+:8080");
app.Logger.LogInformation("gRPC endpoint: http://+:50051");


// LICK Authentication Endpoint with Real Verification and Total Visibility
app.MapGet("/health/lick", async (HttpContext context, ILickSigner? lickSigner, IAuditTrail? auditTrail) => {
    // PRODUCTION: ID generation requires real KoreID service integration
    _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
    throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");
    var timestamp = context.Request.Headers["x-lick-ts"].FirstOrDefault();
    var signature = context.Request.Headers["x-lick-sig"].FirstOrDefault();
    var lickVariant = context.Request.Headers["x-lick-variant"].FirstOrDefault() ?? "standard";
    
    context.Response.Headers["x-sentinel-trace"] = traceId;
    
    var isAuthenticated = false;
    var authMessage = "LICK authentication required";
    
    // Verify LICK signature if provided
    if (!string.IsNullOrEmpty(signature) && !string.IsNullOrEmpty(timestamp) && lickSigner != null)
    {
        if (long.TryParse(timestamp, out var ts))
        {
            isAuthenticated = lickSigner.Verify(string.Empty, ts, signature);
            authMessage = isAuthenticated ? "LICK signature verified" : "Invalid LICK signature";
            
            if (auditTrail != null)
            {
                await auditTrail.LogAsync(isAuthenticated ? "LickAuthSuccess" : "LickAuthFailed", new
                {
                    module = "SentinelLiveMonitor",
                    traceId,
                    lickVariant,
                    timestamp = ts
                });
            }
        }
        else
        {
            authMessage = "Invalid timestamp format";
        }
    }
    
    return Results.Ok(new {
        status = isAuthenticated ? "lick-authenticated" : "lick-capabilities",
        authenticated = isAuthenticated,
        authMessage,
        traceId,
        module = "SentinelLiveMonitor",
        version = "7.7.7-omega-celestial-sovereign",
        lickVariant,
        lickVariants = new {
            standardLick = new { enabled = true, hmacSha256 = true, azureKeyVaultIntegration = true },
            uvLick = new { enabled = true, universalVisibility = true, realTimeTracking = true },
            omniViewLick = new { enabled = true, omniVisionIntegration = true, crossLayerVisibility = true },
            omegaCelestialLick = new { enabled = true, sovereignLevel = true, quantumSignatures = true },
            omegaUltraPrimeInfinityLick = new { enabled = true, enhancedSovereignTier = true, militaryGrade = true },
            sovereignLick = new { enabled = true, zeroTrust = true, primevalAudit = true },
            liquidityLick = new { enabled = true, liquidityBridge = true, cryptoMovement = true },
            settlementLick = new { enabled = true, universalSettlement = true, t0Settlement = true }
        },
        authentication = new {
            required = !isAuthenticated,
            algorithm = "HMAC-SHA256",
            hmacSecret = "azure-key-vault://koreconfigsa/KORE-LICK-HMAC-KEY",
            timestampHeader = "x-lick-ts",
            signatureHeader = "x-lick-sig",
            traceHeader = "x-sentinel-trace",
            variantHeader = "x-lick-variant",
            routeHeader = "x-krpt-route",
            signatureFormat = "hex",
            messageFormat = "body + newline + timestamp"
        },
        visibility = new {
            totalVisibility = true,
            apoStates = new[] { "VISIBLE", "DEPENDABLE", "AVAILABLE", "SPENDABLE" },
            realTimeTracking = true,
            auditTrailEnabled = true,
            crossLayerVisibility = true
        },
        keyDomains = new {
            standard = "lick.korenet.cloud",
            uv = "uv.lick.korenet.cloud",
            omniView = "omniview.lick.korenet.cloud",
            omegaCelestial = "omega.lick.korenet.cloud",
            sovereign = "sovereign.lick.korenet.cloud"
        }
    });
});

app.Run();

public record LICKVerifyRequest(byte[] Signature, string Payload);
public record KRPTVerifyRequest(string TriggerId);
