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

builder.Services.AddAuthorization();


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
try
{
    Console.WriteLine("Attempting to retrieve KoreData-ConnString from Azure Key Vault...");
    
    var testResponse = await secretClient.GetSecretAsync("KoreData-ConnString");
    connectionString = testResponse.Value.Value;
    
    Console.WriteLine("✅ Successfully retrieved connection string from Azure Key Vault");
    Console.WriteLine($"Connection string length: {connectionString.Length} characters");
}
catch (Azure.RequestFailedException ex) when (ex.Status == 404)
{
    Console.WriteLine($"❌ Secret 'KoreData-ConnString' not found in Key Vault: {ex.Message}");
    Console.WriteLine("Falling back to configuration connection string...");
    connectionString = builder.Configuration.GetConnectionString("DefaultConnection") ?? 
        throw new InvalidOperationException("No connection string available from Key Vault or configuration"); // Production: operation guard
}
catch (Azure.Identity.AuthenticationFailedException ex)
{
    Console.WriteLine($"❌ Authentication failed for Key Vault: {ex.Message}");
    Console.WriteLine("Falling back to configuration connection string...");
    connectionString = builder.Configuration.GetConnectionString("DefaultConnection") ?? 
        throw new InvalidOperationException("No connection string available from Key Vault or configuration"); // Production: operation guard
}
catch (Exception ex)
{
    Console.WriteLine($"❌ Unexpected error retrieving connection string from Key Vault: {ex.Message}");
    Console.WriteLine("Falling back to configuration connection string...");
    connectionString = builder.Configuration.GetConnectionString("DefaultConnection") ?? 
        throw new InvalidOperationException("No connection string available from Key Vault or configuration"); // Production: operation guard
}

builder.Services.AddDbContext<SentinelDbContext>(options =>
    options.UseSqlServer(connectionString, 
        sqlOptions => {
            sqlOptions.EnableRetryOnFailure(
                maxRetryCount: 5,
                maxRetryDelay: TimeSpan.FromSeconds(30),
                errorNumbersToAdd: null);
            sqlOptions.MigrationsAssembly("SentinelWebApi");
        }));

builder.Services.AddDbContext<KorePulse.Data.KorePulseDbContext>(options =>
    options.UseNpgsql(builder.Configuration.GetConnectionString("DefaultConnection")));
builder.Services.AddScoped<KorePulse.Services.IFinancialMessageIngestor, KorePulse.Services.FinancialMessageIngestor>();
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

builder.Services.AddCors(options =>
{
    options.AddPolicy("SentinelPWA", policy =>
    {
        var isProduction = builder.Environment.IsProduction();
        var origins = new List<string>
        {
            Environment.GetEnvironmentVariable("CORS_ORIGIN_1") ?? "https://sentinelpwa.com", 
            Environment.GetEnvironmentVariable("CORS_ORIGIN_2") ?? "https://www.sentinelpwa.com", 
            Environment.GetEnvironmentVariable("CORS_ORIGIN_3") ?? "https://api.korenet.cloud", 
            Environment.GetEnvironmentVariable("CORS_ORIGIN_5") ?? "https://sentinel-trigger-processor-app-jp77sk64.devinapps.com"
        };
        
        if (!isProduction)
        {
            // Non-production: Allow localhost for development
            origins.Add(Environment.GetEnvironmentVariable("CORS_ORIGIN_4") ?? "https://localhost:5001");
            origins.Add("http://localhost:5002");
            origins.Add("https://localhost:5003");
        }
        else
        {
            // PRODUCTION: Add production-only origins, no localhost
            origins.Add(Environment.GetEnvironmentVariable("CORS_ORIGIN_4") ?? "https://sentinel.korenet.cloud");
        }
        
        policy.WithOrigins(origins.ToArray())
              .AllowAnyMethod()
              .AllowAnyHeader()
              .AllowCredentials();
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

app.MapGet("/health", () => new
{
    Status = "Healthy",
    Timestamp = DateTime.UtcNow,
    Version = "1.0.0",
    Environment = app.Environment.EnvironmentName
});

app.Run();
