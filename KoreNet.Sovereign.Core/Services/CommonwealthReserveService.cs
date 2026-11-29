using Fabric.Data.Data;
using Fabric.Data.Data.Models.Sovereign;

using KoreNet.Sovereign.Core.Interfaces;
using Microsoft.EntityFrameworkCore;
using System.Security.Cryptography;

namespace KoreNet.Sovereign.Core.Services;

public class CommonwealthReserveService : ICommonwealthReserveService
{
    private readonly FabricDbContext _context;
    private readonly IConstitutionalEnforcementService _constitutionalService;

    public CommonwealthReserveService(FabricDbContext context, IConstitutionalEnforcementService constitutionalService)
    {
        _context = context;
        _constitutionalService = constitutionalService;
    }

    public async Task<CommonwealthReserve> GetReserveAsync(Guid id, CancellationToken ct = default)
    {
        return await _context.CommonwealthReserves
            .Include(r => r.Assets)
            .FirstOrDefaultAsync(r => r.Id == id, ct)
            ?? throw new InvalidOperationException($"Reserve with ID {id} not found");
    }

    public async Task<CommonwealthReserve> CreateReserveAsync(CommonwealthReserve reserve, CancellationToken ct = default)
    {
        reserve.Id = reserve.Id == Guid.Empty ? Guid.NewGuid() : reserve.Id;
        reserve.CreatedAtUtc = DateTime.UtcNow;
        reserve.ModifiedAtUtc = DateTime.UtcNow;
        reserve.IsActive = true;
        _context.CommonwealthReserves.Add(reserve);
        await _context.SaveChangesAsync(ct);
        return reserve;
    }

    public async Task<ReserveAsset> GetAssetAsync(Guid id, CancellationToken ct = default)
    {
        return await _context.ReserveAssets.FindAsync(new object[] { id }, ct)
            ?? throw new InvalidOperationException($"Reserve asset with ID {id} not found");
    }

    public async Task<ReserveAsset> AddAssetAsync(ReserveAsset asset, CancellationToken ct = default)
    {
        asset.Id = asset.Id == Guid.Empty ? Guid.NewGuid() : asset.Id;
        asset.AcquiredAtUtc = DateTime.UtcNow;
        asset.CreatedAtUtc = DateTime.UtcNow;
        asset.ModifiedAtUtc = DateTime.UtcNow;
        asset.IsActive = true;
        _context.ReserveAssets.Add(asset);
        await _context.SaveChangesAsync(ct);
        return asset;
    }

    public async Task<ReserveAsset> UpdateAssetValuationAsync(Guid assetId, decimal newValue, string valuationSource, CancellationToken ct = default)
    {
        var asset = await GetAssetAsync(assetId, ct);
        asset.TotalValue = newValue;
        asset.ValuationSource = valuationSource;
        asset.LastValuationUtc = DateTime.UtcNow;
        asset.ModifiedAtUtc = DateTime.UtcNow;
        await _context.SaveChangesAsync(ct);
        return asset;
    }

    public async Task<ReserveAsset> DisposeAssetAsync(Guid assetId, string reason, CancellationToken ct = default)
    {
        var asset = await GetAssetAsync(assetId, ct);
        asset.DisposedAtUtc = DateTime.UtcNow;
        asset.DisposalReason = reason;
        asset.IsActive = false;
        asset.ModifiedAtUtc = DateTime.UtcNow;
        await _context.SaveChangesAsync(ct);
        return asset;
    }

    public async Task<IEnumerable<ReserveAsset>> GetAssetsByTypeAsync(ReserveAssetType assetType, CancellationToken ct = default)
    {
        return await _context.ReserveAssets.Where(a => a.AssetType == assetType && a.IsActive).ToListAsync(ct);
    }

    public async Task<ProofOfReserves> GetProofOfReservesAsync(Guid id, CancellationToken ct = default)
    {
        return await _context.ProofOfReservesRecords.FindAsync(new object[] { id }, ct)
            ?? throw new InvalidOperationException($"Proof of reserves with ID {id} not found");
    }

    public async Task<ProofOfReserves> GenerateProofOfReservesAsync(Guid reserveId, CancellationToken ct = default)
    {
        var reserve = await GetReserveAsync(reserveId, ct);
        var proof = new ProofOfReserves
        {
            Id = Guid.NewGuid(),
            ReserveId = reserveId,
            AttestationDateUtc = DateTime.UtcNow,
            TotalAssetsValue = reserve.TotalReserveValue,
            TotalLiabilitiesValue = 0,
            NetReserveValue = reserve.TotalReserveValue,
            ValuationCurrency = reserve.ValuationCurrency,
            IsPublished = false,
            CreatedAtUtc = DateTime.UtcNow
        };
        _context.ProofOfReservesRecords.Add(proof);
        await _context.SaveChangesAsync(ct);
        return proof;
    }

    public async Task<ProofOfReserves> PublishProofOfReservesAsync(Guid proofId, CancellationToken ct = default)
    {
        var proof = await GetProofOfReservesAsync(proofId, ct);
        proof.IsPublished = true;
        proof.PublishedAtUtc = DateTime.UtcNow;
        await _context.SaveChangesAsync(ct);
        return proof;
    }

    public async Task<IEnumerable<ProofOfReserves>> GetPublishedProofsAsync(Guid reserveId, CancellationToken ct = default)
    {
        return await _context.ProofOfReservesRecords
            .Where(p => p.ReserveId == reserveId && p.IsPublished)
            .OrderByDescending(p => p.AttestationDateUtc)
            .ToListAsync(ct);
    }

    public async Task<LiquidityBackstopDrawdown> GetBackstopDrawdownAsync(Guid id, CancellationToken ct = default)
    {
        return await _context.LiquidityBackstopDrawdowns.FindAsync(new object[] { id }, ct)
            ?? throw new InvalidOperationException($"Backstop drawdown with ID {id} not found");
    }

    public async Task<LiquidityBackstopDrawdown> RequestBackstopDrawdownAsync(Guid reserveId, decimal amount, string purpose, CancellationToken ct = default)
    {
        var drawdown = new LiquidityBackstopDrawdown
        {
            Id = Guid.NewGuid(),
            ReserveId = reserveId,
            RequestedAmount = amount,
            Purpose = purpose,
            RequestedAtUtc = DateTime.UtcNow,
            CreatedAtUtc = DateTime.UtcNow,
            ModifiedAtUtc = DateTime.UtcNow
        };
        _context.LiquidityBackstopDrawdowns.Add(drawdown);
        await _context.SaveChangesAsync(ct);
        return drawdown;
    }

    public async Task<LiquidityBackstopDrawdown> ApproveBackstopDrawdownAsync(Guid drawdownId, string approvedBy, CancellationToken ct = default)
    {
        var drawdown = await GetBackstopDrawdownAsync(drawdownId, ct);
        drawdown.ApprovedAtUtc = DateTime.UtcNow;
        drawdown.ApprovedBy = approvedBy;
        drawdown.ApprovedAmount = drawdown.RequestedAmount;
        drawdown.ModifiedAtUtc = DateTime.UtcNow;
        await _context.SaveChangesAsync(ct);
        return drawdown;
    }

    public async Task<LiquidityBackstopDrawdown> DisburseBackstopAsync(Guid drawdownId, CancellationToken ct = default)
    {
        var drawdown = await GetBackstopDrawdownAsync(drawdownId, ct);

        // TRUTH-ADOPT: stamping DisbursedAtUtc/DisbursedAmount asserts money
        // moved out of the reserve. That may only happen under payment-identity
        // dedupe and a durable internal-outcome decision. Fail closed — the
        // drawdown is never marked disbursed on denial.
        var instructionHash = CommonwealthTruthGuards.InstructionHash(
            drawdownId, drawdown.ReserveId, drawdown.ApprovedAmount, drawdown.Purpose ?? string.Empty);
        var gate = await CommonwealthTruthGuards.GateDisbursementAsync(
            drawdownId, drawdown.ReserveId, drawdown.ApprovedAmount, drawdown.Purpose ?? string.Empty, ct);
        if (!gate.Granted)
        {
            throw new InvalidOperationException(
                $"Backstop disbursement {drawdownId} denied by settlement-truth gate: {gate.Detail}");
        }

        drawdown.DisbursedAtUtc = DateTime.UtcNow;
        drawdown.DisbursedAmount = drawdown.ApprovedAmount;
        drawdown.ModifiedAtUtc = DateTime.UtcNow;
        await _context.SaveChangesAsync(ct);

        // TRUTH-ADOPT: record the persisted disbursement as an evidence fact
        // (TransportAck-class only — beneficiary credit is never minted here),
        // then complete the deduped execution.
        await CommonwealthTruthGuards.RecordDisbursementAsync(
            drawdownId, drawdown.ReserveId, drawdown.ApprovedAmount,
            drawdown.Purpose ?? string.Empty, instructionHash, ct);
        await CommonwealthTruthGuards.CompleteAsync(gate.ExecutionId, instructionHash, ct);
        return drawdown;
    }

    public async Task<ReserveRebalancing> InitiateRebalancingAsync(Guid reserveId, string reason, CancellationToken ct = default)
    {
        var rebalancing = new ReserveRebalancing
        {
            Id = Guid.NewGuid(),
            ReserveId = reserveId,
            Reason = reason,
            CreatedAtUtc = DateTime.UtcNow
        };
        _context.ReserveRebalancings.Add(rebalancing);
        await _context.SaveChangesAsync(ct);
        return rebalancing;
    }

    public async Task<ReserveRebalancing> CompleteRebalancingAsync(Guid rebalancingId, CancellationToken ct = default)
    {
        var rebalancing = await _context.ReserveRebalancings.FindAsync(new object[] { rebalancingId }, ct)
            ?? throw new InvalidOperationException($"Rebalancing with ID {rebalancingId} not found");
        rebalancing.ExecutedAtUtc = DateTime.UtcNow;
        await _context.SaveChangesAsync(ct);
        return rebalancing;
    }

    public async Task<decimal> GetTotalReserveValueAsync(Guid reserveId, CancellationToken ct = default)
    {
        var reserve = await GetReserveAsync(reserveId, ct);
        return reserve.TotalReserveValue;
    }
}
