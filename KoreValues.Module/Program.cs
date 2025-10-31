using KoreValues.Module.Services;
using Common.Fabric;
using Fabric.Data;
using Microsoft.AspNetCore.Authentication.JwtBearer;
using Microsoft.IdentityModel.Tokens;
using Common.Fabric.Security;

var builder = WebApplication.CreateBuilder(args);
builder.Services.Configure<Common.Fabric.Auth.JwtValidationOptions>(builder.Configuration.GetSection("JwtValidation"));

builder.Services.AddCommonFabric(builder.Configuration);
// builder.Services.AddFabricData(builder.Configuration); // Commented out - Fabric.Data reference removed due to type ambiguity
builder.Services.AddGrpc();

builder.Services.Configure<Microsoft.AspNetCore.Server.Kestrel.Core.KestrelServerOptions>(options =>
{
    options.ListenAnyIP(5006, listenOptions =>
    {
        listenOptions.Protocols = Microsoft.AspNetCore.Server.Kestrel.Core.HttpProtocols.Http2;
    });
});

// builder.Services.AddScoped<ValuesService>(); // Commented out - ValuesService has type ambiguity issues
builder.Services.AddSingleton<LickSigner>();
builder.Services.AddSingleton<ITierPolicyService, TierPolicyService>();
builder.Services.AddScoped<IKoreValuesService, KoreValuesService>();

builder.Services
    .AddAuthentication(JwtBearerDefaults.AuthenticationScheme)
    .AddJwtBearer(options =>
    {
        var jwtSection = builder.Configuration.GetSection("JwtValidation");
        var jwtOpts = jwtSection.Get<Common.Fabric.Auth.JwtValidationOptions>() ?? new Common.Fabric.Auth.JwtValidationOptions();
        options.RequireHttpsMetadata = true;
        options.TokenValidationParameters = Common.Fabric.Auth.JwtValidationOptions.CreateTokenValidationParameters(jwtOpts);
    });
builder.Services.AddAuthorization();


// Military-Grade Security
builder.Services.AddSingleton<Common.Fabric.Security.IMilitaryGradeSecurity, Common.Fabric.Security.MilitaryGradeSecurity>();
builder.Services.AddSingleton<Common.Fabric.Security.IIntrusionDetectionSystem, Common.Fabric.Security.IntrusionDetectionSystem>();

var app = builder.Build();

app.UseRouting();
app.UseMiddleware<Common.Fabric.Security.ZeroTrustMiddleware>();

app.UseAuthentication();
app.UseAuthorization();

// app.MapGrpcService<ValuesService>(); // Commented out - ValuesService has type ambiguity issues
app.MapGet("/", () => "KoreValues Module - Data & Logic Processing Service");
app.MapGet("/health", () => Results.Ok(new { status = "healthy", service = "KoreValues.Module" }));

app.Run();
