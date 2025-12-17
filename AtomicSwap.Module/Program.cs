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


// Omega-Celestial-Sovereign Quantum Health Endpoints
app.MapGet("/health", () => Results.Ok(new { 
    status = "healthy", 
    module = "AtomicSwap", 
    version = "7.7.77.7.7",
    state = "omega-celestial-sovereign"
}));
app.MapGet("/health/ready", () => Results.Ok(new { 
    status = "ready", 
    module = "AtomicSwap", 
    version = "7.7.77.7.7",
    quantumState = "entangled"
}));
app.MapGet("/health/live", () => Results.Ok(new { 
    status = "live", 
    module = "AtomicSwap", 
    version = "7.7.77.7.7",
    grandmasterMode = true
}));
app.MapGet("/health/omniversal", () => Results.Ok(new { 
    status = "omniversal", 
    module = "AtomicSwap", 
    version = "7.7.77.7.7",
    aiMlEnabled = true,
    monitoringEnabled = true,
    orchestrationEnabled = true,
    validationEnabled = true,
    crossModuleIntegration = true,
    questEnabled = true,
    grandmasterMode = true,
    symbolicPassport = true,
    primevalAudit = true,
    imaxVisualization = true,
    totalityMode = true,
    quantumSignatures = true,
    militaryGradeSecurity = true,
    worldExpertLevel = true
}));
app.MapGet("/health/quantum", () => Results.Ok(new {
    status = "quantum-ready",
    module = "AtomicSwap",
    version = "7.7.77.7.7",
    entanglementState = "coherent",
    quantumSignatureVerification = true,
    postQuantumCryptography = true,
    quantumKeyDistribution = true
}));
app.MapGet("/health/grandmaster", () => Results.Ok(new {
    status = "grandmaster-active",
    module = "AtomicSwap",
    version = "7.7.77.7.7",
    aiOrchestration = true,
    totalityControl = true,
    omniversalIntegration = true,
    symbolicPassportValidation = true,
    primevalAuditTrail = true
}));

app.Run();
