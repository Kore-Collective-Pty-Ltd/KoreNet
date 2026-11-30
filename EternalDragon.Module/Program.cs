using Azure.Messaging.ServiceBus;
using Common.Fabric;
using Common.Fabric.Security;
using EternalDragon.Module.Services;
using Fabric.Data;
using Common.Fabric.Messaging;

var builder = WebApplication.CreateBuilder(args);

builder.Services.AddCommonFabric(builder.Configuration);
// KoreID-enforcement Stage 1 - Warn (non-breaking): logs any event-bus publish lacking its own
// KoreID or a sender/predecessor KoreID but still emits. Advance to Enforce per
// docs/runbooks/koreid-enforcement-rollout.md once lineage coverage is 100%.
builder.Services.AddKoreIdEnforcement(Common.Fabric.Messaging.KoreIdEnforcementMode.Warn, requirePredecessor: true);
builder.Services.AddControllers();
builder.Services.AddEndpointsApiExplorer();

// Persistence — all data access via the Fabric data layer (SQL Server).
// Connection resolves via ConnectionStrings:FabricDb / FABRIC_DB_CONNECTION_STRING /
// AZURE_SQL_CONNECTION_STRING.
builder.Services.AddFabricData(builder.Configuration);

// Azure Service Bus
var sbConnection = builder.Configuration["ServiceBus:ConnectionString"]
    ?? Environment.GetEnvironmentVariable("SERVICEBUS_CONNECTION_STRING")
    ?? throw new InvalidOperationException("SERVICEBUS_CONNECTION_STRING is required.");

var sbClient = new ServiceBusClient(sbConnection);
builder.Services.AddSingleton(sbClient);
builder.Services.AddSingleton(_ => sbClient.CreateSender("korenet-continuity-events"));

// Custodian RSA signing via Key Vault (LICK ILICKKeyService)
builder.Services.AddScoped<ILICKKeyService, LICKKeyService>();
builder.Services.AddScoped<ICustodianSigningService, CustodianSigningService>();

// Services
builder.Services.AddScoped<IChronicleService, ChronicleService>();
builder.Services.AddScoped<IDoctrineService, DoctrineService>();

builder.Services.AddHealthChecks()
    .AddDbContextCheck<Fabric.Data.Data.FabricDbContext>("eternal-dragon-db");

var app = builder.Build();

// Ensure the EternalDragon fold-in tables exist. Fabric.Data migrations are not
// compiled into any assembly, so Database.MigrateAsync() cannot create them;
// this idempotent script covers both dbo (current image) and fabric (post-642df05d34).
await EnsureEternalDragonSchemaAsync(app);

app.UseRouting();
app.MapControllers();
app.MapHealthChecks("/health");
app.MapHealthChecks("/health/ready");
app.MapHealthChecks("/health/live");

app.MapGet("/", () => Results.Ok(new
{
    Service = "EternalDragon.Module",
    Version = "1.0.0",
    Doctrine = "Civilization must outlive cycles of collapse.",
    Modules = new[] { "ChronicleStore", "DoctrineEngine", "CustodianRegistry" }
}));

app.Run();

static async Task EnsureEternalDragonSchemaAsync(WebApplication app)
{
    var logger = app.Services.GetRequiredService<ILoggerFactory>().CreateLogger("EternalDragon.SchemaEnsure");
    try
    {
        var cs = Fabric.Data.DependencyInjection.ResolveFabricDbConnectionString(
            app.Services.GetRequiredService<IConfiguration>(), provider: null);
        if (string.IsNullOrWhiteSpace(cs))
        {
            logger.LogWarning("FabricDb connection string not resolved; skipping EternalDragon schema ensure.");
            return;
        }

        await using var stream = typeof(Program).Assembly
            .GetManifestResourceStream("EternalDragon.Module.Schema.EnsureEternalDragonSchema.sql")
            ?? throw new InvalidOperationException("EnsureEternalDragonSchema.sql embedded resource missing.");
        using var reader = new StreamReader(stream);
        var script = await reader.ReadToEndAsync();

        await using var connection = new Microsoft.Data.SqlClient.SqlConnection(cs);
        await connection.OpenAsync();
        foreach (var batch in script.Split("\nGO", StringSplitOptions.RemoveEmptyEntries))
        {
            var sql = string.Join('\n', batch.Split('\n')
                .Where(l => !l.TrimStart().StartsWith("--")));
            if (string.IsNullOrWhiteSpace(sql)) continue;
            await using var cmd = connection.CreateCommand();
            cmd.CommandText = sql;
            cmd.CommandTimeout = 120;
            await cmd.ExecuteNonQueryAsync();
        }
        logger.LogInformation("EternalDragon schema ensure completed.");
    }
    catch (Exception ex)
    {
        logger.LogError(ex, "EternalDragon schema ensure failed; endpoints will error until schema exists.");
    }
}
