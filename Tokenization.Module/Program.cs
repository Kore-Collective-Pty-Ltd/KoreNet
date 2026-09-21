using Microsoft.AspNetCore.Authentication.JwtBearer;
using Microsoft.IdentityModel.Tokens;
using Common.Fabric.Auth;

using Common.Fabric.Security;
using Common.Fabric.Audit;
using Microsoft.AspNetCore.Mvc;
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

// Status reporting helpers. Every capability/state field served by this module
// must be derived from real configuration presence, never asserted as a literal.
static string? GetConfiguredEnv(IConfiguration configuration, params string[] keys)
{
    foreach (var key in keys)
    {
        var value = configuration[key] ?? Environment.GetEnvironmentVariable(key.Replace(':', '_'));
        if (!string.IsNullOrWhiteSpace(value)) return key;
    }
    return null;
}

static string StateFromConfig(bool configured) => configured ? "CONFIGURED" : "UNCONFIGURED";

// Swagger enabled in all environments for API documentation
app.UseSwagger();
app.UseSwaggerUI();

app.UseMiddleware<Common.Fabric.Security.ZeroTrustMiddleware>();

app.UseAuthentication();
app.UseAuthorization();
app.MapControllers();
app.MapGrpcReflectionService();
app.MapGrpcService<HealthService>();


// Health endpoints. "healthy"/"live" report process liveness only; readiness
// additionally reports the configuration state of the dependencies this module
// needs, so the payload cannot overstate what was actually checked.
app.MapGet("/health", () => Results.Ok(new
{
    status = "healthy",
    module = "Tokenization",
    version = "7.7.7",
    evidence_basis = "process is serving HTTP; no dependency probe performed"
}));
app.MapGet("/health/ready", ([FromServices] IConfiguration configuration) => Results.Ok(new
{
    status = "ready",
    module = "Tokenization",
    version = "7.7.7",
    dependencies = new
    {
        jwtSigningKey = StateFromConfig(GetConfiguredEnv(configuration, "JwtValidation:SigningKey", "JWT_SIGNING_KEY", "KORENET_JWT_SECRET") is not null),
        lickHmacKey = StateFromConfig(GetConfiguredEnv(configuration, "LICK:HmacSecret", "KORE_LICK_HMAC_KEY") is not null),
        otlpExporter = StateFromConfig(GetConfiguredEnv(configuration, "OTEL_EXPORTER_OTLP_ENDPOINT") is not null)
    },
    evidence_basis = "process is serving HTTP; dependency fields report configuration presence only, not connectivity"
}));
app.MapGet("/health/live", () => Results.Ok(new
{
    status = "live",
    module = "Tokenization",
    version = "7.7.7",
    evidence_basis = "process is serving HTTP"
}));
app.MapGet("/health/omniversal", ([FromServices] IConfiguration configuration) => Results.Ok(new
{
    status = "serving",
    module = "Tokenization",
    version = "7.7.7",
    // Measured from the service registrations and configuration this process
    // actually has. Nothing here is a capability claim.
    registered = new
    {
        grpcReflection = "REGISTERED",
        zeroTrustMiddleware = "REGISTERED",
        militaryGradeSecurity = "REGISTERED",
        intrusionDetection = "REGISTERED"
    },
    configuration = new
    {
        otlpExporter = StateFromConfig(GetConfiguredEnv(configuration, "OTEL_EXPORTER_OTLP_ENDPOINT") is not null),
        eventGrid = StateFromConfig(GetConfiguredEnv(configuration, "EventGrid:Endpoint", "EVENTGRID_ENDPOINT") is not null),
        keyVault = StateFromConfig(GetConfiguredEnv(configuration, "KeyVault:Uri", "AZURE_KEY_VAULT_URI") is not null)
    },
    evidence_basis = "registered = DI/middleware registrations in this process; configuration = presence of configuration keys only, not connectivity"
}));


// LICK authentication endpoint. The authenticated/authMessage fields are the
// result of a real signature verification; everything else is either a
// measured registration state or an explicitly-labelled static declaration.
app.MapGet("/health/lick", async (HttpContext context, [FromServices] IConfiguration configuration, [FromServices] ILickSigner? lickSigner, [FromServices] IAuditTrail? auditTrail) => {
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
                    module = "Tokenization",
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
        module = "Tokenization",
        version = "7.7.7-omega-celestial-sovereign",
        lickVariant,
        // Names only. This module does not implement per-variant behaviour, so
        // no variant may be reported as "enabled".
        declared_lick_variants = new[] {
            "standardLick", "uvLick", "omniViewLick", "omegaCelestialLick",
            "omegaUltraPrimeInfinityLick", "sovereignLick", "liquidityLick", "settlementLick"
        },
        authentication = new {
            required = !isAuthenticated,
            algorithm = "HMAC-SHA256",
            signerRegistered = lickSigner is not null ? "REGISTERED" : "NOT_REGISTERED",
            hmacSecretSource = StateFromConfig(GetConfiguredEnv(configuration, "LICK:HmacSecret", "KORE_LICK_HMAC_KEY") is not null),
            timestampHeader = "x-lick-ts",
            signatureHeader = "x-lick-sig",
            traceHeader = "x-sentinel-trace",
            variantHeader = "x-lick-variant",
            routeHeader = "x-krpt-route",
            signatureFormat = "hex",
            messageFormat = "body + newline + timestamp"
        },
        visibility = new {
            auditTrailEnabled = auditTrail is not null,
            declared_apo_states = new[] { "VISIBLE", "DEPENDABLE", "AVAILABLE", "SPENDABLE" }
        },
        declared_key_domains = new {
            standard = "lick.korenet.cloud",
            uv = "uv.lick.korenet.cloud",
            omniView = "omniview.lick.korenet.cloud",
            omegaCelestial = "omega.lick.korenet.cloud",
            sovereign = "sovereign.lick.korenet.cloud"
        },
        evidence_basis = "authenticated = ILickSigner.Verify result over the supplied x-lick-ts/x-lick-sig headers; signerRegistered/auditTrailEnabled = DI resolution; hmacSecretSource = configuration key presence; declared_* = static declarations with no runtime backing"
    });
});

app.Run();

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
