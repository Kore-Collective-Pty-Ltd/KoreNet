using Azure.Messaging.ServiceBus;
using FastPass.Module.Services;
using Fabric.Data;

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
// Primary sender: transit events; SettlementService also uses for error topic
builder.Services.AddSingleton(_ => sbClient.CreateSender("korenet-transit-events"));

// Eternal Gateway treaty authority — fail-closed enforcement on submit.
var eternalGatewayUrl = Environment.GetEnvironmentVariable("ETERNAL_GATEWAY_BASE_URL")
    ?? builder.Configuration["EternalGateway:BaseUrl"]
    ?? Environment.GetEnvironmentVariable("ETERNAL_GATEWAY_URL")
    ?? "http://eternal-gateway.korenet.svc.cluster.local";
builder.Services.AddHttpClient<ITreatyAuthority, TreatyAuthorityClient>(c =>
{
    c.BaseAddress = new Uri(eternalGatewayUrl.TrimEnd('/') + "/");
    c.Timeout = TimeSpan.FromSeconds(15);
});

// Services
builder.Services.AddScoped<ISettlementService, SettlementService>();

builder.Services.AddHealthChecks()
    .AddDbContextCheck<Fabric.Data.Data.FabricDbContext>("fastpass-db");

var app = builder.Build();

app.UseRouting();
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
