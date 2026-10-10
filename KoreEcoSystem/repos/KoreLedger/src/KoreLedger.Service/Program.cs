using KoreLedger.Core;
using KoreLedger.Core.Services;

var builder = WebApplication.CreateBuilder(args);
builder.Logging.ClearProviders();
builder.Logging.AddConsole();

// ── Fail-gate: require DB connection string (SqlServer-first; PostgreSQL arm
//    retained until WO-2026-1005 WS-07). Inline port of
//    KoreDb.ResolveConnectionString — KoreNet.Common is not reachable from this
//    nested repo, so the same config/env precedence is mirrored here. ─────────
var cfg = builder.Configuration;
var connectionString = LedgerDb.IsSqlServer
    ? cfg.GetConnectionString("FabricSqlDb")
        ?? Environment.GetEnvironmentVariable("KORENET_SQL_CONNECTION_STRING")
        ?? Environment.GetEnvironmentVariable("AZURE_SQL_CONNECTION_STRING")
        ?? Environment.GetEnvironmentVariable("FABRIC_SQL_CONNECTION_STRING")
        ?? Environment.GetEnvironmentVariable("SQLSERVER_CONNECTION_STRING")
        ?? cfg.GetConnectionString("SqlServer")
        ?? cfg.GetConnectionString("FabricDbSqlServer")
        ?? cfg.GetConnectionString("FabricDb")
        ?? Environment.GetEnvironmentVariable("DATABASE_CONNECTION_STRING")
        ?? throw new InvalidOperationException(
            "[LEDGER-FATAL] SQL Server provider selected but no connection string found " +
            "(ConnectionStrings:FabricSqlDb / KORENET_SQL_CONNECTION_STRING). No in-memory fallback.")
    : cfg.GetConnectionString("FabricDb")
        ?? Environment.GetEnvironmentVariable("KORENET_PG_CONNECTION_STRING")
        ?? Environment.GetEnvironmentVariable("FABRIC_DB_CONNECTION_STRING")
        ?? Environment.GetEnvironmentVariable("AZURE_POSTGRESQL_CONNECTION_STRING")
        ?? Environment.GetEnvironmentVariable("DATABASE_CONNECTION_STRING")
        ?? throw new InvalidOperationException(
            "[LEDGER-FATAL] PostgreSQL (legacy) provider selected but no connection string found " +
            "(ConnectionStrings:FabricDb / KORENET_PG_CONNECTION_STRING). No in-memory fallback.");

// ── Provider-neutral data source ──────────────────────────────────────────────
var dataSource = new LedgerDb(connectionString);
builder.Services.AddSingleton(dataSource);
builder.Services.AddSingleton<LedgerService>(sp =>
    new LedgerService(sp.GetRequiredService<LedgerDb>(),
                      sp.GetRequiredService<ILogger<LedgerService>>()));
builder.Services.AddSingleton<ParityEngine>();

var app = builder.Build();

// ── Schema migration on startup ──────────────────────────────────────────────
var logger = app.Services.GetRequiredService<ILogger<Program>>();
try
{
    await LedgerService.EnsureSchemaAsync(dataSource);
    logger.LogInformation("[LEDGER] Schema ready.");
}
catch (Exception ex)
{
    logger.LogCritical(ex, "[LEDGER-FATAL] Schema migration failed. Aborting.");
    throw;
}

// ── Health endpoint ───────────────────────────────────────────────────────────
app.MapGet("/health", async (LedgerDb ds) =>
{
    try
    {
        await using var conn = await ds.OpenConnectionAsync();
        await using var cmd = conn.CreateCommand();
        cmd.CommandText = "SELECT 1";
        await cmd.ExecuteScalarAsync();
        return Results.Ok(new { status = "ok", service = "korenet-ledger", timestamp = DateTimeOffset.UtcNow });
    }
    catch (Exception ex)
    {
        return Results.Json(
            new { status = "degraded", error = ex.Message },
            statusCode: 503);
    }
});

// ── POST /api/v1/ledger/entries ───────────────────────────────────────────────
app.MapPost("/api/v1/ledger/entries", async (PostEntryRequest req, LedgerService svc) =>
{
    var entry = await svc.PostEntryAsync(
        req.AccountId, req.TransactionId, req.EntryType,
        req.Amount, req.Currency, req.Narrative);
    return Results.Created($"/api/v1/ledger/accounts/{req.AccountId}/entries/{entry.EntryId}", entry);
});

// ── GET /api/v1/ledger/accounts/{accountId}/balance ──────────────────────────
app.MapGet("/api/v1/ledger/accounts/{accountId}/balance", async (string accountId, LedgerService svc) =>
{
    var balance = await svc.GetAccountBalanceAsync(accountId);
    return Results.Ok(new { accountId, balance, currency = "USD", timestamp = DateTimeOffset.UtcNow });
});

// ── GET /api/v1/ledger/accounts/{accountId}/entries ──────────────────────────
app.MapGet("/api/v1/ledger/accounts/{accountId}/entries", async (string accountId, LedgerService svc) =>
{
    var entries = await svc.GetAccountEntriesAsync(accountId);
    return Results.Ok(entries);
});

// ── GET /api/v1/ledger/credit-lines/{institutionId} ──────────────────────────
app.MapGet("/api/v1/ledger/credit-lines/{institutionId}", async (string institutionId, LedgerService svc) =>
{
    var result = await svc.CheckCreditLineAsync(institutionId);
    return Results.Ok(result);
});

// ── PUT /api/v1/ledger/credit-lines/{institutionId} ──────────────────────────
app.MapPut("/api/v1/ledger/credit-lines/{institutionId}", async (string institutionId, SetCreditLimitRequest req, LedgerService svc) =>
{
    await svc.SetCreditLimitAsync(institutionId, req.Limit);
    return Results.Ok(new { institutionId, limit = req.Limit });
});

// ── GET /api/v1/ledger/exposure/{institutionId}/{counterpartyId} ──────────────
app.MapGet("/api/v1/ledger/exposure/{institutionId}/{counterpartyId}", async (
    string institutionId, string counterpartyId,
    decimal collateral, LedgerService svc) =>
{
    var result = await svc.CalculateExposureAsync(institutionId, counterpartyId, collateral);
    return Results.Ok(result);
});

logger.LogInformation("[LEDGER] KoreLedger service starting on port 8080.");
app.Run("http://0.0.0.0:8080");

// ── Request models ────────────────────────────────────────────────────────────
record PostEntryRequest(
    string AccountId,
    string TransactionId,
    string EntryType,
    decimal Amount,
    string Currency,
    string? Narrative = null);

record SetCreditLimitRequest(decimal Limit);
