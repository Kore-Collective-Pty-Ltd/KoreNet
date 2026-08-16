using System.Security.Claims;
using Common.Fabric.Audit;
using Common.Fabric.Auth;
using Common.Fabric.Compliance;
using Common.Fabric.Messaging;
using Common.Fabric.Security;
using Common.Fabric.Services;
using Fabric.Data;
using Fabric.LedgerApi.Endpoints;
using Fabric.LedgerApi.Services;
using KoreNet.Common.Extensions;

var builder = WebApplication.CreateBuilder(args);

builder.Services.AddFabricData(builder.Configuration);
builder.Services.AddKoreNetJwtAuthentication(builder.Configuration);
builder.Services.AddScoped<IEncryptionService, EncryptionService>();
builder.Services.AddScoped<IAuditTrail, AuditTrail>();
builder.Services.AddScoped<ICISVerificationService, CISVerificationService>();
builder.Services.AddScoped<IUccFilingVerificationService, UccFilingVerificationService>();
builder.Services.AddScoped<IRegulatoryComplianceService, RegulatoryComplianceService>();
builder.Services.AddScoped<IMessageBus, MessageBus>();
builder.Services.AddCorrelationEnforcement(CorrelationEnforcementMode.Enforce);
builder.Services.AddSovereignErrorEventBus(builder.Configuration);
builder.Services.AddAuthorization(options =>
{
    options.AddPolicy("LedgerShadowAccess", policy =>
    {
        policy.RequireAuthenticatedUser();
        policy.RequireAssertion(context =>
            context.User.HasClaim("ledger_scope", "shadow.write")
            || context.User.Claims
                .Where(claim => claim.Type is "role" or "roles" || claim.Type == ClaimTypes.Role)
                .SelectMany(claim => claim.Value.Split(',', StringSplitOptions.TrimEntries | StringSplitOptions.RemoveEmptyEntries))
                .Any(role => role.Equals("superadmin", StringComparison.OrdinalIgnoreCase)));
    });
});
builder.Services.AddScoped<FabricLedgerStore>();

var app = builder.Build();

using (var scope = app.Services.CreateScope())
{
    await FabricLedgerSchemaInitializer.InitializeAsync(
        scope.ServiceProvider.GetRequiredService<Fabric.Data.Data.FabricDbContext>());
    await FabricInstitutionTopologyCatalog.InitializeAsync(
        scope.ServiceProvider.GetRequiredService<Fabric.Data.Data.FabricDbContext>());
}

app.UseAuthentication();
app.UseAuthorization();

app.MapGet("/health", async (Fabric.Data.Data.FabricDbContext db, CancellationToken ct) =>
{
    var connected = await db.Database.CanConnectAsync(ct);
    return connected
        ? Results.Ok(new { status = "healthy", service = "fabric-ledger-api", mode = "SHADOW" })
        : Results.Json(new { status = "not_ready", service = "fabric-ledger-api" }, statusCode: 503);
});

app.MapFabricLedgerEndpoints();
app.Run();

public partial class Program;