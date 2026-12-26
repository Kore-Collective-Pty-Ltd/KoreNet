using KoreNet.GovernanceDashboard.Components;
using KoreNet.GovernanceDashboard.Hubs;
using KoreNet.GovernanceDashboard.Services;
using KoreNet.Common.Persistence;

var builder = WebApplication.CreateBuilder(args);

builder.Services.AddRazorComponents()
    .AddInteractiveServerComponents();
builder.Services.AddSignalR();

var postgresConnectionString = KoreDb.ResolveConnectionString(builder.Configuration, "GovernanceDb")
    ?? throw new InvalidOperationException("Connection string 'GovernanceDb' is not configured. Set ConnectionStrings__GovernanceDb, KORENET_SQL_CONNECTION_STRING or ConnectionStrings__FabricSqlDb.");

builder.Services.AddSingleton(sp =>
    new GovernanceDashboardDataService(
        postgresConnectionString,
        sp.GetRequiredService<ILogger<GovernanceDashboardDataService>>()));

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
app.UseAntiforgery();

app.MapHub<GovernanceHub>("/governancehub");
app.MapRazorComponents<App>()
    .AddInteractiveServerRenderMode();

app.Run();
