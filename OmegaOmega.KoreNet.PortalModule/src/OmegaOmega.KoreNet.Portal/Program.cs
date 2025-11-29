using Microsoft.AspNetCore.Builder;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Hosting;
using OmegaOmega.KoreNet.Core.Options;
using OmegaOmega.KoreNet.Core.Services;
using OmegaOmega.KoreNet.Infrastructure.Services;

var builder = WebApplication.CreateBuilder(args);

builder.Services.AddRazorPages();
builder.Services.AddServerSideBlazor();

builder.Services.Configure<OmegaOmegaPortalOptions>(
    builder.Configuration.GetSection("OmegaOmegaPortal"));

builder.Services.AddSingleton<IVisibilityService, InMemoryVisibilityService>();
builder.Services.AddSingleton<IVaultSummaryService, InMemoryVaultSummaryService>();
builder.Services.AddSingleton<IRailSummaryService, InMemoryRailSummaryService>();
builder.Services.AddSingleton<IRoleContextService>(_ =>
{
    // Default role is Admin, can be changed at runtime through UI.
    return new RoleContextService();
});

var app = builder.Build();

if (!app.Environment.IsDevelopment())
{
    app.UseExceptionHandler("/Error");
    app.UseHsts();
}

app.UseHttpsRedirection();
app.UseStaticFiles();
app.UseRouting();

app.MapBlazorHub();
app.MapFallbackToPage("/_Host");
app.MapGet("/health", () => Results.Ok(new { status = "Healthy" }));

app.Run();
