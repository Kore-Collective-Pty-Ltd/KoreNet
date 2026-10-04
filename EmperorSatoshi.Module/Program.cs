using Common.Fabric.Auth;
using Fabric.Data.Data;
using Microsoft.AspNetCore.Authentication.JwtBearer;
using Microsoft.EntityFrameworkCore;
using KoreNet.Common.Persistence;

var builder = WebApplication.CreateBuilder(args);

var connectionString =
    builder.Configuration.GetConnectionString("FabricDb")
    ?? Environment.GetEnvironmentVariable("KORENET_PG_CONNECTION_STRING")
    ?? throw new InvalidOperationException(
        "ConnectionStrings:FabricDb or KORENET_PG_CONNECTION_STRING is required.");

builder.Services.AddDbContext<FabricDbContext>(options => options.UseKoreDb(connectionString, builder.Configuration));
builder.Services.Configure<JwtValidationOptions>(
    builder.Configuration.GetSection("JwtValidation"));
builder.Services
    .AddAuthentication(JwtBearerDefaults.AuthenticationScheme)
    .AddJwtBearer(options =>
    {
        var validation =
            builder.Configuration.GetSection("JwtValidation").Get<JwtValidationOptions>()
            ?? new JwtValidationOptions();
        options.RequireHttpsMetadata = true;
        options.SaveToken = false;
        options.TokenValidationParameters =
            JwtValidationOptions.CreateTokenValidationParameters(validation);
    });
builder.Services.AddAuthorization();
builder.Services.AddControllers();
builder.Services.AddOpenApi();
builder.Services.AddHealthChecks().AddDbContextCheck<FabricDbContext>("fabric-db");

var app = builder.Build();

app.UseAuthentication();
app.UseAuthorization();
app.MapControllers();
app.MapHealthChecks("/health/live", new() { Predicate = _ => false });
app.MapHealthChecks("/health/ready");
app.MapGet("/", () => Results.Ok(new
{
    service = "EmperorSatoshi.Module",
    version = "1.0.0",
    mode = "READ_ONLY_OBSERVABILITY",
    agentId = "5b8ec159-1e06-438a-92e2-66209e22f83e",
    stateChanges = "GOVERNED_RUNBOOK_ONLY"
}));

app.Run();

public partial class Program;