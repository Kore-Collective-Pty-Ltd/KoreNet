using System.CommandLine;
using KoreNet.AccountsOrchestrator.Module.CLI;
using KoreNet.AccountsOrchestrator.Module.Connectors;
using KoreNet.AccountsOrchestrator.Module.Evidence;
using KoreNet.AccountsOrchestrator.Module.Handlers;
using KoreNet.AccountsOrchestrator.Module.Interfaces;
using KoreNet.AccountsOrchestrator.Module.Models;
using KoreNet.AccountsOrchestrator.Module.Orchestrator;
using KoreNet.AccountsOrchestrator.Module.Services;
using Microsoft.AspNetCore.Server.Kestrel.Core;
using Microsoft.Extensions.Options;

var builder = WebApplication.CreateBuilder(args);

builder.WebHost.ConfigureKestrel(options =>
{
    options.ListenLocalhost(5010, listenOptions =>
    {
        listenOptions.Protocols = HttpProtocols.Http1AndHttp2;
    });
    options.ListenLocalhost(50051, listenOptions =>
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

builder.Services.AddSingleton<IBankCaseRepository, BankCaseRepository>();
builder.Services.AddSingleton<IParallelWorkerPool, ParallelWorkerPool>();

builder.Services.AddScoped<IAuthorityModelService, AuthorityModelService>();
builder.Services.AddScoped<IKycGatingService, KycGatingService>();
builder.Services.AddScoped<ILickSigningService, LickSigningService>();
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

app.Logger.LogInformation("KoreNet Accounts Orchestrator Module starting on ports 5010 (HTTP) and 50051 (gRPC)");

await app.RunAsync();
