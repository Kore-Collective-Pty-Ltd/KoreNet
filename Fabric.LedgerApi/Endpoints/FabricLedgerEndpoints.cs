using Fabric.LedgerApi.Models;
using Fabric.LedgerApi.Services;
using KoreNet.Common.Interfaces;

namespace Fabric.LedgerApi.Endpoints;

public static class FabricLedgerEndpoints
{
    public static IEndpointRouteBuilder MapFabricLedgerEndpoints(this IEndpointRouteBuilder endpoints)
    {
        var group = endpoints.MapGroup("/api/v1/ledger")
            .RequireAuthorization("LedgerShadowAccess");

        group.MapGet("/health", async (
            Fabric.Data.Data.FabricDbContext db,
            CancellationToken ct) =>
        {
            var connected = await db.Database.CanConnectAsync(ct);
            return connected
                ? Results.Ok(new
                {
                    status = "healthy",
                    version = "1.0.0",
                    executionMode = "SHADOW",
                    timestamp = DateTime.UtcNow,
                })
                : Results.Json(new { status = "not_ready" }, statusCode: 503);
        });

        group.MapGet("/board", async (
            FabricLedgerStore store,
            CancellationToken ct) =>
            Results.Ok(await store.GetBoardAsync(ct)));

        group.MapGet("/topology/institutions", async (
            FabricLedgerStore store,
            CancellationToken ct) =>
            Results.Ok(await store.GetInstitutionTopologiesAsync(ct)));

        group.MapPost("/process", async (
            HttpContext context,
            FabricLedgerProcessRequest request,
            FabricLedgerStore store,
            CancellationToken ct) =>
            await ExecuteWriteAsync(context, write => store.RecordProcessAsync(request, write, ct)));

        group.MapPost("/entries", async (
            HttpContext context,
            FabricLedgerEntryRequest request,
            FabricLedgerStore store,
            CancellationToken ct) =>
            await ExecuteWriteAsync(context, write => store.CreateEntryAsync(request, write, ct)));

        group.MapGet("/entries/{entryId}", async (
            string entryId,
            FabricLedgerStore store,
            CancellationToken ct) =>
        {
            var entry = await store.GetEntryAsync(entryId, ct);
            return entry is null ? Results.NotFound() : Results.Ok(entry);
        });

        group.MapGet("/entries", async (
            string? accountId,
            string? entryType,
            DateTime? startDate,
            DateTime? endDate,
            int? pageSize,
            FabricLedgerStore store,
            CancellationToken ct) =>
        {
            var entries = await store.QueryEntriesAsync(
                accountId, entryType, startDate, endDate, pageSize ?? 100, ct);
            return Results.Ok(new { entries, totalCount = entries.Count, nextPageToken = (string?)null });
        });

        group.MapPost("/transactions", async (
            HttpContext context,
            FabricLedgerTransactionRequest request,
            FabricLedgerStore store,
            CancellationToken ct) =>
            await ExecuteWriteAsync(context, write => store.LogTransactionAsync(request, write, ct)));

        group.MapGet("/transactions/{transactionId}", async (
            string transactionId,
            FabricLedgerStore store,
            CancellationToken ct) =>
        {
            var logs = await store.GetTransactionLogsAsync(transactionId, ct);
            return Results.Ok(new
            {
                logs = logs.Select(log => new
                {
                    log.LogId,
                    log.TransactionId,
                    log.TransactionType,
                    log.Status,
                    txHash = log.TransactionHash,
                    log.CreatedAt,
                    log.ExecutionMode,
                }),
            });
        });

        group.MapGet("/state/{ledgerId}", async (
            string ledgerId,
            FabricLedgerStore store,
            CancellationToken ct) =>
        {
            var entries = await store.QueryEntriesAsync(ledgerId, null, null, null, 200, ct);
            var latest = entries.FirstOrDefault();
            return Results.Ok(new
            {
                ledgerId,
                currentHash = latest?.LedgerHash ?? string.Empty,
                entryCount = entries.Count,
                lastEntryAt = latest?.CreatedAt,
                status = "SHADOW",
            });
        });

        group.MapPost("/sync", async (
            HttpContext context,
            FabricLedgerSyncRequest request,
            FabricLedgerStore store,
            CancellationToken ct) =>
            await ExecuteWriteAsync(context, write => store.SyncAsync(request, write, ct)));

        group.MapPost("/reconcile", async (
            HttpContext context,
            FabricLedgerReconciliationRequest request,
            FabricLedgerStore store,
            CancellationToken ct) =>
            await ExecuteWriteAsync(context, write => store.ReconcileAsync(request, write, ct)));

        group.MapGet("/reconcile/{reconciliationId}", async (
            string reconciliationId,
            FabricLedgerStore store,
            CancellationToken ct) =>
        {
            var reconciliation = await store.GetReconciliationAsync(reconciliationId, ct);
            if (reconciliation is null) return Results.NotFound();
            return Results.Ok(new
            {
                reconciliation.ReconciliationId,
                reconciliation.Status,
                reconciliation.ProgressPercent,
                reconciliation.MatchedEntries,
                reconciliation.UnmatchedEntries,
                discrepancies = System.Text.Json.JsonSerializer.Deserialize<List<string>>(
                    reconciliation.DiscrepanciesJson) ?? [],
                reconciliation.StartedAt,
                reconciliation.CompletedAt,
                reconciliation.ExecutionMode,
            });
        });

        var audit = endpoints.MapGroup("/api/v1/audit")
            .RequireAuthorization("LedgerShadowAccess");

        audit.MapPost("/entries", async (
            HttpContext context,
            FabricLedgerAuditRequest request,
            FabricLedgerStore store,
            CancellationToken ct) =>
            await ExecuteWriteAsync(context, write => store.CreateAuditEntryAsync(request, write, ct)));

        audit.MapGet("/entries", async (
            string? resourceType,
            string? resourceId,
            string? actorId,
            DateTime? startDate,
            DateTime? endDate,
            int? pageSize,
            FabricLedgerStore store,
            CancellationToken ct) =>
        {
            var entries = await store.QueryAuditEntriesAsync(
                resourceType, resourceId, actorId, startDate, endDate, pageSize ?? 100, ct);
            return Results.Ok(new
            {
                entries = entries.Select(entry => new
                {
                    entry.AuditId,
                    entry.Action,
                    entry.ActorId,
                    entry.ResourceType,
                    entry.ResourceId,
                    entry.OldValue,
                    entry.NewValue,
                    entry.IpAddress,
                    entry.AuditHash,
                    entry.CreatedAt,
                    entry.ExecutionMode,
                }),
                totalCount = entries.Count,
                nextPageToken = (string?)null,
            });
        });

        var blockchain = endpoints.MapGroup("/api/v1/blockchain")
            .RequireAuthorization("LedgerShadowAccess");

        blockchain.MapPost("/anchor", (
            FabricBlockchainAnchorRequest request,
            HttpContext context) => Results.Json(new
            {
                error = "BLOCKCHAIN_ANCHOR_ADAPTER_NOT_CONFIGURED",
                message = "No external blockchain provider returned a verifiable transaction hash and block number. No anchor was created.",
                request.AnchorId,
                request.Chain,
                correlationId = context.Request.Headers["X-Correlation-ID"].ToString(),
            }, statusCode: StatusCodes.Status424FailedDependency));

        blockchain.MapGet("/anchor/{anchorId}", (string anchorId) => Results.NotFound(new
        {
            error = "ANCHOR_NOT_FOUND",
            anchorId,
            message = "No verified external blockchain anchor exists.",
        }));

        return endpoints;
    }

    private static async Task<IResult> ExecuteWriteAsync<T>(
        HttpContext context,
        Func<LedgerWriteContext, Task<T>> action)
    {
        try
        {
            var mode = context.Request.Headers["X-KoreNet-Ledger-Mode"].ToString();
            if (!mode.Equals("SHADOW", StringComparison.OrdinalIgnoreCase))
            {
                return Results.Conflict(new
                {
                    error = "Fabric ledger routes are shadow-only; X-KoreNet-Ledger-Mode must be SHADOW.",
                });
            }

            if (!Guid.TryParse(context.Request.Headers["X-Correlation-ID"], out var correlationId))
            {
                return Results.BadRequest(new { error = "X-Correlation-ID must be a UUID." });
            }

            var idempotencyKey = context.Request.Headers["X-Idempotency-Key"].ToString().Trim();
            if (idempotencyKey.Length is 0 or > 200)
            {
                return Results.BadRequest(new { error = "X-Idempotency-Key is required and must be at most 200 characters." });
            }

            return Results.Ok(await action(new LedgerWriteContext(correlationId, idempotencyKey)));
        }
        catch (LedgerRequestException ex)
        {
            await PublishHandledErrorAsync(context, ex, "LedgerRequestValidation");
            return Results.BadRequest(new { error = ex.Message });
        }
        catch (LedgerIdempotencyConflictException ex)
        {
            await PublishHandledErrorAsync(context, ex, "LedgerIdempotencyConflict");
            return Results.Conflict(new { error = ex.Message });
        }
    }

    private static async Task PublishHandledErrorAsync(
        HttpContext context,
        Exception exception,
        string operation)
    {
        var logger = context.RequestServices
            .GetRequiredService<ILoggerFactory>()
            .CreateLogger("Fabric.LedgerApi.Endpoints");
        logger.LogWarning(exception, "Ledger request rejected during {Operation}", operation);

        var errorBus = context.RequestServices.GetRequiredService<IErrorEventBus>();
        await errorBus.PublishErrorAsync(new ErrorEvent
        {
            ServiceName = "Fabric.LedgerApi",
            Operation = operation,
            ErrorMessage = exception.Message,
            Severity = "MEDIUM",
            CorrelationId = context.Request.Headers["X-Correlation-ID"].ToString(),
            CausationId = context.Request.Headers["X-Idempotency-Key"].ToString(),
            Timestamp = DateTime.UtcNow,
        }, context.RequestAborted);
    }
}