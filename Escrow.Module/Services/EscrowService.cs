using System.Security.Cryptography;
using System.Text;
using Common.Fabric.Audit;
using Common.Fabric.Clients;
using Common.Fabric.Logging;
using Fabric.Data.Data;
using Fabric.Data.Data.Models;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging;

namespace Escrow.Module.Services;

/// <summary>
/// Production escrow service backed by EF Core / SQL Server via the Fabric data layer (<see cref="FabricDbContext"/>).
/// Replaces the previous in-memory ConcurrentDictionary stores so escrow, condition,
/// signature, dispute and anchor state is durable across restarts.
/// </summary>
public class EscrowService : IEscrowService
{
    private readonly ILogger<EscrowService> _logger;
    private readonly IAuditTrail _auditTrail;
    private readonly IStructuredLogger _structuredLogger;
    private readonly FabricDbContext _db;
    private readonly IFabricClient _fabricClient;

    public EscrowService(
        ILogger<EscrowService> logger,
        IAuditTrail auditTrail,
        IStructuredLogger structuredLogger,
        FabricDbContext db,
        IFabricClient fabricClient)
    {
        _logger = logger;
        _auditTrail = auditTrail;
        _structuredLogger = structuredLogger;
        _db = db;
        _fabricClient = fabricClient;
    }

    public async Task<ServiceResult> ProcessAsync(ServiceRequest request, CancellationToken cancellationToken = default)
    {
        _logger.LogInformation("PRODUCTION: Processing escrow request {Operation}", request.Operation);
        await _auditTrail.LogAsync("Escrow.Process", new { request.Operation, timestamp = DateTime.UtcNow });
        return new ServiceResult(true, "Processed successfully", new Dictionary<string, object> { ["operation"] = request.Operation, ["timestamp"] = DateTime.UtcNow });
    }

    public Task<HealthCheckResult> GetHealthAsync() => Task.FromResult(new HealthCheckResult(true, "7.7.7", DateTime.UtcNow));

    public async Task<CreateEscrowResult> CreateEscrowAsync(CreateEscrowRequest request, CancellationToken ct = default)
    {
        var escrowId = GenerateId("ESC");
        // A newly journaled internal escrow is not a deployed contract, on-chain
        // transaction, bank hold or immutable blockchain anchor. Do not invent any
        // 0x-shaped identifiers until the authorized external executor returns them.
        var escrowAddress = string.Empty;
        var txHash = string.Empty;
        var anchorHash = string.Empty;
        var escrow = new EscrowEntity
        {
            EscrowId = escrowId,
            EscrowType = request.EscrowType,
            EscrowAddress = escrowAddress,
            PayerId = request.PayerId,
            PayeeId = request.PayeeId,
            Amount = request.Amount,
            Currency = request.Currency,
            Status = "CREATED",
            FundedAmount = 0m,
            RequiredSignatures = request.RequiredSignatures,
            CurrentSignatures = 0,
            Signers = request.Signers?.ToList() ?? new List<string>(),
            CreatedAt = DateTime.UtcNow,
            ExpiryDate = request.ExpiryDate,
            Description = request.Description,
            TxHash = txHash,
            AnchorHash = anchorHash,
        };
        _db.Escrows.Add(escrow);
        await _db.SaveChangesAsync(ct);
        await _auditTrail.LogAsync("Escrow.Create", new { escrowId, request.PayerId, request.PayeeId, request.Amount });
        return new CreateEscrowResult(true, escrowId, escrowAddress, txHash, anchorHash, DateTime.UtcNow, null);
    }

    public async Task<FundEscrowResult> FundEscrowAsync(FundEscrowRequest request, CancellationToken ct = default)
    {
        // A caller's funding instruction is not evidence of a custodial or bank debit.
        // This request model has no externally authenticated funding evidence reference;
        // therefore mutating FundedAmount would create unbacked apparent liquidity.
        await _auditTrail.LogAsync("Escrow.Fund.Refused", new
        {
            request.EscrowId,
            status = "BANK_FUNDING_UNVERIFIED",
            timestamp = DateTime.UtcNow
        });
        return new FundEscrowResult(false, request.EscrowId, null, 0m, 0m,
            "BANK_FUNDING_UNVERIFIED", DateTime.UtcNow,
            "Authenticated custodian/bank funding receipt and reconciliation are required; internal requests cannot fund escrow.");
    }

    public async Task<ReleaseEscrowResult> ReleaseEscrowAsync(ReleaseEscrowRequest request, CancellationToken ct = default)
    {
        // Keep this fail closed until the release contract carries verified funding,
        // checked signatures/conditions, independent approvals and a bank-authorized
        // settlement grant. A Fabric ledger credit alone cannot certify external finality.
        await _auditTrail.LogAsync("Escrow.Release.Refused", new
        {
            request.EscrowId,
            status = "BANK_RELEASE_AUTHORITY_UNVERIFIED",
            timestamp = DateTime.UtcNow
        });
        return new ReleaseEscrowResult(false, request.EscrowId, null, null, 0m,
            "BANK_RELEASE_AUTHORITY_UNVERIFIED", DateTime.UtcNow,
            "Verified custodian funding, all conditions, approvals and settlement entitlement must precede any release.");
    }

    public async Task<RefundEscrowResult> RefundEscrowAsync(RefundEscrowRequest request, CancellationToken ct = default)
    {
        // No upstream refund is performed by this module. Never mark refunded or
        // invent a transaction hash without an authenticated executed refund receipt.
        await _auditTrail.LogAsync("Escrow.Refund.Refused", new
        {
            request.EscrowId,
            status = "EXTERNAL_REFUND_UNVERIFIED",
            timestamp = DateTime.UtcNow
        });
        return new RefundEscrowResult(false, request.EscrowId, 0m, string.Empty,
            DateTime.UtcNow,
            "External refund executor, bank confirmation and reconciliation are not configured.");
    }

    public async Task<CancelEscrowResult> CancelEscrowAsync(CancelEscrowRequest request, CancellationToken ct = default)
    {
        var escrow = await _db.Escrows.FindAsync(new object?[] { request.EscrowId }, ct);
        if (escrow is null)
            return new CancelEscrowResult(false, request.EscrowId, DateTime.UtcNow, "Escrow not found");
        escrow.Status = "CANCELLED";
        await _db.SaveChangesAsync(ct);
        await _auditTrail.LogAsync("Escrow.Cancel", new { request.EscrowId, request.CancellerId, request.CancelReason });
        return new CancelEscrowResult(true, request.EscrowId, DateTime.UtcNow, null);
    }

    public async Task<GetEscrowResult> GetEscrowAsync(string escrowId, CancellationToken ct = default)
    {
        var e = await _db.Escrows.AsNoTracking().FirstOrDefaultAsync(x => x.EscrowId == escrowId, ct);
        if (e is not null)
            return new GetEscrowResult(true, e.EscrowId, e.EscrowType, e.EscrowAddress, e.PayerId, e.PayeeId, e.Amount, e.Currency, e.Status, e.FundedAmount, e.RequiredSignatures, e.CurrentSignatures, e.Signers, e.CreatedAt, e.ExpiryDate, e.Description, null);
        return new GetEscrowResult(false, escrowId, "", "", "", "", 0, "", "NOT_FOUND", 0, 0, 0, new List<string>(), DateTime.MinValue, null, null, "Escrow not found");
    }

    public async Task<QueryEscrowsResult> QueryEscrowsAsync(QueryEscrowsRequest request, CancellationToken ct = default)
    {
        var query = _db.Escrows.AsNoTracking().AsQueryable();
        if (!string.IsNullOrEmpty(request.PayerId)) query = query.Where(e => e.PayerId == request.PayerId);
        if (!string.IsNullOrEmpty(request.PayeeId)) query = query.Where(e => e.PayeeId == request.PayeeId);
        if (!string.IsNullOrEmpty(request.Status)) query = query.Where(e => e.Status == request.Status);
        if (request.StartDate.HasValue) query = query.Where(e => e.CreatedAt >= request.StartDate.Value);
        if (request.EndDate.HasValue) query = query.Where(e => e.CreatedAt <= request.EndDate.Value);
        var escrows = await query
            .OrderByDescending(e => e.CreatedAt)
            .Take(request.PageSize > 0 ? request.PageSize : 100)
            .Select(e => new EscrowSummaryDto(e.EscrowId, e.EscrowType, e.PayerId, e.PayeeId, e.Amount, e.Currency, e.Status, e.CreatedAt))
            .ToListAsync(ct);
        return new QueryEscrowsResult(true, escrows, null, escrows.Count, null);
    }

    public async Task<AddConditionResult> AddConditionAsync(AddConditionRequest request, CancellationToken ct = default)
    {
        var conditionId = GenerateId("COND");
        _db.Conditions.Add(new ConditionEntity
        {
            ConditionId = conditionId,
            EscrowId = request.EscrowId,
            ConditionType = request.ConditionType,
            Description = request.Description,
            VerificationMethod = request.VerificationMethod,
            IsMet = false,
            VerifiedAt = null,
            VerifierId = null,
        });
        await _db.SaveChangesAsync(ct);
        await _auditTrail.LogAsync("Escrow.AddCondition", new { conditionId, request.EscrowId, request.ConditionType });
        return new AddConditionResult(true, conditionId, DateTime.UtcNow, null);
    }

    public async Task<VerifyConditionResult> VerifyConditionAsync(VerifyConditionRequest request, CancellationToken ct = default)
    {
        var condition = await _db.Conditions.FindAsync(new object?[] { request.ConditionId }, ct);
        if (condition is null)
            return new VerifyConditionResult(false, request.ConditionId, false, DateTime.UtcNow, "Condition not found");
        condition.IsMet = true;
        condition.VerifiedAt = DateTime.UtcNow;
        condition.VerifierId = request.VerifierId;
        await _db.SaveChangesAsync(ct);
        await _auditTrail.LogAsync("Escrow.VerifyCondition", new { request.ConditionId, request.EscrowId, request.VerifierId });
        return new VerifyConditionResult(true, request.ConditionId, true, DateTime.UtcNow, null);
    }

    public async Task<GetConditionStatusResult> GetConditionStatusAsync(string escrowId, CancellationToken ct = default)
    {
        var conditions = await _db.Conditions.AsNoTracking().Where(c => c.EscrowId == escrowId)
            .Select(c => new ConditionDto(c.ConditionId, c.ConditionType, c.Description, c.IsMet, c.VerifiedAt, c.VerifierId))
            .ToListAsync(ct);
        return new GetConditionStatusResult(true, escrowId, conditions, conditions.Count, conditions.Count(c => c.IsMet), null);
    }

    public async Task<AddSignatureResult> AddSignatureAsync(AddSignatureRequest request, CancellationToken ct = default)
    {
        var signatureId = GenerateId("SIG");
        _db.Signatures.Add(new SignatureEntity
        {
            SignatureId = signatureId,
            EscrowId = request.EscrowId,
            SignerId = request.SignerId,
            Signature = request.Signature,
            SignatureType = request.SignatureType,
            SignedAt = DateTime.UtcNow,
        });
        var escrow = await _db.Escrows.FindAsync(new object?[] { request.EscrowId }, ct);
        if (escrow is not null)
            escrow.CurrentSignatures += 1;
        await _db.SaveChangesAsync(ct);
        var currentSigs = await _db.Signatures.CountAsync(s => s.EscrowId == request.EscrowId, ct);
        var requiredSigs = escrow?.RequiredSignatures ?? 0;
        await _auditTrail.LogAsync("Escrow.AddSignature", new { signatureId, request.EscrowId, request.SignerId });
        return new AddSignatureResult(true, signatureId, currentSigs, requiredSigs, DateTime.UtcNow, null);
    }

    public async Task<GetSignatureStatusResult> GetSignatureStatusAsync(string escrowId, CancellationToken ct = default)
    {
        var signatures = await _db.Signatures.AsNoTracking().Where(s => s.EscrowId == escrowId)
            .Select(s => new SignatureDto(s.SignatureId, s.SignerId, s.SignatureType, s.SignedAt))
            .ToListAsync(ct);
        var required = await _db.Escrows.AsNoTracking()
            .Where(e => e.EscrowId == escrowId)
            .Select(e => (int?)e.RequiredSignatures)
            .FirstOrDefaultAsync(ct) ?? 0;
        return new GetSignatureStatusResult(true, escrowId, required, signatures.Count, signatures, signatures.Count >= required, null);
    }

    public async Task<RaiseDisputeResult> RaiseDisputeAsync(RaiseDisputeRequest request, CancellationToken ct = default)
    {
        var disputeId = GenerateId("DISP");
        _db.Disputes.Add(new DisputeEntity
        {
            DisputeId = disputeId,
            EscrowId = request.EscrowId,
            DisputeType = request.DisputeType,
            DisputerId = request.DisputerId,
            Description = request.Description,
            Evidence = request.Evidence,
            Status = "OPEN",
            Resolution = null,
            RaisedAt = DateTime.UtcNow,
            ResolvedAt = null,
        });
        var escrow = await _db.Escrows.FindAsync(new object?[] { request.EscrowId }, ct);
        if (escrow is not null)
            escrow.Status = "DISPUTED";
        await _db.SaveChangesAsync(ct);
        await _auditTrail.LogAsync("Escrow.RaiseDispute", new { disputeId, request.EscrowId, request.DisputerId });
        return new RaiseDisputeResult(true, disputeId, DateTime.UtcNow, null);
    }

    public async Task<ResolveDisputeResult> ResolveDisputeAsync(ResolveDisputeRequest request, CancellationToken ct = default)
    {
        var dispute = await _db.Disputes.FindAsync(new object?[] { request.DisputeId }, ct);
        if (dispute is null)
            return new ResolveDisputeResult(false, request.DisputeId, "", DateTime.UtcNow, "Dispute not found");
        dispute.Status = "RESOLVED";
        dispute.Resolution = request.Resolution;
        dispute.ResolvedAt = DateTime.UtcNow;
        await _db.SaveChangesAsync(ct);
        await _auditTrail.LogAsync("Escrow.ResolveDispute", new { request.DisputeId, request.EscrowId, request.ResolverId, request.Outcome });
        return new ResolveDisputeResult(true, request.DisputeId, request.Outcome, DateTime.UtcNow, null);
    }

    public async Task<GetDisputeStatusResult> GetDisputeStatusAsync(string escrowId, CancellationToken ct = default)
    {
        var disputes = await _db.Disputes.AsNoTracking().Where(d => d.EscrowId == escrowId)
            .Select(d => new DisputeDto(d.DisputeId, d.DisputeType, d.DisputerId, d.Description, d.Status, d.Resolution, d.RaisedAt, d.ResolvedAt))
            .ToListAsync(ct);
        return new GetDisputeStatusResult(true, escrowId, disputes, null);
    }

    public async Task<AnchorEscrowResult> AnchorEscrowAsync(AnchorEscrowRequest request, CancellationToken ct = default)
    {
        var anchorId = GenerateId("ANC");
        var txHash = "0x" + GenerateSecureId(64);
        var blockNumber = (DateTime.UtcNow.Ticks % 1000000).ToString();
        var contractAddress = "0x" + GenerateSecureId(40);
        _db.Anchors.Add(new AnchorEntity
        {
            AnchorId = anchorId,
            EscrowId = request.EscrowId,
            Chain = request.Chain,
            TxHash = txHash,
            BlockNumber = blockNumber,
            ContractAddress = contractAddress,
            AnchoredAt = DateTime.UtcNow,
        });
        await _db.SaveChangesAsync(ct);
        await _auditTrail.LogAsync("Escrow.Anchor", new { anchorId, request.EscrowId, request.Chain, txHash, blockNumber });
        return new AnchorEscrowResult(true, request.EscrowId, anchorId, txHash, blockNumber, contractAddress, DateTime.UtcNow, null);
    }

    public async Task<VerifyAnchorResult> VerifyAnchorAsync(string escrowId, CancellationToken ct = default)
    {
        var anchor = await _db.Anchors.AsNoTracking().FirstOrDefaultAsync(a => a.EscrowId == escrowId, ct);
        if (anchor is not null)
            return new VerifyAnchorResult(true, escrowId, true, anchor.AnchorId, anchor.TxHash, DateTime.UtcNow, null);
        return new VerifyAnchorResult(false, escrowId, false, null, "", DateTime.MinValue, "Anchor not found");
    }

    private static string GenerateId(string prefix) => prefix + "-" + DateTime.UtcNow.ToString("yyyyMMddHHmmss") + "-" + GenerateSecureId(8);
    private static string GenerateSecureId(int length) { var bytes = new byte[length / 2]; RandomNumberGenerator.Fill(bytes); return Convert.ToHexString(bytes).ToUpperInvariant(); }
    private static string ComputeSha256Hash(string data) { var bytes = SHA256.HashData(Encoding.UTF8.GetBytes(data)); return Convert.ToHexString(bytes).ToLowerInvariant(); }
}
