using System.CommandLine;
using KoreNet.AccountsOrchestrator.Module.CLI;
using KoreNet.AccountsOrchestrator.Module.Connectors;
using KoreNet.AccountsOrchestrator.Module.Data;
using KoreNet.AccountsOrchestrator.Module.Evidence;
using KoreNet.AccountsOrchestrator.Module.Handlers;
using KoreNet.AccountsOrchestrator.Module.Interfaces;
using KoreNet.AccountsOrchestrator.Module.Models;
using KoreNet.AccountsOrchestrator.Module.Orchestrator;
using KoreNet.AccountsOrchestrator.Module.Services;
using Microsoft.AspNetCore.Server.Kestrel.Core;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Options;
using KoreNet.Common.Persistence;

var builder = WebApplication.CreateBuilder(args);

builder.WebHost.ConfigureKestrel(options =>
{
    options.ListenAnyIP(8081, listenOptions =>
    {
        listenOptions.Protocols = HttpProtocols.Http1AndHttp2;
    });
    options.ListenAnyIP(50051, listenOptions =>
    {
        listenOptions.Protocols = HttpProtocols.Http2;
    });
});

builder.Services.AddGrpc();
builder.Services.AddGrpcReflection();
builder.Services.AddHttpClient();
builder.Services.AddHealthChecks();

builder.Services.Configure<OrchestratorConfig>(builder.Configuration.GetSection("Orchestrator"));
builder.Services.Configure<BankConnectorRegistry>(builder.Configuration.GetSection("BankConnectors"));
builder.Services.Configure<EvidenceIngestionPolicy>(builder.Configuration.GetSection("EvidenceIngestion"));
builder.Services.Configure<LiquidityPoolsPolicy>(builder.Configuration.GetSection("LiquidityPools"));
builder.Services.Configure<BroadcastConfig>(builder.Configuration.GetSection("Broadcast"));
builder.Services.Configure<KoreChainAnchorConfig>(builder.Configuration.GetSection("KoreChainAnchor"));

// Database configuration - uses Azure PostgreSQL for persistent bank case storage
var connectionString = builder.Configuration.GetConnectionString("AccountsOrchestratorDb") 
    ?? builder.Configuration["Database:ConnectionString"]
    ?? Environment.GetEnvironmentVariable("ACCOUNTS_ORCHESTRATOR_DB_CONNECTION_STRING");

if (!string.IsNullOrEmpty(connectionString))
{
    builder.Services.AddDbContext<AccountsOrchestratorDbContext>(options =>
        options.UseKoreDb(connectionString, builder.Configuration, npgsql: npgsqlOptions =>
        {
            npgsqlOptions.EnableRetryOnFailure(
                maxRetryCount: 5,
                maxRetryDelay: TimeSpan.FromSeconds(30),
                errorCodesToAdd: null);
        }, sqlserver: npgsqlOptions =>
        {
            npgsqlOptions.EnableRetryOnFailure(
                maxRetryCount: 5,
                maxRetryDelay: TimeSpan.FromSeconds(30),
                errorNumbersToAdd: null);
        }));
    
    // Use database-backed repository for persistent storage
    builder.Services.AddScoped<IBankCaseRepository, DbBankCaseRepository>();
    builder.Logging.AddConsole().SetMinimumLevel(LogLevel.Information);
    Console.WriteLine("Using PostgreSQL database backend for bank case storage");
}
else
{
    throw new InvalidOperationException("FATAL: No database connection string configured. Refusing to start with in-memory storage. Set PostgresConnection or ConnectionStrings__KoreNetDb.");
}

builder.Services.AddSingleton<IParallelWorkerPool, ParallelWorkerPool>();

builder.Services.AddScoped<IAuthorityModelService, AuthorityModelService>();
builder.Services.AddScoped<IKycGatingService, KycGatingService>();
// Celestial Quantum IMAX Cinematic Totality Grandmaster LICK Authentication
builder.Services.AddScoped<ILickSigningService, CelestialQuantumLickService>();
builder.Services.AddScoped<CelestialQuantumLickService>();

// Universal Visibility (UV) Service - all modes: Universal, Sovereign, Quantum, Celestial
builder.Services.AddScoped<IUniversalVisibilityService, UniversalVisibilityService>();

// Omniversal OmniVision - complete visibility across all layers
builder.Services.AddScoped<IOmniversalOmniVisionService, OmniversalOmniVisionService>();

builder.Services.AddScoped<IHumanAckService, HumanAckService>();
builder.Services.AddScoped<IUVEventService, UVEventService>();
builder.Services.AddScoped<IBankConnectorService, BankConnectorService>();
builder.Services.AddScoped<IEvidenceIngestionService, EvidenceIngestionService>();
builder.Services.AddScoped<IPackGenerationService, PackGenerationService>();
builder.Services.AddScoped<ILedgerSyncService, LedgerSyncService>();
builder.Services.AddScoped<IBroadcastService, BroadcastService>();
builder.Services.AddScoped<IKoreChainAnchorService, KoreChainAnchorService>();
builder.Services.AddScoped<ICourtesyCommitmentService, CourtesyCommitmentService>();
builder.Services.AddScoped<IFacilityRequestService, FacilityRequestService>();
builder.Services.AddScoped<ILiquidityPoolService, LiquidityPoolService>();
builder.Services.AddScoped<IDeltaProcessor, DeltaProcessor>();

builder.Services.AddScoped<IMT940Parser, MT940Parser>();
builder.Services.AddScoped<ICamt053Parser, Camt053Parser>();

builder.Services.AddScoped<IPhase0CapabilityProofHandler, Phase0CapabilityProofHandler>();
builder.Services.AddScoped<IPhase1ProfileLinkHandler, Phase1ProfileLinkHandler>();
builder.Services.AddScoped<IPhase2AccountPlanHandler, Phase2AccountPlanHandler>();
builder.Services.AddScoped<IPhase3PackGenerationHandler, Phase3PackGenerationHandler>();
builder.Services.AddScoped<IPhase4LickHumanAckHandler, Phase4LickHumanAckHandler>();
builder.Services.AddScoped<IPhase5SubmissionHandler, Phase5SubmissionHandler>();
builder.Services.AddScoped<IPhase6BankConfirmationIngestHandler, Phase6BankConfirmationIngestHandler>();
builder.Services.AddScoped<IPhase7CustomerFacingVerificationHandler, Phase7CustomerFacingVerificationHandler>();
builder.Services.AddScoped<IPhase8CourtesyDepositCommitmentsHandler, Phase8CourtesyDepositCommitmentsHandler>();
builder.Services.AddScoped<IPhase9CreditFacilitiesHandler, Phase9CreditFacilitiesHandler>();
builder.Services.AddScoped<IPhase10LiquidityPoolsHandler, Phase10LiquidityPoolsHandler>();
builder.Services.AddScoped<IPhase11LedgerSyncHandler, Phase11LedgerSyncHandler>();
builder.Services.AddScoped<IPhase12KoreChainAnchoringHandler, Phase12KoreChainAnchoringHandler>();

builder.Services.AddScoped<IAccountsOrchestrator, AccountsOrchestrator>();

var app = builder.Build();

// Apply pending migrations on startup (if database is configured)
if (!string.IsNullOrEmpty(connectionString))
{
    try
    {
        using var scope = app.Services.CreateScope();
        var dbContext = scope.ServiceProvider.GetRequiredService<AccountsOrchestratorDbContext>();
        await dbContext.Database.MigrateAsync();
        var startupLogger = scope.ServiceProvider.GetRequiredService<ILoggerFactory>().CreateLogger("AccountsOrchestrator.Startup");
        startupLogger.LogInformation("AccountsOrchestrator database migrations applied successfully");
    }
    catch (Exception ex)
    {
        var startupLogger = app.Services.GetRequiredService<ILoggerFactory>().CreateLogger("AccountsOrchestrator.Startup");
        startupLogger.LogWarning(ex, "Error applying database migrations - attempting to ensure database is created");
        
        // Fallback: try to create the database if migrations fail
        try
        {
            using var scope = app.Services.CreateScope();
            var dbContext = scope.ServiceProvider.GetRequiredService<AccountsOrchestratorDbContext>();
            await dbContext.Database.EnsureCreatedAsync();
            startupLogger.LogInformation("AccountsOrchestrator database created successfully");
        }
        catch (Exception createEx)
        {
            startupLogger.LogError(createEx, "Failed to create database - bank cases will not be persisted");
        }
    }
}

app.MapHealthChecks("/health");

if (app.Environment.IsDevelopment())
{
    app.MapGrpcReflectionService();
}

if (args.Length > 0 && args[0] == "banks")
{
    var serviceProvider = app.Services;
    var rootCommand = new RootCommand("KoreNet Accounts Orchestrator CLI");
    rootCommand.AddCommand(BanksCommand.CreateCommand(serviceProvider));
    
    await rootCommand.InvokeAsync(args);
    return;
}

app.Logger.LogInformation("KoreNet Accounts Orchestrator Module starting on ports 8081 (HTTP) and 50051 (gRPC)");

await app.RunAsync();
