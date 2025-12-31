using Microsoft.AspNetCore.Server.Kestrel.Core;

var builder = WebApplication.CreateBuilder(args);

builder.Services.AddControllers();
builder.Services.AddEndpointsApiExplorer();
builder.Services.AddSwaggerGen();
builder.Services.AddGrpc();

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
    
    // HTTPS is optional - only configure if certificate is available
    var certPath = Environment.GetEnvironmentVariable("ASPNETCORE_Kestrel__Certificates__Default__Path");
    var disableHttps = Environment.GetEnvironmentVariable("DISABLE_HTTPS");
    if (!string.IsNullOrEmpty(certPath) && File.Exists(certPath) && string.IsNullOrEmpty(disableHttps))
    {
        try
        {
            options.ListenAnyIP(8443, listenOptions =>
            {
                listenOptions.Protocols = HttpProtocols.Http1AndHttp2;
                listenOptions.UseHttps();
            });
        }
        catch (Exception)
        {
            // HTTPS configuration failed, continue without HTTPS
            Console.WriteLine("HTTPS configuration skipped - certificate not available");
        }
    }
    
    options.ListenAnyIP(9090, listenOptions =>
    {
        listenOptions.Protocols = HttpProtocols.Http1AndHttp2;
    });
});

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
    version = "7.7.7",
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
