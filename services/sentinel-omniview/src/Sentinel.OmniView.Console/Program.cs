using Microsoft.AspNetCore.Components;
using Microsoft.AspNetCore.Components.Web;
using Sentinel.OmniView.Console.Services;

var builder = WebApplication.CreateBuilder(args);

builder.Services.AddRazorPages();
builder.Services.AddServerSideBlazor();

builder.Services.AddHttpClient<OmniViewClient>(client =>
{
    var baseUrl = builder.Configuration["OmniView:BaseUrl"] ?? "https://omniview.korenet.cloud";
    client.BaseAddress = new Uri(baseUrl);
});

builder.Services.AddHttpClient<KrptEventsClient>(client =>
{
    var baseUrl = builder.Configuration["SentinelKrpt:BaseUrl"] ?? "https://sentinel-krpt.korenet.cloud";
    client.BaseAddress = new Uri(baseUrl);
    client.Timeout = TimeSpan.FromSeconds(10);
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

app.Run();
