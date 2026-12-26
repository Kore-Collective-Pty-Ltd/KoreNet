using Azure.Messaging.ServiceBus;
using EternalGateway.Module.Middleware;
using EternalGateway.Module.Services;
using Fabric.Data;
using Microsoft.EntityFrameworkCore;

var builder = WebApplication.CreateBuilder(args);

builder.Services.AddControllers();
builder.Services.AddEndpointsApiExplorer();

// Persistence — all data access via the Fabric data layer (SQL Server).
// Connection resolves via ConnectionStrings:FabricDb / FABRIC_DB_CONNECTION_STRING /
// AZURE_SQL_CONNECTION_STRING.
builder.Services.AddFabricData(builder.Configuration);

// Azure Service Bus
var sbConnection = builder.Configuration["ServiceBus:ConnectionString"]
    ?? Environment.GetEnvironmentVariable("SERVICEBUS_CONNECTION_STRING")
    ?? throw new InvalidOperationException("SERVICEBUS_CONNECTION_STRING is required.");

var sbClient = new ServiceBusClient(sbConnection);
builder.Services.AddSingleton(sbClient);
builder.Services.AddSingleton(_ => sbClient.CreateSender("korenet-treaty-events"));

// Services
builder.Services.AddScoped<ITreatyRegistryService, TreatyRegistryService>();
builder.Services.AddScoped<IProductRegistryService, ProductRegistryService>();

builder.Services.AddHealthChecks()
    .AddDbContextCheck<Fabric.Data.Data.FabricDbContext>("eternal-gateway-db");

var app = builder.Build();

// Startup migration convoy fix (mirrors KoreNet.API): schema application is
// owned out-of-band by the additive, idempotent SQL runner. Startup does NOT
// migrate by default; the gate exists only for deliberately controlled,
// one-instance migration runs (e.g. a fresh database).
var startupMigrationsEnabled = string.Equals(
    Environment.GetEnvironmentVariable("KORENET_STARTUP_MIGRATIONS"),
    "true",
    StringComparison.OrdinalIgnoreCase);
if (startupMigrationsEnabled)
{
    try
    {
        using var scope = app.Services.CreateScope();
        var db = scope.ServiceProvider.GetRequiredService<Fabric.Data.Data.FabricDbContext>();
        await db.Database.MigrateAsync();
        app.Logger.LogInformation("Startup EF migrations applied (KORENET_STARTUP_MIGRATIONS=true).");
    }
    catch (Exception migrationEx)
    {
        app.Logger.LogError(migrationEx,
            "Startup EF migration failed; schema is owned out-of-band by the idempotent SQL runner.");
    }
}
else
{
    app.Logger.LogInformation(
        "Startup EF migrations skipped. Set KORENET_STARTUP_MIGRATIONS=true on one controlled instance to run them.");
}

app.UseRouting();
app.UseMiddleware<TreatyValidationMiddleware>();
app.MapControllers();
app.MapHealthChecks("/health");
app.MapHealthChecks("/health/ready");
app.MapHealthChecks("/health/live");

app.MapGet("/", () => Results.Ok(new
{
    Service = "EternalGateway.Module",
    Version = "1.0.0",
    Doctrine = "No sovereign shall transact without a treaty.",
    Modules = new[] { "TreatyRegistry", "ConstitutionalCompatibilityValidator", "SovereignIdentityBroker" }
}));

app.Run();
