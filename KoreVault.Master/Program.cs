using Microsoft.AspNetCore.Builder;
using Common.Fabric.Messaging;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Hosting;
using Microsoft.EntityFrameworkCore;
using Fabric.Data.Data;
using KoreNet.Common.Extensions;
using Common.Fabric;
using KoreVault.Master.Extensions;
using KoreNet.Common.Persistence;

var builder = WebApplication.CreateBuilder(args);

// Always use Azure PostgreSQL
var connectionString = Environment.GetEnvironmentVariable("KV_DB_DSN") ??
    builder.Configuration.GetConnectionString("KoreVaultDb") ??
    KoreDb.ResolveConnectionString(builder.Configuration, "FabricSqlDb") ??
    Environment.GetEnvironmentVariable("POSTGRES_CONNECTION_STRING") ??
    throw new InvalidOperationException("KoreVaultDb connection string is not configured. Set KV_DB_DSN, ConnectionStrings__KoreVaultDb, KORENET_SQL_CONNECTION_STRING, or POSTGRES_CONNECTION_STRING (legacy pg arm).");

builder.Services.AddDbContext<FabricDbContext>(options =>
    options.UseKoreDb(connectionString, builder.Configuration));

builder.Services.AddControllers();

// Sovereign Error Event Bus - All errors logged, shown, and sent on Azure Service Bus - no exceptions
builder.Services.AddSovereignErrorEventBus(builder.Configuration);

// Common.Fabric registers the Key Vault-backed ILickKeyService, IEncryptionService,
// IAuditTrail and compliance dependencies the master vault services rely on.
builder.Services.AddCommonFabric(builder.Configuration);
// KoreID-enforcement Stage 1 - Warn (non-breaking): logs any event-bus publish lacking its own
// KoreID or a sender/predecessor KoreID but still emits. Advance to Enforce per
// docs/runbooks/koreid-enforcement-rollout.md once lineage coverage is 100%.
builder.Services.AddKoreIdEnforcement(Common.Fabric.Messaging.KoreIdEnforcementMode.Warn, requirePredecessor: true);

// KoreVault Master vault, SWIFT MT103, quantum key rotation and cross-vault
// arbitrage services consumed by KoreVaultMasterController.
builder.Services.AddKoreVaultMasterServices();

builder.Services.AddCors(options =>
{
    options.AddDefaultPolicy(policy =>
    {
        policy.AllowAnyOrigin()
              .AllowAnyMethod()
              .AllowAnyHeader();
    });
});

var app = builder.Build();

app.UseCors();
app.UseRouting();
app.MapControllers();

app.MapGet("/health", () => Results.Ok(new { status = "healthy", timestamp = DateTime.UtcNow, database = "postgresql" }));

app.Run();
