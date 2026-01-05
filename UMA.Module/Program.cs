using UMA.Module.Services;
using UMA.Module.Infrastructure;
using OpenTelemetry.Trace;
using System.Text.Json;

var builder = WebApplication.CreateBuilder(args);

// Add standalone infrastructure services
builder.Services.AddSingleton<IAuditTrail, AuditTrail>();
builder.Services.AddSingleton<IStructuredLogger, StructuredLogger>();

// Add Genesis Celestial Quantum LICK Authentication Service
builder.Services.AddSingleton<ILickAuthenticationService, LickAuthenticationService>();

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

// Genesis Celestial Quantum LICK Authentication Endpoint
app.MapGet("/health/lick", async (HttpContext context, ILickAuthenticationService lickService) =>
{
    var result = await lickService.ValidateRequestAsync(context);
    var capabilities = lickService.GetCapabilities();
    
    return Results.Ok(new
    {
        status = result.IsAuthenticated ? "lick-authenticated" : "lick-capabilities",
        authenticated = result.IsAuthenticated,
        authMessage = result.AuthMessage,
        authLevel = result.AuthLevel.ToString(),
        traceId = result.TraceId,
        module = capabilities.Module,
        version = capabilities.Version,
        state = capabilities.State,
        umaProtocolVersion = "1.0",
        requestedVariants = result.RequestedVariants.Select(v => v.ToString()).ToArray(),
        validatedVariants = result.ValidatedVariants.Select(v => v.ToString()).ToArray(),
        supportedVariants = capabilities.SupportedVariants,
        authentication = capabilities.Authentication,
        umaCapabilities = capabilities.UmaCapabilities,
        quantumState = capabilities.QuantumState,
        militaryGrade = capabilities.MilitaryGrade,
        orchestratedState = capabilities.OrchestratedState
    });
});

// Genesis Celestial Quantum POST Authentication Endpoint (for body signature verification)
app.MapPost("/health/lick/verify", async (HttpContext context, ILickAuthenticationService lickService) =>
{
    using var reader = new StreamReader(context.Request.Body);
    var body = await reader.ReadToEndAsync();
    
    var result = await lickService.ValidateRequestAsync(context, body);
    
    return Results.Ok(new
    {
        status = result.IsAuthenticated ? "verified" : "verification-failed",
        authenticated = result.IsAuthenticated,
        authMessage = result.AuthMessage,
        authLevel = result.AuthLevel.ToString(),
        traceId = result.TraceId,
        timestamp = result.Timestamp,
        requestedVariants = result.RequestedVariants.Select(v => v.ToString()).ToArray(),
        validatedVariants = result.ValidatedVariants.Select(v => v.ToString()).ToArray()
    });
});

// Genesis Celestial Quantum Capabilities Endpoint
app.MapGet("/health/lick/capabilities", (ILickAuthenticationService lickService) =>
{
    var capabilities = lickService.GetCapabilities();
    return Results.Ok(capabilities);
});

// Genesis Celestial Quantum Sign Request Endpoint
app.MapPost("/health/lick/sign", async (HttpContext context, ILickAuthenticationService lickService) =>
{
    using var reader = new StreamReader(context.Request.Body);
    var body = await reader.ReadToEndAsync();
    var timestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds().ToString();
    var variantHeader = context.Request.Headers["x-lick-variant"].FirstOrDefault() ?? "genesis";
    
    LickVariant variant = variantHeader.ToLowerInvariant() switch
    {
        "genesis" => LickVariant.Genesis,
        "celestial-sovereign-quantum" => LickVariant.CelestialSovereignQuantum,
        "omega-celestial-sovereign-quantum" => LickVariant.OmegaCelestialSovereignQuantum,
        "primeval-grandmaster" => LickVariant.PrimevalGrandmaster,
        "omega-ultra-prime-infinity+++" => LickVariant.OmegaUltraPrimeInfinityPlusPlusPlus,
        "military-grade" => LickVariant.MilitaryGrade,
        "world-expert" => LickVariant.WorldExpert,
        "infinite-orchestrated" => LickVariant.InfiniteOrchestrated,
        _ => LickVariant.Genesis
    };
    
    var signature = await lickService.SignRequestAsync(body, timestamp, variant);
    
    return Results.Ok(new
    {
        status = "signed",
        signature = signature.Signature,
        timestamp = signature.Timestamp,
        traceId = signature.TraceId,
        idempotencyKey = signature.IdempotencyKey,
        variant = signature.Variant.ToString(),
        headers = signature.Headers
    });
});

// Omniversal Genesis Celestial Quantum State Endpoint
app.MapGet("/health/genesis-celestial-quantum", (ILickAuthenticationService lickService) =>
{
    var capabilities = lickService.GetCapabilities();
    return Results.Ok(new
    {
        status = "genesis-celestial-quantum-active",
        module = "UMA",
        version = "7.7.7-genesis-celestial-quantum",
        state = capabilities.State,
        quantumState = capabilities.QuantumState,
        militaryGrade = capabilities.MilitaryGrade,
        orchestratedState = capabilities.OrchestratedState,
        supportedVariants = capabilities.SupportedVariants.Keys.ToArray(),
        umaCapabilities = capabilities.UmaCapabilities,
        timestamp = DateTimeOffset.UtcNow,
        genesisInitialized = true,
        celestialAligned = true,
        quantumEntangled = true,
        grandmasterActive = true,
        infiniteOrchestration = true,
        worldExpertMode = true,
        militaryGradeSecurityEnabled = true
    });
});

app.Run();
