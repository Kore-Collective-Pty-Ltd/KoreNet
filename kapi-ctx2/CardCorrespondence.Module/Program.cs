using CardCorrespondence.Module;
using CardCorrespondence.Module.Services;
using Common.Fabric.Auth;

var builder = WebApplication.CreateBuilder(args);

builder.Services.AddHealthChecks();
builder.Services.AddHttpClient();
builder.Services.AddKoreNetJwtAuthentication(builder.Configuration);
builder.Services.AddAuthorization();
builder.Services.AddCardCorrespondence();
builder.Services.AddScoped<ICardCorrespondenceService, CardCorrespondenceService>();

builder.WebHost.UseUrls("http://0.0.0.0:8080");

var app = builder.Build();

app.UseAuthentication();
app.UseAuthorization();

app.MapHealthChecks("/health/live");
app.MapHealthChecks("/health/ready");

app.MapGet("/", () => Results.Ok(new { service = "cardcorrespondence", version = "77.7.38", status = "running" }));

app.Run();
