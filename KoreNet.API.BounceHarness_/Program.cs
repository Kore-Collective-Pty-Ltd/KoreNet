using Microsoft.AspNetCore.Builder;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Hosting;

var builder = WebApplication.CreateBuilder(args);
builder.Services
    .AddControllers()
    .AddApplicationPart(typeof(KoreNet.API.Controllers.BounceBackController).Assembly);
builder.Services.AddLogging();

var app = builder.Build();
app.MapControllers();
app.MapGet("/health", () => Results.Ok(new { status = "healthy", harness = "bounce-back" }));

app.Run();
