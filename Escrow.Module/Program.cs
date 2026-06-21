using Microsoft.AspNetCore.Authentication.JwtBearer;
using Microsoft.IdentityModel.Tokens;
using Microsoft.EntityFrameworkCore;
using Escrow.Module.Data;
using Escrow.Module.Services;
using Common.Fabric.Audit;
using Common.Fabric.Clients;
using Common.Fabric.Logging;
using Common.Fabric.Auth;

using Common.Fabric.Security;
var builder = WebApplication.CreateBuilder(args);

// Add services
builder.Services.AddControllers();
builder.Services.AddGrpc();
builder.Services.AddGrpcReflection();
builder.Services.AddEndpointsApiExplorer();
builder.Services.AddSwaggerGen(c =>
{
// Include XML documentation comments for Swagger
    var xmlFile = $"{System.Reflection.Assembly.GetExecutingAssembly().GetName().Name}.xml";
    var xmlPath = Path.Combine(AppContext.BaseDirectory, xmlFile);
    if (File.Exists(xmlPath))
    {
        c.IncludeXmlComments(xmlPath, includeControllerXmlComments: true);
    }
});

builder.Services.AddHttpClient();

// JWT Authentication with centralized HMAC validation
builder.Services.Configure<JwtValidationOptions>(builder.Configuration.GetSection("JwtValidation"));
builder.Services.AddAuthentication(JwtBearerDefaults.AuthenticationScheme)
    .AddJwtBearer(options =>
    {
        var jwtSection = builder.Configuration.GetSection("JwtValidation");
        var jwtOpts = jwtSection.Get<JwtValidationOptions>() ?? new JwtValidationOptions();
        options.RequireHttpsMetadata = false;
        options.SaveToken = true;
        options.TokenValidationParameters = JwtValidationOptions.CreateTokenValidationParameters(jwtOpts);
    });

// Military-Grade Security
builder.Services.AddSingleton<Common.Fabric.Security.IMilitaryGradeSecurity, Common.Fabric.Security.MilitaryGradeSecurity>();
builder.Services.AddSingleton<Common.Fabric.Security.IIntrusionDetectionSystem, Common.Fabric.Security.IntrusionDetectionSystem>();
builder.Services.AddSingleton<ILickSigner, LickSigner>();

builder.Services.AddSingleton<IAuditTrail, Common.Fabric.Audit.AuditTrail>();
builder.Services.AddSingleton<IStructuredLogger, Common.Fabric.Logging.StructuredLogger>();

// Escrow persistence (PostgreSQL via EF Core) — durable replacement for the former in-memory stores.
var escrowConnectionString = builder.Configuration.GetConnectionString("EscrowDb")
    ?? Environment.GetEnvironmentVariable("ESCROW_DB_CONNECTION_STRING")
    ?? Environment.GetEnvironmentVariable("POSTGRES_CONNECTION_STRING")
    ?? $"Host={Environment.GetEnvironmentVariable("POSTGRES_HOST") ?? "korenetprog.postgres.database.azure.com"};Database=korenet_escrow;Username={Environment.GetEnvironmentVariable("POSTGRES_USER") ?? "bryanadmin"};Password={Environment.GetEnvironmentVariable("POSTGRES_PASSWORD") ?? ""};SSL Mode=Require;Trust Server Certificate=true";
builder.Services.AddDbContext<EscrowDbContext>(options =>
    options.UseNpgsql(escrowConnectionString, npgsqlOptions =>
        npgsqlOptions.MigrationsHistoryTable("__EFMigrationsHistory", "escrow")));

builder.Services.AddScoped<IEscrowService, EscrowService>();

// Register IFabricClient — gRPC client to Fabric.Data. The escrow money-movement path
// (release) routes its ledger credit + anchor through Fabric so the module never talks
// directly to other microservices (isolation via Fabric/mesh only).
builder.Services.AddScoped<IFabricClient>(provider =>
{
    var grpcEndpoint = builder.Configuration["GrpcServices:FabricData"]
        ?? Environment.GetEnvironmentVariable("FABRIC_GRPC_ENDPOINT")
        ?? "http://fabric-grpc.korenet-prod.svc.cluster.local:50051";
    return new FabricGrpcClient(grpcEndpoint);
});

builder.Services.AddScoped<IEnhancedEscrowOrchestrationService, EnhancedEscrowOrchestrationService>();
builder.Services.AddScoped<IKoreIDIntegration, KoreIDIntegrationService>();
builder.Services.AddScoped<IKorePulseIntegration, KorePulseIntegrationService>();
builder.Services.AddScoped<IKoreRouterIntegration, KoreRouterIntegrationService>();
builder.Services.AddScoped<INvidiaAIFoundryIntegration, NvidiaAIFoundryIntegrationService>();
builder.Services.AddScoped<IKoreAIIntegration, KoreAIIntegrationService>();
builder.Services.AddScoped<ISymbolicAIIntegration, SymbolicAIIntegrationService>();
builder.Services.AddScoped<IUniversalModuleOrchestrator, UniversalModuleOrchestratorService>();
builder.Services.AddScoped<IPersonaManager, PersonaManagerService>();
builder.Services.AddScoped<ISmartContractOrchestrator, SmartContractOrchestratorService>();

builder.Services.AddHttpClient("KoreID", client =>
{
    client.BaseAddress = new Uri(builder.Configuration["KoreID:BaseUrl"] ?? "https://koreid.korenet.cloud");
    client.Timeout = TimeSpan.FromSeconds(30);
});

builder.Services.AddHttpClient("KorePulse", client =>
{
    client.BaseAddress = new Uri(builder.Configuration["KorePulse:BaseUrl"] ?? "https://pulse.korenet.cloud");
    client.Timeout = TimeSpan.FromSeconds(30);
});

builder.Services.AddHttpClient("KoreRouter", client =>
{
    client.BaseAddress = new Uri(builder.Configuration["KoreRouter:BaseUrl"] ?? "https://router.korenet.cloud");
    client.Timeout = TimeSpan.FromSeconds(30);
});

builder.Services.AddHttpClient("NvidiaAIFoundry", client =>
{
    client.BaseAddress = new Uri(builder.Configuration["NvidiaAI:BaseUrl"] ?? "https://ai.nvidia.com");
    client.Timeout = TimeSpan.FromSeconds(60);
});

builder.Services.AddHttpClient("KoreAI", client =>
{
    client.BaseAddress = new Uri(builder.Configuration["KoreAI:BaseUrl"] ?? "https://ai.korenet.cloud");
    client.Timeout = TimeSpan.FromSeconds(45);
});

builder.Services.AddHttpClient("UniversalOrchestrator", client =>
{
    client.BaseAddress = new Uri(builder.Configuration["UniversalOrchestrator:BaseUrl"] ?? "https://orchestrator.korenet.cloud");
    client.Timeout = TimeSpan.FromSeconds(60);
});

builder.Services.AddHttpClient("SmartContract", client =>
{
    client.BaseAddress = new Uri(builder.Configuration["SmartContract:BaseUrl"] ?? "https://contracts.korenet.cloud");
    client.Timeout = TimeSpan.FromSeconds(45);
});


builder.WebHost.ConfigureKestrel(options =>
{
    options.ListenAnyIP(8080, listenOptions =>
    {
        listenOptions.Protocols = Microsoft.AspNetCore.Server.Kestrel.Core.HttpProtocols.Http1;
    });
    
    options.ListenAnyIP(50051, listenOptions =>
    {
        listenOptions.Protocols = Microsoft.AspNetCore.Server.Kestrel.Core.HttpProtocols.Http2;
    });
});

var app = builder.Build();

// Ensure the escrow schema exists on startup (mirrors the GSSC module pattern).
using (var scope = app.Services.CreateScope())
{
    var db = scope.ServiceProvider.GetRequiredService<EscrowDbContext>();
    await db.Database.EnsureCreatedAsync();
}

// Swagger enabled in all environments for API documentation
app.UseSwagger();
app.UseSwaggerUI();

app.UseMiddleware<Common.Fabric.Security.ZeroTrustMiddleware>();

app.UseAuthentication();
app.UseAuthorization();
app.MapControllers();
app.MapGrpcReflectionService();
app.MapGrpcService<EscrowGrpcService>();

app.Run();
