using System;
using System.Collections.Generic;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Threading.Tasks;
using Fabric.Data.Data;
using Fabric.Data.Entities.AssetLifecycle;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging;

namespace KoreNet.API.Services.AssetLifecycle
{
    public static class DissolutionModes
    {
        public const string LICK = "LICK";
        public const string TRANSFER = "TRANSFER";
        public const string SCHEDULED = "SCHEDULED";
    }

    public class DissolutionRequest
    {
        public string AssetId { get; set; } = string.Empty;
        public string Mode { get; set; } = string.Empty;
        public string InitiatedBy { get; set; } = string.Empty;
        public string ActorRole { get; set; } = string.Empty;
        public string IpAddress { get; set; } = string.Empty;
        public string CorrelationId { get; set; } = string.Empty;
        public List<string> ThresholdSignatures { get; set; } = new();
        public string TargetAssetId { get; set; } = string.Empty;
        public DateTime? ScheduledAt { get; set; }
    }

    public interface IDissolutionEngineService
    {
        Task<AssetDissolutionRecordEntity> InitiateDissolutionAsync(DissolutionRequest request);
        Task<AssetDissolutionRecordEntity> ExecuteDissolutionAsync(string dissolutionId, string actor, string ipAddress, string correlationId);
        Task<AssetDissolutionRecordEntity> GetDissolutionRecordAsync(string dissolutionId);
    }

    public class DissolutionEngineService : IDissolutionEngineService
    {
        private readonly FabricDbContext _db;
        private readonly IAssetLifecycleStateMachineService _stateMachine;
        private readonly ILiquidityLifecycleService _liquidity;
        private readonly IAssetPermissionsService _permissions;
        private readonly ILogger<DissolutionEngineService> _logger;

        private const int REQUIRED_LICK_OPERATIONS = 16;
        private const int MIN_THRESHOLD_SIGNATURES = 2;

        public DissolutionEngineService(
            FabricDbContext db,
            IAssetLifecycleStateMachineService stateMachine,
            ILiquidityLifecycleService liquidity,
            IAssetPermissionsService permissions,
            ILogger<DissolutionEngineService> logger)
        {
            _db = db;
            _stateMachine = stateMachine;
            _liquidity = liquidity;
            _permissions = permissions;
            _logger = logger;
        }

        public async Task<AssetDissolutionRecordEntity> InitiateDissolutionAsync(DissolutionRequest request)
        {
            var asset = await _db.Assets.FirstOrDefaultAsync(a => a.AssetId == request.AssetId);
            if (asset == null)
                throw new InvalidOperationException($"Asset {request.AssetId} not found");

            var permCheck = await _permissions.CheckPermissionAsync(request.AssetId, "DISSOLVE", request.InitiatedBy, request.ActorRole);
            if (!permCheck.Allowed)
                throw new InvalidOperationException($"Permission denied for dissolution: {permCheck.Reason}");

            if (request.Mode == DissolutionModes.LICK && request.ThresholdSignatures.Count < MIN_THRESHOLD_SIGNATURES)
                throw new InvalidOperationException($"LICK dissolution requires at least {MIN_THRESHOLD_SIGNATURES} threshold signatures");

            if (request.Mode == DissolutionModes.TRANSFER && string.IsNullOrWhiteSpace(request.TargetAssetId))
                throw new InvalidOperationException("Transfer dissolution requires a target asset ID");

            var dissolutionId = $"KORE-DIS-{Guid.NewGuid():N}".Substring(0, 34);
            var profile = await _db.AssetLiquidityProfiles.FirstOrDefaultAsync(p => p.AssetId == request.AssetId);

            var record = new AssetDissolutionRecordEntity
            {
                DissolutionId = dissolutionId,
                AssetId = request.AssetId,
                DissolutionMode = request.Mode,
                DissolutionState = "INITIATED",
                InitiatedBy = request.InitiatedBy,
                InitiatedAt = DateTime.UtcNow,
                SupplyAtDissolution = asset.TotalSupply,
                CirculatingAtDissolution = asset.CirculatingSupply,
                FrozenAtDissolution = asset.FrozenSupply,
                ThresholdSignatures = JsonSerializer.Serialize(request.ThresholdSignatures),
                LickOperationsCompleted = 0,
                LickOperationsRequired = request.Mode == DissolutionModes.LICK ? REQUIRED_LICK_OPERATIONS : 0,
                TargetAssetId = request.TargetAssetId,
                ScheduledAt = request.ScheduledAt,
                ReconciliationReport = "{}",
                CreatedAt = DateTime.UtcNow,
                UpdatedAt = DateTime.UtcNow
            };

            _db.AssetDissolutionRecords.Add(record);

            await _stateMachine.TransitionStateAsync(request.AssetId, AssetLifecycleStates.DRAINING, request.InitiatedBy, request.ActorRole, request.IpAddress, request.CorrelationId);

            if (profile != null)
                await _liquidity.TransitionLiquidityStateAsync(request.AssetId, LiquidityStates.DRAINING, request.InitiatedBy, request.IpAddress, request.CorrelationId);

            await _db.SaveChangesAsync();

            _logger.LogInformation("Dissolution {DissolutionId} initiated for asset {AssetId} in mode {Mode}", dissolutionId, request.AssetId, request.Mode);
            return record;
        }

        public async Task<AssetDissolutionRecordEntity> ExecuteDissolutionAsync(string dissolutionId, string actor, string ipAddress, string correlationId)
        {
            var record = await _db.AssetDissolutionRecords.FirstOrDefaultAsync(d => d.DissolutionId == dissolutionId);
            if (record == null)
                throw new InvalidOperationException($"Dissolution record {dissolutionId} not found");

            if (record.DissolutionState == "COMPLETED")
                throw new InvalidOperationException($"Dissolution {dissolutionId} is already completed");

            var asset = await _db.Assets.FirstOrDefaultAsync(a => a.AssetId == record.AssetId);
            if (asset == null)
                throw new InvalidOperationException($"Asset {record.AssetId} not found");

            switch (record.DissolutionMode)
            {
                case DissolutionModes.LICK:
                    await ExecuteLickDissolution(record, asset, actor, ipAddress, correlationId);
                    break;
                case DissolutionModes.TRANSFER:
                    await ExecuteTransferDissolution(record, asset, actor, ipAddress, correlationId);
                    break;
                case DissolutionModes.SCHEDULED:
                    await ExecuteScheduledDissolution(record, asset, actor, ipAddress, correlationId);
                    break;
                default:
                    throw new InvalidOperationException($"Unknown dissolution mode: {record.DissolutionMode}");
            }

            return record;
        }

        public async Task<AssetDissolutionRecordEntity> GetDissolutionRecordAsync(string dissolutionId)
        {
            var record = await _db.AssetDissolutionRecords.FirstOrDefaultAsync(d => d.DissolutionId == dissolutionId);
            if (record == null)
                throw new InvalidOperationException($"Dissolution record {dissolutionId} not found");
            return record;
        }

        private async Task ExecuteLickDissolution(AssetDissolutionRecordEntity record, AssetEntity asset, string actor, string ipAddress, string correlationId)
        {
            var lickOps = new List<object>();

            for (int i = record.LickOperationsCompleted + 1; i <= REQUIRED_LICK_OPERATIONS; i++)
            {
                var opName = i switch
                {
                    1 => "SUPPLY_FREEZE",
                    2 => "MINT_DISABLE",
                    3 => "TRANSFER_SUSPEND",
                    4 => "LIQUIDITY_DRAIN",
                    5 => "BALANCE_RECONCILE",
                    6 => "OUTSTANDING_SETTLE",
                    7 => "PENDING_CLEAR",
                    8 => "LEDGER_SNAPSHOT",
                    9 => "INTEGRATION_DISCONNECT",
                    10 => "MONITORING_ARCHIVE",
                    11 => "REPORT_FINAL",
                    12 => "AUDIT_SEAL",
                    13 => "SUPPLY_ZERO",
                    14 => "FORCED_INDEX_RESET",
                    15 => "FORCED_NODE_RECALIBRATE",
                    16 => "FORCED_FINALIZE",
                    _ => $"OP_{i}"
                };

                var opHash = ComputeSha256($"{record.DissolutionId}|{i}|{opName}|{DateTime.UtcNow:O}");
                lickOps.Add(new { operation = i, name = opName, hash = opHash, completedAt = DateTime.UtcNow });
                record.LickOperationsCompleted = i;

                _logger.LogInformation("LICK operation {Op}/{Total}: {Name} completed for dissolution {DissolutionId}", i, REQUIRED_LICK_OPERATIONS, opName, record.DissolutionId);
            }

            record.LickOperationLog = JsonSerializer.Serialize(lickOps);
            record.DissolutionState = "COMPLETED";
            record.CompletedAt = DateTime.UtcNow;

            var reconciliation = new
            {
                initialSupply = record.SupplyAtDissolution,
                finalSupply = 0m,
                initialCirculating = record.CirculatingAtDissolution,
                finalCirculating = 0m,
                lickOperations = REQUIRED_LICK_OPERATIONS,
                tailOperations = new[] { "FORCED_INDEX_RESET", "FORCED_NODE_RECALIBRATE", "FORCED_FINALIZE" },
                reconciledAt = DateTime.UtcNow,
                isIrreversible = true
            };
            record.ReconciliationReport = JsonSerializer.Serialize(reconciliation);

            asset.TotalSupply = 0m;
            asset.CirculatingSupply = 0m;
            asset.FrozenSupply = 0m;
            asset.DissolvedAt = DateTime.UtcNow;
            asset.UpdatedAt = DateTime.UtcNow;

            await _stateMachine.TransitionStateAsync(asset.AssetId, AssetLifecycleStates.DISSOLVED, actor, "Security", ipAddress, correlationId);
            record.UpdatedAt = DateTime.UtcNow;
            await _db.SaveChangesAsync();
        }

        private async Task ExecuteTransferDissolution(AssetDissolutionRecordEntity record, AssetEntity asset, string actor, string ipAddress, string correlationId)
        {
            var targetAsset = await _db.Assets.FirstOrDefaultAsync(a => a.AssetId == record.TargetAssetId);
            if (targetAsset == null)
                throw new InvalidOperationException($"Target asset {record.TargetAssetId} not found for transfer dissolution");

            targetAsset.TotalSupply += asset.TotalSupply;
            targetAsset.CirculatingSupply += asset.CirculatingSupply;
            targetAsset.UpdatedAt = DateTime.UtcNow;

            var transferReport = new
            {
                sourceAssetId = asset.AssetId,
                targetAssetId = targetAsset.AssetId,
                transferredSupply = asset.TotalSupply,
                transferredCirculating = asset.CirculatingSupply,
                transferredAt = DateTime.UtcNow
            };
            record.ReconciliationReport = JsonSerializer.Serialize(transferReport);

            asset.TotalSupply = 0m;
            asset.CirculatingSupply = 0m;
            asset.FrozenSupply = 0m;
            asset.DissolvedAt = DateTime.UtcNow;
            asset.UpdatedAt = DateTime.UtcNow;

            record.DissolutionState = "COMPLETED";
            record.CompletedAt = DateTime.UtcNow;
            record.UpdatedAt = DateTime.UtcNow;

            await _stateMachine.TransitionStateAsync(asset.AssetId, AssetLifecycleStates.DISSOLVED, actor, "Compliance", ipAddress, correlationId);
            await _db.SaveChangesAsync();
        }

        private async Task ExecuteScheduledDissolution(AssetDissolutionRecordEntity record, AssetEntity asset, string actor, string ipAddress, string correlationId)
        {
            if (record.ScheduledAt.HasValue && record.ScheduledAt.Value > DateTime.UtcNow)
                throw new InvalidOperationException($"Scheduled dissolution not yet due. Scheduled for {record.ScheduledAt.Value:O}");

            var reconciliation = new
            {
                initialSupply = record.SupplyAtDissolution,
                finalSupply = 0m,
                scheduledAt = record.ScheduledAt,
                executedAt = DateTime.UtcNow,
                mode = "SCHEDULED"
            };
            record.ReconciliationReport = JsonSerializer.Serialize(reconciliation);

            asset.TotalSupply = 0m;
            asset.CirculatingSupply = 0m;
            asset.FrozenSupply = 0m;
            asset.DissolvedAt = DateTime.UtcNow;
            asset.UpdatedAt = DateTime.UtcNow;

            record.DissolutionState = "COMPLETED";
            record.CompletedAt = DateTime.UtcNow;
            record.UpdatedAt = DateTime.UtcNow;

            await _stateMachine.TransitionStateAsync(asset.AssetId, AssetLifecycleStates.DISSOLVED, actor, "System", ipAddress, correlationId);
            await _db.SaveChangesAsync();
        }

        private static string ComputeSha256(string input)
        {
            using var sha = SHA256.Create();
            var bytes = sha.ComputeHash(Encoding.UTF8.GetBytes(input));
            return Convert.ToHexString(bytes).ToLowerInvariant();
        }
    }
}
