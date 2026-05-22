using KoreNet.EdgeNode.Configuration;
using KoreNet.EdgeNode.Services;
using Microsoft.AspNetCore.Authentication.JwtBearer;
using Prometheus;
using Serilog;

var builder = WebApplication.CreateBuilder(args);

Log.Logger = new LoggerConfiguration()
    .ReadFrom.Configuration(builder.Configuration)
    .Enrich.WithProperty("Component", "EdgeNode")
    .Enrich.WithProperty("BankCode", builder.Configuration["BANK_CODE"] ?? "UNKNOWN")
    .CreateLogger();

builder.Host.UseSerilog();

// Bind configuration
builder.Services.Configure<BankConfiguration>(builder.Configuration.GetSection("Bank"));
builder.Services.Configure<EdgeNodeConfiguration>(builder.Configuration.GetSection("EdgeNode"));
builder.Services.Configure<ComplianceConfiguration>(builder.Configuration.GetSection("Compliance"));
builder.Services.Configure<RoutingConfiguration>(builder.Configuration.GetSection("Routing"));

// Authentication
builder.Services.AddAuthentication(JwtBearerDefaults.AuthenticationScheme)
    .AddJwtBearer(options =>
    {
        options.Authority = builder.Configuration["Auth:Authority"];
        options.Audience = builder.Configuration["Auth:Audience"];
    });

builder.Services.AddAuthorization(options =>
{
    options.AddPolicy("BankOperator", policy =>
        policy.RequireClaim("role", "bank-operator", "admin"));
    options.AddPolicy("ComplianceOfficer", policy =>
        policy.RequireClaim("role", "compliance-officer", "admin"));
});

// Core services
builder.Services.AddSingleton<IComplianceEngine, SarbComplianceEngine>();
builder.Services.AddSingleton<ITransactionRelay, TransactionRelayService>();
builder.Services.AddSingleton<IDataSovereigntyGuard, DataSovereigntyGuard>();
builder.Services.AddSingleton<ICentralClusterClient, CentralClusterClient>();
builder.Services.AddSingleton<IEdgeNodeHealthMonitor, EdgeNodeHealthMonitor>();
builder.Services.AddSingleton<IPaymentRailRegistry, PaymentRailRegistry>();
builder.Services.AddSingleton<ICorridorManager, CorridorManager>();
builder.Services.AddSingleton<IJurisdictionRouter, JurisdictionRouter>();
builder.Services.AddHostedService<HeartbeatService>();
builder.Services.AddHostedService<ComplianceReportingService>();

builder.Services.AddControllers();
builder.Services.AddGrpc();
builder.Services.AddHealthChecks()
    .AddCheck<EdgeNodeHealthCheck>("edge_node")
    .AddCheck<CentralClusterHealthCheck>("central_cluster")
    .AddCheck<DatabaseHealthCheck>("database");

var app = builder.Build();

app.UseSerilogRequestLogging();
app.UseRouting();
app.UseAuthentication();
app.UseAuthorization();

// Prometheus metrics
app.UseHttpMetrics();
app.MapMetrics();

app.MapControllers();
app.MapHealthChecks("/health/live", new() { Predicate = _ => true });
app.MapHealthChecks("/health/ready", new()
{
    Predicate = check => check.Tags.Contains("ready")
});
app.MapHealthChecks("/health/startup", new()
{
    Predicate = check => check.Tags.Contains("startup")
});

Log.Information(
    "KoreNet Edge Node starting for bank {BankCode} ({BankName})",
    builder.Configuration["BANK_CODE"],
    builder.Configuration["BANK_NAME"]);

app.Run();
