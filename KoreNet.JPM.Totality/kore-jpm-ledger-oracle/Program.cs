using Microsoft.AspNetCore.Authentication.JwtBearer;
using Microsoft.IdentityModel.Tokens;
using Microsoft.OpenApi;
using System.Text;
using Fabric.Data;
using KoreNet.JPM.LedgerOracle.Services;
using Microsoft.EntityFrameworkCore;
using StackExchange.Redis;

var builder = WebApplication.CreateBuilder(args);

builder.Services.AddControllers();
builder.Services.AddEndpointsApiExplorer();
builder.Services.AddSwaggerGen(c =>
{
    c.SwaggerDoc("v1", new OpenApiInfo
    {
        Title = "KoreNet JPM Ledger Oracle",
        Version = "7.7.7",
        Description = "JPMorgan Chase Ledger Oracle - Real-time ledger synchronization, reconciliation, and APO state management",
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

var jwtSecret = builder.Configuration["JWT:Secret"]
    ?? throw new InvalidOperationException(
        "JWT:Secret is required. Provide it via environment configuration or Key Vault. Refusing to start with a default signing key (fail-closed).");
builder.Services.AddAuthentication(JwtBearerDefaults.AuthenticationScheme)
    .AddJwtBearer(options =>
    {
        options.TokenValidationParameters = new TokenValidationParameters
        {
            ValidateIssuer = true,
            ValidateAudience = true,
            ValidateLifetime = true,
            ValidateIssuerSigningKey = true,
            ValidIssuer = builder.Configuration["JWT:Issuer"] ?? "korenet-jpm-ledger",
            ValidAudience = builder.Configuration["JWT:Audience"] ?? "korenet-jpm-services",
            IssuerSigningKey = new SymmetricSecurityKey(Encoding.UTF8.GetBytes(jwtSecret))
        };
    });

// Ledger-oracle persistence — all data access via the shared Fabric data layer
// (SQL Server). The module's private PostgreSQL LedgerDbContext and its four
// entity types were migrated to schema "jpm_ledger" on FabricDbContext.
builder.Services.AddFabricData(builder.Configuration);

var redisConnection = builder.Configuration["Redis:ConnectionString"]
    ?? builder.Configuration.GetConnectionString("Redis")
    ?? throw new InvalidOperationException(
        "Redis:ConnectionString must be set to Azure Cache for Redis (*.redis.cache.windows.net).");
if (!redisConnection.Contains(".redis.cache.windows.net", StringComparison.OrdinalIgnoreCase))
    throw new InvalidOperationException("In-cluster Redis endpoints are forbidden; use Azure Cache for Redis.");
builder.Services.AddSingleton<IConnectionMultiplexer>(sp =>
    ConnectionMultiplexer.Connect(redisConnection));

builder.Services.AddSingleton<ILedgerOracleService, LedgerOracleService>();
builder.Services.AddSingleton<IAPOStateService, APOStateService>();
builder.Services.AddSingleton<IReconciliationService, ReconciliationService>();
builder.Services.AddSingleton<ILedgerSyncService, LedgerSyncService>();
builder.Services.AddSingleton<IBalanceService, BalanceService>();

builder.Services.AddHealthChecks();

var app = builder.Build();

app.UseSwagger();
app.UseSwaggerUI();

app.UseHttpsRedirection();
app.UseAuthentication();
app.UseAuthorization();

app.MapControllers();
app.MapGrpcService<LedgerOracleGrpcService>();
app.MapGrpcReflectionService();
app.MapHealthChecks("/health");

app.MapGet("/", () => Results.Json(new
{
    service = "KoreNet JPM Ledger Oracle",
    version = "7.7.7",
    features = new[]
    {
        "Real-time Ledger Synchronization",
        "APO State Management (VISIBLE -> DEPENDABLE -> AVAILABLE -> SPENDABLE)",
        "Multi-Currency Balance Tracking",
        "Reconciliation Engine",
        "Dual-Entry Ledger System",
        "Hold Management",
        "Audit Trail"
    },
    status = "operational"
}));

app.Run();
