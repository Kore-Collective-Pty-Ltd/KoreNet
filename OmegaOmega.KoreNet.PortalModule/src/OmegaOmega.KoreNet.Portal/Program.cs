using Microsoft.AspNetCore.Builder;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Hosting;
using OmegaOmega.KoreNet.Core.Options;
using OmegaOmega.KoreNet.Core.Services;
using OmegaOmega.KoreNet.Infrastructure.Services;
using OmegaOmega.KoreNet.Infrastructure.Extensions;
using OmegaOmega.KoreNet.Infrastructure.Hubs;
using KoreNet.Common.Extensions;
using KoreNet.Shared.Extensions;
using KoreNet.Config.Extensions;
using KoreNet.Auth.Extensions;
using KoreNet.Auth.Services;

var builder = WebApplication.CreateBuilder(args);

builder.Services.AddRazorPages();
builder.Services.AddServerSideBlazor();

builder.Services.Configure<OmegaOmegaPortalOptions>(
    builder.Configuration.GetSection("OmegaOmegaPortal"));

// Add KoreNet shared library services
builder.Services.AddKoreNetCommon();
builder.Services.AddKoreNetShared();
builder.Services.AddKoreNetConfig(builder.Configuration);
builder.Services.AddKoreNetAuth(builder.Configuration);

// Add KoreNet integration services (REST clients for all KoreNet modules)
builder.Services.AddKoreNetIntegration(builder.Configuration);
builder.Services.AddKoreNetSignalR();

// Register OmegaOmega portal-specific services (API implementations)
builder.Services.AddSingleton<IVisibilityService, ApiVisibilityService>();
builder.Services.AddSingleton<IVaultSummaryService, ApiVaultSummaryService>();
builder.Services.AddSingleton<IRailSummaryService, ApiRailSummaryService>();
builder.Services.AddSingleton<IQuestHyperledgerQuantumService, ApiQuestHyperledgerQuantumService>();

// Use KoreNet.Auth RoleContextService as the primary role context
// The OmegaOmega portal's IRoleContextService interface is compatible
builder.Services.AddSingleton<OmegaOmega.KoreNet.Core.Services.IRoleContextService>(_ =>
{
    // Default role is Admin, can be changed at runtime through UI.
    return new OmegaOmega.KoreNet.Infrastructure.Services.RoleContextService();
});

var app = builder.Build();

if (!app.Environment.IsDevelopment())
{
    app.UseExceptionHandler("/Error");
    app.UseHsts();
}

app.UseHttpsRedirection();
app.Use(async (context, next) =>
{
    context.Response.OnStarting(() =>
    {
        var headers = context.Response.Headers;
        headers["X-Content-Type-Options"] = "nosniff";
        headers["X-Frame-Options"] = "SAMEORIGIN";
        headers["X-XSS-Protection"] = "1; mode=block";
        headers["Referrer-Policy"] = "strict-origin-when-cross-origin";
        var ct = context.Response.ContentType;
        if (ct != null && ct.StartsWith("text/html", StringComparison.OrdinalIgnoreCase))
            headers["Cache-Control"] = "no-cache, no-store, must-revalidate";
        return Task.CompletedTask;
    });
    await next();
});
app.UseStaticFiles();
app.UseRouting();

app.MapBlazorHub();
app.MapHub<KoreNetHub>("/korenet-hub");
app.MapFallbackToPage("/_Host");
app.MapGet("/health", () => Results.Ok(new { status = "Healthy" }));

// QUEST Hyperledger Quantum — spec-backed registry surface. Read endpoints
// proxy KoreNet.API /api/v1/quest-hyperledger/*; an unreachable backend
// returns the service's UNAVAILABLE state rather than fabricated panels.
app.MapGet("/quest-hyperledger/state", async (IQuestHyperledgerQuantumService svc, CancellationToken ct) =>
{
    var state = await svc.GetStateAsync(ct);
    return state.Available ? Results.Ok(state) : Results.Json(state, statusCode: 503);
});
app.MapGet("/quest-hyperledger/diagnostics", async (IQuestHyperledgerQuantumService svc, CancellationToken ct) =>
{
    var diag = await svc.GetDiagnosticsAsync(ct);
    return diag is null ? Results.StatusCode(503) : Results.Ok(diag);
});
app.MapPost("/quest-hyperledger/convert", async (QuestConvertRequest req, IQuestHyperledgerQuantumService svc, CancellationToken ct) =>
{
    var quote = await svc.ConvertAsync(req.Amount, req.From, req.To, ct);
    return quote is null ? Results.StatusCode(503) : Results.Ok(quote);
});

app.Run();

internal sealed record QuestConvertRequest(decimal Amount, string From, string To);
