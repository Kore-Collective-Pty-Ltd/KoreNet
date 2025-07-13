using KoreNet.API.Handlers;
using Common.Fabric;
using Fabric.Data;
using Fabric.Data.Protos;
using Grpc.Net.Client;
using Microsoft.AspNetCore.Authentication.JwtBearer;
using Microsoft.IdentityModel.Tokens;
using System.Text;
using Microsoft.AspNetCore.RateLimiting;
using System.Threading.RateLimiting;
using Microsoft.OpenApi.Models;

var builder = WebApplication.CreateBuilder(args);

builder.Services.AddApplicationInsightsTelemetry();

builder.Services.AddCommonFabric(builder.Configuration);
builder.Services.AddFabricData(builder.Configuration);

builder.Services.AddControllers();
builder.Services.AddEndpointsApiExplorer();
builder.Services.AddSwaggerGen(c =>
{
    c.SwaggerDoc("v1", new OpenApiInfo 
    { 
        Title = "KoreNet API", 
        Version = "v1",
        Description = "Comprehensive KoreNet Enterprise API with Open Banking, Vault Management, and Multi-Signature Operations",
        Contact = new OpenApiContact
        {
            Name = "KoreNet Support",
            Email = "support@korenet.cloud",
            Url = new Uri("https://korenet.cloud")
        }
    });
    
    c.SwaggerDoc("openbanking", new OpenApiInfo 
    { 
        Title = "KoreNet Open Banking API", 
        Version = "v1",
        Description = "Open Banking API with regional compliance (PSD2, CMA9, CDR) and settlement message relay",
        Contact = new OpenApiContact
        {
            Name = "KoreNet Open Banking Support",
            Email = "openbanking@korenet.cloud",
            Url = new Uri("https://openbanking.korenet.cloud")
        }
    });

    c.AddSecurityDefinition("Bearer", new OpenApiSecurityScheme
    {
        Description = "JWT Authorization header using the Bearer scheme. Example: \"Authorization: Bearer {token}\"",
        Name = "Authorization",
        In = ParameterLocation.Header,
        Type = SecuritySchemeType.ApiKey,
        Scheme = "Bearer"
    });

    c.AddSecurityRequirement(new OpenApiSecurityRequirement()
    {
        {
            new OpenApiSecurityScheme
            {
                Reference = new OpenApiReference
                {
                    Type = ReferenceType.SecurityScheme,
                    Id = "Bearer"
                },
                Scheme = "oauth2",
                Name = "Bearer",
                In = ParameterLocation.Header,
            },
            new List<string>()
        }
    });

    c.TagActionsBy(api =>
    {
        if (api.ActionDescriptor.RouteValues["controller"] == "OpenBanking")
            return new[] { "Open Banking" };
        if (api.ActionDescriptor.RouteValues["controller"] == "Transfer")
            return new[] { "Transfers" };
        if (api.ActionDescriptor.RouteValues["controller"] == "Vault")
            return new[] { "Vault Management" };
        if (api.ActionDescriptor.RouteValues["controller"] == "Approval")
            return new[] { "DAO Approval Workflow" };
        if (api.ActionDescriptor.RouteValues["controller"] == "Onboarding")
            return new[] { "User Onboarding" };
        if (api.ActionDescriptor.RouteValues["controller"] == "Identity")
            return new[] { "Identity Management" };
        if (api.ActionDescriptor.RouteValues["controller"] == "Morrison")
            return new[] { "Morrison Card Issuance" };
        
        return new[] { api.ActionDescriptor.RouteValues["controller"] ?? "Default" };
    });
});

builder.Services.AddScoped<IVaultHandler, VaultHandler>();
builder.Services.AddScoped<IIdentityHandler, IdentityHandler>();
builder.Services.AddScoped<IMorrisonHandler, MorrisonHandler>();
builder.Services.AddScoped<ITransferHandler, TransferHandler>();
builder.Services.AddScoped<BunkerVaultController>();
builder.Services.AddScoped<KoreNet.API.Services.IApprovalWorkflowService, KoreNet.API.Services.ApprovalWorkflowService>();
builder.Services.AddScoped<KoreNet.API.Services.ISignatureValidationService, KoreNet.API.Services.SignatureValidationService>();
builder.Services.AddScoped<KoreNet.API.Services.IProductionBlockchainService, KoreNet.API.Services.ProductionBlockchainService>();
builder.Services.AddHttpClient<KoreNet.API.Services.IProductionBlockchainService, KoreNet.API.Services.ProductionBlockchainService>();
builder.Services.AddScoped<KoreChain.Validators.Services.IEthereumValidatorService, KoreChain.Validators.Services.EthereumValidatorService>();
builder.Services.AddScoped<KoreChain.Validators.Services.ITronValidatorService, KoreChain.Validators.Services.TronValidatorService>();
builder.Services.AddScoped<KoreChain.Validators.Services.IPolygonValidatorService, KoreChain.Validators.Services.PolygonValidatorService>();
builder.Services.AddScoped<KoreChain.Validators.Services.IBscValidatorService, KoreChain.Validators.Services.BscValidatorService>();
builder.Services.AddScoped<KoreChain.Validators.Services.IAvalancheValidatorService, KoreChain.Validators.Services.AvalancheValidatorService>();
builder.Services.AddScoped<KoreChain.Validators.Services.IArbitrumValidatorService, KoreChain.Validators.Services.ArbitrumValidatorService>();
builder.Services.AddScoped<KoreChain.Validators.Services.IValidatorCoordinatorService, KoreChain.Validators.Services.ValidatorCoordinatorService>();
builder.Services.AddScoped<LICK.Module.Services.LiquidityService>();
builder.Services.AddScoped<Stablecoin.Module.Services.StablecoinService>();
builder.Services.AddScoped<Common.Fabric.Security.IEncryptionService, Common.Fabric.Security.EncryptionService>();
builder.Services.AddScoped<Common.Fabric.Audit.IAuditTrail, Common.Fabric.Audit.AuditTrail>();

builder.Services.AddScoped<KoreNet.API.Services.IOpenBankingService, KoreNet.API.Services.OpenBankingService>();
builder.Services.AddScoped<KoreNet.API.Services.IRegionalComplianceService, KoreNet.API.Services.RegionalComplianceService>();
builder.Services.AddScoped<KoreNet.API.Services.ISettlementRelayService, KoreNet.API.Services.SettlementRelayService>();
builder.Services.AddScoped<KoreNet.API.Services.IBarclaysQuantumService, KoreNet.API.Services.BarclaysQuantumService>();
builder.Services.AddScoped<KoreNet.API.Services.IWiseRoutingService, KoreNet.API.Services.WiseRoutingService>();
builder.Services.AddHttpClient<KoreNet.API.Services.SettlementRelayService>();
builder.Services.AddHttpClient<KoreNet.API.Services.BarclaysQuantumService>();
builder.Services.AddScoped<KoreNet.API.Services.IAbsaApiService, KoreNet.API.Services.AbsaApiService>();
builder.Services.AddHttpClient<KoreNet.API.Services.AbsaApiService>();
builder.Services.AddScoped<KoreNet.API.Services.INedbankApiService, KoreNet.API.Services.NedbankApiService>();
builder.Services.AddHttpClient<KoreNet.API.Services.NedbankApiService>();
builder.Services.AddScoped<KoreNet.API.Services.ITymebankApiService, KoreNet.API.Services.TymebankApiService>();
builder.Services.AddHttpClient<KoreNet.API.Services.TymebankApiService>();
builder.Services.AddScoped<KoreNet.API.Services.IAfricanBankApiService, KoreNet.API.Services.AfricanBankApiService>();
builder.Services.AddHttpClient<KoreNet.API.Services.AfricanBankApiService>();
builder.Services.AddScoped<KoreNet.API.Services.IIthalaApiService, KoreNet.API.Services.IthalaApiService>();
builder.Services.AddHttpClient<KoreNet.API.Services.IthalaApiService>();
builder.Services.AddScoped<KoreNet.API.Services.IFnbApiService, KoreNet.API.Services.FnbApiService>();
builder.Services.AddHttpClient<KoreNet.API.Services.FnbApiService>();
builder.Services.AddScoped<KoreNet.API.Services.ICapitecApiService, KoreNet.API.Services.CapitecApiService>();
builder.Services.AddHttpClient<KoreNet.API.Services.CapitecApiService>();
builder.Services.AddScoped<KoreNet.API.Services.IStanlibApiService, KoreNet.API.Services.StanlibApiService>();
builder.Services.AddHttpClient<KoreNet.API.Services.StanlibApiService>();

builder.Services.AddScoped(provider =>
{
    var channel = GrpcChannel.ForAddress("https://localhost:5001");
    return new FabricData.FabricDataClient(channel);
});

builder.Services.AddAuthentication(JwtBearerDefaults.AuthenticationScheme)
    .AddJwtBearer(options =>
    {
        var jwtSecret = builder.Configuration["JWT:SecretKey"] ?? "KoreNet-Enterprise-JWT-Secret-Key-2024-Production-Grade";
        byte[] keyBytes;
        
        Console.WriteLine($"JWT: Raw secret from config: {jwtSecret}");
        
        try
        {
            var decodedSecret = Convert.FromBase64String(jwtSecret);
            var secretString = Encoding.UTF8.GetString(decodedSecret);
            Console.WriteLine($"JWT: Decoded K8s secret: {secretString}");
            
            keyBytes = Convert.FromBase64String(secretString);
            Console.WriteLine($"JWT: Successfully decoded double base64 secret, final length: {keyBytes.Length} bytes");
        }
        catch (Exception ex)
        {
            Console.WriteLine($"JWT: Failed to decode double base64, trying single decode: {ex.Message}");
            try
            {
                keyBytes = Convert.FromBase64String(jwtSecret);
                Console.WriteLine($"JWT: Successfully decoded single base64 secret, length: {keyBytes.Length} bytes");
            }
            catch (Exception ex2)
            {
                Console.WriteLine($"JWT: Failed to decode base64, using UTF8: {ex2.Message}");
                keyBytes = Encoding.UTF8.GetBytes(jwtSecret);
                Console.WriteLine($"JWT: Using UTF8 secret, length: {keyBytes.Length} bytes");
            }
        }
        
        if (keyBytes.Length != 16 && keyBytes.Length != 24 && keyBytes.Length != 32)
        {
            Console.WriteLine($"JWT: Invalid key size {keyBytes.Length}, using SHA256 hash");
            using var sha256 = System.Security.Cryptography.SHA256.Create();
            keyBytes = sha256.ComputeHash(keyBytes);
            Console.WriteLine($"JWT: Final key size after SHA256: {keyBytes.Length} bytes");
        }
        
        options.TokenValidationParameters = new TokenValidationParameters
        {
            ValidateIssuerSigningKey = true,
            IssuerSigningKey = new SymmetricSecurityKey(keyBytes),
            ValidateIssuer = true,
            ValidIssuer = builder.Configuration["JWT:Issuer"] ?? "korenet.cloud",
            ValidateAudience = true,
            ValidAudience = builder.Configuration["JWT:Audience"] ?? "api.korenet.cloud",
            ValidateLifetime = true,
            ClockSkew = TimeSpan.FromMinutes(5)
        };
        
        Console.WriteLine($"JWT: Configuration complete - Issuer: {options.TokenValidationParameters.ValidIssuer}, Audience: {options.TokenValidationParameters.ValidAudience}");
    });

builder.Services.AddRateLimiter(options =>
{
    options.AddFixedWindowLimiter("ApiPolicy", limiterOptions =>
    {
        limiterOptions.PermitLimit = 100;
        limiterOptions.Window = TimeSpan.FromMinutes(1);
        limiterOptions.QueueProcessingOrder = QueueProcessingOrder.OldestFirst;
        limiterOptions.QueueLimit = 10;
    });
});

var app = builder.Build();

app.Urls.Add("http://localhost:8081");

app.UseSwagger(c =>
{
    c.RouteTemplate = "swagger/{documentName}/swagger.json";
});

app.UseSwaggerUI(c =>
{
    c.SwaggerEndpoint("/swagger/v1/swagger.json", "KoreNet API v1");
    c.SwaggerEndpoint("/swagger/openbanking/swagger.json", "KoreNet Open Banking API v1");
    c.RoutePrefix = "swagger";
    c.DocumentTitle = "KoreNet Enterprise API Documentation";
    c.DefaultModelsExpandDepth(-1);
    c.DocExpansion(Swashbuckle.AspNetCore.SwaggerUI.DocExpansion.None);
    c.EnableDeepLinking();
    c.DisplayRequestDuration();
});

app.UseHttpsRedirection();
app.UseRateLimiter();
app.UseAuthentication();
app.UseAuthorization();

app.MapControllers().RequireRateLimiting("ApiPolicy");

app.MapGet("/health", () => Results.Ok(new { 
    status = "healthy", 
    timestamp = DateTime.UtcNow,
    version = "1.0.0",
    environment = app.Environment.EnvironmentName
}));

app.MapGet("/health/ready", () => Results.Ok(new { 
    status = "ready", 
    timestamp = DateTime.UtcNow 
}));

app.MapGet("/health/live", () => Results.Ok(new { 
    status = "live", 
    timestamp = DateTime.UtcNow 
}));

app.MapGet("/api/info", () => Results.Ok(new {
    service = "KoreNet.API",
    version = "1.0.0",
    domains = new[] { "hooks.korenet.cloud", "api.korenet.cloud" },
    timestamp = DateTime.UtcNow
}));

app.MapGet("/api/test-auth", () => Results.Ok(new {
    message = "Test endpoint - no auth required",
    timestamp = DateTime.UtcNow,
    jwtConfig = new {
        issuer = "korenet.cloud",
        audience = "api.korenet.cloud",
        secretKeyLength = "KoreNet-Default-Secret-Key-2024-Enterprise".Length
    }
}));

app.Run();
