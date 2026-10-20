using Common.Fabric;
using Common.Fabric.Auth;
using Fabric.Data.Data;
using KoreNet.API.Services.AssetLifecycle;
using Microsoft.EntityFrameworkCore;
using OpenTelemetry.Trace;
using KoreNet.Common.Persistence;

var builder = WebApplication.CreateBuilder(args);

builder.Services.AddCommonFabric(builder.Configuration);
builder.Services.AddKoreNetJwtAuthentication(builder.Configuration);

builder.Services.AddControllers();
builder.Services.AddEndpointsApiExplorer();
builder.Services.AddSwaggerGen(c =>
{
    var xmlFile = $"{System.Reflection.Assembly.GetExecutingAssembly().GetName().Name}.xml";
    var xmlPath = Path.Combine(AppContext.BaseDirectory, xmlFile);
    if (File.Exists(xmlPath))
    {
        c.IncludeXmlComments(xmlPath, includeControllerXmlComments: true);
    }
});

var connectionString = builder.Configuration.GetConnectionString("FabricDb")
    ?? Environment.GetEnvironmentVariable("DATABASE_CONNECTION_STRING")
    ?? KoreDb.ResolveConnectionString(builder.Configuration, "FabricSqlDb")
    ?? Environment.GetEnvironmentVariable("KORENET_SQL_CONNECTION_STRING")
    ?? throw new InvalidOperationException(
        "FAIL-CLOSED: no database connection string configured (DATABASE_CONNECTION_STRING / KORENET_SQL_CONNECTION_STRING).");

builder.Services.AddDbContext<FabricDbContext>(options => options.UseKoreDb(connectionString, builder.Configuration));

// The real implementations, source-linked from KoreNet.API — same code the API runs.
builder.Services.AddScoped<IAssetPermissionsService, AssetPermissionsService>();
builder.Services.AddScoped<INetworkTokenService, KoreNet.API.Services.AssetLifecycle.NetworkTokenService>();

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
});

var app = builder.Build();

app.UseSwagger();
app.UseSwaggerUI();

if (string.IsNullOrEmpty(Environment.GetEnvironmentVariable("KUBERNETES_SERVICE_HOST")))
    app.UseHttpsRedirection();

app.UseAuthentication();
app.UseAuthorization();
app.MapControllers();

app.MapGet("/health", () => Results.Ok(new { status = "healthy", module = "NetworkTokenService", version = "7.7.7", evidence_basis = "process is running and serving HTTP; no dependency was probed" }));
app.MapGet("/healthz", () => Results.Ok(new { status = "healthy", module = "NetworkTokenService", version = "7.7.7", evidence_basis = "process is running and serving HTTP; no dependency was probed" }));

app.MapGet("/readyz", async (FabricDbContext db) =>
    await db.Database.CanConnectAsync()
        ? Results.Ok(new { status = "ready", evidence_basis = "FabricDbContext.Database.CanConnectAsync()" })
        : Results.Json(new { status = "not-ready", evidence_basis = "FabricDbContext.Database.CanConnectAsync()" }, statusCode: StatusCodes.Status503ServiceUnavailable));

app.MapGet("/health/ready", async (FabricDbContext db) =>
    await db.Database.CanConnectAsync()
        ? Results.Ok(new { status = "ready", evidence_basis = "FabricDbContext.Database.CanConnectAsync()" })
        : Results.Json(new { status = "not-ready", evidence_basis = "FabricDbContext.Database.CanConnectAsync()" }, statusCode: StatusCodes.Status503ServiceUnavailable));

await app.RunAsync();
