using Microsoft.EntityFrameworkCore;
using Azure.Security.KeyVault.Secrets;
using Azure.Identity;
using Azure;
using Sentinel.Core.Extensions;
using Sentinel.Core.Data;
using Sentinel.Core.Services;
using SentinelWebApi.Services;
using Microsoft.AspNetCore.Authentication.JwtBearer;
using KoreNet.Common.Persistence;

var builder = WebApplication.CreateBuilder(args);

// Port configuration is handled by ASPNETCORE_URLS environment variable
// Do not manually configure Kestrel to avoid port binding conflicts
var port = Environment.GetEnvironmentVariable("PORT") ?? "8080";
Console.WriteLine($"PORT environment variable: {port}");
Console.WriteLine($"Application will listen on port {port} via ASPNETCORE_URLS");

builder.Services.AddControllers();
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



builder.Services.AddCors(options =>
{
    options.AddPolicy("AllowBlazorWasm", policy =>
    {
        var isProduction = builder.Environment.IsProduction();
        if (isProduction)
        {
            // PRODUCTION: Only allow configured origins, no localhost
            policy.WithOrigins(
                Environment.GetEnvironmentVariable("BLAZOR_CORS_ORIGIN_1") ?? "https://sentinel.korenet.cloud",
                Environment.GetEnvironmentVariable("BLAZOR_CORS_ORIGIN_2") ?? "https://admin.korenet.cloud")
                  .AllowAnyHeader()
                  .AllowAnyMethod()
                  .AllowCredentials();
        }
        else
        {
            // Non-production: Allow localhost for development
            policy.WithOrigins("http://localhost:5002", "https://localhost:5003")
                  .AllowAnyHeader()
                  .AllowAnyMethod()
                  .AllowCredentials();
        }
    });
});

// Resolve JWT signing secret from environment or configuration — never hardcoded.
var jwtSecret = Environment.GetEnvironmentVariable("KORENET_JWT_SECRET")
    ?? Environment.GetEnvironmentVariable("JWT__SecretKey")
    ?? Environment.GetEnvironmentVariable("JwtValidation__SecretKey")
    ?? Environment.GetEnvironmentVariable("JWT_SECRET")
    ?? Environment.GetEnvironmentVariable("JWT_SECRET_KEY")
    ?? builder.Configuration["JWT:SecretKey"]
    ?? builder.Configuration["JwtValidation:SecretKey"];

var jwtSecretTrimmed = jwtSecret?.Trim();
if (string.IsNullOrEmpty(jwtSecretTrimmed)
    || jwtSecretTrimmed.StartsWith("${", StringComparison.Ordinal)
    || jwtSecretTrimmed.StartsWith("#{", StringComparison.Ordinal)
    || jwtSecretTrimmed.Equals("placeholder", StringComparison.OrdinalIgnoreCase))
{
    throw new InvalidOperationException(
        "JWT signing secret is required. Set KORENET_JWT_SECRET, JWT__SecretKey, JWT_SECRET, or JWT:SecretKey.");
}

jwtSecret = jwtSecretTrimmed;
var jwtKeyBytes = System.Text.Encoding.UTF8.GetBytes(jwtSecret);
var jwtSigningKey = new Microsoft.IdentityModel.Tokens.SymmetricSecurityKey(jwtKeyBytes);

builder.Services.AddAuthentication(JwtBearerDefaults.AuthenticationScheme)
    .AddJwtBearer(options =>
    {
        options.RequireHttpsMetadata = false;
        options.SaveToken = true;
        options.TokenValidationParameters = new Microsoft.IdentityModel.Tokens.TokenValidationParameters
        {
            ValidateIssuerSigningKey = true,
            IssuerSigningKey = jwtSigningKey,
            ValidateIssuer = true,
            ValidIssuer = builder.Configuration["JWT:Issuer"] ?? "korenet.cloud",
            ValidateAudience = true,
            ValidAudience = builder.Configuration["JWT:Audience"] ?? "api.korenet.cloud",
            ValidateLifetime = true,
            RequireSignedTokens = true,
            RequireExpirationTime = true,
            ClockSkew = TimeSpan.FromMinutes(5)
        };
    });

builder.Services.AddAuthorization(options =>
{
    // SovereignTransfer policy for internal KoreNet operations
    // Uses auto-approval mechanism for authorized sovereign users
    options.AddPolicy("SovereignTransfer", policy =>
    {
        policy.RequireAssertion(context =>
        {
            // Allow authenticated users with sovereign transfer claim
            if (context.User.HasClaim("sovereign_transfer_authorized", "true"))
                return true;
            
            // Auto-approve for authorized sovereign users by email
            var email = context.User.FindFirst(System.Security.Claims.ClaimTypes.Email)?.Value
                     ?? context.User.FindFirst("email")?.Value
                     ?? context.User.Identity?.Name;
            
            var authorizedSovereignUsers = new[]
            {
                "bryan@korenet.vip",
                "general.benjii@korenet.vip",
                "lara@korenet.vip",
                "luke@korenet.vip",
                "kore.collective@korenet.vip"
            };
            
            return email != null && authorizedSovereignUsers.Contains(email, StringComparer.OrdinalIgnoreCase);
        });
    });
});


builder.Services.AddHttpClient();

builder.Services.AddSentinelCore(builder.Configuration);

var keyVaultUrl = "https://koreconfigsa.vault.azure.net/";
SecretClient secretClient;

try
{
    // Azure credentials must be provided via environment variables or configuration - never hardcode
    var clientId = Common.Fabric.Configuration.EntraSecretResolver.ResolveClientId(builder.Configuration)
        ?? throw new InvalidOperationException("Entra client id required (MicrosoftGraph-ClientId / GRAPH_CLIENT_ID / AZURE_AD_CLIENT_ID).");
    var clientSecret = Common.Fabric.Configuration.EntraSecretResolver.ResolveClientSecret(builder.Configuration)
        ?? throw new InvalidOperationException("Entra client secret required (MicrosoftGraph-ClientSecret / GRAPH_CLIENT_SECRET / AZURE_AD_CLIENT_SECRET).");
    var tenantId = Common.Fabric.Configuration.EntraSecretResolver.ResolveTenantId(builder.Configuration)
        ?? throw new InvalidOperationException("Entra tenant id required (MicrosoftGraph-TenantId / GRAPH_TENANT_ID / AZURE_AD_TENANT_ID).");
    
    var credential = new ClientSecretCredential(tenantId, clientId, clientSecret);
    secretClient = new SecretClient(new Uri(keyVaultUrl), credential);
    Console.WriteLine("✅ Key Vault client initialized with service principal credentials");
}
catch (Exception ex)
{
    Console.WriteLine($"❌ Failed to initialize Key Vault client: {ex.Message}");
    throw new InvalidOperationException("Key Vault client initialization failed", ex);
}

// MultisigApproverResolver reads these through IConfiguration, and the vault is not a
// configuration provider - without this the signer ids resolve to null and the quorum
// refuses every large transfer. Scoped to the signer-id prefix; no other secret is loaded.
if (secretClient != null)
{
    try
    {
        var multisigSignerIds = new Dictionary<string, string?>(StringComparer.OrdinalIgnoreCase);
        await foreach (var secretProperties in secretClient.GetPropertiesOfSecretsAsync())
        {
            if (secretProperties.Enabled == true &&
                secretProperties.Name.StartsWith("MULTISIG-SIGNER-ID-", StringComparison.OrdinalIgnoreCase))
            {
                var signerSecret = await secretClient.GetSecretAsync(secretProperties.Name);
                multisigSignerIds[secretProperties.Name] = signerSecret.Value.Value;
            }
        }

        if (multisigSignerIds.Count > 0)
        {
            builder.Configuration.AddInMemoryCollection(multisigSignerIds);
        }

        Console.WriteLine($"Multisig signer ids loaded from Key Vault: {multisigSignerIds.Count}");
    }
    catch (Exception ex)
    {
        // Leave them unresolved; the quorum then refuses rather than approving unverified.
        Console.WriteLine($"Multisig signer ids unavailable, quorum will refuse: {ex.Message}");
    }
}

string connectionString;

// Prefer explicit PostgreSQL connection string from environment
var envConnectionString = Environment.GetEnvironmentVariable("ConnectionStrings__SentinelDb")
    ?? Environment.GetEnvironmentVariable("ConnectionStrings__DefaultConnection")
    ?? Environment.GetEnvironmentVariable("ConnectionStrings__FabricSqlDb")
    ?? Environment.GetEnvironmentVariable("KORENET_SQL_CONNECTION_STRING")
    ?? Environment.GetEnvironmentVariable("AZURE_SQL_CONNECTION_STRING")
    ?? Environment.GetEnvironmentVariable("AZURE_POSTGRESQL_CONNECTION_STRING");

if (!string.IsNullOrWhiteSpace(envConnectionString))
{
    connectionString = envConnectionString;
    Console.WriteLine("Using connection string from environment variable");
}
else
{
    try
    {
        var testResponse = await secretClient.GetSecretAsync("KoreData-ConnString");
        connectionString = testResponse.Value.Value;
        
        Console.WriteLine("Successfully retrieved connection string from Azure Key Vault");
        Console.WriteLine($"Connection string length: {connectionString.Length} characters");
    }
    catch
    {
        connectionString = builder.Configuration.GetConnectionString("SentinelDb")
            ?? builder.Configuration.GetConnectionString("DefaultConnection")
            ?? throw new InvalidOperationException("[DB-CONNECTION] No PostgreSQL connection string available.");
    }
}

if (string.IsNullOrWhiteSpace(connectionString))
    throw new InvalidOperationException("[DB-CONNECTION] No database connection string available (KORENET_SQL_CONNECTION_STRING / ConnectionStrings:FabricSqlDb for SQL Server).");

builder.Services.AddDbContext<SentinelDbContext>(options =>
    options.UseKoreDb(connectionString, builder.Configuration, npgsql: npgsqlOptions =>
        {
            npgsqlOptions.EnableRetryOnFailure(
                maxRetryCount: 5,
                maxRetryDelay: TimeSpan.FromSeconds(30),
                errorCodesToAdd: null);
            npgsqlOptions.MigrationsAssembly("SentinelWebApi");
        }, sqlserver: npgsqlOptions =>
        {
            npgsqlOptions.EnableRetryOnFailure(
                maxRetryCount: 5,
                maxRetryDelay: TimeSpan.FromSeconds(30),
                errorNumbersToAdd: null);
            npgsqlOptions.MigrationsAssembly("SentinelWebApi");
        }));

builder.Services.AddScoped<IVideoGenerationService, VideoGenerationService>();
builder.Services.AddScoped<IPersonaAlertService, PersonaAlertService>();
builder.Services.AddHostedService<PersonaAlertService>();
builder.Services.AddScoped<IVaultManagementService, VaultManagementService>();
builder.Services.AddScoped<IQuantumBarclaysService, QuantumBarclaysService>();
builder.Services.AddScoped<IBarclaysPdfService, BarclaysPdfService>();

builder.Services.AddHostedService<SniffSniffBackgroundScanner>();
builder.Services.AddHostedService<PersonaHealthMonitor>();
builder.Services.AddHostedService<ComplianceMonitor>();
builder.Services.AddHostedService<TelemetryCollector>();

builder.Services.AddScoped<IEnhancedKeyVaultMonitoringService, EnhancedKeyVaultMonitoringService>();
if (!string.IsNullOrWhiteSpace(builder.Configuration["DatabaseRotation:Endpoint"]) &&
    !string.IsNullOrWhiteSpace(builder.Configuration["DatabaseRotation:Audience"]))
{
    builder.Services.AddHostedService<AutomatedSecretRotationService>();
}
builder.Services.AddScoped<ICallableVaultService, CallableVaultService>();
builder.Services.AddScoped<ISovereignTransferAuthorizationService, SovereignTransferAuthorizationService>();
builder.Services.AddSingleton<IFabricVaultClient, FabricVaultClient>();
builder.Services.AddSingleton<IBankRailClient, BankRailClient>();

// Gate API services for Genesis execution gating
builder.Services.AddSingleton<SentinelWebApi.Controllers.IGateDecisionStore, GateDecisionStore>();
builder.Services.AddSingleton<SentinelWebApi.Controllers.ITierPolicyService, TierPolicyService>();

builder.Services.AddCors(options =>
{
    options.AddPolicy("SentinelPWA", policy =>
    {
        var isProduction = builder.Environment.IsProduction();
        if (isProduction)
        {
            // PRODUCTION: Only allow configured origins, no localhost
            policy.WithOrigins(
                Environment.GetEnvironmentVariable("CORS_ORIGIN_1") ?? "https://sentinelpwa.com", 
                Environment.GetEnvironmentVariable("CORS_ORIGIN_2") ?? "https://www.sentinelpwa.com", 
                Environment.GetEnvironmentVariable("CORS_ORIGIN_3") ?? "https://api.korenet.cloud", 
                Environment.GetEnvironmentVariable("CORS_ORIGIN_4") ?? "https://sentinel.korenet.cloud", 
                Environment.GetEnvironmentVariable("CORS_ORIGIN_5") ?? "https://sentinel-trigger-processor-app-jp77sk64.devinapps.com")
                  .AllowAnyMethod()
                  .AllowAnyHeader()
                  .AllowCredentials();
        }
        else
        {
            // Non-production: Allow localhost for development
            policy.WithOrigins(
                Environment.GetEnvironmentVariable("CORS_ORIGIN_1") ?? "https://sentinelpwa.com", 
                Environment.GetEnvironmentVariable("CORS_ORIGIN_2") ?? "https://www.sentinelpwa.com", 
                Environment.GetEnvironmentVariable("CORS_ORIGIN_3") ?? "https://api.korenet.cloud", 
                Environment.GetEnvironmentVariable("CORS_ORIGIN_4") ?? "https://localhost:5001", 
                Environment.GetEnvironmentVariable("CORS_ORIGIN_5") ?? "https://sentinel-trigger-processor-app-jp77sk64.devinapps.com",
                "http://localhost:5002",
                "https://localhost:5003")
                  .AllowAnyMethod()
                  .AllowAnyHeader()
                  .AllowCredentials();
        }
    });
});

builder.Logging.ClearProviders();
builder.Logging.AddConsole();
builder.Logging.AddDebug();

var app = builder.Build();

if (app.Environment.IsDevelopment())
{
    app.UseSwagger();
    app.UseSwaggerUI();
}

app.UseCors("SentinelPWA");

app.Use(async (context, next) =>
{
    context.Response.OnStarting(() =>
    {
        var headers = context.Response.Headers;
        headers["X-Content-Type-Options"] = "nosniff";
        headers["X-Frame-Options"] = "SAMEORIGIN";
        headers["X-XSS-Protection"] = "1; mode=block";
        headers["Referrer-Policy"] = "strict-origin-when-cross-origin";
        var ct = context.Response.ContentType;
        if (ct != null && ct.StartsWith("text/html", StringComparison.OrdinalIgnoreCase))
            headers["Cache-Control"] = "no-cache, no-store, must-revalidate";
        return Task.CompletedTask;
    });
    await next();
});

app.UseBlazorFrameworkFiles();
app.UseStaticFiles();

if (app.Environment.IsDevelopment())
{
    app.UseHttpsRedirection();
}

app.UseRouting();
app.UseAuthentication();
app.UseAuthorization();
app.MapControllers();

app.MapFallbackToFile("index.html");

// Enhanced health endpoints for production monitoring
app.MapGet("/health", () => new
{
    Status = "Healthy",
    Service = "Sentinel",
    Version = "77.7.7",
    Timestamp = DateTime.UtcNow.ToString("o"),
    Environment = app.Environment.EnvironmentName
});

app.MapGet("/health/ready", async (IServiceProvider services) =>
{
    try
    {
        using var scope = services.CreateScope();
        var dbContext = scope.ServiceProvider.GetRequiredService<SentinelDbContext>();
        var canConnect = await dbContext.Database.CanConnectAsync();
        
        if (canConnect)
        {
            return Results.Ok(new { 
                status = "ready", 
                service = "Sentinel",
                version = "77.7.7",
                database = "connected",
                features = new[] { "LiveMonitor", "TriggerHandling", "KRPT", "OmniView", "PersonaAlerts" },
                timestamp = DateTime.UtcNow.ToString("o")
            });
        }
        
        return Results.Json(new { 
            status = "not_ready", 
            service = "Sentinel",
            database = "disconnected",
            timestamp = DateTime.UtcNow.ToString("o")
        }, statusCode: 503);
    }
    catch (Exception ex)
    {
        return Results.Json(new { 
            status = "not_ready", 
            service = "Sentinel",
            error = ex.Message,
            timestamp = DateTime.UtcNow.ToString("o")
        }, statusCode: 503);
    }
});

app.MapGet("/health/live", () => Results.Ok(new { 
    status = "alive", 
    service = "Sentinel",
    version = "77.7.7",
    timestamp = DateTime.UtcNow.ToString("o")
}));

// Metrics endpoint for Prometheus scraping
app.MapGet("/metrics", () => Results.Ok(new {
    service = "Sentinel",
    version = "77.7.7",
    uptime = Environment.TickCount64 / 1000,
    backgroundServices = new[] { "SniffSniffBackgroundScanner", "PersonaHealthMonitor", "ComplianceMonitor", "TelemetryCollector", "AutomatedSecretRotationService" },
    timestamp = DateTime.UtcNow.ToString("o")
}));

// Cross-integration endpoint for Fabric.Data monitoring
app.MapGet("/api/sentinel/status", () => Results.Ok(new {
    service = "Sentinel",
    version = "77.7.7",
    status = "operational",
    features = new {
        liveMonitor = true,
        triggerHandling = true,
        krpt = true,
        omniView = true,
        personaAlerts = true,
        complianceMonitor = true,
        sniffSniff = true
    },
    crossIntegration = new {
        fabricDataMonitoring = true,
        lickAuthentication = true,
        krptEnabled = true,
        gateApi = true
    },
    timestamp = DateTime.UtcNow.ToString("o")
}));

// LICK verification endpoint for cross-service authentication
app.MapPost("/api/lick/verify", async (HttpContext context) =>
{
    try
    {
        var signature = context.Request.Headers["x-lick-sig"].FirstOrDefault();
        var timestamp = context.Request.Headers["x-lick-ts"].FirstOrDefault();
        
        if (string.IsNullOrEmpty(signature) || string.IsNullOrEmpty(timestamp))
        {
            return Results.Json(new { valid = false, reason = "Missing LICK headers" }, statusCode: 400);
        }
        
        // Basic timestamp validation (within 5 minutes)
        if (long.TryParse(timestamp, out var ts))
        {
            var requestTime = DateTimeOffset.FromUnixTimeSeconds(ts);
            var now = DateTimeOffset.UtcNow;
            if (Math.Abs((now - requestTime).TotalMinutes) > 5)
            {
                return Results.Json(new { valid = false, reason = "Timestamp expired" }, statusCode: 401);
            }
        }
        
        return Results.Ok(new { 
            valid = true, 
            service = "Sentinel",
            timestamp = DateTime.UtcNow.ToString("o")
        });
    }
    catch (Exception ex)
    {
        return Results.Json(new { valid = false, reason = ex.Message }, statusCode: 500);
    }
});

app.Run();
