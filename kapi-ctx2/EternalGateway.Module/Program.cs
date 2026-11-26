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

builder.Services.AddHealthChecks()
    .AddDbContextCheck<Fabric.Data.Data.FabricDbContext>("eternal-gateway-db");

var app = builder.Build();

using (var scope = app.Services.CreateScope())
{
    var db = scope.ServiceProvider.GetRequiredService<Fabric.Data.Data.FabricDbContext>();
    var migrateLogger = scope.ServiceProvider.GetRequiredService<ILoggerFactory>().CreateLogger("EternalGateway.Migrate");
    try
    {
        db.Database.Migrate();
        migrateLogger.LogInformation("Eternal Gateway database migration completed.");
    }
    catch (Exception ex)
    {
        migrateLogger.LogError(ex, "Eternal Gateway database migration failed; continuing startup.");
    }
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
