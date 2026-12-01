using System;
using System.Collections.Generic;
using System.Linq;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Fabric.Data.Data;
using Fabric.Data.Entities;
using KoreNet.TransactionGate.Holds;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.DependencyInjection;

namespace KoreNet.API.Services.Holds
{
    /// <summary>
    /// SQL Server (FabricDbContext) implementation of <see cref="ITransferHoldRepository"/>.
    /// Opens a scope per call so it can be hosted by the singleton hold manager.
    /// </summary>
    public sealed class FabricTransferHoldRepository : ITransferHoldRepository
    {
        private readonly IServiceScopeFactory _scopeFactory;

        public FabricTransferHoldRepository(IServiceScopeFactory scopeFactory)
        {
            _scopeFactory = scopeFactory;
        }

        public async Task<TransferHold?> GetAsync(string holdId, CancellationToken cancellationToken = default)
        {
            using var scope = _scopeFactory.CreateScope();
            var db = scope.ServiceProvider.GetRequiredService<FabricDbContext>();
            var entity = await db.TransferHolds.FirstOrDefaultAsync(h => h.HoldId == holdId, cancellationToken);
            return entity is null ? null : ToDomain(entity);
        }

        public async Task<IReadOnlyList<TransferHold>> GetActiveByTransferIdAsync(string transferId, CancellationToken cancellationToken = default)
        {
            using var scope = _scopeFactory.CreateScope();
            var db = scope.ServiceProvider.GetRequiredService<FabricDbContext>();
            var entities = await db.TransferHolds
                .Where(h => h.TransferId == transferId && h.State == nameof(TransferHoldState.Active))
                .ToListAsync(cancellationToken);
            return entities.Select(ToDomain).ToList();
        }

        public async Task<IReadOnlyList<TransferHold>> GetActiveHoldsAsync(CancellationToken cancellationToken = default)
        {
            using var scope = _scopeFactory.CreateScope();
            var db = scope.ServiceProvider.GetRequiredService<FabricDbContext>();
            var entities = await db.TransferHolds
                .Where(h => h.State == nameof(TransferHoldState.Active))
                .ToListAsync(cancellationToken);
            return entities.Select(ToDomain).ToList();
        }

        /// <summary>
        /// Idempotent save on HoldId — updates in place or inserts.
        /// </summary>
        public async Task SaveAsync(TransferHold hold, CancellationToken cancellationToken = default)
        {
            using var scope = _scopeFactory.CreateScope();
            var db = scope.ServiceProvider.GetRequiredService<FabricDbContext>();

            var entity = await db.TransferHolds.FirstOrDefaultAsync(e => e.HoldId == hold.HoldId, cancellationToken);
            if (entity is null)
            {
                entity = new TransferHoldEntity { Id = Guid.NewGuid(), HoldId = hold.HoldId };
                Apply(entity, hold);
                db.TransferHolds.Add(entity);
            }
            else
            {
                Apply(entity, hold);
            }

            await db.SaveChangesAsync(cancellationToken);
        }

        private static void Apply(TransferHoldEntity e, TransferHold h)
        {
            e.TransferId = h.TransferId;
            e.CorrelationId = h.CorrelationId;
            e.HoldType = h.HoldType.ToString();
            e.State = h.State.ToString();
            e.Reason = h.Reason;
            e.PlacedBy = h.PlacedBy;
            e.PlacedAtUtc = h.PlacedAtUtc;
            e.ApprovedDesignatedAccountId = h.ApprovedDesignatedAccountId;
            e.ApprovedBeneficialHolderId = h.ApprovedBeneficialHolderId;
            e.ResolvedAtUtc = h.ResolvedAtUtc;
            e.ResolvedBy = h.ResolvedBy;
            e.ResolutionReason = h.ResolutionReason;
            e.ReleaseApprovalId = h.ReleaseApprovalId;
            e.LastRevalidatedAtUtc = h.LastRevalidatedAtUtc;
            e.RevalidationCount = h.RevalidationCount;
            e.LastUnmetConditionsJson = JsonSerializer.Serialize(h.LastUnmetConditions);
        }

        private static TransferHold ToDomain(TransferHoldEntity e) => new()
        {
            HoldId = e.HoldId,
            TransferId = e.TransferId,
            CorrelationId = e.CorrelationId,
            HoldType = Enum.TryParse<TransferHoldType>(e.HoldType, out var t)
                ? t
                : TransferHoldType.StaleProcessingHold,
            State = Enum.TryParse<TransferHoldState>(e.State, out var s)
                ? s
                : TransferHoldState.Active,
            Reason = e.Reason,
            PlacedBy = e.PlacedBy,
            PlacedAtUtc = e.PlacedAtUtc,
            ApprovedDesignatedAccountId = e.ApprovedDesignatedAccountId,
            ApprovedBeneficialHolderId = e.ApprovedBeneficialHolderId,
            ResolvedAtUtc = e.ResolvedAtUtc,
            ResolvedBy = e.ResolvedBy,
            ResolutionReason = e.ResolutionReason,
            ReleaseApprovalId = e.ReleaseApprovalId,
            LastRevalidatedAtUtc = e.LastRevalidatedAtUtc,
            RevalidationCount = e.RevalidationCount,
            LastUnmetConditions = string.IsNullOrWhiteSpace(e.LastUnmetConditionsJson)
                ? new List<string>()
                : JsonSerializer.Deserialize<List<string>>(e.LastUnmetConditionsJson) ?? new List<string>()
        };
    }
}
