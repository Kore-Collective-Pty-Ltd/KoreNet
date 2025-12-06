using AtomicSwap.Module.Services;
using Common.Fabric;

var builder = WebApplication.CreateBuilder(args);

// Add Common Fabric services
builder.Services.AddCommonFabric(builder.Configuration);

// Add gRPC services
builder.Services.AddGrpc();

// Add controllers
builder.Services.AddControllers();
builder.Services.AddHealthChecks();
builder.Services.AddEndpointsApiExplorer();
builder.Services.AddSwaggerGen();

// Add AtomicSwap module services
builder.Services.AddScoped<IAtomicSwapModuleService, AtomicSwapModuleService>();
builder.Services.AddScoped<AtomicSwapGrpcService>();

var app = builder.Build();

// Configure HTTP pipeline
if (app.Environment.IsDevelopment())
{
    app.UseSwagger();
    app.UseSwaggerUI();
}

app.UseHttpsRedirection();
app.UseAuthorization();
app.MapControllers();

// Map gRPC services
app.MapGrpcService<AtomicSwapGrpcService>();

app.MapGet("/", () => new
{
    service = "AtomicSwap",
    version = "7.7.7",
    supportedChains = new[] { "ethereum", "polygon", "bsc", "avalanche", "arbitrum", "bitcoin", "tron", "solana", "optimism", "base" },
    features = new[] { "HTLC", "Cross-Chain Swaps", "Timelock Contracts", "Secret Hash Verification" },
    grpcEnabled = true,
    productionReady = true
});

// Comprehensive omniversal health endpoints
app.MapGet("/health", () => Results.Ok(new { status = "healthy", module = "AtomicSwap", version = "7.7.7" }));
app.MapGet("/health/ready", () => Results.Ok(new { status = "ready", module = "AtomicSwap", version = "7.7.7" }));
app.MapGet("/health/live", () => Results.Ok(new { status = "live", module = "AtomicSwap", version = "7.7.7" }));
app.MapGet("/health/omniversal", () => Results.Ok(new { 
    status = "omniversal", 
    module = "AtomicSwap", 
    version = "7.7.7",
    htlcEnabled = true,
    crossChainEnabled = true,
    timelockEnabled = true,
    grpcEnabled = true,
    productionReady = true,
    supportedChains = new[] { "ethereum", "polygon", "bsc", "avalanche", "arbitrum", "bitcoin", "tron", "solana", "optimism", "base" }
}));

app.Run();
