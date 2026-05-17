using Azure.Messaging.ServiceBus;
using EternalGateway.Module.Data;
using EternalGateway.Module.Middleware;
using EternalGateway.Module.Services;
using Microsoft.EntityFrameworkCore;

var builder = WebApplication.CreateBuilder(args);

builder.Services.AddControllers();
builder.Services.AddEndpointsApiExplorer();

// Database
builder.Services.AddDbContext<EternalGatewayDbContext>(options =>
{
    var connectionString =
        builder.Configuration.GetConnectionString("EternalGatewayDb")
        ?? Environment.GetEnvironmentVariable("ETERNAL_GATEWAY_DB_CONNECTION_STRING")
        ?? throw new InvalidOperationException(
            "[ETERNAL GATEWAY] EternalGatewayDb connection string is required. " +
            "Set ConnectionStrings:EternalGatewayDb or ETERNAL_GATEWAY_DB_CONNECTION_STRING.");
    options.UseNpgsql(connectionString);
});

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
    .AddDbContextCheck<EternalGatewayDbContext>("eternal-gateway-db");

var app = builder.Build();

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
