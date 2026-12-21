using System.Text.Json;
using Fabric.Data.Data;
using Fabric.Data.Data.Models;
using Microsoft.AspNetCore.Mvc;
using Microsoft.EntityFrameworkCore;

namespace ALIE.Module.Controllers;

/// <summary>
/// Sovereign liquidity objectives API consumed by the governed runbook executor
/// (<c>sovereign-liquidity-production-deploy-v1</c> phase 4). The objective
/// document is stored verbatim; idempotent on <c>objective_id</c> — a retry with
/// the same id returns the existing registration instead of duplicating.
/// </summary>
[ApiController]
[Route("api/v1/objectives")]
public sealed class ObjectivesV1Controller : ControllerBase
{
    private readonly IDbContextFactory<FabricDbContext> _dbFactory;

    public ObjectivesV1Controller(IDbContextFactory<FabricDbContext> dbFactory)
    {
        _dbFactory = dbFactory;
    }

    /// <summary>List registered liquidity objectives (scalar projection only).</summary>
    [HttpGet]
    public async Task<IActionResult> List(CancellationToken ct)
    {
        await using var db = await _dbFactory.CreateDbContextAsync(ct);
        var rows = await db.AlieObjectives
            .OrderByDescending(o => o.RegisteredAt)
            .Select(o => new
            {
                objectiveId = o.ObjectiveId,
                entity = o.Entity,
                currency = o.Currency,
                isActive = o.IsActive,
                registeredAt = o.RegisteredAt,
                updatedAt = o.UpdatedAt,
            })
            .ToListAsync(ct);
        return Ok(new { objectives = rows, count = rows.Count });
    }

    /// <summary>Fetch one objective document by id.</summary>
    [HttpGet("{objectiveId}")]
    public async Task<IActionResult> Get(string objectiveId, CancellationToken ct)
    {
        await using var db = await _dbFactory.CreateDbContextAsync(ct);
        var row = await db.AlieObjectives.FindAsync([objectiveId], ct);
        if (row is null)
        {
            return NotFound(new { error = $"objective '{objectiveId}' not registered" });
        }
        return Content(row.Document, "application/json");
    }

    /// <summary>
    /// Register (or idempotently re-register) a liquidity objective. Accepts the
    /// runbook's objective schema (<c>objective_id</c> / <c>objectiveId</c>);
    /// unknown fields are preserved in the stored document.
    /// </summary>
    [HttpPost]
    public async Task<IActionResult> Register([FromBody] JsonElement payload, CancellationToken ct)
    {
        if (payload.ValueKind != JsonValueKind.Object)
        {
            return BadRequest(new { error = "objective payload must be a JSON object" });
        }

        var objectiveId =
            (payload.TryGetProperty("objective_id", out var sn) ? sn.GetString() : null)
            ?? (payload.TryGetProperty("objectiveId", out var cc) ? cc.GetString() : null);
        if (string.IsNullOrWhiteSpace(objectiveId))
        {
            return BadRequest(new { error = "objective_id is required" });
        }

        var entity =
            (payload.TryGetProperty("entity", out var en) ? en.GetString() : null) ?? string.Empty;
        var currency =
            (payload.TryGetProperty("currency", out var cu) ? cu.GetString() : null) ?? string.Empty;
        var idemKey = Request.Headers["Idempotency-Key"].ToString();
        var now = DateTime.UtcNow;
        var document = payload.GetRawText();

        await using var db = await _dbFactory.CreateDbContextAsync(ct);
        var existing = await db.AlieObjectives.FindAsync([objectiveId], ct);
        if (existing is not null)
        {
            existing.Entity = entity;
            existing.Currency = currency;
            existing.Document = document;
            existing.UpdatedAt = now;
            if (!string.IsNullOrEmpty(idemKey))
            {
                existing.IdempotencyKey = idemKey;
            }
            await db.SaveChangesAsync(ct);
            return Ok(new
            {
                objectiveId,
                status = "registered",
                idempotentReplay = true,
                updatedAt = now,
            });
        }

        db.AlieObjectives.Add(new LiquidityObjectiveEntity
        {
            ObjectiveId = objectiveId,
            Entity = entity,
            Currency = currency,
            IsActive = true,
            RegisteredAt = now,
            UpdatedAt = now,
            IdempotencyKey = idemKey ?? string.Empty,
            Document = document,
        });
        await db.SaveChangesAsync(ct);
        return Ok(new
        {
            objectiveId,
            status = "registered",
            idempotentReplay = false,
            registeredAt = now,
        });
    }
}
