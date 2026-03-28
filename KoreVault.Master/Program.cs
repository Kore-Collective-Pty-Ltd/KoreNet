using Microsoft.AspNetCore.Builder;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Hosting;
using Microsoft.EntityFrameworkCore;
using Fabric.Data.Data;
using KoreNet.Common.Extensions;

var builder = WebApplication.CreateBuilder(args);

// Always use Azure PostgreSQL
var connectionString = Environment.GetEnvironmentVariable("KV_DB_DSN") ?? 
    builder.Configuration.GetConnectionString("KoreVaultDb") ?? 
    $"Host={Environment.GetEnvironmentVariable("POSTGRES_HOST") ?? "korenetprog.postgres.database.azure.com"};Database=korenet_fabric;Username={Environment.GetEnvironmentVariable("POSTGRES_USER") ?? "bryanadmin"};Password={Environment.GetEnvironmentVariable("POSTGRES_PASSWORD") ?? "S!exy!@#12345"};SSL Mode=Require;Trust Server Certificate=true";

builder.Services.AddDbContext<FabricDbContext>(options =>
    options.UseNpgsql(connectionString));

builder.Services.AddControllers();

// Sovereign Error Event Bus - All errors logged, shown, and sent on Azure Service Bus - no exceptions
builder.Services.AddSovereignErrorEventBus(builder.Configuration);

builder.Services.AddCors(options =>
{
    options.AddDefaultPolicy(policy =>
    {
        policy.AllowAnyOrigin()
              .AllowAnyMethod()
              .AllowAnyHeader();
    });
});

var app = builder.Build();

app.UseCors();
app.UseRouting();
app.MapControllers();

app.MapGet("/health", () => Results.Ok(new { status = "healthy", timestamp = DateTime.UtcNow, database = "postgresql" }));

app.Run();
