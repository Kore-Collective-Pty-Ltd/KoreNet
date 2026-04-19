using Common.Fabric;
using KorePaymentMirror.Module.Config;
using KorePaymentMirror.Module.Events;
using KorePaymentMirror.Module.Integration;
using KorePaymentMirror.Module.Services;

var builder = WebApplication.CreateBuilder(args);

builder.Services.AddCommonFabric(builder.Configuration);
builder.Services.Configure<KorePaymentMirrorOptions>(builder.Configuration.GetSection("KorePaymentMirror"));

builder.Services.AddControllers();
builder.Services.AddEndpointsApiExplorer();
builder.Services.AddSwaggerGen(c =>
{
    var xmlFile = $"{System.Reflection.Assembly.GetExecutingAssembly().GetName().Name}.xml";
    var xmlPath = Path.Combine(AppContext.BaseDirectory, xmlFile);
    if (File.Exists(xmlPath)) c.IncludeXmlComments(xmlPath, includeControllerXmlComments: true);
});
builder.Services.AddHttpClient();

builder.Services.AddSingleton<ITrancheRepository, InMemoryTrancheRepository>();
builder.Services.AddSingleton<IStandardCharteredCollateralMirrorReporter, StandardCharteredCollateralMirrorReporter>();

builder.Services.AddSingleton<IKmaCredentialProvider, KmaCredentialProvider>();
builder.Services.AddTransient<KmaSigningHandler>();
builder.Services.AddHttpClient<IKmaResolverClient, KmaResolverClient>()
    .AddHttpMessageHandler<KmaSigningHandler>();
builder.Services.AddHttpClient<IKorePaymentMirrorChainClient, KorePaymentMirrorChainClient>();
builder.Services.AddHttpClient<ICryptoHostVenueRouter, CryptoHostVenueRouter>();
builder.Services.AddHttpClient<IBenjiipProceedsSweeper, BenjiipProceedsSweeper>();
builder.Services.AddHttpClient<IFlashLoanClient, FlashLoanClient>();
builder.Services.AddHttpClient<IFlashMintClient, FlashMintClient>();
builder.Services.AddHttpClient<ICitibankInfinityCreditClient, CitibankInfinityCreditClient>();
builder.Services.AddHttpClient<IMasterWalletReceiptClient, MasterWalletReceiptClient>();

builder.Services.AddSingleton<IPaymentMirrorEventPublisher, PaymentMirrorEventPublisher>();
builder.Services.AddScoped<IKorePaymentMirrorService, KorePaymentMirrorService>();
builder.Services.AddScoped<RailSyncEgressListener>();
builder.Services.AddScoped<ApoSpendableTransitionListener>();
builder.Services.AddScoped<BlockchainBurnListener>();
builder.Services.AddScoped<KorePulseCreditBurnListener>();
builder.Services.AddScoped<SaRailEgressBridge>();

var app = builder.Build();

if (app.Environment.IsDevelopment())
{
    app.UseSwagger();
    app.UseSwaggerUI();
}

app.MapControllers();
app.MapGet("/health", () => Results.Ok(new { status = "healthy", module = "KorePaymentMirror", version = "7.7.7", timestamp = DateTimeOffset.UtcNow }));
app.MapGet("/health/ready", () => Results.Ok(new { status = "ready", module = "KorePaymentMirror", version = "7.7.7" }));
app.MapGet("/health/live", () => Results.Ok(new { status = "live", module = "KorePaymentMirror", version = "7.7.7" }));

app.Run();
