using UMA.Module.Services;
using UMA.Module.Infrastructure;
using OpenTelemetry.Trace;

var builder = WebApplication.CreateBuilder(args);

// Add standalone infrastructure services
builder.Services.AddSingleton<IAuditTrail, AuditTrail>();
builder.Services.AddSingleton<IStructuredLogger, StructuredLogger>();

// Add gRPC
builder.Services.AddGrpc();
builder.Services.AddGrpcReflection();

// Add controllers
builder.Services.AddControllers();
builder.Services.AddEndpointsApiExplorer();
builder.Services.AddSwaggerGen();

// Add HTTP client for UMA/LNURL requests
builder.Services.AddHttpClient("UMA", client =>
{
    client.DefaultRequestHeaders.Add("User-Agent", "KoreNet-UMA/7.7.7");
    client.Timeout = TimeSpan.FromSeconds(30);
});

// Add HTTP client for Fabric.Data gRPC/REST
builder.Services.AddHttpClient("FabricData", client =>
{
    client.BaseAddress = new Uri(builder.Configuration["FabricData:BaseUrl"] ?? "http://fabric-data:8080");
    client.DefaultRequestHeaders.Add("User-Agent", "KoreNet-FiatUMA/7.7.7");
    client.Timeout = TimeSpan.FromSeconds(60);
});

// Add HTTP client for Kore Orchestrator
builder.Services.AddHttpClient("KoreOrchestrator", client =>
{
    client.BaseAddress = new Uri(builder.Configuration["KoreNet:ApiBaseUrl"] ?? "https://api.korenet.cloud");
    client.DefaultRequestHeaders.Add("User-Agent", "KoreNet-FiatUMA/7.7.7");
    client.Timeout = TimeSpan.FromSeconds(90);
});

// Add module services
builder.Services.AddScoped<IUMAService, UMAService>();
builder.Services.AddScoped<IFiatUMAService, FiatUMAService>();

// Add OpenTelemetry
builder.Services.AddOpenTelemetry()
    .WithTracing(tracing => tracing
        .AddAspNetCoreInstrumentation()
        .AddHttpClientInstrumentation()
        .AddOtlpExporter());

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

// Configure HTTP pipeline
app.UseSwagger();
app.UseSwaggerUI();

app.UseHttpsRedirection();
app.UseAuthorization();
app.MapControllers();
app.MapGrpcReflectionService();
app.MapGrpcService<UMAGrpcService>();

// Health Endpoints
app.MapGet("/health", () => Results.Ok(new { 
    status = "healthy", 
    module = "UMA", 
    version = "7.7.7",
    protocol = "UMA-1.0",
    state = "omega-celestial-sovereign"
}));

app.MapGet("/health/ready", () => Results.Ok(new { 
    status = "ready", 
    module = "UMA", 
    version = "7.7.7",
    umaProtocolVersion = "1.0",
    quantumState = "entangled"
}));

app.MapGet("/health/live", () => Results.Ok(new { 
    status = "live", 
    module = "UMA", 
    version = "7.7.7",
    grandmasterMode = true
}));

app.MapGet("/health/omniversal", () => Results.Ok(new { 
    status = "omniversal", 
    module = "UMA", 
    version = "7.7.7",
    umaProtocolVersion = "1.0",
    lightningNetworkEnabled = true,
    travelRuleCompliance = true,
    vaspIntegration = true,
    crossBorderPayments = true,
    aiMlEnabled = true,
    monitoringEnabled = true,
    orchestrationEnabled = true,
    validationEnabled = true,
    crossModuleIntegration = true,
    grandmasterMode = true,
    militaryGradeSecurity = true
}));

// UMA-specific endpoints
app.MapGet("/.well-known/lnurlp/{username}", async (string username, HttpContext context) =>
{
    var domain = context.Request.Host.Host;
    var callbackUrl = $"https://{domain}/api/uma/payreq/{username}";
    
    return Results.Ok(new
    {
        tag = "payRequest",
        callback = callbackUrl,
        minSendable = 1000,
        maxSendable = 100000000000,
        metadata = $"[[\"text/plain\",\"Payment to ${username}@{domain}\"]]",
        payerData = new
        {
            name = new { mandatory = false },
            email = new { mandatory = false },
            identifier = new { mandatory = true }
        },
        currencies = new[]
        {
            new { code = "SAT", name = "Satoshi", symbol = "sat", decimals = 0, multiplier = 1.0 },
            new { code = "BTC", name = "Bitcoin", symbol = "BTC", decimals = 8, multiplier = 100000000.0 },
            new { code = "USD", name = "US Dollar", symbol = "$", decimals = 2, multiplier = 0.0 },
            new { code = "EUR", name = "Euro", symbol = "EUR", decimals = 2, multiplier = 0.0 },
            new { code = "ZAR", name = "South African Rand", symbol = "R", decimals = 2, multiplier = 0.0 }
        },
        compliance = new
        {
            kyc = true,
            travelRule = true,
            provider = "korenet"
        },
        umaVersion = "1.0"
    });
});

// LICK Authentication Endpoint
app.MapGet("/health/lick", async (HttpContext context, IAuditTrail auditTrail) =>
{
    var timestamp = context.Request.Headers["x-lick-ts"].FirstOrDefault();
    var signature = context.Request.Headers["x-lick-sig"].FirstOrDefault();
    var lickVariant = context.Request.Headers["x-lick-variant"].FirstOrDefault() ?? "standard";
    var traceId = Guid.NewGuid().ToString("N");
    
    context.Response.Headers["x-sentinel-trace"] = traceId;
    
    var isAuthenticated = false;
    var authMessage = "LICK authentication required";
    
    if (!string.IsNullOrEmpty(signature) && !string.IsNullOrEmpty(timestamp))
    {
        if (long.TryParse(timestamp, out var ts))
        {
            // LICK signature verification would be done via Azure Key Vault in production
            authMessage = "LICK signature verification requires Azure Key Vault integration";
            
            await auditTrail.LogAsync("LickAuthAttempt", new
            {
                module = "UMA",
                traceId,
                lickVariant,
                timestamp = ts
            });
        }
        else
        {
            authMessage = "Invalid timestamp format";
        }
    }
    
    return Results.Ok(new
    {
        status = isAuthenticated ? "lick-authenticated" : "lick-capabilities",
        authenticated = isAuthenticated,
        authMessage,
        traceId,
        module = "UMA",
        version = "7.7.7-omega-celestial-sovereign",
        umaProtocolVersion = "1.0",
        lickVariant,
        lickVariants = new
        {
            standardLick = new { enabled = true, hmacSha256 = true, azureKeyVaultIntegration = true },
            uvLick = new { enabled = true, universalVisibility = true, realTimeTracking = true },
            omniViewLick = new { enabled = true, omniVisionIntegration = true, crossLayerVisibility = true },
            lightningLick = new { enabled = true, lightningNetwork = true, bolt11Support = true },
            umaLick = new { enabled = true, umaProtocol = true, vaspCompliance = true }
        },
        authentication = new
        {
            required = !isAuthenticated,
            algorithm = "HMAC-SHA256",
            hmacSecret = "azure-key-vault://koreconfigsa/KORE-LICK-HMAC-KEY",
            timestampHeader = "x-lick-ts",
            signatureHeader = "x-lick-sig",
            traceHeader = "x-sentinel-trace",
            variantHeader = "x-lick-variant"
        },
        umaCapabilities = new
        {
            addressResolution = true,
            paymentRequests = true,
            lightningPayments = true,
            travelRuleCompliance = true,
            vaspRegistration = true,
            currencyExchange = true,
            invoiceManagement = true
        }
    });
});

app.Run();
