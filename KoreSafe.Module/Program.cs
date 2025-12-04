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


// Comprehensive omniversal health endpoints
app.MapGet("/health", () => Results.Ok(new { status = "healthy", module = "KoreSafe", version = "7.7.7" }));
app.MapGet("/health/ready", () => Results.Ok(new { status = "ready", module = "KoreSafe", version = "7.7.7" }));
app.MapGet("/health/live", () => Results.Ok(new { status = "live", module = "KoreSafe", version = "7.7.7" }));
app.MapGet("/health/omniversal", () => Results.Ok(new { 
    status = "omniversal", 
    module = "KoreSafe", 
    version = "7.7.7",
    aiMlEnabled = true,
    monitoringEnabled = true,
    orchestrationEnabled = true,
    validationEnabled = true,
    crossModuleIntegration = true
}));

app.MapGet("/health/ready", () => Results.Ok(new { status = "ready", module = "KoreSafe", version = "7.7.7" }));
app.MapGet("/health/live", () => Results.Ok(new { status = "live", module = "KoreSafe", version = "7.7.7" }));

app.MapPost("/wallets/create", async (IKoreSafeService service, WalletCreationRequest request) =>
{
    var result = await service.CreateWalletAsync(request);
    return result.Success ? Results.Ok(result) : Results.BadRequest(result);
});

app.MapGet("/wallets", async (IKoreSafeService service) =>
{
    var wallets = await service.GetAllWalletsAsync();
    return Results.Ok(wallets);
});

app.MapGet("/wallets/{walletId}", async (IKoreSafeService service, string walletId) =>
{
    var wallet = await service.GetWalletAsync(walletId);
    return wallet != null ? Results.Ok(wallet) : Results.NotFound();
});

app.Run();
