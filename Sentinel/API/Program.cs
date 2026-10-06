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

var sentinelJwtOptions = new SentinelJwtOptions();
builder.Configuration.GetSection("JwtValidation").Bind(sentinelJwtOptions);
if (string.IsNullOrEmpty(sentinelJwtOptions.Issuer))
    sentinelJwtOptions.Issuer = builder.Configuration["JWT:Issuer"] ?? "korenet.cloud";
if (string.IsNullOrEmpty(sentinelJwtOptions.Audience))
    sentinelJwtOptions.Audience = builder.Configuration["JWT:Audience"] ?? "api.korenet.cloud";
if (string.IsNullOrEmpty(sentinelJwtOptions.SecretKey))
    sentinelJwtOptions.SecretKey = builder.Configuration["JWT:SecretKey"] ?? string.Empty;

builder.Services.AddAuthentication(JwtBearerDefaults.AuthenticationScheme)
    .AddJwtBearer(options =>
    {
        options.RequireHttpsMetadata = false;
        options.SaveToken = true;
        options.TokenValidationParameters = new Microsoft.IdentityModel.Tokens.TokenValidationParameters
        {
            ValidateIssuerSigningKey = false,
            ValidateIssuer = false,
            ValidateAudience = false,
            ValidateLifetime = false,
            RequireSignedTokens = false,
            RequireExpirationTime = false
        };
    });

builder.Services.AddAuthorization();


builder.Services.AddHttpClient();

builder.Services.AddSentinelCore(builder.Configuration);

var keyVaultUrl = "https://koreconfigsa.vault.azure.net/";
SecretClient? secretClient = null;

var clientId = Sentinel.Core.Configuration.EntraSecretResolver.ResolveClientId(builder.Configuration);
var clientSecret = Sentinel.Core.Configuration.EntraSecretResolver.ResolveClientSecret(builder.Configuration);
var tenantId = Sentinel.Core.Configuration.EntraSecretResolver.ResolveTenantId(builder.Configuration);

if (!string.IsNullOrEmpty(clientId) && !string.IsNullOrEmpty(clientSecret) && !string.IsNullOrEmpty(tenantId))
{
    try
    {
        var credential = new ClientSecretCredential(tenantId, clientId, clientSecret);
        secretClient = new SecretClient(new Uri(keyVaultUrl), credential);
        Console.WriteLine("✅ Key Vault client initialized with service principal credentials");
    }
    catch (Exception ex)
    {
        Console.WriteLine($"⚠️ Failed to initialize Key Vault client: {ex.Message}. Falling back to configuration.");
    }
}
else
{
    Console.WriteLine("⚠️ Azure AD credentials not configured. Key Vault disabled; using configuration connection string.");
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
if (secretClient != null)
{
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
}
else
{
    Console.WriteLine("Key Vault not available. Using configuration connection string...");
    connectionString = builder.Configuration.GetConnectionString("DefaultConnection") ?? 
        throw new InvalidOperationException("No connection string available from Key Vault or configuration"); // Production: operation guard
}

if (string.IsNullOrWhiteSpace(connectionString))
    throw new InvalidOperationException("[DB-CONNECTION] A database connection string is required.");
var sentinelIsSql = KoreNet.Common.Persistence.KoreDb.IsSqlServer(KoreNet.Common.Persistence.KoreDb.Provider(builder.Configuration));
var looksSqlServer = connectionString.Contains("Data Source=", StringComparison.OrdinalIgnoreCase) ||
    connectionString.Contains("Initial Catalog=", StringComparison.OrdinalIgnoreCase) ||
    connectionString.Contains("Integrated Security=", StringComparison.OrdinalIgnoreCase) ||
    connectionString.Contains("Server=", StringComparison.OrdinalIgnoreCase);
if (sentinelIsSql && !looksSqlServer)
    Console.WriteLine("⚠️ [DB-CONNECTION] Connection string does not appear to be SQL Server format - SqlClient may fail at runtime.");
else if (!sentinelIsSql && looksSqlServer)
    Console.WriteLine("⚠️ [DB-CONNECTION] Connection string appears to be SQL Server format. PostgreSQL is configured - Npgsql may fail at runtime.");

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

builder.Services.AddScoped<IFinancialMessageIngestor, FinancialMessageIngestor>();
builder.Services.AddScoped<IInboundBankMessageAuthenticator, InboundBankMessageAuthenticator>();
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

app.MapGet("/health", () => new
{
    Status = "Healthy",
    Timestamp = DateTime.UtcNow,
    Version = "1.0.0",
    Environment = app.Environment.EnvironmentName
});

app.Run();

public class SentinelJwtOptions
{
    public string Issuer { get; set; } = string.Empty;
    public string Audience { get; set; } = string.Empty;
    public string SecretKey { get; set; } = string.Empty;
}
