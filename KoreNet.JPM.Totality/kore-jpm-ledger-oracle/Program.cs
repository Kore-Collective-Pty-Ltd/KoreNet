using Microsoft.AspNetCore.Authentication.JwtBearer;
using Microsoft.IdentityModel.Tokens;
using Microsoft.OpenApi.Models;
using System.Text;
using KoreNet.JPM.LedgerOracle.Services;
using KoreNet.JPM.LedgerOracle.Data;
using Microsoft.EntityFrameworkCore;
using StackExchange.Redis;
using KoreNet.Common.Persistence;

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

var jwtSecret = builder.Configuration["JWT:Secret"] ?? "KoreNet-JPM-Ledger-Oracle-Secret-Key-2024";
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

var connectionString = builder.Configuration.GetConnectionString("LedgerDb")
    ?? KoreDb.ResolveConnectionString(builder.Configuration, "LedgerDb")
    ?? throw new InvalidOperationException(
        "ConnectionStrings:LedgerDb (or KORENET_SQL_CONNECTION_STRING / ConnectionStrings:FabricSqlDb) must be set to Azure SQL Database (managed: *.database.windows.net).");
if (KoreDb.IsSqlServer(KoreDb.Provider(builder.Configuration)))
{
    if (!connectionString.Contains(".database.windows.net", StringComparison.OrdinalIgnoreCase))
        throw new InvalidOperationException(
            "In-cluster/local database endpoints are forbidden; use Azure SQL Database (managed).");
}
else if (!connectionString.Contains(".postgres.database.azure.com", StringComparison.OrdinalIgnoreCase))
{
    throw new InvalidOperationException(
        "In-cluster/local Postgres is forbidden; use Azure Database for PostgreSQL (managed).");
}
builder.Services.AddDbContext<LedgerDbContext>(options =>
    options.UseKoreDb(connectionString, builder.Configuration));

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
