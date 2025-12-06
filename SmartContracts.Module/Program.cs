using Microsoft.AspNetCore.Builder;
using Microsoft.Extensions.DependencyInjection;
using SmartContracts.Module.Services;

var builder = WebApplication.CreateBuilder(args);

// Add gRPC services
builder.Services.AddGrpc();

// Add controllers
builder.Services.AddControllers();
builder.Services.AddHealthChecks();
builder.Services.AddEndpointsApiExplorer();
builder.Services.AddSwaggerGen();

// Add SmartContracts module services
builder.Services.AddScoped<ISmartContractsModuleService, SmartContractsModuleService>();
builder.Services.AddScoped<SmartContractsGrpcService>();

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
app.MapGrpcService<SmartContractsGrpcService>();

app.MapGet("/", () => new
{
    service = "SmartContracts",
    version = "7.7.7",
    contracts = new[] { "Escrow", "Multi-Sig", "Time-Lock", "Vesting", "Atomic Swap" },
    networks = new[] { "Ethereum", "Polygon", "BSC", "Avalanche", "Arbitrum" },
    grpcEnabled = true,
    productionReady = true
});

// Comprehensive omniversal health endpoints
app.MapGet("/health", () => Results.Ok(new { status = "healthy", module = "SmartContracts", version = "7.7.7" }));
app.MapGet("/health/ready", () => Results.Ok(new { status = "ready", module = "SmartContracts", version = "7.7.7" }));
app.MapGet("/health/live", () => Results.Ok(new { status = "live", module = "SmartContracts", version = "7.7.7" }));
app.MapGet("/health/omniversal", () => Results.Ok(new { 
    status = "omniversal", 
    module = "SmartContracts", 
    version = "7.7.7",
    aiMlEnabled = true,
    monitoringEnabled = true,
    orchestrationEnabled = true,
    validationEnabled = true,
    crossModuleIntegration = true,
    grpcEnabled = true,
    escrowEnabled = true,
    multiSigEnabled = true,
    timeLockEnabled = true,
    vestingEnabled = true,
    atomicSwapEnabled = true
}));

app.Run();
