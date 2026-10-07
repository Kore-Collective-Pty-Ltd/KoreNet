using Grpc.Health.V1;
using Microsoft.AspNetCore.Authentication.JwtBearer;
using Microsoft.IdentityModel.Tokens;
using Microsoft.EntityFrameworkCore;
using Common.Fabric.Auth;
using Common.Fabric.Security;
using Common.Fabric.Audit;
using Microsoft.AspNetCore.Mvc;
using Common.Fabric.Logging;
using Fabric.Data.Data;
using CardTokenVault.Module.Services;
using KoreNet.Common.Persistence;

var builder = WebApplication.CreateBuilder(args);

// Add services
builder.Services.AddControllers();
builder.Services.AddGrpc();
builder.Services.AddGrpcReflection();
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


// Database Context - FabricDbContext for card tokenization persistence - Always use Azure PostgreSQL
var connectionString = builder.Configuration.GetConnectionString("FabricDb")
    ?? KoreDb.ResolveConnectionString(builder.Configuration, "FabricSqlDb")
    ?? Environment.GetEnvironmentVariable("FABRIC_DB_CONNECTION_STRING")
    ?? Environment.GetEnvironmentVariable("POSTGRES_CONNECTION_STRING")
    ?? throw new InvalidOperationException("FabricDb connection string is not configured. Set ConnectionStrings__FabricDb or POSTGRES_CONNECTION_STRING.");
builder.Services.AddDbContext<FabricDbContext>(options =>
    options.UseKoreDb(connectionString, builder.Configuration));

// Card Token Vault Service
builder.Services.AddScoped<ICardTokenVaultService, CardTokenVaultService>();

// Audit and Logging
builder.Services.AddSingleton<IAuditTrail, AuditTrail>();
builder.Services.AddSingleton<IStructuredLogger, StructuredLogger>();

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

// Military-Grade Security
builder.Services.AddSingleton<Common.Fabric.Security.IMilitaryGradeSecurity, Common.Fabric.Security.MilitaryGradeSecurity>();
builder.Services.AddSingleton<Common.Fabric.Security.IIntrusionDetectionSystem, Common.Fabric.Security.IntrusionDetectionSystem>();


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

// Swagger enabled in all environments for API documentation
app.UseSwagger();
app.UseSwaggerUI();

app.UseMiddleware<Common.Fabric.Security.ZeroTrustMiddleware>();

app.UseAuthentication();
app.UseAuthorization();
app.MapControllers();
app.MapGrpcReflectionService();
app.MapGrpcService<HealthService>();


// Health endpoints. Every field below is either measured at request time or is an explicitly
// DECLARED value derived from configuration presence. Nothing here asserts a capability that
// the process cannot demonstrate.
app.MapGet("/health", () => Results.Ok(new {
    status = "healthy",
    module = "CardTokenVault",
    version = "7.7.7",
    evidence_basis = "process is running and serving HTTP; no dependency was probed"
}));

// Kubernetes readinessProbe/startupProbe target: must reflect the backing store, otherwise the
// pod is advertised as able to serve tokenisation traffic while the vault database is unreachable.
app.MapGet("/health/ready", async (FabricDbContext db) =>
{
    var dbReachable = await ConfigProbe.CanConnectAsync(db);
    var body = new
    {
        status = dbReachable ? "ready" : "not-ready",
        module = "CardTokenVault",
        version = "7.7.7",
        database = ConfigProbe.StateFromConfig(dbReachable, "REACHABLE", "UNREACHABLE"),
        evidence_basis = "FabricDbContext.Database.CanConnectAsync() against the card vault store"
    };
    return dbReachable ? Results.Ok(body) : Results.Json(body, statusCode: StatusCodes.Status503ServiceUnavailable);
});

app.MapGet("/health/live", () => Results.Ok(new {
    status = "live",
    module = "CardTokenVault",
    version = "7.7.7",
    evidence_basis = "process liveness only; no dependency or capability was probed"
}));

app.MapGet("/health/omniversal", () => Results.Ok(new {
    status = "reporting",
    module = "CardTokenVault",
    version = "7.7.7",
    declared_features = new[] { "card-tokenisation", "network-token-registry", "token-lifecycle", "access-audit" },
    dlt_integration = ConfigProbe.LedgerStates(),
    payment_providers = ConfigProbe.PaymentProviderStates(),
    evidence_basis = "declared_features are static declarations; integration states derive solely from environment variable presence, not from any connectivity or handshake test"
}));

// Post-quantum / QKD claims removed: this module performs no post-quantum key exchange and no
// quantum signature verification. Certification reference is surfaced only when externally supplied.
app.MapGet("/health/quantum", () => Results.Ok(new {
    status = "not-implemented",
    module = "CardTokenVault",
    version = "7.7.7",
    post_quantum_cryptography = false,
    quantum_key_distribution = false,
    certification_ref = ConfigProbe.GetConfiguredEnv("KORE_PQC_CERTIFICATION_REF"),
    evidence_basis = "no post-quantum or QKD primitive is implemented in this module; certification_ref is null unless KORE_PQC_CERTIFICATION_REF is set"
}));

app.MapGet("/health/grandmaster", () => Results.Ok(new {
    status = "not-implemented",
    module = "CardTokenVault",
    version = "7.7.7",
    evidence_basis = "no orchestration, passport-validation or audit subsystem is implemented behind this route; retained only so existing callers do not 404"
}));

app.MapGet("/health/dlt", () => Results.Ok(new {
    status = "reporting",
    module = "CardTokenVault",
    version = "7.7.7",
    ledgers = ConfigProbe.LedgerStates(),
    sync_status = (string?)null,
    last_broadcast_at = (string?)null,
    evidence_basis = "environment variable presence only; this module performs no ledger broadcast, so sync_status and last_broadcast_at are unmeasured"
}));

app.MapGet("/health/payments", () => Results.Ok(new {
    status = "reporting",
    module = "CardTokenVault",
    version = "7.7.7",
    providers = ConfigProbe.PaymentProviderStates(),
    evidence_basis = "CONFIGURED means the provider credential environment variable is non-empty in this process; it does not assert reachability, authentication or settlement capability"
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
                    module = "CardTokenVault",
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
        module = "CardTokenVault",
        version = "7.7.7",
        lickVariant,
        declared_lick_variants = new[] { "standard", "uv", "omniview", "omegaCelestial", "sovereign", "liquidity", "settlement" },
        signer = new {
            configured = lickSigner != null,
            algorithm = lickSigner != null ? "HMAC-SHA256" : null,
            timestampHeader = "x-lick-ts",
            signatureHeader = "x-lick-sig",
            traceHeader = "x-sentinel-trace",
            variantHeader = "x-lick-variant",
            signatureFormat = "hex",
            messageFormat = "body + newline + timestamp"
        },
        evidence_basis = isAuthenticated
            ? "ILickSigner.Verify returned true for the supplied x-lick-sig/x-lick-ts pair"
            : "no valid LICK signature was presented on this request; declared_lick_variants is a static declaration and asserts no per-variant verification, routing or key-domain capability"
    });
});

app.Run();

/// <summary>
/// Derives reported state from observable facts only: environment variable presence and live
/// dependency probes. It never asserts reachability, authentication or compliance.
/// </summary>
internal static class ConfigProbe
{
    /// <summary>Returns the first non-empty value among <paramref name="keys"/>, else null.</summary>
    internal static string? GetConfiguredEnv(params string[] keys)
    {
        foreach (var key in keys)
        {
            var value = Environment.GetEnvironmentVariable(key);
            if (!string.IsNullOrWhiteSpace(value)) return value;
        }
        return null;
    }

    internal static bool HasConfiguredEnv(params string[] keys) => GetConfiguredEnv(keys) != null;

    internal static string StateFromConfig(bool configured, string whenTrue = "CONFIGURED", string whenFalse = "UNCONFIGURED")
        => configured ? whenTrue : whenFalse;

    internal static async Task<bool> CanConnectAsync(FabricDbContext db)
    {
        try { return await db.Database.CanConnectAsync(); }
        catch { return false; }
    }

    internal static Dictionary<string, string> LedgerStates() => new()
    {
        ["universalLiquidityLedger"] = StateFromConfig(HasConfiguredEnv("ULL_API_ENDPOINT", "ULL_BROADCAST_URL")),
        ["universalBankingLedger"] = StateFromConfig(HasConfiguredEnv("UBL_API_ENDPOINT")),
        ["universalAssetLedger"] = StateFromConfig(HasConfiguredEnv("UAL_API_ENDPOINT")),
        ["universalVisibility"] = StateFromConfig(HasConfiguredEnv("UV_API_ENDPOINT"))
    };

    internal static Dictionary<string, string> PaymentProviderStates() => new()
    {
        ["stripe"] = StateFromConfig(HasConfiguredEnv("STRIPE_API_KEY", "STRIPE_SECRET_KEY")),
        ["wise"] = StateFromConfig(HasConfiguredEnv("WISE_API_TOKEN", "WISE_API_KEY")),
        ["okx"] = StateFromConfig(HasConfiguredEnv("OKX_API_KEY")),
        ["binance"] = StateFromConfig(HasConfiguredEnv("BINANCE_API_KEY")),
        ["coinbase"] = StateFromConfig(HasConfiguredEnv("COINBASE_API_KEY")),
        ["kraken"] = StateFromConfig(HasConfiguredEnv("KRAKEN_API_KEY")),
        ["ovex"] = StateFromConfig(HasConfiguredEnv("OVEX_API_KEY")),
        ["vertofx"] = StateFromConfig(HasConfiguredEnv("VERTOFX_API_KEY"))
    };
}

// Health check service
public class HealthService : Grpc.Health.V1.Health.HealthBase
{
    public override Task<Grpc.Health.V1.HealthCheckResponse> Check(
        Grpc.Health.V1.HealthCheckRequest request,
        Grpc.Core.ServerCallContext context)
    {
        return Task.FromResult(new Grpc.Health.V1.HealthCheckResponse
        {
            Status = Grpc.Health.V1.HealthCheckResponse.Types.ServingStatus.Serving
        }); // Production: sync result wrapped
    }
}
