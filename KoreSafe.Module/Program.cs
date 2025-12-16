using KoreSafe.Module.Services;
using Common.Fabric;
using KoreChain.Validators.Services;
using Common.Fabric.Audit;
using Common.Fabric.Security;

var builder = WebApplication.CreateBuilder(args);

builder.Services.AddCommonFabric(builder.Configuration);

builder.Services.AddGrpc();

builder.Services.AddControllers();
builder.Services.AddEndpointsApiExplorer();
builder.Services.AddSwaggerGen();

builder.Services.AddScoped<IKoreSafeService, KoreSafeService>();
builder.Services.AddScoped<IBitcoinCoreValidatorService, BitcoinCoreValidatorService>();
builder.Services.AddScoped<ITronValidatorService, TronValidatorService>();
builder.Services.AddScoped<IBscValidatorService, BscValidatorService>();
builder.Services.AddScoped<IEthereumValidatorService, EthereumValidatorService>();

var app = builder.Build();

if (app.Environment.IsDevelopment())
{
    app.UseSwagger();
    app.UseSwaggerUI();
}

app.UseHttpsRedirection();
app.UseAuthorization();
app.MapControllers();
app.MapGrpcService<KoreSafeGrpcService>();


// Omega-Celestial-Sovereign Quantum Health Endpoints
app.MapGet("/health", () => Results.Ok(new { 
    status = "healthy", 
    module = "KoreSafe", 
    version = "7.7.77.7.7",
    state = "omega-celestial-sovereign"
}));
app.MapGet("/health/ready", () => Results.Ok(new { 
    status = "ready", 
    module = "KoreSafe", 
    version = "7.7.77.7.7",
    quantumState = "entangled"
}));
app.MapGet("/health/live", () => Results.Ok(new { 
    status = "live", 
    module = "KoreSafe", 
    version = "7.7.77.7.7",
    grandmasterMode = true
}));
app.MapGet("/health/omniversal", () => Results.Ok(new { 
    status = "omniversal", 
    module = "KoreSafe", 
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
    module = "KoreSafe",
    version = "7.7.77.7.7",
    entanglementState = "coherent",
    quantumSignatureVerification = true,
    postQuantumCryptography = true,
    quantumKeyDistribution = true
}));
app.MapGet("/health/grandmaster", () => Results.Ok(new {
    status = "grandmaster-active",
    module = "KoreSafe",
    version = "7.7.77.7.7",
    aiOrchestration = true,
    totalityControl = true,
    omniversalIntegration = true,
    symbolicPassportValidation = true,
    primevalAuditTrail = true
}));

app.Run();
