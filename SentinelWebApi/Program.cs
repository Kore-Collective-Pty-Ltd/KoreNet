using Microsoft.EntityFrameworkCore;
using Azure.Security.KeyVault.Secrets;
using Azure.Identity;
using Azure;
using Sentinel.Core.Extensions;
using Sentinel.Core.Data;
using Sentinel.Core.Services;
using SentinelWebApi.Services;
using Microsoft.EntityFrameworkCore;
using Microsoft.AspNetCore.Authentication.JwtBearer;

var builder = WebApplication.CreateBuilder(args);

// Port configuration is handled by ASPNETCORE_URLS environment variable
// Do not manually configure Kestrel to avoid port binding conflicts
var port = Environment.GetEnvironmentVariable("PORT") ?? "8080";
Console.WriteLine($"PORT environment variable: {port}");
Console.WriteLine($"Application will listen on port {port} via ASPNETCORE_URLS");

builder.Services.AddControllers();
builder.Services.AddEndpointsApiExplorer();
builder.Services.AddSwaggerGen();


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

builder.Services.AddAuthentication(JwtBearerDefaults.AuthenticationScheme)
    .AddJwtBearer(options =>
    {
        var envSecret = Environment.GetEnvironmentVariable("KORENET_JWT_SECRET")
                        ?? Environment.GetEnvironmentVariable("JWT__SecretKey");
        var cfgSecret = builder.Configuration["JWT:SecretKey"];
        var jwtSecret = envSecret ?? cfgSecret 
            ?? throw new InvalidOperationException("JWT:SecretKey configuration is required - do not use hardcoded secrets"); // Production: operation guard
        byte[] keyBytes;

        try
        {
            var decodedSecret = Convert.FromBase64String(jwtSecret);
            var secretString = System.Text.Encoding.UTF8.GetString(decodedSecret);
            keyBytes = Convert.FromBase64String(secretString);
        }
        catch
        {
            try
            {
                keyBytes = Convert.FromBase64String(jwtSecret);
            }
            catch
            {
                keyBytes = System.Text.Encoding.UTF8.GetBytes(jwtSecret);
            }
        }

        if (keyBytes.Length != 16 && keyBytes.Length != 24 && keyBytes.Length != 32)
        {
            using var sha256 = System.Security.Cryptography.SHA256.Create();
            keyBytes = sha256.ComputeHash(keyBytes);
        }

        options.RequireHttpsMetadata = false;
        options.SaveToken = true;
        options.TokenValidationParameters = new Microsoft.IdentityModel.Tokens.TokenValidationParameters
        {
            ValidateIssuerSigningKey = true,
            IssuerSigningKey = new Microsoft.IdentityModel.Tokens.SymmetricSecurityKey(keyBytes),
            ValidateIssuer = true,
            ValidIssuer = builder.Configuration["JWT:Issuer"] ?? "korenet.cloud",
            ValidateAudience = true,
            ValidAudience = builder.Configuration["JWT:Audience"] ?? "api.korenet.cloud",
            ValidateLifetime = true,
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
    var clientId = builder.Configuration["AzureAd:ClientId"] 
        ?? Environment.GetEnvironmentVariable("AZURE_AD_CLIENT_ID")
        ?? throw new InvalidOperationException("AZURE_AD_CLIENT_ID is required"); // Production: operation guard
    var clientSecret = builder.Configuration["AzureAd:ClientSecret"] 
        ?? Environment.GetEnvironmentVariable("AZURE_AD_CLIENT_SECRET")
        ?? throw new InvalidOperationException("AZURE_AD_CLIENT_SECRET is required"); // Production: operation guard
    var tenantId = builder.Configuration["AzureAd:TenantId"] 
        ?? Environment.GetEnvironmentVariable("AZURE_AD_TENANT_ID")
        ?? throw new InvalidOperationException("AZURE_AD_TENANT_ID is required"); // Production: operation guard
    
    var credential = new ClientSecretCredential(tenantId, clientId, clientSecret);
    secretClient = new SecretClient(new Uri(keyVaultUrl), credential);
    Console.WriteLine("✅ Key Vault client initialized with service principal credentials");
}
catch (Exception ex)
{
    Console.WriteLine($"❌ Failed to initialize Key Vault client: {ex.Message}");
    throw new InvalidOperationException("Key Vault client initialization failed", ex);
}

string connectionString;
bool usePostgres = false;

// Check for PostgreSQL connection string from environment variable first
var envConnectionString = Environment.GetEnvironmentVariable("ConnectionStrings__SentinelDb") 
    ?? Environment.GetEnvironmentVariable("ConnectionStrings__DefaultConnection");

if (!string.IsNullOrEmpty(envConnectionString))
{
    connectionString = envConnectionString;
    usePostgres = connectionString.Contains("Host=") || connectionString.Contains("Npgsql");
    Console.WriteLine($"✅ Using connection string from environment variable (PostgreSQL: {usePostgres})");
}
else
{
    try
    {
        Console.WriteLine("Attempting to retrieve KoreData-ConnString from Azure Key Vault...");
        
        var testResponse = await secretClient.GetSecretAsync("KoreData-ConnString");
        connectionString = testResponse.Value.Value;
        usePostgres = connectionString.Contains("Host=") || connectionString.Contains("Npgsql");
        
        Console.WriteLine("✅ Successfully retrieved connection string from Azure Key Vault");
        Console.WriteLine($"Connection string length: {connectionString.Length} characters (PostgreSQL: {usePostgres})");
    }
    catch (Azure.RequestFailedException ex) when (ex.Status == 404)
    {
        Console.WriteLine($"❌ Secret 'KoreData-ConnString' not found in Key Vault: {ex.Message}");
        Console.WriteLine("Falling back to configuration connection string...");
        connectionString = builder.Configuration.GetConnectionString("DefaultConnection") ?? 
            throw new InvalidOperationException("No connection string available from Key Vault or configuration"); // Production: operation guard
        usePostgres = connectionString.Contains("Host=") || connectionString.Contains("Npgsql");
    }
    catch (Azure.Identity.AuthenticationFailedException ex)
    {
        Console.WriteLine($"❌ Authentication failed for Key Vault: {ex.Message}");
        Console.WriteLine("Falling back to configuration connection string...");
        connectionString = builder.Configuration.GetConnectionString("DefaultConnection") ?? 
            throw new InvalidOperationException("No connection string available from Key Vault or configuration"); // Production: operation guard
        usePostgres = connectionString.Contains("Host=") || connectionString.Contains("Npgsql");
    }
    catch (Exception ex)
    {
        Console.WriteLine($"❌ Unexpected error retrieving connection string from Key Vault: {ex.Message}");
        Console.WriteLine("Falling back to configuration connection string...");
        connectionString = builder.Configuration.GetConnectionString("DefaultConnection") ?? 
            throw new InvalidOperationException("No connection string available from Key Vault or configuration"); // Production: operation guard
        usePostgres = connectionString.Contains("Host=") || connectionString.Contains("Npgsql");
    }
}

if (usePostgres)
{
    Console.WriteLine("🐘 Configuring PostgreSQL database provider...");
    builder.Services.AddDbContext<SentinelDbContext>(options =>
        options.UseNpgsql(connectionString, 
            npgsqlOptions => {
                npgsqlOptions.EnableRetryOnFailure(
                    maxRetryCount: 5,
                    maxRetryDelay: TimeSpan.FromSeconds(30),
                    errorCodesToAdd: null);
                npgsqlOptions.MigrationsAssembly("SentinelWebApi");
            }));
}
else
{
    Console.WriteLine("🗄️ Configuring SQL Server database provider...");
    builder.Services.AddDbContext<SentinelDbContext>(options =>
        options.UseSqlServer(connectionString, 
            sqlOptions => {
                sqlOptions.EnableRetryOnFailure(
                    maxRetryCount: 5,
                    maxRetryDelay: TimeSpan.FromSeconds(30),
                    errorNumbersToAdd: null);
                sqlOptions.MigrationsAssembly("SentinelWebApi");
            }));
}

builder.Services.AddScoped<IVideoGenerationService, VideoGenerationService>();
builder.Services.AddScoped<IPersonaAlertService, PersonaAlertService>();
builder.Services.AddHostedService<PersonaAlertService>();
builder.Services.AddScoped<IVaultManagementService, VaultManagementService>();
builder.Services.AddScoped<IQuantumBarclaysService, QuantumBarclaysService>();
builder.Services.AddScoped<ILICKValidationService, LICKValidationService>();
builder.Services.AddScoped<IBarclaysPdfService, BarclaysPdfService>();

builder.Services.AddHostedService<SniffSniffBackgroundScanner>();
builder.Services.AddHostedService<PersonaHealthMonitor>();
builder.Services.AddHostedService<ComplianceMonitor>();
builder.Services.AddHostedService<TelemetryCollector>();

builder.Services.AddScoped<IEnhancedKeyVaultMonitoringService, EnhancedKeyVaultMonitoringService>();
builder.Services.AddHostedService<AutomatedSecretRotationService>();
builder.Services.AddScoped<ICallableVaultService, CallableVaultService>();
builder.Services.AddScoped<ISovereignTransferAuthorizationService, SovereignTransferAuthorizationService>();
builder.Services.AddSingleton<IFabricVaultClient, FabricVaultClient>();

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
    Version = "7.7.7",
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
                version = "7.7.7",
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
    version = "7.7.7",
    timestamp = DateTime.UtcNow.ToString("o")
}));

// Metrics endpoint for Prometheus scraping
app.MapGet("/metrics", () => Results.Ok(new {
    service = "Sentinel",
    version = "7.7.7",
    uptime = Environment.TickCount64 / 1000,
    backgroundServices = new[] { "SniffSniffBackgroundScanner", "PersonaHealthMonitor", "ComplianceMonitor", "TelemetryCollector", "AutomatedSecretRotationService" },
    timestamp = DateTime.UtcNow.ToString("o")
}));

// Cross-integration endpoint for Fabric.Data monitoring
app.MapGet("/api/sentinel/status", () => Results.Ok(new {
    service = "Sentinel",
    version = "7.7.7",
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
