using KoreNet.PostGenesisVerification.Host;
using KoreNet.Correspondent.Domain.Interfaces;
using KoreNet.Correspondent.Infrastructure.Persistence;
using KoreNet.Correspondent.Infrastructure.Services;
using KoreNet.PreGenesisReadiness.Host;
using KoreNet.GenesisFinalization.Host;
using Microsoft.EntityFrameworkCore;
using KoreNet.Common.Persistence;

var builder = WebApplication.CreateBuilder(args);

var connectionString = builder.Configuration.GetValue<string>("Data:PostgresConnectionString");

if (!string.IsNullOrEmpty(connectionString))
{
    builder.Services.AddDbContext<CorrespondentDbContext>(opts => opts.UseKoreDb(connectionString, builder.Configuration));
}
else
{
    builder.Services.AddDbContext<CorrespondentDbContext>(opts => opts.UseInMemoryDatabase("CorrespondentDb"));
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
