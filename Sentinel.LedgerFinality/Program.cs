using Microsoft.AspNetCore.Server.Kestrel.Core;
using Sentinel.LedgerFinality;
using Sentinel.LedgerFinality.Data;

var builder = WebApplication.CreateBuilder(args);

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
});

builder.Services.AddSentinelLedgerFinality(builder.Configuration);
builder.Services.AddSentinelLedgerFinalityWorkers();

builder.Services.AddHealthChecks()
    .AddDbContextCheck<LedgerFinalityDbContext>("database");

var app = builder.Build();

app.MapHealthChecks("/health");

await app.Services.EnsureLedgerFinalityDatabaseAsync();

app.Run();

public partial class Program { }
