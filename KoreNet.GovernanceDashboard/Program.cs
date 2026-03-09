using KoreNet.GovernanceDashboard.Components;
using KoreNet.GovernanceDashboard.Hubs;
using KoreNet.GovernanceDashboard.Services;

var builder = WebApplication.CreateBuilder(args);

builder.Services.AddRazorComponents()
    .AddInteractiveServerComponents();
builder.Services.AddSignalR();

var postgresConnectionString = builder.Configuration.GetConnectionString("GovernanceDb")
    ?? "Host=korenetprog.postgres.database.azure.com;Database=korenet_governance;SSL Mode=Require;Trust Server Certificate=true";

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
app.UseStaticFiles();
app.UseRouting();
app.UseAntiforgery();

app.MapHub<GovernanceHub>("/governancehub");
app.MapRazorComponents<App>()
    .AddInteractiveServerRenderMode();

app.Run();
