using Azure.Messaging.ServiceBus;
using Common.Fabric;
using Common.Fabric.Security;
using EternalDragon.Module.Data;
using EternalDragon.Module.Services;
using Microsoft.EntityFrameworkCore;

var builder = WebApplication.CreateBuilder(args);

builder.Services.AddCommonFabric(builder.Configuration);
builder.Services.AddControllers();
builder.Services.AddEndpointsApiExplorer();

// Database
builder.Services.AddDbContext<EternalDragonDbContext>(options =>
{
    var connectionString =
        builder.Configuration.GetConnectionString("EternalDragonDb")
        ?? Environment.GetEnvironmentVariable("ETERNAL_DRAGON_DB_CONNECTION_STRING")
        ?? throw new InvalidOperationException(
            "[ETERNAL DRAGON] EternalDragonDb connection string is required. " +
            "Set ConnectionStrings:EternalDragonDb or ETERNAL_DRAGON_DB_CONNECTION_STRING.");
    options.UseNpgsql(connectionString);
});

// Azure Service Bus
var sbConnection = builder.Configuration["ServiceBus:ConnectionString"]
    ?? Environment.GetEnvironmentVariable("SERVICEBUS_CONNECTION_STRING")
    ?? throw new InvalidOperationException("SERVICEBUS_CONNECTION_STRING is required.");

var sbClient = new ServiceBusClient(sbConnection);
builder.Services.AddSingleton(sbClient);
builder.Services.AddSingleton(_ => sbClient.CreateSender("korenet-continuity-events"));

// Custodian RSA signing via Key Vault (LICK ILICKKeyService)
builder.Services.AddScoped<ILICKKeyService, LICKKeyService>();
builder.Services.AddScoped<ICustodianSigningService, CustodianSigningService>();

// Services
builder.Services.AddScoped<IChronicleService, ChronicleService>();
builder.Services.AddScoped<IDoctrineService, DoctrineService>();

builder.Services.AddHealthChecks()
    .AddDbContextCheck<EternalDragonDbContext>("eternal-dragon-db");

var app = builder.Build();

app.UseRouting();
app.MapControllers();
app.MapHealthChecks("/health");
app.MapHealthChecks("/health/ready");
app.MapHealthChecks("/health/live");

app.MapGet("/", () => Results.Ok(new
{
    Service = "EternalDragon.Module",
    Version = "1.0.0",
    Doctrine = "Civilization must outlive cycles of collapse.",
    Modules = new[] { "ChronicleStore", "DoctrineEngine", "CustodianRegistry" }
}));

app.Run();
