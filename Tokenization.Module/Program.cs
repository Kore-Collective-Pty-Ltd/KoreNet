using Microsoft.AspNetCore.Authentication.JwtBearer;
using Microsoft.IdentityModel.Tokens;
using Common.Fabric.Auth;

var builder = WebApplication.CreateBuilder(args);

// Add services
builder.Services.AddControllers();
builder.Services.AddGrpc();
builder.Services.AddEndpointsApiExplorer();
builder.Services.AddSwaggerGen();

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

var app = builder.Build();

if (app.Environment.IsDevelopment())
{
    app.UseSwagger();
    app.UseSwaggerUI();
}

app.UseMiddleware<Common.Fabric.Security.ZeroTrustMiddleware>();

app.UseAuthentication();
app.UseAuthorization();
app.MapControllers();
app.MapGrpcService<HealthService>();


// Comprehensive omniversal health endpoints
app.MapGet("/health", () => Results.Ok(new { status = "healthy", module = "Tokenization", version = "7.7.7" }));
app.MapGet("/health/ready", () => Results.Ok(new { status = "ready", module = "Tokenization", version = "7.7.7" }));
app.MapGet("/health/live", () => Results.Ok(new { status = "live", module = "Tokenization", version = "7.7.7" }));
app.MapGet("/health/omniversal", () => Results.Ok(new { 
    status = "omniversal", 
    module = "Tokenization", 
    version = "7.7.7",
    aiMlEnabled = true,
    monitoringEnabled = true,
    orchestrationEnabled = true,
    validationEnabled = true,
    crossModuleIntegration = true
}));


app.MapGet("/health/lick", () => Results.Ok(new {
    status = "lick-authenticated",
    module = "Tokenization",
    version = "7.7.77.7.7",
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
        hmacSecret = "azure-key-vault://koreconfigsa/KORE-LICK-HMAC-KEY",
        signatureAlgorithm = "HMAC-SHA256",
        timestampHeader = "x-lick-ts",
        signatureHeader = "x-lick-sig",
        traceHeader = "x-sentinel-trace",
        routeHeader = "x-krpt-route"
    },
    keyDomains = new {
        standard = "lick.korenet.cloud",
        uv = "uv.lick.korenet.cloud",
        omniView = "omniview.lick.korenet.cloud",
        omegaCelestial = "omega.lick.korenet.cloud",
        sovereign = "sovereign.lick.korenet.cloud"
    }
}));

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
        });
    }
}
