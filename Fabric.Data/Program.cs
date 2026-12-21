using Common.Fabric.Messaging;
using Fabric.Data;
using Fabric.Data.Data;
using Fabric.Data.Endpoints;
using Fabric.Data.Services;
using Microsoft.EntityFrameworkCore;
using Microsoft.AspNetCore.Builder;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Hosting;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;
using Microsoft.AspNetCore.Http;
using Microsoft.AspNetCore.Authentication.JwtBearer;
using Microsoft.IdentityModel.Tokens;
using Common.Fabric;
using Common.Fabric.Auth;
using Common.Fabric.Middleware;
using Common.Fabric.Services;
using Common.Fabric.Security;
using Microsoft.AspNetCore.Server.Kestrel.Core;
using System;
using System.Net;
using KoreCardGateway.Module;
using KoreNet.Common.Extensions;
using KoreNet.Common.Interfaces;
using KoreNet.Common.Services;

var builder = WebApplication.CreateBuilder(args);

AppContext.SetSwitch("System.Net.Http.SocketsHttpHandler.Http2UnencryptedSupport", true);

builder.Services.Configure<Common.Fabric.Auth.JwtValidationOptions>(builder.Configuration.GetSection("JwtValidation"));

builder.Services.AddCommonFabric(builder.Configuration);
builder.Services.AddFabricData(builder.Configuration);

builder.Services.AddGrpc();
builder.Services.AddGrpcReflection();

// PaymentsGrpcService requires an authenticated caller. With no signing key the
// bearer scheme has nothing to validate against, so every call is refused (fail closed)
// while the anonymous read services keep serving.
InvalidOperationException? paymentsAuthUnavailable = null;
try
{
    builder.Services.AddKoreNetJwtAuthentication(builder.Configuration);
}
catch (InvalidOperationException ex)
{
    paymentsAuthUnavailable = ex;
    builder.Services.AddAuthentication(JwtBearerDefaults.AuthenticationScheme)
        .AddJwtBearer(o => o.TokenValidationParameters = new TokenValidationParameters
        {
            IssuerSigningKeyResolver = (_, _, _, _) => Array.Empty<SecurityKey>(),
        });
}
builder.Services.AddAuthorization();

// Sovereign Error Event Bus - All errors logged, shown, and sent on Azure Service Bus - no exceptions
builder.Services.AddSovereignErrorEventBus(builder.Configuration);
builder.Services.AddSingleton<LickSigner>();
builder.Services.AddSingleton<Common.Fabric.Security.ILickSigner>(sp => sp.GetRequiredService<LickSigner>());

// Repository/service closure required by the gRPC services mapped below.
builder.Services.AddScoped<Fabric.Data.Repositories.IVaultRepository, Fabric.Data.Repositories.Impl.VaultRepository>();
builder.Services.AddScoped<Fabric.Data.Repositories.INostroRepository, Fabric.Data.Repositories.Impl.NostroRepository>();
builder.Services.AddScoped<Common.Fabric.Security.IEncryptionService, Common.Fabric.Security.EncryptionService>();
builder.Services.AddScoped<Common.Fabric.Audit.IAuditTrail, Common.Fabric.Audit.AuditTrail>();
builder.Services.AddScoped<Common.Fabric.Services.IKoreIdService, Common.Fabric.Services.KoreIdService>();
builder.Services.AddScoped<Fabric.Data.Services.IKoreGuidRegistryService, Fabric.Data.Services.KoreGuidRegistryService>();
builder.Services.AddScoped<Fabric.Data.Services.NostroGrpcService>();
builder.Services.AddScoped<Fabric.Data.Services.RealTreasuryTransferService>();
builder.Services.AddHttpClient<Fabric.Data.Services.IMinimalSamosSettlementClient, Fabric.Data.Services.MinimalSamosSettlementClient>();

builder.Services.AddKoreCardGateway(builder.Configuration);
builder.Services.AddFabricCryptoRelay();

if (string.IsNullOrEmpty(Environment.GetEnvironmentVariable("ASPNETCORE_URLS")))
{
    builder.Services.Configure<KestrelServerOptions>(options =>
    {
        options.ListenAnyIP(50051, listenOptions =>
        {
            listenOptions.Protocols = HttpProtocols.Http2;
        });

        options.ListenAnyIP(8080, listenOptions =>
        {
            listenOptions.Protocols = HttpProtocols.Http1AndHttp2;
        });

        options.Limits.MinRequestBodyDataRate = null;
        options.Limits.MinResponseDataRate = null;
        options.Limits.KeepAliveTimeout = TimeSpan.FromMinutes(2);
        options.Limits.RequestHeadersTimeout = TimeSpan.FromSeconds(30);
    });
}
else
{
    builder.Services.Configure<KestrelServerOptions>(options =>
    {
        options.ConfigureEndpointDefaults(listenOptions =>
        {
            listenOptions.Protocols = HttpProtocols.Http2;
        });

        options.Limits.MinRequestBodyDataRate = null;
        options.Limits.MinResponseDataRate = null;
        options.Limits.KeepAliveTimeout = TimeSpan.FromMinutes(2);
        options.Limits.RequestHeadersTimeout = TimeSpan.FromSeconds(30);
    });
}

// Fail fast at container-build time if AddCommonFabric's canonical
// IMessageBus or IKoreEventHubPublisher registrations have been shadowed
// by a later AddSingleton/AddScoped, or if a pre-AddCommonFabric
// IMessageBus pre-registration silently no-op'd the EventHub mirroring
// decorator (the class of bug fixed in PR #4431/#4462/#4466). Runs once
// at startup - zero cost in the hot path.
// KoreID-enforcement rollout Stage 1 - Warn (non-breaking): logs any publish lacking a
// KoreID or sender/predecessor KoreID but still emits. Guarantees every event-bus message
// carries its own KoreID + the sender's KoreID (lineage predecessor). Advance to Enforce
// per docs/runbooks/koreid-enforcement-rollout.md once coverage is 100%.
builder.Services.AddKoreIdEnforcement(Common.Fabric.Messaging.KoreIdEnforcementMode.Warn, requirePredecessor: true);
builder.Services.ValidateCommonFabricMessaging();

var app = builder.Build();

// Startup migration convoy fix (mirrors KoreNet.API): schema application is
// owned out-of-band by the additive, idempotent SQL runner. Startup does NOT
// migrate by default; the gate exists only for deliberately controlled,
// one-instance migration runs (e.g. a fresh database).
var startupMigrationsEnabled = string.Equals(
    Environment.GetEnvironmentVariable("KORENET_STARTUP_MIGRATIONS"),
    "true",
    StringComparison.OrdinalIgnoreCase);
if (startupMigrationsEnabled)
{
    try
    {
        using var scope = app.Services.CreateScope();
        var dbContext = scope.ServiceProvider.GetRequiredService<Fabric.Data.Data.FabricDbContext>();
        await dbContext.Database.MigrateAsync();
        app.Logger.LogInformation("Startup EF migrations applied (KORENET_STARTUP_MIGRATIONS=true).");
    }
    catch (Exception migrationEx)
    {
        app.Logger.LogError(migrationEx,
            "Startup EF migration failed; schema is owned out-of-band by the idempotent SQL runner.");
        // Publish migration error to Azure Service Bus event bus
        var errorBus = app.Services.GetService<IErrorEventBus>();
        if (errorBus != null)
        {
            await errorBus.PublishErrorAsync(migrationEx, "Fabric.Data", "DatabaseMigration");
        }
    }
}
else
{
    app.Logger.LogInformation(
        "Startup EF migrations skipped. Set KORENET_STARTUP_MIGRATIONS=true on one controlled instance to run them.");
}

if (paymentsAuthUnavailable != null)
{
    // Auth outages route to the vault/auth topic as Critical, not the generic error topic.
    var authCorrelationId = Guid.NewGuid().ToString("N");
    var authLogger = app.Services.GetRequiredService<ILogger<Program>>();
    using (authLogger.BeginScope(new Dictionary<string, object> { ["correlationId"] = authCorrelationId }))
    {
        authLogger.LogCritical(paymentsAuthUnavailable,
            "JWT signing key unavailable; PaymentsGrpcService will refuse all calls. correlationId={CorrelationId}",
            authCorrelationId);
    }
    var serviceBusConnection = builder.Configuration["AzureServiceBus:ConnectionString"]
        ?? builder.Configuration["ConnectionStrings:AzureServiceBus"]
        ?? Environment.GetEnvironmentVariable("AZURE_SERVICEBUS_CONNECTION_STRING")
        ?? Environment.GetEnvironmentVariable("KORENET_SERVICEBUS_CONNECTION_STRING")
        ?? Environment.GetEnvironmentVariable("SERVICEBUS_CONNECTION_STRING");
    if (string.IsNullOrWhiteSpace(serviceBusConnection) || serviceBusConnection.Contains("${"))
    {
        serviceBusConnection = null;
    }
    await using var vaultErrorBus = new AzureServiceBusErrorEventBus(
        app.Services.GetRequiredService<ILogger<AzureServiceBusErrorEventBus>>(),
        serviceBusConnection,
        "korenet-vault-errors");
    var authError = ErrorEvent.FromException(paymentsAuthUnavailable, "Fabric.Data", "PaymentsGrpcAuthentication");
    authError.CorrelationId = authCorrelationId;
    authError.Metadata["category"] = "auth";
    await vaultErrorBus.PublishCriticalErrorAsync(authError);
}

app.UseRouting();
app.UseAuthentication();
app.UseAuthorization();

app.MapGrpcService<VaultGrpcService>().AllowAnonymous();
app.MapGrpcService<PaymentsGrpcService>().RequireAuthorization();
app.MapGrpcService<CardOperationsGrpcService>().AllowAnonymous();
// DatabaseService is served by the azure-sql data host (src/KoreNet.AzureSql), not Fabric.
app.MapGrpcService<OpsControlPlaneGrpcService>().AllowAnonymous();
app.MapGrpcReflectionService();

var logger = app.Services.GetRequiredService<ILogger<Program>>();
logger.LogInformation("Fabric.Data startup: build=7.7.9, mapping=Vault+Payments+CardOps+OpsControlPlane");

app.MapGet("/", () => "Communication with gRPC endpoints must be made through a gRPC client.");

// Enhanced health endpoints for production monitoring
app.MapGet("/health", () => Results.Ok(new {
    status = "healthy",
    service = "Fabric.Data",
    version = "7.7.7",
    timestamp = DateTime.UtcNow.ToString("o")
}));

app.MapGet("/health/ready", async (IServiceProvider services, IHttpClientFactory httpClientFactory) =>
{
    try
    {
        using var scope = services.CreateScope();
        var dbContext = scope.ServiceProvider.GetRequiredService<Fabric.Data.Data.FabricDbContext>();
        var canConnect = await dbContext.Database.CanConnectAsync();
        var cryptoChecks = new Dictionary<string, string>();
        var cryptoReady = true;

        var ethNode = Environment.GetEnvironmentVariable("ETHEREUM_NODE_URL")
            ?? "http://ethereum-node.korenet.svc:80";
        var bitcoinServiceUrl = Environment.GetEnvironmentVariable("BITCOIN_SERVICE_URL")
            ?? "http://bitcoin-service.korenet.svc:80";
        var bitcoinRpc = Environment.GetEnvironmentVariable("BITCOIN_RPC_URL")
            ?? Environment.GetEnvironmentVariable("BITCOIN_RPC_ENDPOINT");

        var client = httpClientFactory.CreateClient();
        client.Timeout = TimeSpan.FromSeconds(10);

        if (string.IsNullOrWhiteSpace(bitcoinRpc))
        {
            try
            {
                var bitcoinHealth = await client.GetAsync($"{bitcoinServiceUrl.TrimEnd('/')}/health");
                cryptoChecks["bitcoinService"] = bitcoinHealth.IsSuccessStatusCode
                    ? "reachable"
                    : $"http_{(int)bitcoinHealth.StatusCode}";
                if (!bitcoinHealth.IsSuccessStatusCode)
                {
                    cryptoReady = false;
                }
            }
            catch (Exception ex)
            {
                cryptoChecks["bitcoinService"] = $"unreachable:{ex.Message}";
                cryptoReady = false;
            }
        }
        else
        {
            cryptoChecks["bitcoinRpc"] = "configured";
        }

        try
        {
            var ethHealth = await client.GetAsync($"{ethNode.TrimEnd('/')}/health");
            cryptoChecks["ethereumNode"] = ethHealth.IsSuccessStatusCode
                ? "reachable"
                : $"http_{(int)ethHealth.StatusCode}";
            if (!ethHealth.IsSuccessStatusCode)
            {
                cryptoReady = false;
            }
        }
        catch (Exception ex)
        {
            cryptoChecks["ethereumNode"] = $"unreachable:{ex.Message}";
            cryptoReady = false;
        }

        if (canConnect && cryptoReady)
        {
            return Results.Ok(new {
                status = "ready",
                service = "Fabric.Data",
                version = "7.7.7",
                database = "connected",
                cryptoRelay = cryptoChecks,
                grpcServices = new[] { "VaultGrpcService", "PaymentsGrpcService", "CardOperationsGrpcService", "DatabaseGrpcService", "OpsControlPlaneGrpcService" },
                timestamp = DateTime.UtcNow.ToString("o")
            });
        }

        return Results.Json(new {
            status = "not_ready",
            service = "Fabric.Data",
            database = canConnect ? "connected" : "disconnected",
            cryptoRelay = cryptoChecks,
            timestamp = DateTime.UtcNow.ToString("o")
        }, statusCode: 503);
    }
    catch (Exception ex)
    {
        return Results.Json(new {
            status = "not_ready",
            service = "Fabric.Data",
            error = ex.Message,
            timestamp = DateTime.UtcNow.ToString("o")
        }, statusCode: 503);
    }
});

app.MapGet("/health/live", () => Results.Ok(new {
    status = "alive",
    service = "Fabric.Data",
    version = "7.7.7",
    timestamp = DateTime.UtcNow.ToString("o")
}));

// Metrics endpoint for Prometheus scraping
app.MapGet("/metrics", () => Results.Ok(new {
    service = "Fabric.Data",
    version = "7.7.7",
    uptime = Environment.TickCount64 / 1000,
    grpcServicesCount = 5,
    timestamp = DateTime.UtcNow.ToString("o")
}));

// Cross-integration endpoint for Sentinel monitoring
app.MapGet("/api/fabric/status", () => Results.Ok(new {
    service = "Fabric.Data",
    version = "7.7.7",
    status = "operational",
    grpcServices = new {
        vault = "active",
        payments = "active",
        cardOperations = "active",
        database = "active",
        opsControlPlane = "active"
    },
    crossIntegration = new {
        sentinelMonitoring = true,
        lickAuthentication = true,
        krptEnabled = true
    },
    timestamp = DateTime.UtcNow.ToString("o")
}));

app.MapFabricCryptoRelayEndpoints();

app.Run();
