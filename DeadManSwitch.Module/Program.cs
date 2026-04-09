using KoreNet.DeadManSwitch.Controllers;
using KoreNet.DeadManSwitch.Services;
using Microsoft.AspNetCore.Builder;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Hosting;

var builder = WebApplication.CreateBuilder(args);

// Add services
builder.Services.AddControllers();
builder.Services.AddEndpointsApiExplorer();
builder.Services.AddSwaggerGen(c =>
{
    c.SwaggerDoc("v1", new() { Title = "Dead Man Switch API", Version = "v1" });
});

// Add HttpClient for external API calls
builder.Services.AddHttpClient();

// Register Dead Man Switch services
builder.Services.AddSingleton<IDeadManSwitchService, DeadManSwitchService>();
builder.Services.AddSingleton<IDeadManSwitchWithdrawalService, DeadManSwitchWithdrawalService>();

// Add hosted service for monitoring
builder.Services.AddHostedService<KoreNet.DeadManSwitch.Workers.DeadManSwitchMonitorWorker>();

// Configure logging
builder.Services.AddLogging();

// Configure URLs (use port 52956 to match KoreNet.API HTTP port)
builder.WebHost.UseUrls("http://localhost:52956");

var app = builder.Build();

// Configure middleware
if (app.Environment.IsDevelopment())
{
    app.UseSwagger();
    app.UseSwaggerUI();
}

app.UseRouting();
app.MapControllers();

// Health check endpoint
app.MapGet("/health", () => Results.Ok(new
{
    status = "healthy",
    timestamp = DateTime.UtcNow,
    service = "Dead-Man-Switch"
}));

Console.WriteLine("======================================================================");
Console.WriteLine("🔐 DEAD MAN SWITCH API");
Console.WriteLine("======================================================================");
Console.WriteLine($"⏰ Started: {DateTime.UtcNow:yyyy-MM-dd HH:mm:ss} UTC");
Console.WriteLine($"🌐 Listening: http://localhost:52956");
Console.WriteLine($"📖 Swagger: http://localhost:52956/swagger");
Console.WriteLine($"❤️  Health: http://localhost:52956/health");
Console.WriteLine("======================================================================");
Console.WriteLine();

app.Run();
