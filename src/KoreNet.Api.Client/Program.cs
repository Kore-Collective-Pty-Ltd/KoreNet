using KoreNet.Api.Client.Models;
using KoreNet.Api.Client.Services;
using KoreNet.Extensions;
using KoreNet.GenesisFinalization.Host;
using KoreNet.PostGenesisVerification.Host;
using KoreNet.PreGenesisReadiness.Host;
using Microsoft.AspNetCore.Diagnostics.HealthChecks;
using Microsoft.Extensions.Diagnostics.HealthChecks;
using Microsoft.Extensions.Options;
using System.Reflection;
using System.Text.Json;
using KoreNet.Api.Client.Configuration;

var executeMode = args.Contains("--execute-lick-extraction", StringComparer.OrdinalIgnoreCase);

var builder = WebApplication.CreateBuilder(args);

builder.Services.AddKoreNetApi(builder.Configuration);
builder.Services.AddLickExtractionClient(builder.Configuration);

if (!executeMode)
{
    builder.Services.AddPreGenesisReadiness(builder.Configuration);
    builder.Services.AddGenesisFinalization(builder.Configuration);
    builder.Services.AddPostGenesisVerification(builder.Configuration);
}

var app = builder.Build();

if (executeMode)
{
    await RunLickExtractionAsync(app.Services);
    return;
}

var assemblyVersion = Assembly.GetExecutingAssembly()
    .GetCustomAttribute<AssemblyInformationalVersionAttribute>()?
    .InformationalVersion ?? "7.7.7";

app.MapGet("/", () => Results.Ok(new
{
    service = "KoreNet.Api.Client",
    status = "operational",
    version = assemblyVersion,
    timestamp = DateTime.UtcNow
}));

app.MapGet("/health/live", () => Results.Ok(new { status = "alive" }));

app.MapHealthChecks("/health", new HealthCheckOptions
{
    ResultStatusCodes =
    {
        [HealthStatus.Healthy] = StatusCodes.Status200OK,
        [HealthStatus.Degraded] = StatusCodes.Status200OK,
        [HealthStatus.Unhealthy] = StatusCodes.Status200OK
    },
    ResponseWriter = async (context, report) =>
    {
        context.Response.ContentType = "application/json";
        var result = JsonSerializer.Serialize(new
        {
            status = report.Status.ToString(),
            checks = report.Entries.Select(e => new
            {
                name = e.Key,
                status = e.Value.Status.ToString(),
                description = e.Value.Description
            }),
            duration = report.TotalDuration
        });
        await context.Response.WriteAsync(result);
    }
});

app.MapGet("/health/ready", () => Results.Ok(new { status = "ready" }));

app.Run();

static async Task RunLickExtractionAsync(IServiceProvider services)
{
    try
    {
        using var scope = services.CreateScope();
        var client = scope.ServiceProvider.GetRequiredService<ILickExtractionClient>();
        var options = scope.ServiceProvider.GetRequiredService<IOptions<LickExtractionClientOptions>>().Value;
        var destination = options.WhitelistEntries.FirstOrDefault(e => e.IsActive)?.Address
            ?? throw new InvalidOperationException("No active whitelist destination configured.");

        var result = await client.InitiateConfiguredUsdtExtractionAsync(
            destination,
            new LickExtractionWhitelistInput
            {
                DestinationLabel = options.WhitelistEntries.First(e => e.IsActive).Label,
                Memo = "LICK sovereign USDT liquidity extraction",
                RequestedBy = Environment.GetEnvironmentVariable("OPERATOR_ID") ?? "korenet-lick-extraction-client"
            });

        var output = new
        {
            success = result.Initiated.Success,
            correlationId = result.CorrelationId,
            trackingId = result.TrackingId,
            vaultId = options.UsdtVaultId,
            amount = options.UsdtExtractionAmount,
            asset = "USDT",
            destinationLabel = options.WhitelistEntries.First(e => e.IsActive).Label,
            initiated = result.Initiated,
            initialStatus = result.InitialStatus,
            walletPayout = result.WalletPayout
        };

        Console.WriteLine(JsonSerializer.Serialize(output, new JsonSerializerOptions { WriteIndented = true }));
        Environment.ExitCode = result.Initiated.Success
            && (!options.EnableLiquidityBridgePayout || result.WalletPayout?.Success == true)
            ? 0
            : 1;
    }
    catch (Exception ex)
    {
        Console.Error.WriteLine(JsonSerializer.Serialize(new { success = false, error = ex.Message, type = ex.GetType().Name }));
        Environment.ExitCode = 1;
    }
}
