var builder = WebApplication.CreateBuilder(args);
builder.Services.AddLogging();
builder.Services.AddHealthChecks();
builder.WebHost.UseUrls("http://+:80");
var app = builder.Build();
app.MapHealthChecks("/healthz");
await app.RunAsync();
