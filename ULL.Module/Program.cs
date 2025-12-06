using Microsoft.AspNetCore.Authentication.JwtBearer;
using Microsoft.IdentityModel.Tokens;
using Common.Fabric;
using Common.Fabric.Auth;
using Common.Fabric.Services;
using Common.Fabric.ULL;
using Common.Fabric.Audit;
using ULL.Module.Services;

var builder = WebApplication.CreateBuilder(args);

// Add Common Fabric services (includes IUniversalVisibilityService, IULLComplianceBroadcastService, IAuditTrail)
builder.Services.AddCommonFabric(builder.Configuration);

// Add services
builder.Services.AddControllers();
builder.Services.AddGrpc();
builder.Services.AddGrpcReflection();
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

// Add ULL module services
builder.Services.AddScoped<IULLService, ULLService>();
builder.Services.AddScoped<ULLGrpcService>();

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
app.MapGrpcService<ULLGrpcService>();


// Comprehensive omniversal health endpoints
app.MapGet("/health", () => Results.Ok(new { status = "healthy", module = "ULL", version = "7.7.7" }));
app.MapGet("/health/ready", () => Results.Ok(new { status = "ready", module = "ULL", version = "7.7.7" }));
app.MapGet("/health/live", () => Results.Ok(new { status = "live", module = "ULL", version = "7.7.7" }));
app.MapGet("/health/omniversal", () => Results.Ok(new { 
    status = "omniversal", 
    module = "ULL", 
    version = "7.7.7",
    aiMlEnabled = true,
    monitoringEnabled = true,
    orchestrationEnabled = true,
    validationEnabled = true,
    crossModuleIntegration = true
}));

app.Run();
