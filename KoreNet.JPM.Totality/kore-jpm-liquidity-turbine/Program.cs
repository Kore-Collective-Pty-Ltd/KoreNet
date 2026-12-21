using Microsoft.AspNetCore.Authentication.JwtBearer;
using Microsoft.IdentityModel.Tokens;
using Microsoft.OpenApi.Models;
using System.Text;
using KoreNet.JPM.LiquidityTurbine.Services;
using StackExchange.Redis;

var builder = WebApplication.CreateBuilder(args);

builder.Services.AddControllers();
builder.Services.AddEndpointsApiExplorer();
builder.Services.AddSwaggerGen(c =>
{
    c.SwaggerDoc("v1", new OpenApiInfo
    {
        Title = "KoreNet JPM Liquidity Turbine",
        Version = "7.7.7",
        Description = "JPMorgan Chase Liquidity Turbine - Real-time liquidity management, optimization, and ULL broadcasting",
        Contact = new OpenApiContact
        {
            Name = "Kore Collective",
            Email = "sovereign@korenet.cloud"
        }
    });

    // Include XML documentation comments for Swagger
    var xmlFile = $"{System.Reflection.Assembly.GetExecutingAssembly().GetName().Name}.xml";
    var xmlPath = Path.Combine(AppContext.BaseDirectory, xmlFile);
    if (File.Exists(xmlPath))
    {
        c.IncludeXmlComments(xmlPath, includeControllerXmlComments: true);
    }
});

builder.Services.AddGrpc();
builder.Services.AddGrpcReflection();

var jwtSecret = builder.Configuration["JWT:Secret"] ?? "KoreNet-JPM-Liquidity-Turbine-Secret-Key-2024";
builder.Services.AddAuthentication(JwtBearerDefaults.AuthenticationScheme)
    .AddJwtBearer(options =>
    {
        options.TokenValidationParameters = new TokenValidationParameters
        {
            ValidateIssuer = true,
            ValidateAudience = true,
            ValidateLifetime = true,
            ValidateIssuerSigningKey = true,
            ValidIssuer = builder.Configuration["JWT:Issuer"] ?? "korenet-jpm-liquidity",
            ValidAudience = builder.Configuration["JWT:Audience"] ?? "korenet-jpm-services",
            IssuerSigningKey = new SymmetricSecurityKey(Encoding.UTF8.GetBytes(jwtSecret))
        };
    });

var redisConnection = builder.Configuration["Redis:ConnectionString"]
    ?? builder.Configuration.GetConnectionString("Redis")
    ?? throw new InvalidOperationException(
        "Redis:ConnectionString must be set to Azure Cache for Redis (*.redis.cache.windows.net).");
if (!redisConnection.Contains(".redis.cache.windows.net", StringComparison.OrdinalIgnoreCase))
    throw new InvalidOperationException("In-cluster Redis endpoints are forbidden; use Azure Cache for Redis.");
builder.Services.AddSingleton<IConnectionMultiplexer>(sp =>
    ConnectionMultiplexer.Connect(redisConnection));

builder.Services.AddSingleton<ILiquidityTurbineService, LiquidityTurbineService>();
builder.Services.AddSingleton<IULLBroadcastService, ULLBroadcastService>();
builder.Services.AddSingleton<ILiquidityPoolService, LiquidityPoolService>();
builder.Services.AddSingleton<ILiquidityOptimizationService, LiquidityOptimizationService>();
builder.Services.AddSingleton<ICashPositionService, CashPositionService>();

builder.Services.AddHealthChecks();

var app = builder.Build();

app.UseSwagger();
app.UseSwaggerUI();

app.UseHttpsRedirection();
app.UseAuthentication();
app.UseAuthorization();

app.MapControllers();
app.MapGrpcService<LiquidityTurbineGrpcService>();
app.MapGrpcReflectionService();
app.MapHealthChecks("/health");

app.MapGet("/", () => Results.Json(new
{
    service = "KoreNet JPM Liquidity Turbine",
    version = "7.7.7",
    features = new[]
    {
        "Real-time Liquidity Management",
        "ULL (Universal Liquidity Ledger) Broadcasting",
        "Multi-Currency Liquidity Pools",
        "Intraday Liquidity Optimization",
        "Cash Position Management",
        "Liquidity Stress Testing",
        "Basel III LCR/NSFR Compliance"
    },
    status = "operational"
}));

app.Run();
