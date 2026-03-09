using KoreNet.GovernanceDashboard.Components;
using KoreNet.GovernanceDashboard.Hubs;
using KoreNet.GovernanceDashboard.Services;

var builder = WebApplication.CreateBuilder(args);

builder.Services.AddRazorComponents()
    .AddInteractiveServerComponents();
builder.Services.AddSignalR();

var postgresConnectionString = builder.Configuration.GetConnectionString("GovernanceDb")
    ?? throw new InvalidOperationException("Connection string 'GovernanceDb' is not configured. Set ConnectionStrings__GovernanceDb or add it to appsettings.json.");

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
