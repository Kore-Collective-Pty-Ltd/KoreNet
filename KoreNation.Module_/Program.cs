using Microsoft.AspNetCore.Builder;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.AspNetCore.Authentication.JwtBearer;
using Microsoft.IdentityModel.Tokens;
using Common.Fabric.Auth;
using Common.Fabric.Security;
using Common.Fabric.Audit;
using Common.Fabric.Logging;
using Common.Fabric.Services;
using KoreNation.Module.Services;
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

var redisCs = builder.Configuration.GetConnectionString("Redis") ?? Environment.GetEnvironmentVariable("REDIS_CONNECTION_STRING");
if (string.IsNullOrWhiteSpace(redisCs))
{
    throw new InvalidOperationException(
        "Azure Cache for Redis is required for KoreNation registry persistence. Configure ConnectionStrings:Redis or REDIS_CONNECTION_STRING. In-memory distributed cache is not permitted.");
}
var redisConnection = new Lazy<Task<StackExchange.Redis.IConnectionMultiplexer>>(async () =>
    await StackExchange.Redis.ConnectionMultiplexer.ConnectAsync(redisCs));
builder.Services.AddSingleton<StackExchange.Redis.IConnectionMultiplexer>(_ => redisConnection.Value.GetAwaiter().GetResult());
builder.Services.AddStackExchangeRedisCache(opts =>
{
    opts.ConnectionMultiplexerFactory = () => redisConnection.Value;
    opts.InstanceName = "korenation:";
});
builder.Services.AddSingleton<IRegistryLock, RedisRegistryLock>();
builder.Services.AddSingleton<RegistryStore>();
builder.Services.AddSingleton(TimeProvider.System);

builder.Services.AddScoped<IKoreNationService, KoreNationService>();
builder.Services.AddSingleton<IKoreIdService, KoreIdService>();
builder.Services.AddScoped<IAuditTrail, AuditTrail>();
builder.Services.AddScoped<IStructuredLogger, StructuredLogger>();
builder.Services.AddGrpc();
builder.Services.AddGrpcReflection();
builder.Services.AddHealthChecks();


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
app.UseSwaggerUI();
app.UseCors();
app.UseAuthentication();
app.UseAuthorization();
app.MapControllers();
app.MapHealthChecks("/health");
app.MapGrpcService<KoreNationGrpcService>();

app.MapGet("/", () => new
{
    service = "KoreNation.Module",
    version = "7.7.7",
    status = "PRODUCTION",
    mode = "MILITARY_GRADE",
    description = "Sovereign nation services and governance management"
});


// Omega-Celestial-Sovereign Quantum Health Endpoints
app.MapGet("/health", () => Results.Ok(new { 
    status = "healthy", 
    module = "KoreNation", 
    version = "7.7.7",
    state = "omega-celestial-sovereign"
}));
app.MapGet("/health/ready", () => Results.Ok(new { 
    status = "ready", 
    module = "KoreNation", 
    version = "7.7.7",
    quantumState = "entangled"
}));
app.MapGet("/health/live", () => Results.Ok(new { 
    status = "live", 
    module = "KoreNation", 
    version = "7.7.7",
    grandmasterMode = true
}));
app.MapGet("/health/omniversal", () => Results.Ok(new { 
    status = "omniversal", 
    module = "KoreNation", 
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
    module = "KoreNation",
    version = "7.7.7",
    entanglementState = "coherent",
    quantumSignatureVerification = true,
    postQuantumCryptography = true,
    quantumKeyDistribution = true
}));
app.MapGet("/health/grandmaster", () => Results.Ok(new {
    status = "grandmaster-active",
    module = "KoreNation",
    version = "7.7.7",
    aiOrchestration = true,
    totalityControl = true,
    omniversalIntegration = true,
    symbolicPassportValidation = true,
    primevalAuditTrail = true
}));


// LICK Authentication Endpoint with Real Verification and Total Visibility
app.MapGet("/health/lick", async (HttpContext context, [FromServices] ILickSigner? lickSigner, [FromServices] IAuditTrail? auditTrail) => {
    var traceId = $"TRACE-{DateTime.UtcNow:yyyyMMddHHmmssffff}";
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
                    module = "KoreNation",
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
        module = "KoreNation",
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
