using KoreNet.PostGenesisVerification.Host;
using Common.Fabric.Services.LedgerAssertion;
using KoreNet.PreGenesisReadiness.Host;
using KoreNet.GenesisFinalization.Host;
using Microsoft.AspNetCore.Builder;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;

var builder = WebApplication.CreateBuilder(args);

builder.Services.AddControllers();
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

builder.Services.AddHealthChecks();

// Register SentinelEnforcementService
builder.Services.AddScoped<SentinelEnforcementService>();

if (HasDatabaseForGenesis(builder.Configuration))
{
    // Pre-Genesis Readiness Assessment
    builder.Services.AddPreGenesisReadiness(builder.Configuration);
    // Genesis Global Finalization
    builder.Services.AddGenesisFinalization(builder.Configuration);
    // Post-Genesis Verification
    builder.Services.AddPostGenesisVerification(builder.Configuration);
}

var app = builder.Build();

app.UseSwagger();
app.UseSwaggerUI();
app.MapControllers();
app.MapHealthChecks("/health");
app.MapHealthChecks("/health/live");
app.MapHealthChecks("/health/ready");

app.Run();

static bool HasDatabaseForGenesis(IConfiguration configuration) =>
    HasConnection(configuration, "ReadinessDb")
    || HasConnection(configuration, "DefaultConnection")
    || HasConnection(configuration, "FabricDb")
    || HasConnection(configuration, "KoreNetDb")
    || HasConnection(configuration, "FabricSqlDb")
    || HasConnection(configuration, "Postgres")
    || !string.IsNullOrWhiteSpace(configuration.GetValue<string>("Data:PostgresConnectionString"))
    || !string.IsNullOrWhiteSpace(configuration["KORENET_SQL_CONNECTION_STRING"])
    || !string.IsNullOrWhiteSpace(configuration["AZURE_SQL_CONNECTION_STRING"])
    || !string.IsNullOrWhiteSpace(configuration["POSTGRES_CONNECTION_STRING"]);

static bool HasConnection(IConfiguration configuration, string name) =>
    !string.IsNullOrWhiteSpace(configuration.GetConnectionString(name));
