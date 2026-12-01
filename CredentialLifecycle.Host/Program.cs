using Fabric.Data;
using KoreNet.API.Services.CorePlatform;

var builder = WebApplication.CreateBuilder(args);

if (string.IsNullOrEmpty(Environment.GetEnvironmentVariable("ASPNETCORE_ENVIRONMENT")))
{
    Environment.SetEnvironmentVariable("ASPNETCORE_ENVIRONMENT", "Production");
}

builder.Services.AddControllers();
builder.Services.AddAuthorization();

// Credential lifecycle persistence — all data access via the Fabric data layer (SQL Server;
// conn resolves via ConnectionStrings:FabricDb / FABRIC_DB_CONNECTION_STRING /
// AZURE_SQL_CONNECTION_STRING, fail-closed when unset).
builder.Services.AddFabricData(builder.Configuration);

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