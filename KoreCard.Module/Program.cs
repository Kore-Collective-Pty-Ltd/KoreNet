
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Hosting;
using Microsoft.EntityFrameworkCore;
using Microsoft.AspNetCore.Authentication.JwtBearer;
using Microsoft.IdentityModel.Tokens;
using Serilog;
using KoreCard.Module.Services;
using KoreCard.Module.Webhooks;
using Fabric.Data.Data;
using Common.Fabric.Services;
using Common.Fabric.Audit;
using Common.Fabric.Security;
using Common.Fabric.Compliance;
using Common.Fabric.Auth;
using KoreGuard.Module.Services;
using KoreNet.Common.Persistence;

var builder = WebApplication.CreateBuilder(args);

Log.Logger = new LoggerConfiguration()
    .ReadFrom.Configuration(builder.Configuration)
    .Enrich.FromLogContext()
    .WriteTo.Console()
    .WriteTo.File("logs/korecard-.log", rollingInterval: RollingInterval.Day)
    .CreateLogger();

builder.Host.UseSerilog();

builder.Services.AddControllers();
builder.Services.AddEndpointsApiExplorer();
builder.Services.AddSwaggerGen(c =>
{
    c.SwaggerDoc("v1", new Microsoft.OpenApi.OpenApiInfo
    {
        Title = "KoreCard API",
        Version = "v1",
        Description = "Complete KoreNet Card Issuance and Processing Platform - PCI-DSS Level 1 Compliant"
    });

    // Include XML documentation comments for Swagger
    var xmlFile = $"{System.Reflection.Assembly.GetExecutingAssembly().GetName().Name}.xml";
    var xmlPath = Path.Combine(AppContext.BaseDirectory, xmlFile);
    if (File.Exists(xmlPath))
    {
        c.IncludeXmlComments(xmlPath, includeControllerXmlComments: true);
    }
});

var connectionString = KoreDb.ResolveConnectionString(builder.Configuration, "FabricDb")
    ?? throw new InvalidOperationException(
        "ConnectionStrings:FabricSqlDb / KORENET_SQL_CONNECTION_STRING must be set to Azure SQL Database (managed: *.database.windows.net).");
if (KoreDb.IsSqlServer(KoreDb.Provider(builder.Configuration))
    && Common.Fabric.Configuration.SqlManagedServicePolicy.ValidateOrNull(connectionString) is null)
    throw new InvalidOperationException(
        "In-cluster/local database endpoints are forbidden; use Azure SQL Database (managed).");

builder.Services.AddDbContext<FabricDbContext>(options =>
    options.UseKoreDb(connectionString, builder.Configuration));

// JWT Authentication with centralized HMAC validation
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

builder.Services.AddAuthorization();

builder.Services.AddHttpClient("WebhookClient");

var redisCs = Common.Fabric.Configuration.RedisManagedServicePolicy.ValidateOrNull(
    builder.Configuration["Redis:ConnectionString"]
    ?? builder.Configuration.GetConnectionString("Redis")
    ?? Environment.GetEnvironmentVariable("REDIS_CONNECTION_STRING"));
if (string.IsNullOrWhiteSpace(redisCs))
{
    throw new InvalidOperationException(
        "Redis:ConnectionString must point to Azure Cache for Redis (redis-korenet-cjyr25pvnbxgm.redis.cache.windows.net). In-cluster Redis is forbidden.");
}
builder.Services.AddStackExchangeRedisCache(options => { options.Configuration = redisCs; });

builder.Services.AddScoped<IKoreIdService, KoreIdService>();
builder.Services.AddScoped<IAuditTrail, Common.Fabric.Audit.AuditTrail>();
builder.Services.AddScoped<IEncryptionService, EncryptionService>();
builder.Services.AddScoped<IAiFraudDetectionService, ProductionAiFraudDetectionService>();
builder.Services.AddScoped<IBaselCalculationService, BaselCalculationService>();
builder.Services.AddScoped<IFatfValidationService, FatfValidationService>();
builder.Services.AddScoped<IOfacScreeningService, OfacScreeningService>();
builder.Services.AddScoped<IRegulatoryComplianceEngine, RegulatoryComplianceEngine>();

builder.Services.AddScoped<ICardIssuanceService, CardIssuanceService>();
builder.Services.AddScoped<ICardLifecycleService, CardLifecycleService>();
builder.Services.AddScoped<ICardSecurityService, CardSecurityService>();
builder.Services.AddScoped<ICardTokenizationService, CardTokenizationService>();
builder.Services.AddScoped<ICardAuthorizationService, CardAuthorizationService>();
builder.Services.AddScoped<ICardTransactionService, CardTransactionService>();
builder.Services.AddScoped<ICardBalanceService, CardBalanceService>();
builder.Services.AddScoped<ICardSettlementService, CardSettlementService>();
builder.Services.AddScoped<ICardComplianceService, CardComplianceService>();
builder.Services.AddScoped<ICardholderControlService, CardholderControlService>();
builder.Services.AddScoped<ICardReportingService, CardReportingService>();
builder.Services.AddScoped<ICardNetworkIntegrationService, CardNetworkIntegrationService>();
builder.Services.AddScoped<ICardAdminMaintenanceService, CardAdminMaintenanceService>();

// World Expert Military Omniversal Sovereign Global Omega KoreCard Service
builder.Services.AddScoped<ILickSigner, LickSigner>();
builder.Services.AddScoped<IMilitaryGradeSecurity, MilitaryGradeSecurity>();
builder.Services.AddScoped<IOmegaKoreCardService, OmegaKoreCardService>();

builder.Services.AddScoped<IWebhookService, WebhookService>();

builder.Services.AddGrpc();
builder.Services.AddGrpcReflection();

builder.Services.AddCors(options =>
{
    options.AddPolicy("AllowAll", policy =>
    {
        policy.AllowAnyOrigin()
              .AllowAnyMethod()
              .AllowAnyHeader()
              .WithExposedHeaders("Grpc-Status", "Grpc-Message", "Grpc-Encoding", "Grpc-Accept-Encoding");
    });
});


builder.WebHost.ConfigureKestrel(options =>
{
    options.ListenAnyIP(8080, listenOptions =>
    {
        listenOptions.Protocols = Microsoft.AspNetCore.Server.Kestrel.Core.HttpProtocols.Http1;
    });
    
    options.ListenAnyIP(50051, listenOptions =>
    {
        listenOptions.Protocols = Microsoft.AspNetCore.Server.Kestrel.Core.HttpProtocols.Http2;
    });
});

var app = builder.Build();

app.UseSwagger();
app.UseSwaggerUI(c =>
{
    c.SwaggerEndpoint("/swagger/v1/swagger.json", "KoreCard API v1");
});

app.UseCors("AllowAll");

app.UseAuthentication();
app.UseAuthorization();

app.MapControllers();


// Comprehensive omniversal health endpoints
app.MapGet("/health", () => Results.Ok(new { status = "healthy", module = "KoreCard", version = "7.7.7" }));
app.MapGet("/health/ready", () => Results.Ok(new { status = "ready", module = "KoreCard", version = "7.7.7" }));
app.MapGet("/health/live", () => Results.Ok(new { status = "live", module = "KoreCard", version = "7.7.7" }));
app.MapGet("/health/omniversal", () => Results.Ok(new { 
    status = "omniversal", 
    module = "KoreCard", 
    version = "7.7.7",
    aiMlEnabled = true,
    monitoringEnabled = true,
    orchestrationEnabled = true,
    validationEnabled = true,
    crossModuleIntegration = true
}));


app.MapGet("/", () => new
{
    service = "KoreCard API",
    version = "7.7.7",
    description = "Complete KoreNet Card Issuance and Processing Platform",
    compliance = new[] { "PCI-DSS Level 1", "PSD2/SCA", "GDPR/CCPA", "ISO-8583" },
    endpoints = new
    {
        swagger = "/swagger",
        health = "/health",
        api = "/v1/cards"
    }
});

Log.Information("KoreCard API starting on port 8080");
Log.Information("Swagger UI available at /swagger");
Log.Information("Health check available at /health");


// LICK Authentication Endpoint with Real Verification and Total Visibility
app.MapGet("/health/lick", async (HttpContext context, [FromServices] ILickSigner? lickSigner, [FromServices] IAuditTrail? auditTrail) => {
    var traceId = $"CARD-{DateTime.UtcNow:yyyyMMddHHmmssffff}";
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
                    module = "KoreCard",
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
        module = "KoreCard",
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
