using Microsoft.AspNetCore.Builder;
using Common.Fabric.Messaging;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Hosting;
using Fabric.Data;
using Fabric.Data.Data;
using KoreNet.Common.Extensions;
using Common.Fabric;
using KoreVault.Master.Extensions;

var builder = WebApplication.CreateBuilder(args);

// KoreVault Master persistence — all data access via the shared Fabric data
// layer (SQL Server). Connection string resolution (ConnectionStrings:FabricDb
// / FABRIC_DB_CONNECTION_STRING / AZURE_SQL_CONNECTION_STRING) happens inside
// AddFabricData and fails closed when unresolved.
builder.Services.AddFabricData(builder.Configuration);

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

app.MapGet("/health", () => Results.Ok(new { status = "healthy", timestamp = DateTime.UtcNow, database = "sqlserver-fabric" }));

app.Run();
