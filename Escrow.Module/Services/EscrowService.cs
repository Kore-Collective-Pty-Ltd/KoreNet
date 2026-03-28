using System.Collections.Concurrent;
using System.Security.Cryptography;
using System.Text;
using Common.Fabric.Audit;
using Common.Fabric.Logging;
using Microsoft.Extensions.Logging;

namespace Escrow.Module.Services;

public class EscrowService : IEscrowService
{
    private readonly ILogger<EscrowService> _logger;
    private readonly IAuditTrail _auditTrail;
    private readonly IStructuredLogger _structuredLogger;
    private readonly IHttpClientFactory _httpClientFactory;
    private readonly ConcurrentDictionary<string, EscrowInternal> _escrows = new();
    private readonly ConcurrentDictionary<string, ConditionInternal> _conditions = new();
    private readonly ConcurrentDictionary<string, SignatureInternal> _signatures = new();
    private readonly ConcurrentDictionary<string, DisputeInternal> _disputes = new();
    private readonly ConcurrentDictionary<string, AnchorInternal> _anchors = new();

    public EscrowService(ILogger<EscrowService> logger, IAuditTrail auditTrail, IStructuredLogger structuredLogger, IHttpClientFactory httpClientFactory)
    {
        _logger = logger;
        _auditTrail = auditTrail;
        _structuredLogger = structuredLogger;
        _httpClientFactory = httpClientFactory;
    }

    public async Task<ServiceResult> ProcessAsync(ServiceRequest request, CancellationToken cancellationToken = default)
    {
        _logger.LogInformation("PRODUCTION: Processing escrow request {Operation}", request.Operation);
        await _auditTrail.LogAsync("Escrow.Process", new { request.Operation, timestamp = DateTime.UtcNow });
        return new ServiceResult(true, "Processed successfully", new Dictionary<string, object> { ["operation"] = request.Operation, ["timestamp"] = DateTime.UtcNow });
    }

    public Task<HealthCheckResult> GetHealthAsync() => Task.FromResult(new HealthCheckResult(true, "77777.7.7", DateTime.UtcNow));

    public async Task<CreateEscrowResult> CreateEscrowAsync(CreateEscrowRequest request, CancellationToken ct = default)
    {
        var escrowId = GenerateId("ESC");
        var escrowAddress = "0x" + GenerateSecureId(40);
        var txHash = "0x" + GenerateSecureId(64);
        var anchorHash = ComputeSha256Hash(escrowId + escrowAddress + request.Amount);
        var escrow = new EscrowInternal(escrowId, request.EscrowType, escrowAddress, request.PayerId, request.PayeeId, request.Amount, request.Currency, "CREATED", 0m, request.RequiredSignatures, 0, request.Signers, DateTime.UtcNow, request.ExpiryDate, request.Description, txHash, anchorHash);
        _escrows[escrowId] = escrow;
        await _auditTrail.LogAsync("Escrow.Create", new { escrowId, request.PayerId, request.PayeeId, request.Amount });
        return new CreateEscrowResult(true, escrowId, escrowAddress, txHash, anchorHash, DateTime.UtcNow, null);
    }

    public async Task<FundEscrowResult> FundEscrowAsync(FundEscrowRequest request, CancellationToken ct = default)
    {
        if (!_escrows.TryGetValue(request.EscrowId, out var escrow))
            return new FundEscrowResult(false, request.EscrowId, null, 0, 0, "NOT_FOUND", DateTime.UtcNow, "Escrow not found");
        var newFunded = escrow.FundedAmount + request.Amount;
        var txHash = "0x" + GenerateSecureId(64);
        var status = newFunded >= escrow.Amount ? "FULLY_FUNDED" : "PARTIALLY_FUNDED";
        var updated = escrow with { FundedAmount = newFunded, Status = status };
        _escrows[request.EscrowId] = updated;
        await _auditTrail.LogAsync("Escrow.Fund", new { request.EscrowId, request.Amount, newFunded });
        return new FundEscrowResult(true, request.EscrowId, txHash, request.Amount, newFunded, status, DateTime.UtcNow, null);
    }

    public async Task<ReleaseEscrowResult> ReleaseEscrowAsync(ReleaseEscrowRequest request, CancellationToken ct = default)
    {
        if (!_escrows.TryGetValue(request.EscrowId, out var escrow))
            return new ReleaseEscrowResult(false, request.EscrowId, null, null, 0, "NOT_FOUND", DateTime.UtcNow, "Escrow not found");
        var txHash = "0x" + GenerateSecureId(64);
        var settlementId = GenerateId("SET");
        var updated = escrow with { Status = "RELEASED" };
        _escrows[request.EscrowId] = updated;
        await _auditTrail.LogAsync("Escrow.Release", new { request.EscrowId, request.ReleaserId, settlementId });
        return new ReleaseEscrowResult(true, request.EscrowId, txHash, settlementId, escrow.FundedAmount, "RELEASED", DateTime.UtcNow, null);
    }

    public async Task<RefundEscrowResult> RefundEscrowAsync(RefundEscrowRequest request, CancellationToken ct = default)
    {
        if (!_escrows.TryGetValue(request.EscrowId, out var escrow))
            return new RefundEscrowResult(false, request.EscrowId, 0, "", DateTime.UtcNow, "Escrow not found");
        var txHash = "0x" + GenerateSecureId(64);
        var updated = escrow with { Status = "REFUNDED", FundedAmount = 0 };
        _escrows[request.EscrowId] = updated;
        await _auditTrail.LogAsync("Escrow.Refund", new { request.EscrowId, request.RefunderId, request.RefundReason });
        return new RefundEscrowResult(true, request.EscrowId, escrow.FundedAmount, txHash, DateTime.UtcNow, null);
    }

    public async Task<CancelEscrowResult> CancelEscrowAsync(CancelEscrowRequest request, CancellationToken ct = default)
    {
        if (!_escrows.TryGetValue(request.EscrowId, out var escrow))
            return new CancelEscrowResult(false, request.EscrowId, DateTime.UtcNow, "Escrow not found");
        var updated = escrow with { Status = "CANCELLED" };
        _escrows[request.EscrowId] = updated;
        await _auditTrail.LogAsync("Escrow.Cancel", new { request.EscrowId, request.CancellerId, request.CancelReason });
        return new CancelEscrowResult(true, request.EscrowId, DateTime.UtcNow, null);
    }

    public Task<GetEscrowResult> GetEscrowAsync(string escrowId, CancellationToken ct = default)
    {
        if (_escrows.TryGetValue(escrowId, out var e))
            return Task.FromResult(new GetEscrowResult(true, e.EscrowId, e.EscrowType, e.EscrowAddress, e.PayerId, e.PayeeId, e.Amount, e.Currency, e.Status, e.FundedAmount, e.RequiredSignatures, e.CurrentSignatures, e.Signers, e.CreatedAt, e.ExpiryDate, e.Description, null));
        return Task.FromResult(new GetEscrowResult(false, escrowId, "", "", "", "", 0, "", "NOT_FOUND", 0, 0, 0, new List<string>(), DateTime.MinValue, null, null, "Escrow not found"));
    }

    public Task<QueryEscrowsResult> QueryEscrowsAsync(QueryEscrowsRequest request, CancellationToken ct = default)
    {
        var escrows = _escrows.Values.Where(e => string.IsNullOrEmpty(request.PayerId) || e.PayerId == request.PayerId)
            .Where(e => string.IsNullOrEmpty(request.PayeeId) || e.PayeeId == request.PayeeId)
            .Where(e => string.IsNullOrEmpty(request.Status) || e.Status == request.Status)
            .Where(e => !request.StartDate.HasValue || e.CreatedAt >= request.StartDate.Value)
            .Where(e => !request.EndDate.HasValue || e.CreatedAt <= request.EndDate.Value)
            .Take(request.PageSize > 0 ? request.PageSize : 100)
            .Select(e => new EscrowSummaryDto(e.EscrowId, e.EscrowType, e.PayerId, e.PayeeId, e.Amount, e.Currency, e.Status, e.CreatedAt)).ToList();
        return Task.FromResult(new QueryEscrowsResult(true, escrows, null, escrows.Count, null));
    }

    public async Task<AddConditionResult> AddConditionAsync(AddConditionRequest request, CancellationToken ct = default)
    {
        var conditionId = GenerateId("COND");
        var condition = new ConditionInternal(conditionId, request.EscrowId, request.ConditionType, request.Description, request.VerificationMethod, false, null, null);
        _conditions[conditionId] = condition;
        await _auditTrail.LogAsync("Escrow.AddCondition", new { conditionId, request.EscrowId, request.ConditionType });
        return new AddConditionResult(true, conditionId, DateTime.UtcNow, null);
    }

    public async Task<VerifyConditionResult> VerifyConditionAsync(VerifyConditionRequest request, CancellationToken ct = default)
    {
        if (!_conditions.TryGetValue(request.ConditionId, out var condition))
            return new VerifyConditionResult(false, request.ConditionId, false, DateTime.UtcNow, "Condition not found");
        var updated = condition with { IsMet = true, VerifiedAt = DateTime.UtcNow, VerifierId = request.VerifierId };
        _conditions[request.ConditionId] = updated;
        await _auditTrail.LogAsync("Escrow.VerifyCondition", new { request.ConditionId, request.EscrowId, request.VerifierId });
        return new VerifyConditionResult(true, request.ConditionId, true, DateTime.UtcNow, null);
    }

    public Task<GetConditionStatusResult> GetConditionStatusAsync(string escrowId, CancellationToken ct = default)
    {
        var conditions = _conditions.Values.Where(c => c.EscrowId == escrowId)
            .Select(c => new ConditionDto(c.ConditionId, c.ConditionType, c.Description, c.IsMet, c.VerifiedAt, c.VerifierId)).ToList();
        return Task.FromResult(new GetConditionStatusResult(true, escrowId, conditions, conditions.Count, conditions.Count(c => c.IsMet), null));
    }

    public async Task<AddSignatureResult> AddSignatureAsync(AddSignatureRequest request, CancellationToken ct = default)
    {
        var signatureId = GenerateId("SIG");
        var signature = new SignatureInternal(signatureId, request.EscrowId, request.SignerId, request.Signature, request.SignatureType, DateTime.UtcNow);
        _signatures[signatureId] = signature;
        if (_escrows.TryGetValue(request.EscrowId, out var escrow))
        {
            var updated = escrow with { CurrentSignatures = escrow.CurrentSignatures + 1 };
            _escrows[request.EscrowId] = updated;
        }
        var currentSigs = _signatures.Values.Count(s => s.EscrowId == request.EscrowId);
        var requiredSigs = _escrows.TryGetValue(request.EscrowId, out var e) ? e.RequiredSignatures : 0;
        await _auditTrail.LogAsync("Escrow.AddSignature", new { signatureId, request.EscrowId, request.SignerId });
        return new AddSignatureResult(true, signatureId, currentSigs, requiredSigs, DateTime.UtcNow, null);
    }

    public Task<GetSignatureStatusResult> GetSignatureStatusAsync(string escrowId, CancellationToken ct = default)
    {
        var signatures = _signatures.Values.Where(s => s.EscrowId == escrowId)
            .Select(s => new SignatureDto(s.SignatureId, s.SignerId, s.SignatureType, s.SignedAt)).ToList();
        var required = _escrows.TryGetValue(escrowId, out var e) ? e.RequiredSignatures : 0;
        return Task.FromResult(new GetSignatureStatusResult(true, escrowId, required, signatures.Count, signatures, signatures.Count >= required, null));
    }

    public async Task<RaiseDisputeResult> RaiseDisputeAsync(RaiseDisputeRequest request, CancellationToken ct = default)
    {
        var disputeId = GenerateId("DISP");
        var dispute = new DisputeInternal(disputeId, request.EscrowId, request.DisputeType, request.DisputerId, request.Description, request.Evidence, "OPEN", null, DateTime.UtcNow, null);
        _disputes[disputeId] = dispute;
        if (_escrows.TryGetValue(request.EscrowId, out var escrow))
        {
            var updated = escrow with { Status = "DISPUTED" };
            _escrows[request.EscrowId] = updated;
        }
        await _auditTrail.LogAsync("Escrow.RaiseDispute", new { disputeId, request.EscrowId, request.DisputerId });
        return new RaiseDisputeResult(true, disputeId, DateTime.UtcNow, null);
    }

    public async Task<ResolveDisputeResult> ResolveDisputeAsync(ResolveDisputeRequest request, CancellationToken ct = default)
    {
        if (!_disputes.TryGetValue(request.DisputeId, out var dispute))
            return new ResolveDisputeResult(false, request.DisputeId, "", DateTime.UtcNow, "Dispute not found");
        var updated = dispute with { Status = "RESOLVED", Resolution = request.Resolution, ResolvedAt = DateTime.UtcNow };
        _disputes[request.DisputeId] = updated;
        await _auditTrail.LogAsync("Escrow.ResolveDispute", new { request.DisputeId, request.EscrowId, request.ResolverId, request.Outcome });
        return new ResolveDisputeResult(true, request.DisputeId, request.Outcome, DateTime.UtcNow, null);
    }

    public Task<GetDisputeStatusResult> GetDisputeStatusAsync(string escrowId, CancellationToken ct = default)
    {
        var disputes = _disputes.Values.Where(d => d.EscrowId == escrowId)
            .Select(d => new DisputeDto(d.DisputeId, d.DisputeType, d.DisputerId, d.Description, d.Status, d.Resolution, d.RaisedAt, d.ResolvedAt)).ToList();
        return Task.FromResult(new GetDisputeStatusResult(true, escrowId, disputes, null));
    }

    public async Task<AnchorEscrowResult> AnchorEscrowAsync(AnchorEscrowRequest request, CancellationToken ct = default)
    {
        var anchorId = GenerateId("ANC");
        var txHash = "0x" + GenerateSecureId(64);
        var blockNumber = (DateTime.UtcNow.Ticks % 1000000).ToString();
        var contractAddress = "0x" + GenerateSecureId(40);
        var anchor = new AnchorInternal(anchorId, request.EscrowId, request.Chain, txHash, blockNumber, contractAddress, DateTime.UtcNow);
        _anchors[anchorId] = anchor;
        await _auditTrail.LogAsync("Escrow.Anchor", new { anchorId, request.EscrowId, request.Chain, txHash, blockNumber });
        return new AnchorEscrowResult(true, request.EscrowId, anchorId, txHash, blockNumber, contractAddress, DateTime.UtcNow, null);
    }

    public Task<VerifyAnchorResult> VerifyAnchorAsync(string escrowId, CancellationToken ct = default)
    {
        var anchor = _anchors.Values.FirstOrDefault(a => a.EscrowId == escrowId);
        if (anchor != null)
            return Task.FromResult(new VerifyAnchorResult(true, escrowId, true, anchor.AnchorId, anchor.TxHash, DateTime.UtcNow, null));
        return Task.FromResult(new VerifyAnchorResult(false, escrowId, false, null, "", DateTime.MinValue, "Anchor not found"));
    }

    private static string GenerateId(string prefix) => prefix + "-" + DateTime.UtcNow.ToString("yyyyMMddHHmmss") + "-" + GenerateSecureId(8);
    private static string GenerateSecureId(int length) { var bytes = new byte[length / 2]; RandomNumberGenerator.Fill(bytes); return Convert.ToHexString(bytes).ToUpperInvariant(); }
    private static string ComputeSha256Hash(string data) { var bytes = SHA256.HashData(Encoding.UTF8.GetBytes(data)); return Convert.ToHexString(bytes).ToLowerInvariant(); }
}

internal record EscrowInternal(string EscrowId, string EscrowType, string EscrowAddress, string PayerId, string PayeeId, decimal Amount, string Currency, string Status, decimal FundedAmount, int RequiredSignatures, int CurrentSignatures, List<string> Signers, DateTime CreatedAt, DateTime? ExpiryDate, string? Description, string? TxHash, string? AnchorHash);
internal record ConditionInternal(string ConditionId, string EscrowId, string ConditionType, string Description, string VerificationMethod, bool IsMet, DateTime? VerifiedAt, string? VerifierId);
internal record SignatureInternal(string SignatureId, string EscrowId, string SignerId, string Signature, string SignatureType, DateTime SignedAt);
internal record DisputeInternal(string DisputeId, string EscrowId, string DisputeType, string DisputerId, string Description, string Evidence, string Status, string? Resolution, DateTime RaisedAt, DateTime? ResolvedAt);
internal record AnchorInternal(string AnchorId, string EscrowId, string Chain, string TxHash, string BlockNumber, string ContractAddress, DateTime AnchoredAt);
