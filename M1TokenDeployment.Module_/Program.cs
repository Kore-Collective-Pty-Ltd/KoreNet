using Common.Fabric.Messaging;
using M1TokenDeployment.Module.Services;
using Common.Fabric;
using Common.Fabric.Security;
using Common.Fabric.Audit;
using Microsoft.AspNetCore.Mvc;

var builder = WebApplication.CreateBuilder(args);

builder.Services.AddCommonFabric(builder.Configuration);
builder.Services.AddGrpc();
builder.Services.AddGrpcReflection();
builder.Services.AddControllers();
builder.Services.AddHealthChecks();
builder.Services.AddEndpointsApiExplorer();
builder.Services.AddSwaggerGen(c =>
{
    var xmlFile = $"{System.Reflection.Assembly.GetExecutingAssembly().GetName().Name}.xml";
    var xmlPath = Path.Combine(AppContext.BaseDirectory, xmlFile);
    if (File.Exists(xmlPath)) c.IncludeXmlComments(xmlPath, includeControllerXmlComments: true);
});

builder.Services.AddScoped<IM1TokenDeploymentService, M1TokenDeploymentService>();
builder.Services.AddScoped<M1TokenDeploymentGrpcService>();

builder.WebHost.ConfigureKestrel(options =>
{
    options.ListenAnyIP(8080, lo => lo.Protocols = Microsoft.AspNetCore.Server.Kestrel.Core.HttpProtocols.Http1);
    options.ListenAnyIP(50051, lo => lo.Protocols = Microsoft.AspNetCore.Server.Kestrel.Core.HttpProtocols.Http2);
});

// Fail fast at container-build time if AddCommonFabric's canonical
// IMessageBus or IKoreEventHubPublisher registrations have been shadowed
// by a later AddSingleton/AddScoped, or if a pre-AddCommonFabric
// IMessageBus pre-registration silently no-op'd the EventHub mirroring
// decorator (the class of bug fixed in PR #4431/#4462/#4466). Runs once
// at startup - zero cost in the hot path.
// KoreID-enforcement rollout Stage 1 - Warn (non-breaking): logs any publish lacking a
// KoreID or sender/predecessor KoreID but still emits. Guarantees every event-bus message
// carries its own KoreID + the sender's KoreID (lineage predecessor). Advance to Enforce
// per docs/runbooks/koreid-enforcement-rollout.md once coverage is 100%.
builder.Services.AddKoreIdEnforcement(Common.Fabric.Messaging.KoreIdEnforcementMode.Warn, requirePredecessor: true);
builder.Services.ValidateCommonFabricMessaging();

var app = builder.Build();

app.UseSwagger();
app.UseSwaggerUI();
app.UseHttpsRedirection();
app.UseAuthorization();
app.MapControllers();

app.MapGrpcReflectionService();
app.MapGrpcService<M1TokenDeploymentGrpcService>();

app.MapGet("/", () => new
{
    service = "M1TokenDeployment",
    version = "7.7.7",
    description = "M1 Token Deployment Lifecycle - Ethereum Mainnet (request surface only)",
    declared_deployment_flow = new[]
    {
        "1. Commander Deploys M1 Token Contract",
        "2. Contract Verified on Etherscan",
        "3. Operator Configures Metadata (Alchemy, 0xSplits, Uniswap)",
        "4. 2-of-3 Gnosis Safe Created (Commander, Operator, Treasurer)",
        "5. Token Ownership Transferred to Safe",
        "6. Uniswap V3 Pool Created + Liquidity Added",
        "7. Transaction Simulated via Tenderly",
        "8. Test Swap Executed",
        "9. Handover Package Generated for Commander"
    },
    declared_uniswap_defaults = new
    {
        tokenB = "USDC (0xA0b86991c6218b36c1d19D4a2e9Eb0cE3606eB48)",
        feeTier = "0.3%",
        initialPrice = "1 M1 = 0.01 USDC",
        liquidity = "10,000 USDC / 1,000,000 M1"
    },
    declared_gnosis_safe = new { threshold = "2-of-3", roles = new[] { "Commander", "Operator", "Treasurer" } },
    grpcEnabled = true,
    onChainExecutionState = "UNCONFIGURED",
    productionReady = false,
    evidence_basis = "declared_* fields are static configuration intent, not executed steps; no EVM signer or JSON-RPC transport is registered, so every on-chain operation fails closed"
});

app.MapGet("/health", () => Results.Ok(new { status = "healthy", module = "M1TokenDeployment", version = "7.7.7", evidence_basis = "process is serving HTTP; no chain or downstream dependency is probed" }));
app.MapGet("/health/ready", () => Results.Ok(new { status = "ready", module = "M1TokenDeployment", version = "7.7.7", ethereum = "UNCONFIGURED", evidence_basis = "process is accepting requests; no Ethereum JSON-RPC client is registered so chain connectivity is not probed" }));
app.MapGet("/health/live", () => Results.Ok(new { status = "live", module = "M1TokenDeployment", version = "7.7.7", nethereum = false, evidence_basis = "Nethereum is referenced in the csproj but no Web3 client is constructed or used by this service" }));

app.MapGet("/health/lick", async (HttpContext context, [FromServices] ILickSigner? lickSigner, [FromServices] IAuditTrail? auditTrail) =>
{
    var traceId = $"TRACE-{DateTime.UtcNow:yyyyMMddHHmmssffff}";
    var timestamp = context.Request.Headers["x-lick-ts"].FirstOrDefault();
    var signature = context.Request.Headers["x-lick-sig"].FirstOrDefault();
    var lickVariant = context.Request.Headers["x-lick-variant"].FirstOrDefault() ?? "standard";
    context.Response.Headers["x-sentinel-trace"] = traceId;

    var isAuthenticated = false;
    var authMessage = "LICK authentication required";

    if (!string.IsNullOrEmpty(signature) && !string.IsNullOrEmpty(timestamp) && lickSigner != null)
    {
        if (long.TryParse(timestamp, out var ts))
        {
            isAuthenticated = lickSigner.Verify(string.Empty, ts, signature);
            authMessage = isAuthenticated ? "LICK signature verified" : "Invalid LICK signature";
            if (auditTrail != null)
                await auditTrail.LogAsync(isAuthenticated ? "LickAuthSuccess" : "LickAuthFailed", new { module = "M1TokenDeployment", traceId, lickVariant, timestamp = ts });
        }
        else authMessage = "Invalid timestamp format";
    }

    return Results.Ok(new { status = isAuthenticated ? "lick-authenticated" : "lick-capabilities", authenticated = isAuthenticated, authMessage, traceId, module = "M1TokenDeployment", version = "7.7.7", lickVariant });
});

app.Run();
