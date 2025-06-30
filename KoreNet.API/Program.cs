using KoreNet.API.Handlers;
using Common.Fabric;
using Fabric.Data;
using Fabric.Data.Protos;
using Grpc.Net.Client;
using Microsoft.AspNetCore.Authentication.JwtBearer;
using Microsoft.IdentityModel.Tokens;
using System.Text;
using Microsoft.AspNetCore.RateLimiting;
using System.Threading.RateLimiting;

var builder = WebApplication.CreateBuilder(args);

builder.Services.AddApplicationInsightsTelemetry();

builder.Services.AddCommonFabric(builder.Configuration);
builder.Services.AddFabricData(builder.Configuration);

builder.Services.AddControllers();
builder.Services.AddEndpointsApiExplorer();
builder.Services.AddSwaggerGen();

builder.Services.AddScoped<IVaultHandler, VaultHandler>();
builder.Services.AddScoped<IIdentityHandler, IdentityHandler>();
builder.Services.AddScoped<ITransferHandler, TransferHandler>();
builder.Services.AddScoped<LICK.Module.Services.LiquidityService>();
builder.Services.AddScoped<Stablecoin.Module.Services.StablecoinService>();
builder.Services.AddScoped<Common.Fabric.Security.IEncryptionService, Common.Fabric.Security.EncryptionService>();
builder.Services.AddScoped<Common.Fabric.Audit.IAuditTrail, Common.Fabric.Audit.AuditTrail>();

builder.Services.AddScoped(provider =>
{
    var channel = GrpcChannel.ForAddress("https://localhost:5001");
    return new FabricData.FabricDataClient(channel);
});

builder.Services.AddAuthentication(JwtBearerDefaults.AuthenticationScheme)
    .AddJwtBearer(options =>
    {
        options.TokenValidationParameters = new TokenValidationParameters
        {
            ValidateIssuerSigningKey = true,
            IssuerSigningKey = new SymmetricSecurityKey(Encoding.ASCII.GetBytes(
                builder.Configuration["JWT:SecretKey"] ?? "KoreNet-Default-Secret-Key-2024-Enterprise")),
            ValidateIssuer = true,
            ValidIssuer = builder.Configuration["JWT:Issuer"] ?? "korenet.cloud",
            ValidateAudience = true,
            ValidAudience = builder.Configuration["JWT:Audience"] ?? "api.korenet.cloud",
            ValidateLifetime = true,
            ClockSkew = TimeSpan.Zero
        };
    });

builder.Services.AddRateLimiter(options =>
{
    options.AddFixedWindowLimiter("ApiPolicy", limiterOptions =>
    {
        limiterOptions.PermitLimit = 100;
        limiterOptions.Window = TimeSpan.FromMinutes(1);
        limiterOptions.QueueProcessingOrder = QueueProcessingOrder.OldestFirst;
        limiterOptions.QueueLimit = 10;
    });
});

var app = builder.Build();

if (app.Environment.IsDevelopment())
{
    app.UseSwagger();
    app.UseSwaggerUI();
}

app.UseHttpsRedirection();
app.UseRateLimiter();
app.UseAuthentication();
app.UseAuthorization();

app.MapControllers().RequireRateLimiting("ApiPolicy");

app.MapGet("/health", () => Results.Ok(new { 
    status = "healthy", 
    timestamp = DateTime.UtcNow,
    version = "1.0.0",
    environment = app.Environment.EnvironmentName
}));

app.MapGet("/health/ready", () => Results.Ok(new { 
    status = "ready", 
    timestamp = DateTime.UtcNow 
}));

app.MapGet("/health/live", () => Results.Ok(new { 
    status = "live", 
    timestamp = DateTime.UtcNow 
}));

app.MapGet("/api/info", () => Results.Ok(new {
    service = "KoreNet.API",
    version = "1.0.0",
    domains = new[] { "hooks.korenet.cloud", "api.korenet.cloud" },
    timestamp = DateTime.UtcNow
}));

app.MapGet("/api/test-auth", () => Results.Ok(new {
    message = "Test endpoint - no auth required",
    timestamp = DateTime.UtcNow,
    jwtConfig = new {
        issuer = "korenet.cloud",
        audience = "api.korenet.cloud",
        secretKeyLength = "KoreNet-Default-Secret-Key-2024-Enterprise".Length
    }
}));

app.Run();
