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

app.Run();
