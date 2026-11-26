using CoreWCF;
using CoreWCF.Configuration;
using KoreNet.WCF.Services;
using KoreNet.WCF.Infrastructure;
using Microsoft.ApplicationInsights.Extensibility;
using Serilog;
using Azure.Identity;
using Azure.Security.KeyVault.Secrets;

var builder = WebApplication.CreateBuilder(args);

Log.Logger = new LoggerConfiguration()
    .ReadFrom.Configuration(builder.Configuration)
    .WriteTo.Console()
    .WriteTo.ApplicationInsights(
        new TelemetryConfiguration
        {
            ConnectionString = builder.Configuration["ApplicationInsights:ConnectionString"]
        },
        TelemetryConverter.Traces)
    .CreateLogger();

builder.Host.UseSerilog();

builder.Services.AddApplicationInsightsTelemetry();

var keyVaultUri = builder.Configuration["Azure:KeyVault:Uri"];
if (!string.IsNullOrEmpty(keyVaultUri))
{
    var secretClient = new SecretClient(
        new Uri(keyVaultUri),
        new DefaultAzureCredential()
    );

    var lickSecretKey = await secretClient.GetSecretAsync("LICK-SECRET-KEY");
    var jwtSecretKey = await secretClient.GetSecretAsync("JWT-SECRET-KEY");
    var serviceBusConnectionString = await secretClient.GetSecretAsync("ServiceBus-ConnectionString");
    var bitcoinRpcPassword = await secretClient.GetSecretAsync("BITCOIN-RPC-PASSWORD");

    builder.Configuration["LICK:SecretKey"] = lickSecretKey.Value.Value;
    builder.Configuration["JWT:SecretKey"] = jwtSecretKey.Value.Value;
    builder.Configuration["ServiceBus:ConnectionString"] = serviceBusConnectionString.Value.Value;
    builder.Configuration["Bitcoin:RpcPassword"] = bitcoinRpcPassword.Value.Value;
}

builder.Services.AddServiceModelServices();
builder.Services.AddServiceModelMetadata();

builder.Services.AddGrpcClient<Fabric.FabricClient>(o =>
{
    o.Address = new Uri(builder.Configuration["KoreNet:Fabric:GrpcEndpoint"] ?? "https://fabric.korenet.cloud");
})
.ConfigurePrimaryHttpMessageHandler(() => new SocketsHttpHandler
{
    EnableMultipleHttp2Connections = true,
    KeepAlivePingDelay = TimeSpan.FromSeconds(60),
    KeepAlivePingTimeout = TimeSpan.FromSeconds(30)
});

builder.Services.AddGrpcClient<Vault.VaultClient>(o =>
{
    o.Address = new Uri(builder.Configuration["KoreNet:Vault:GrpcEndpoint"] ?? "https://vault.korenet.cloud");
});

builder.Services.AddSingleton<IRabbitMQService, RabbitMQService>();

builder.Services.AddStackExchangeRedisCache(options =>
{
    options.Configuration = builder.Configuration["Redis:ConnectionString"] 
        ?? "korenet-redis.redis.cache.windows.net:6380,ssl=True,abortConnect=False";
    options.InstanceName = "KoreNetWCF_";
});

builder.Services.AddSingleton<ILickAuthenticationService, LickAuthenticationService>();

builder.Services.AddAuthentication("Bearer")
    .AddJwtBearer(options =>
    {
        options.TokenValidationParameters = new Microsoft.IdentityModel.Tokens.TokenValidationParameters
        {
            ValidateIssuer = true,
            ValidateAudience = true,
            ValidateLifetime = true,
            ValidateIssuerSigningKey = true,
            ValidIssuer = builder.Configuration["JWT:Issuer"] ?? "korenet.cloud",
            ValidAudience = builder.Configuration["JWT:Audience"] ?? "api.korenet.cloud",
            IssuerSigningKey = new Microsoft.IdentityModel.Tokens.SymmetricSecurityKey(
                System.Text.Encoding.UTF8.GetBytes(
                    // W26 credential scrub: JWT signing key must come from config/Key Vault — fail closed, no literal fallback.
                    builder.Configuration["JWT:SecretKey"]
                        ?? throw new InvalidOperationException(
                            "JWT:SecretKey is not configured — set it via user-secrets, environment (JWT__SecretKey) or Key Vault. No hardcoded fallback permitted (W26).")
                )
            )
        };
    });

builder.Services.AddHttpClient("KoreNetAPI", client =>
{
    client.BaseAddress = new Uri(builder.Configuration["KoreNet:API:BaseUrl"] ?? "https://api.korenet.cloud");
    client.DefaultRequestHeaders.Add("User-Agent", "KoreNet-WCF/7.7.7");
});

builder.Services.AddScoped<IVaultOrchestrationService, VaultOrchestrationService>();
builder.Services.AddScoped<IBlockchainIntegrationService, BlockchainIntegrationService>();
builder.Services.AddScoped<IPaymentProcessingService, PaymentProcessingService>();

builder.Services.AddHealthChecks()
    .AddCheck<GrpcHealthCheck>("grpc-fabric")
    .AddCheck<RabbitMQHealthCheck>("servicebus")
    .AddCheck<RedisHealthCheck>("redis");

var app = builder.Build();

app.UseServiceModel(serviceBuilder =>
{
    serviceBuilder.AddService<KoreOpsService>();
    serviceBuilder.AddServiceEndpoint<KoreOpsService, IKoreOpsService>(
        new BasicHttpBinding(),
        "/KoreOps.svc"
    );

    serviceBuilder.AddService<VaultService>();
    serviceBuilder.AddServiceEndpoint<VaultService, IVaultService>(
        new BasicHttpBinding(),
        "/Vault.svc"
    );

    serviceBuilder.AddService<BlockchainService>();
    serviceBuilder.AddServiceEndpoint<BlockchainService, IBlockchainService>(
        new BasicHttpBinding(),
        "/Blockchain.svc"
    );

    serviceBuilder.AddService<PaymentService>();
    serviceBuilder.AddServiceEndpoint<PaymentService, IPaymentService>(
        new BasicHttpBinding(),
        "/Payment.svc"
    );

    var serviceMetadataBehavior = app.Services.GetRequiredService<ServiceMetadataBehavior>();
    serviceMetadataBehavior.HttpGetEnabled = true;
});

app.UseSerilogRequestLogging();
app.UseAuthentication();
app.UseAuthorization();

app.MapHealthChecks("/health");

app.Lifetime.ApplicationStarted.Register(() =>
{
    Log.Information("KoreNet WCF Services started successfully");
    Log.Information("Version: 7.7.7");
    Log.Information("Environment: {Environment}", app.Environment.EnvironmentName);
    Log.Information("Fabric Endpoint: {Endpoint}", builder.Configuration["KoreNet:Fabric:GrpcEndpoint"]);
    Log.Information("Application Insights Enabled: {Enabled}", !string.IsNullOrEmpty(builder.Configuration["ApplicationInsights:ConnectionString"]));
});

app.Run();
