using Common.Fabric;
using Common.Fabric.Auth;
using KoreVirtualCardManager.Module;
using KoreVirtualCardManager.Module.Services;
using Microsoft.AspNetCore.Authentication.JwtBearer;
using Common.Fabric.Messaging;

var builder = WebApplication.CreateBuilder(args);

builder.Services.AddCommonFabric(builder.Configuration);
// KoreID-enforcement Stage 1 - Warn (non-breaking): logs any event-bus publish lacking its own
// KoreID or a sender/predecessor KoreID but still emits. Advance to Enforce per
// docs/runbooks/koreid-enforcement-rollout.md once lineage coverage is 100%.
builder.Services.AddKoreIdEnforcement(Common.Fabric.Messaging.KoreIdEnforcementMode.Warn, requirePredecessor: true);
builder.Services.AddControllers();
builder.Services.AddEndpointsApiExplorer();
builder.Services.AddHealthChecks();
builder.Services.AddKoreVirtualCardManager();

builder.Services.Configure<JwtValidationOptions>(builder.Configuration.GetSection("JwtValidation"));
builder.Services.AddAuthentication(JwtBearerDefaults.AuthenticationScheme)
    .AddJwtBearer(options =>
    {
        var jwtSection = builder.Configuration.GetSection("JwtValidation");
        var jwtOpts = jwtSection.Get<JwtValidationOptions>() ?? new JwtValidationOptions();
        options.RequireHttpsMetadata = false;
        options.SaveToken = true;
        options.TokenValidationParameters = JwtValidationOptions.CreateTokenValidationParameters(jwtOpts);
    });
builder.Services.AddAuthorization();

var app = builder.Build();

app.UseRouting();
app.UseAuthentication();
app.UseAuthorization();
app.MapControllers();
app.MapHealthChecks("/health");
app.MapHealthChecks("/ready");
app.MapGet("/", () => Results.Ok(new { service = "KoreVirtualCardManager", version = "7.7.7", status = "running" }));

app.Run();
