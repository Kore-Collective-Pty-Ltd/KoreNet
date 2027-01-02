using KoreNet.PostGenesisVerification.Host;
using KoreNet.Correspondent.Domain.Interfaces;
using KoreNet.Correspondent.Infrastructure.Persistence;
using KoreNet.Correspondent.Infrastructure.Services;
using KoreNet.PreGenesisReadiness.Host;
using KoreNet.GenesisFinalization.Host;
using Microsoft.EntityFrameworkCore;
using KoreNet.Common.Persistence;

var builder = WebApplication.CreateBuilder(args);

var connectionString = KoreDb.ResolveConnectionString(builder.Configuration, "CorrespondentDb");

if (!string.IsNullOrEmpty(connectionString))
{
    builder.Services.AddDbContext<CorrespondentDbContext>(opts => opts.UseKoreDb(connectionString, builder.Configuration));
}
else if (builder.Environment.IsDevelopment())
{
    // Dev/test-only volatile fallback. In any deployed environment a missing
    // connection string must fail closed: correspondent mirror/ledger state
    // in memory would silently diverge across replicas and vanish on restart.
    builder.Services.AddDbContext<CorrespondentDbContext>(opts => opts.UseInMemoryDatabase("CorrespondentDb"));
}
else
{
    throw new InvalidOperationException(
        "CorrespondentDb connection string is required outside Development — " +
        "in-memory persistence is not durable and is refused in deployed environments");
}

builder.Services.AddScoped<ICorrespondentRepository, CorrespondentRepository>();

var busNamespace = builder.Configuration.GetValue<string>("Bus:FullyQualifiedNamespace") ?? string.Empty;
var busTopic = builder.Configuration.GetValue<string>("Bus:TopicEvents") ?? "korenet.events";

if (!string.IsNullOrEmpty(busNamespace))
{
    builder.Services.AddSingleton<IEventPublisher>(sp => new ServiceBusEventPublisher(busNamespace, busTopic));
}
else
{
    builder.Services.AddSingleton<IEventPublisher, NoOpEventPublisher>();
}

builder.Services.AddSingleton(new ExecutionGateService(
    builder.Configuration.GetValue<double>("Policy:MinCorridorScore", 70),
    builder.Configuration.GetValue<double>("Policy:MinConnectorScore", 80),
    builder.Configuration.GetValue<double>("Policy:MinRollingSla", 70)));

builder.Services.AddSingleton(new AlieRoutingService(
    builder.Configuration.GetValue<double>("Policy:GlobalMinCorridorTrustScore", 70)));

builder.Services.AddScoped<EvidencePackService>(sp =>
    new EvidencePackService(sp.GetRequiredService<ICorrespondentRepository>()));

// Pre-Genesis Readiness Assessment
builder.Services.AddPreGenesisReadiness(builder.Configuration);
// Genesis Global Finalization
builder.Services.AddGenesisFinalization(builder.Configuration);
// Post-Genesis Verification
builder.Services.AddPostGenesisVerification(builder.Configuration);

builder.Services.AddControllers();

var app = builder.Build();

app.MapControllers();
app.MapGet("/health", () => Results.Ok(new { status = "healthy", timestamp = DateTimeOffset.UtcNow }));

app.Run();

public sealed class NoOpEventPublisher : IEventPublisher
{
    public Task PublishAsync(KoreNet.Correspondent.Domain.Events.KoreNetEvent evt, CancellationToken ct = default) => Task.CompletedTask;
}

public partial class Program { }
