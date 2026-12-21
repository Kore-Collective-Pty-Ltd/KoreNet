using Microsoft.AspNetCore.Authentication.JwtBearer;
using Microsoft.IdentityModel.Tokens;
using Microsoft.OpenApi.Models;
using System.Text;
using KoreNet.JPM.VisibilityGodMode.Services;
using KoreNet.JPM.VisibilityGodMode.Hubs;
using StackExchange.Redis;

var builder = WebApplication.CreateBuilder(args);

builder.Services.AddControllers();
builder.Services.AddEndpointsApiExplorer();
builder.Services.AddSwaggerGen(c =>
{
    c.SwaggerDoc("v1", new OpenApiInfo
    {
        Title = "KoreNet JPM Visibility God Mode",
        Version = "7.7.7",
        Description = "JPMorgan Chase Visibility God Mode - Comprehensive transaction visibility, APO state tracking, and cinematic reporting",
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
builder.Services.AddSignalR();

var jwtSecret = builder.Configuration["JWT:Secret"] ?? "KoreNet-JPM-Visibility-GodMode-Secret-Key-2024";
builder.Services.AddAuthentication(JwtBearerDefaults.AuthenticationScheme)
    .AddJwtBearer(options =>
    {
        options.TokenValidationParameters = new TokenValidationParameters
        {
            ValidateIssuer = true,
            ValidateAudience = true,
            ValidateLifetime = true,
            ValidateIssuerSigningKey = true,
            ValidIssuer = builder.Configuration["JWT:Issuer"] ?? "korenet-jpm-visibility",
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

builder.Services.AddSingleton<IVisibilityGodModeService, VisibilityGodModeService>();
builder.Services.AddSingleton<IAPOVisibilityService, APOVisibilityService>();
builder.Services.AddSingleton<ICinematicReportService, CinematicReportService>();
builder.Services.AddSingleton<IDeepTraceService, DeepTraceService>();
builder.Services.AddSingleton<IDashboardService, DashboardService>();
builder.Services.AddSingleton<IAlertService, AlertService>();

builder.Services.AddHealthChecks();

var app = builder.Build();

app.UseSwagger();
app.UseSwaggerUI();

app.UseHttpsRedirection();
app.UseAuthentication();
app.UseAuthorization();

app.MapControllers();
app.MapGrpcService<VisibilityGodModeGrpcService>();
app.MapGrpcReflectionService();
app.MapHub<VisibilityHub>("/hubs/visibility");
app.MapHealthChecks("/health");

app.MapGet("/", () => Results.Json(new
{
    service = "KoreNet JPM Visibility God Mode",
    version = "7.7.7",
    features = new[]
    {
        "Real-time Transaction Visibility",
        "APO State Pipeline (VISIBLE -> DEPENDABLE -> AVAILABLE -> SPENDABLE)",
        "Hummingbird Trace (L1-L6)",
        "SniffSniff Network Monitoring (L1-L6)",
        "Deep Ledger Trace (L3-L5)",
        "Cinematic Report Generation",
        "Real-time Dashboard via SignalR",
        "Sovereign Alert System"
    },
    status = "operational"
}));

app.Run();
