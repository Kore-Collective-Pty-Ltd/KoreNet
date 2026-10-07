using Fabric.Data.Data;
using KoreNet.API.Services.CorePlatform;
using Microsoft.EntityFrameworkCore;
using KoreNet.Common.Persistence;

static bool IsMissingOrPlaceholder(string? value)
{
    if (string.IsNullOrWhiteSpace(value)) return true;
    var trimmed = value.Trim();
    return trimmed.StartsWith("${", StringComparison.Ordinal) ||
           trimmed.StartsWith("#{", StringComparison.Ordinal) ||
           trimmed.Equals("placeholder", StringComparison.OrdinalIgnoreCase);
}

static string? GetFirstReal(params string?[] candidates)
{
    foreach (var value in candidates)
    {
        if (!IsMissingOrPlaceholder(value))
        {
            return value;
        }
    }

    return null;
}

var builder = WebApplication.CreateBuilder(args);

if (string.IsNullOrEmpty(Environment.GetEnvironmentVariable("ASPNETCORE_ENVIRONMENT")))
{
    Environment.SetEnvironmentVariable("ASPNETCORE_ENVIRONMENT", "Production");
}

var fabricDbConnectionString = GetFirstReal(
    builder.Configuration.GetConnectionString("FabricDb"),
    builder.Configuration.GetConnectionString("KoreNetDb"),
    KoreNet.Common.Persistence.KoreDb.ResolveConnectionString(builder.Configuration, "FabricSqlDb"),
    builder.Configuration["PostgreSQL:ConnectionString"],
    Environment.GetEnvironmentVariable("DB_CONNECTION_STRING"),
    Environment.GetEnvironmentVariable("FABRIC_DB_CONNECTION_STRING"),
    Environment.GetEnvironmentVariable("POSTGRESQL__CONNECTIONSTRING"),
    Environment.GetEnvironmentVariable("PostgreSQL__ConnectionString"),
    Environment.GetEnvironmentVariable("AZURE_POSTGRESQL_CONNECTION_STRING"),
    Environment.GetEnvironmentVariable("ConnectionStrings__FabricDb"),
    Environment.GetEnvironmentVariable("ConnectionStrings__KoreNetDb"));

if (string.IsNullOrWhiteSpace(fabricDbConnectionString))
{
    throw new InvalidOperationException(
        "[DB-CONNECTION] No PostgreSQL connection string found for credential-lifecycle. " +
        "Set ConnectionStrings:FabricDb or ConnectionStrings__FabricDb.");
}

builder.Services.AddControllers();
builder.Services.AddAuthorization();

builder.Services.AddDbContext<FabricDbContext>(options =>
    options.UseKoreDb(fabricDbConnectionString, builder.Configuration));

builder.Services.AddScoped<ICredentialLifecycleService, CredentialLifecycleService>();

var app = builder.Build();

app.UseAuthorization();
app.MapControllers();

app.MapGet("/health", () => Results.Ok(new
{
    service = "CredentialLifecycle",
    status = "HEALTHY",
    version = "7.7.7",
    timestamp = DateTime.UtcNow.ToString("O")
}));

app.MapGet("/readiness", () => Results.Ok(new
{
    ready = true,
    service = "CredentialLifecycle",
    version = "7.7.7",
    timestamp = DateTime.UtcNow.ToString("O")
}));

app.Run();