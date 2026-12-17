using Azure.Core;
using Azure.Identity;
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

builder.Services.AddOptions<BankConfiguration>()
    .Bind(builder.Configuration.GetSection("Bank"))
    .Validate(bank => !string.IsNullOrWhiteSpace(bank.Code), "Bank:Code is required")
    .Validate(bank => !string.IsNullOrWhiteSpace(bank.Name), "Bank:Name is required")
    .Validate(bank => System.Text.RegularExpressions.Regex.IsMatch(
        bank.SwiftBic ?? string.Empty,
        "^[A-Z0-9]{8}([A-Z0-9]{3})?$"), "Bank:SwiftBic is invalid")
    .Validate(bank => !string.IsNullOrWhiteSpace(bank.SarbLicense), "Bank:SarbLicense is required")
    .ValidateOnStart();
builder.Services.AddOptions<EdgeNodeConfiguration>()
    .Bind(builder.Configuration.GetSection("EdgeNode"))
    .Validate(config => config.DataSovereignty.CrossBorderBlocked,
        "EdgeNode:DataSovereignty:CrossBorderBlocked must remain true")
    .ValidateOnStart();
builder.Services.AddHttpClient();
builder.Services.AddSingleton<TokenCredential>(_ => new DefaultAzureCredential(
    new DefaultAzureCredentialOptions
    {
        ExcludeInteractiveBrowserCredential = true
    }));

var authAuthority = builder.Configuration["Auth:Authority"];
if (!Uri.TryCreate(authAuthority, UriKind.Absolute, out var authorityUri)
    || authorityUri.Scheme != Uri.UriSchemeHttps
    || !string.Equals(authorityUri.Host, "login.microsoftonline.com", StringComparison.OrdinalIgnoreCase))
{
    throw new InvalidOperationException(
        "Auth:Authority must be a real Microsoft Entra HTTPS tenant authority.");
}
if (string.IsNullOrWhiteSpace(builder.Configuration["Auth:Audience"]))
{
    throw new InvalidOperationException("Auth:Audience is required.");
}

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
builder.Services.AddSingleton<IPostgresConnectionFactory, EntraPostgresConnectionFactory>();
builder.Services.AddSingleton<IObservationAuditStore, PostgresObservationAuditStore>();
builder.Services.AddSingleton<IPaymentRailRegistry, PaymentRailRegistry>();
builder.Services.AddSingleton<ICorridorManager, CorridorManager>();
builder.Services.AddSingleton<IJurisdictionRouter, JurisdictionRouter>();
builder.Services.AddHostedService<HeartbeatService>();
builder.Services.AddHostedService<ComplianceReportingService>();

builder.Services.AddControllers();
builder.Services.AddGrpc();
builder.Services.AddHealthChecks()
    .AddCheck<EdgeNodeHealthCheck>("edge_node", tags: ["live", "ready", "startup"])
    .AddCheck<CentralClusterHealthCheck>("central_cluster", tags: ["ready"])
    .AddCheck<DatabaseHealthCheck>("database", tags: ["ready"]);

var app = builder.Build();

app.UseSerilogRequestLogging();
app.UseRouting();
app.UseAuthentication();
app.UseAuthorization();

// Prometheus metrics
app.UseHttpMetrics();
app.MapMetrics();

app.MapControllers();
app.MapHealthChecks("/health/live", new()
{
    Predicate = check => check.Tags.Contains("live")
});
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
