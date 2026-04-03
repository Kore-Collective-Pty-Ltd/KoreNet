using Microsoft.AspNetCore.Server.Kestrel.Core;

var builder = WebApplication.CreateBuilder(args);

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

builder.Services.AddGrpc();

// Only configure Kestrel explicitly if ASPNETCORE_URLS is not set (to avoid port conflicts)
var aspnetCoreUrls = Environment.GetEnvironmentVariable("ASPNETCORE_URLS");
if (string.IsNullOrEmpty(aspnetCoreUrls))
{
    builder.WebHost.ConfigureKestrel(options =>
    {
        options.ListenAnyIP(8080, listenOptions =>
        {
            listenOptions.Protocols = HttpProtocols.Http1AndHttp2;
        });
        
        options.ListenAnyIP(50051, listenOptions =>
        {
            listenOptions.Protocols = HttpProtocols.Http2;
        });
        
        options.ListenAnyIP(9090, listenOptions =>
        {
            listenOptions.Protocols = HttpProtocols.Http1AndHttp2;
        });
    });
}
else
{
    // When ASPNETCORE_URLS is set, only configure gRPC port
    builder.WebHost.ConfigureKestrel(options =>
    {
        options.ListenAnyIP(50051, listenOptions =>
        {
            listenOptions.Protocols = HttpProtocols.Http2;
        });
    });
}

var app = builder.Build();

if (app.Environment.IsDevelopment())
{
    app.UseSwagger();
    app.UseSwaggerUI();
}

app.UseRouting();
app.UseAuthorization();
app.MapControllers();

app.MapGet("/health/live", () => Results.Ok(new { status = "healthy", timestamp = DateTime.UtcNow, service = Environment.GetEnvironmentVariable("BRIDGE_TYPE") ?? "universal-bridge" }));
app.MapGet("/health/ready", () => Results.Ok(new { status = "ready", timestamp = DateTime.UtcNow, service = Environment.GetEnvironmentVariable("BRIDGE_TYPE") ?? "universal-bridge" }));
app.MapGet("/metrics", () => Results.Ok(new { metrics = "prometheus_format", timestamp = DateTime.UtcNow }));

app.MapGet("/bridge/status", () => Results.Ok(new { 
    bridgeType = Environment.GetEnvironmentVariable("BRIDGE_TYPE") ?? "universal-bridge",
    version = "77.7.7",
    status = "operational",
    timestamp = DateTime.UtcNow,
    supportedChains = Environment.GetEnvironmentVariable("SUPPORTED_CHAINS")?.Split(',') ?? new string[0],
    bankingPartners = Environment.GetEnvironmentVariable("BANKING_PARTNERS")?.Split(',') ?? new string[0],
    paymentRails = Environment.GetEnvironmentVariable("PAYMENT_RAILS")?.Split(',') ?? new string[0],
    cbdcNetworks = Environment.GetEnvironmentVariable("CBDC_NETWORKS")?.Split(',') ?? new string[0],
    stablecoins = Environment.GetEnvironmentVariable("STABLECOINS")?.Split(',') ?? new string[0],
    domains = Environment.GetEnvironmentVariable("DOMAINS")?.Split(',') ?? new string[0]
}));

app.MapPost("/bridge/route", (object request) => Results.Ok(new { 
    status = "route_calculated", 
    timestamp = DateTime.UtcNow,
    bridgeType = Environment.GetEnvironmentVariable("BRIDGE_TYPE") ?? "universal-bridge"
}));

app.MapPost("/bridge/execute", (object request) => Results.Ok(new { 
    status = "execution_started", 
    timestamp = DateTime.UtcNow,
    bridgeType = Environment.GetEnvironmentVariable("BRIDGE_TYPE") ?? "universal-bridge"
}));

app.Run();
