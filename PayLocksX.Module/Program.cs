using Common.Fabric;
using Fabric.Data;
using KoreNet.Messaging.Extensions;
using PayLocksX.Module.Services;
using Common.Fabric.Messaging;

var builder = WebApplication.CreateBuilder(args);

builder.Services.AddCommonFabric(builder.Configuration);
// KoreID-enforcement Stage 1 - Warn (non-breaking): logs any event-bus publish lacking its own
// KoreID or a sender/predecessor KoreID but still emits. Advance to Enforce per
// docs/runbooks/koreid-enforcement-rollout.md once lineage coverage is 100%.
builder.Services.AddKoreIdEnforcement(Common.Fabric.Messaging.KoreIdEnforcementMode.Warn, requirePredecessor: true);

// KoreNet.Messaging event bus (Azure Service Bus) — required by
// PayLocksXService / PayLocksXUetrSearchService for lifecycle event publish.
// Registration is lazy: ServiceBusEventBus is only constructed when
// IEventPublisher is first resolved.
builder.Services.AddKoreNetServiceBusOnly(builder.Configuration);

builder.Services.AddControllers();
builder.Services.AddEndpointsApiExplorer();
builder.Services.AddSwaggerGen(c =>
{
    var xmlFile = $"{System.Reflection.Assembly.GetExecutingAssembly().GetName().Name}.xml";
    var xmlPath = Path.Combine(AppContext.BaseDirectory, xmlFile);
    if (File.Exists(xmlPath))
    {
        c.IncludeXmlComments(xmlPath, includeControllerXmlComments: true);
    }
});

builder.Services.AddHealthChecks();
builder.Services.AddHttpClient();

// FabricDbContext is required by PayLocksXService. Registered only when a
// FabricDb connection string resolves — hosts without one keep the module
// running for health/swagger while lock operations fail closed at resolve
// time rather than at container start.
if (Fabric.Data.DependencyInjection.ResolveFabricDbConnectionString(builder.Configuration, "sqlserver") is not null)
{
    builder.Services.AddFabricData(builder.Configuration);
    builder.Services.AddScoped<IPayLocksXService, PayLocksXService>();
}
builder.Services.AddScoped<IPayLocksXUetrSearchService, PayLocksXUetrSearchService>();

var app = builder.Build();

app.UseSwagger();
app.UseSwaggerUI();
app.UseRouting();
app.UseAuthorization();
app.MapControllers();
app.MapHealthChecks("/health");
app.MapHealthChecks("/health/live");
app.MapHealthChecks("/health/ready");
app.MapGet("/", () => Results.Redirect("/swagger"));

app.Run();
