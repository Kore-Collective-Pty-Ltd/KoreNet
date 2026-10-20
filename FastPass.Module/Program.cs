using Azure.Messaging.ServiceBus;
using FastPass.Module.Data;
using FastPass.Module.Security;
using FastPass.Module.Services;
using Microsoft.EntityFrameworkCore;
using KoreNet.Common.Persistence;

var builder = WebApplication.CreateBuilder(args);

builder.Services.AddControllers();
builder.Services.AddEndpointsApiExplorer();

// Database
builder.Services.AddDbContext<FastPassDbContext>(options =>
{
    var connectionString =
        builder.Configuration.GetConnectionString("FastPassDb")
        ?? Environment.GetEnvironmentVariable("FASTPASS_DB_CONNECTION_STRING")
        ?? throw new InvalidOperationException(
            "[FASTPASS] FastPassDb connection string is required. " +
            "Set ConnectionStrings:FastPassDb or FASTPASS_DB_CONNECTION_STRING.");
    options.UseKoreDb(connectionString, builder.Configuration);
});

// Azure Service Bus
var sbConnection = builder.Configuration["ServiceBus:ConnectionString"]
    ?? Environment.GetEnvironmentVariable("SERVICEBUS_CONNECTION_STRING")
    ?? throw new InvalidOperationException("SERVICEBUS_CONNECTION_STRING is required.");

var sbClient = new ServiceBusClient(sbConnection);
builder.Services.AddSingleton(sbClient);
// Primary sender: transit events; SettlementService also uses for error topic
builder.Services.AddSingleton(_ => sbClient.CreateSender("korenet-transit-events"));

// Services
builder.Services.AddScoped<ISettlementService, SettlementService>();

builder.Services.AddHealthChecks()
    .AddDbContextCheck<FastPassDbContext>("fastpass-db");

var app = builder.Build();

app.UseRouting();
app.UseMiddleware<ApiKeyMiddleware>();
app.MapControllers();
app.MapHealthChecks("/health");
app.MapHealthChecks("/health/ready");
app.MapHealthChecks("/health/live");

app.MapGet("/", () => Results.Ok(new
{
    Service = "FastPass.Module",
    Version = "1.0.0",
    Doctrine = "Every satoshi moves with treaty authority and audit proof.",
    StateMachine = new[]
    {
        "SUBMITTED", "TREATY_VALIDATED", "LIQUIDITY_RESERVED",
        "RAIL_SELECTED", "OPERATOR_GATE", "IN_TRANSIT", "CONFIRMED", "FINAL", "FAILED"
    }
}));

app.Run();
