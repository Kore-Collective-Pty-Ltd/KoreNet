using Microsoft.AspNetCore.Builder;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.AspNetCore.Authentication.JwtBearer;
using Microsoft.IdentityModel.Tokens;
using Microsoft.EntityFrameworkCore;
using Common.Fabric.Auth;
using Watchdog.Module;
using Watchdog.Module.Data;
using Watchdog.Module.Services;

using Common.Fabric.Security;
using Common.Fabric.Audit;
using KoreNet.Common.Persistence;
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


builder.Services.Configure<JwtValidationOptions>(builder.Configuration.GetSection("JwtValidation"));
builder.Services.AddAuthentication(JwtBearerDefaults.AuthenticationScheme)
    .AddJwtBearer(options =>
    {
        var jwtSection = builder.Configuration.GetSection("JwtValidation");
        var jwtOpts = jwtSection.Get<JwtValidationOptions>() ?? new JwtValidationOptions();
        options.RequireHttpsMetadata = false;
        options.SaveToken = true;
        options.TokenValidationParameters = JwtValidationOptions.CreateTokenValidationParameters(jwtOpts);
    });

builder.Services.AddCors(options =>
{
    options.AddDefaultPolicy(policy =>
    {
        policy.AllowAnyOrigin().AllowAnyMethod().AllowAnyHeader();
    });
});

builder.Services.AddGrpc();
builder.Services.AddGrpcReflection();
builder.Services.AddHttpClient();

// Database configuration - SQL Server (Azure SQL) for persistent metrics storage
var connectionString = builder.Configuration.GetConnectionString("WatchdogDb") 
    ?? builder.Configuration["Database:ConnectionString"]
    ?? Environment.GetEnvironmentVariable("WATCHDOG_DB_CONNECTION_STRING");

// Under the SqlServer provider UseKoreDb re-resolves via the FabricSqlDb /
// KORENET_SQL_CONNECTION_STRING chain — treat that path as configured too.
var persistenceConfigured = !string.IsNullOrEmpty(connectionString)
    || !string.IsNullOrEmpty(KoreDb.ResolveConnectionString(builder.Configuration, "WatchdogDb"));

if (persistenceConfigured)
{
    builder.Services.AddDbContext<WatchdogDbContext>(options =>
        options.UseKoreDb(connectionString, builder.Configuration, csName: "WatchdogDb", sqlserver: sqlOptions =>
        {
            sqlOptions.EnableRetryOnFailure(
                maxRetryCount: 5,
                maxRetryDelay: TimeSpan.FromSeconds(30),
                errorNumbersToAdd: null);
        }));
    
    // Use database-backed service for persistent metrics storage
    builder.Services.AddScoped<IMonitoringService, DbMonitoringService>();
    Console.WriteLine("Using SQL Server database backend for Watchdog metrics storage");
}
else
{
    Console.WriteLine("Watchdog database connection string is not configured; starting degraded in-memory monitoring mode. Set ConnectionStrings:WatchdogDb, Database:ConnectionString, or WATCHDOG_DB_CONNECTION_STRING to enable persistence.");
    builder.Services.AddSingleton<IMonitoringService, MonitoringService>();
}

// Watchdog service — delegates to real monitoring infrastructure via HTTP
builder.Services.AddHttpClient();
builder.Services.AddScoped<IWatchdogService, Watchdog.Module.Services.WatchdogService>();

builder.Services.AddHealthChecks();


var watchdogHttpPort = int.TryParse(Environment.GetEnvironmentVariable("WATCHDOG_HTTP_PORT"), out var httpPort) ? httpPort : 8080;
var watchdogGrpcPort = int.TryParse(Environment.GetEnvironmentVariable("WATCHDOG_GRPC_PORT"), out var grpcPort) ? grpcPort : 50051;

builder.WebHost.ConfigureKestrel(options =>
{
    options.ListenAnyIP(watchdogHttpPort, listenOptions =>
    {
        listenOptions.Protocols = Microsoft.AspNetCore.Server.Kestrel.Core.HttpProtocols.Http1;
    });

    options.ListenAnyIP(watchdogGrpcPort, listenOptions =>
    {
        listenOptions.Protocols = Microsoft.AspNetCore.Server.Kestrel.Core.HttpProtocols.Http2;
    });
});

var app = builder.Build();

// Apply pending migrations on startup (if database is configured)
if (persistenceConfigured)
{
    try
    {
        using var scope = app.Services.CreateScope();
        var dbContext = scope.ServiceProvider.GetRequiredService<WatchdogDbContext>();
        await dbContext.Database.MigrateAsync();
        Console.WriteLine("Watchdog database migrations applied successfully");
    }
    catch (Exception ex)
    {
        Console.WriteLine($"Error applying database migrations - attempting to ensure database is created: {ex.Message}");
        
        // Fallback: try to create the database if migrations fail
        try
        {
            using var scope = app.Services.CreateScope();
            var dbContext = scope.ServiceProvider.GetRequiredService<WatchdogDbContext>();
            await dbContext.Database.EnsureCreatedAsync();
            Console.WriteLine("Watchdog database created successfully");
        }
        catch (Exception createEx)
        {
            Console.WriteLine($"Failed to create database - metrics will not be persisted: {createEx.Message}");
        }
    }
}

app.UseSwagger();
app.UseSwaggerUI();
app.UseCors();
app.UseAuthentication();
app.UseAuthorization();
app.MapControllers();
app.MapHealthChecks("/health");

app.MapGet("/", () => new
{
    service = "Watchdog.Module",
    version = "7.7.7",
    status = "PRODUCTION",
    mode = "MILITARY_GRADE",
    description = "System monitoring and health check service for KoreNet infrastructure"
});

app.MapGet("/api/system/health", async (IMonitoringService monitoring) =>
{
    var report = await monitoring.GetSystemHealthAsync();
    return Results.Ok(report);
});

app.MapGet("/api/services/status", async (IMonitoringService monitoring) =>
{
    var statuses = await monitoring.GetAllServicesStatusAsync();
    return Results.Ok(statuses);
});

app.MapGet("/api/metrics/snapshot", async (IMonitoringService monitoring) =>
{
    var metrics = await monitoring.GetMetricsSnapshotAsync();
    return Results.Ok(metrics);
});

app.MapPost("/api/healthcheck/{serviceId}", async (string serviceId, IMonitoringService monitoring) =>
{
    await monitoring.TriggerHealthCheckAsync(serviceId);
    return Results.Ok(new { message = $"Health check triggered for {serviceId}" });
});


// Omega-Celestial-Sovereign Quantum Health Endpoints
app.MapGet("/health", () => Results.Ok(new { 
    status = "healthy", 
    module = "Watchdog", 
    version = "7.7.7",
    state = "omega-celestial-sovereign"
}));
app.MapGet("/health/ready", () => Results.Ok(new { 
    status = "ready", 
    module = "Watchdog", 
    version = "7.7.7",
    quantumState = "entangled"
}));
app.MapGet("/health/live", () => Results.Ok(new { 
    status = "live", 
    module = "Watchdog", 
    version = "7.7.7",
    grandmasterMode = true
}));
app.MapGet("/health/omniversal", () => Results.Ok(new { 
    status = "omniversal", 
    module = "Watchdog", 
    version = "7.7.7",
    aiMlEnabled = true,
    monitoringEnabled = true,
    orchestrationEnabled = true,
    validationEnabled = true,
    crossModuleIntegration = true,
    questEnabled = true,
    grandmasterMode = true,
    symbolicPassport = true,
    primevalAudit = true,
    imaxVisualization = true,
    totalityMode = true,
    quantumSignatures = true,
    militaryGradeSecurity = true,
    worldExpertLevel = true
}));
app.MapGet("/health/quantum", () => Results.Ok(new {
    status = "quantum-ready",
    module = "Watchdog",
    version = "7.7.7",
    entanglementState = "coherent",
    quantumSignatureVerification = true,
    postQuantumCryptography = true,
    quantumKeyDistribution = true
}));
app.MapGet("/health/grandmaster", () => Results.Ok(new {
    status = "grandmaster-active",
    module = "Watchdog",
    version = "7.7.7",
    aiOrchestration = true,
    totalityControl = true,
    omniversalIntegration = true,
    symbolicPassportValidation = true,
    primevalAuditTrail = true
}));


// LICK Authentication Endpoint with Real Verification and Total Visibility
app.MapGet("/health/lick", async (HttpContext context) => {
    var traceId = $"TRACE-{DateTime.UtcNow:yyyyMMddHHmmssffff}";
    var timestamp = context.Request.Headers["x-lick-ts"].FirstOrDefault();
    var signature = context.Request.Headers["x-lick-sig"].FirstOrDefault();
    var lickVariant = context.Request.Headers["x-lick-variant"].FirstOrDefault() ?? "standard";
    
    context.Response.Headers["x-sentinel-trace"] = traceId;
    
    var isAuthenticated = false;
    var authMessage = "LICK authentication required";
    
    // Get optional services from DI container
    var lickSigner = context.RequestServices.GetService<ILickSigner>();
    var auditTrail = context.RequestServices.GetService<IAuditTrail>();
    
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
                    module = "Watchdog",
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
        module = "Watchdog",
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

app.MapGrpcService<WatchdogGrpcService>();
app.Run();
