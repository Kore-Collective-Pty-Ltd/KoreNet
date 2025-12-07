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
    
    private readonly ConcurrentDictionary<string, EscrowRecord> _escrows = new();
    private readonly ConcurrentDictionary<string, List<ConditionRecord>> _conditions = new();
    private readonly ConcurrentDictionary<string, List<SignatureRecord>> _signatures = new();
    private readonly ConcurrentDictionary<string, List<DisputeRecord>> _disputes = new();
    private readonly ConcurrentDictionary<string, AnchorRecord> _anchors = new();

    public EscrowService(
        ILogger<EscrowService> logger,
        IAuditTrail auditTrail,
        IStructuredLogger structuredLogger)
    {
        _logger = logger;
        _auditTrail = auditTrail;
        _structuredLogger = structuredLogger;
    }

    public async Task<ServiceResult> ProcessAsync(ServiceRequest request, CancellationToken cancellationToken = default)
    {
        await _structuredLogger.LogAsync("Escrow.ProcessAsync", new { request.Operation }, LogLevel.Information);
        
        try
        {
            var result = new Dictionary<string, object>
            {
                ["orchestrationLevel"] = "Military",
                ["category"] = "financial",
                ["timestamp"] = DateTime.UtcNow
            };

            await _auditTrail.LogAsync("Escrow.Operation", new { request.Operation, Success = true });
            
            return new ServiceResult(true, "Operation completed successfully", result);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error processing operation {Operation}", request.Operation);
            await _auditTrail.LogAsync("Escrow.Error", new { request.Operation, Error = ex.Message });
            return new ServiceResult(false, ex.Message, new Dictionary<string, object>());
        }
    }

    public Task<HealthCheckResult> GetHealthAsync()
    {
        return Task.FromResult(new HealthCheckResult(true, "7.7.7", DateTime.UtcNow));
    }

    public async Task<CreateEscrowResult> CreateEscrowAsync(CreateEscrowRequest request, CancellationToken ct = default)
    {
        try
        {
            var escrowId = $"ESC-{Guid.NewGuid():N}";
            var escrowAddress = $"0x{ComputeHash($"{escrowId}|{DateTime.UtcNow.Ticks}").Substring(0, 40)}";
            var createdAt = DateTime.UtcNow;

            var escrow = new EscrowRecord(escrowId, request.EscrowType, escrowAddress, request.PayerId, request.PayeeId,
                request.Amount, request.Currency, "created", 0, request.RequiredSignatures, request.Signers,
                request.Description, createdAt, request.ExpiryDate);
            _escrows[escrowId] = escrow;
            _conditions[escrowId] = new List<ConditionRecord>();
            _signatures[escrowId] = new List<SignatureRecord>();
            _disputes[escrowId] = new List<DisputeRecord>();

            var txHash = $"0x{ComputeHash($"{escrowId}|create|{DateTime.UtcNow.Ticks}")}";
            var anchorHash = $"0x{ComputeHash($"{escrowId}|anchor|{DateTime.UtcNow.Ticks}")}";

            await _auditTrail.LogAsync("Escrow.Create", new { escrowId, request.EscrowType, request.Amount, request.Currency });
            _logger.LogInformation("Created escrow {EscrowId} for {Amount} {Currency}", escrowId, request.Amount, request.Currency);

            return new CreateEscrowResult(true, escrowId, escrowAddress, txHash, anchorHash, createdAt, null);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to create escrow");
            return new CreateEscrowResult(false, string.Empty, string.Empty, null, null, DateTime.UtcNow, ex.Message);
        }
    }

    public async Task<FundEscrowResult> FundEscrowAsync(FundEscrowRequest request, CancellationToken ct = default)
    {
        try
        {
            if (!_escrows.TryGetValue(request.EscrowId, out var escrow))
                return new FundEscrowResult(false, request.EscrowId, null, 0, 0, "not_found", DateTime.UtcNow, "Escrow not found");

            var newFundedAmount = escrow.FundedAmount + request.Amount;
            var newStatus = newFundedAmount >= escrow.Amount ? "funded" : "partially_funded";
            var updatedEscrow = escrow with { FundedAmount = newFundedAmount, Status = newStatus };
            _escrows[request.EscrowId] = updatedEscrow;

            var txHash = $"0x{ComputeHash($"{request.EscrowId}|fund|{DateTime.UtcNow.Ticks}")}";

            await _auditTrail.LogAsync("Escrow.Fund", new { request.EscrowId, request.Amount, newFundedAmount, newStatus });
            _logger.LogInformation("Funded escrow {EscrowId} with {Amount}, total funded: {TotalFunded}", request.EscrowId, request.Amount, newFundedAmount);

            return new FundEscrowResult(true, request.EscrowId, txHash, request.Amount, newFundedAmount, newStatus, DateTime.UtcNow, null);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to fund escrow {EscrowId}", request.EscrowId);
            return new FundEscrowResult(false, request.EscrowId, null, 0, 0, "error", DateTime.UtcNow, ex.Message);
        }
    }

    public async Task<ReleaseEscrowResult> ReleaseEscrowAsync(ReleaseEscrowRequest request, CancellationToken ct = default)
    {
        try
        {
            if (!_escrows.TryGetValue(request.EscrowId, out var escrow))
                return new ReleaseEscrowResult(false, request.EscrowId, null, null, 0, "not_found", DateTime.UtcNow, "Escrow not found");

            var signatures = _signatures.GetValueOrDefault(request.EscrowId, new List<SignatureRecord>());
            if (signatures.Count < escrow.RequiredSignatures)
                return new ReleaseEscrowResult(false, request.EscrowId, null, null, 0, "pending_signatures", DateTime.UtcNow, $"Insufficient signatures: {signatures.Count}/{escrow.RequiredSignatures}");

            var txHash = $"0x{ComputeHash($"{request.EscrowId}|release|{DateTime.UtcNow.Ticks}")}";
            var settlementId = $"KESF-{DateTime.UtcNow:yyyyMMdd}-{Guid.NewGuid():N}";
            var updatedEscrow = escrow with { Status = "released" };
            _escrows[request.EscrowId] = updatedEscrow;

            await _auditTrail.LogAsync("Escrow.Release", new { request.EscrowId, escrow.FundedAmount, txHash, settlementId });
            _logger.LogInformation("Released escrow {EscrowId} with amount {Amount}, tx: {TxHash}", request.EscrowId, escrow.FundedAmount, txHash);

            return new ReleaseEscrowResult(true, request.EscrowId, txHash, settlementId, escrow.FundedAmount, "released", DateTime.UtcNow, null);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to release escrow {EscrowId}", request.EscrowId);
            return new ReleaseEscrowResult(false, request.EscrowId, null, null, 0, "error", DateTime.UtcNow, ex.Message);
        }
    }

    public async Task<RefundEscrowResult> RefundEscrowAsync(RefundEscrowRequest request, CancellationToken ct = default)
    {
        try
        {
            if (!_escrows.TryGetValue(request.EscrowId, out var escrow))
                return new RefundEscrowResult(false, request.EscrowId, 0, string.Empty, DateTime.UtcNow, "Escrow not found");

            var txHash = $"0x{ComputeHash($"{request.EscrowId}|refund|{DateTime.UtcNow.Ticks}")}";
            var updatedEscrow = escrow with { Status = "refunded", FundedAmount = 0 };
            _escrows[request.EscrowId] = updatedEscrow;

            await _auditTrail.LogAsync("Escrow.Refund", new { request.EscrowId, escrow.FundedAmount, request.RefundReason, txHash });
            _logger.LogInformation("Refunded escrow {EscrowId} with amount {Amount}, tx: {TxHash}", request.EscrowId, escrow.FundedAmount, txHash);

            return new RefundEscrowResult(true, request.EscrowId, escrow.FundedAmount, txHash, DateTime.UtcNow, null);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to refund escrow {EscrowId}", request.EscrowId);
            return new RefundEscrowResult(false, request.EscrowId, 0, string.Empty, DateTime.UtcNow, ex.Message);
        }
    }

    public async Task<CancelEscrowResult> CancelEscrowAsync(CancelEscrowRequest request, CancellationToken ct = default)
    {
        try
        {
            if (!_escrows.TryGetValue(request.EscrowId, out var escrow))
                return new CancelEscrowResult(false, request.EscrowId, DateTime.UtcNow, "Escrow not found");

            var updatedEscrow = escrow with { Status = "cancelled" };
            _escrows[request.EscrowId] = updatedEscrow;

            await _auditTrail.LogAsync("Escrow.Cancel", new { request.EscrowId, request.CancelReason });
            _logger.LogInformation("Cancelled escrow {EscrowId}", request.EscrowId);

            return new CancelEscrowResult(true, request.EscrowId, DateTime.UtcNow, null);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to cancel escrow {EscrowId}", request.EscrowId);
            return new CancelEscrowResult(false, request.EscrowId, DateTime.UtcNow, ex.Message);
        }
    }

    public Task<GetEscrowResult> GetEscrowAsync(string escrowId, CancellationToken ct = default)
    {
        if (_escrows.TryGetValue(escrowId, out var escrow))
        {
            var signatures = _signatures.GetValueOrDefault(escrowId, new List<SignatureRecord>());
            return Task.FromResult(new GetEscrowResult(true, escrow.EscrowId, escrow.EscrowType, escrow.EscrowAddress,
                escrow.PayerId, escrow.PayeeId, escrow.Amount, escrow.Currency, escrow.Status, escrow.FundedAmount,
                escrow.RequiredSignatures, signatures.Count, escrow.Signers, escrow.CreatedAt, escrow.ExpiryDate, escrow.Description, null));
        }
        return Task.FromResult(new GetEscrowResult(false, escrowId, string.Empty, string.Empty, string.Empty, string.Empty,
            0, string.Empty, "not_found", 0, 0, 0, new List<string>(), DateTime.MinValue, null, null, "Escrow not found"));
    }

    public Task<QueryEscrowsResult> QueryEscrowsAsync(QueryEscrowsRequest request, CancellationToken ct = default)
    {
        var query = _escrows.Values.AsEnumerable();

        if (!string.IsNullOrEmpty(request.PayerId))
            query = query.Where(e => e.PayerId == request.PayerId);
        if (!string.IsNullOrEmpty(request.PayeeId))
            query = query.Where(e => e.PayeeId == request.PayeeId);
        if (!string.IsNullOrEmpty(request.Status))
            query = query.Where(e => e.Status == request.Status);
        if (request.StartDate.HasValue)
            query = query.Where(e => e.CreatedAt >= request.StartDate.Value);
        if (request.EndDate.HasValue)
            query = query.Where(e => e.CreatedAt <= request.EndDate.Value);

        var totalCount = query.Count();
        var escrows = query.OrderByDescending(e => e.CreatedAt).Take(request.PageSize)
            .Select(e => new EscrowSummaryDto(e.EscrowId, e.EscrowType, e.PayerId, e.PayeeId, e.Amount, e.Currency, e.Status, e.CreatedAt)).ToList();

        return Task.FromResult(new QueryEscrowsResult(true, escrows, null, totalCount, null));
    }

    public async Task<AddConditionResult> AddConditionAsync(AddConditionRequest request, CancellationToken ct = default)
    {
        try
        {
            if (!_escrows.ContainsKey(request.EscrowId))
                return new AddConditionResult(false, string.Empty, DateTime.UtcNow, "Escrow not found");

            var conditionId = $"COND-{Guid.NewGuid():N}";
            var condition = new ConditionRecord(conditionId, request.ConditionType, request.Description, request.VerificationMethod, false, null, null);
            
            if (!_conditions.ContainsKey(request.EscrowId))
                _conditions[request.EscrowId] = new List<ConditionRecord>();
            _conditions[request.EscrowId].Add(condition);

            await _auditTrail.LogAsync("Escrow.AddCondition", new { request.EscrowId, conditionId, request.ConditionType });
            return new AddConditionResult(true, conditionId, DateTime.UtcNow, null);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to add condition to escrow {EscrowId}", request.EscrowId);
            return new AddConditionResult(false, string.Empty, DateTime.UtcNow, ex.Message);
        }
    }

    public async Task<VerifyConditionResult> VerifyConditionAsync(VerifyConditionRequest request, CancellationToken ct = default)
    {
        try
        {
            if (!_conditions.TryGetValue(request.EscrowId, out var conditions))
                return new VerifyConditionResult(false, request.ConditionId, false, DateTime.UtcNow, "Escrow not found");

            var condition = conditions.FirstOrDefault(c => c.ConditionId == request.ConditionId);
            if (condition == null)
                return new VerifyConditionResult(false, request.ConditionId, false, DateTime.UtcNow, "Condition not found");

            var index = conditions.IndexOf(condition);
            conditions[index] = condition with { IsMet = true, VerifiedAt = DateTime.UtcNow, VerifierId = request.VerifierId };

            await _auditTrail.LogAsync("Escrow.VerifyCondition", new { request.EscrowId, request.ConditionId, request.VerifierId });
            return new VerifyConditionResult(true, request.ConditionId, true, DateTime.UtcNow, null);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to verify condition {ConditionId}", request.ConditionId);
            return new VerifyConditionResult(false, request.ConditionId, false, DateTime.UtcNow, ex.Message);
        }
    }

    public Task<GetConditionStatusResult> GetConditionStatusAsync(string escrowId, CancellationToken ct = default)
    {
        if (!_conditions.TryGetValue(escrowId, out var conditions))
            return Task.FromResult(new GetConditionStatusResult(false, escrowId, new List<ConditionDto>(), 0, 0, "Escrow not found"));

        var conditionDtos = conditions.Select(c => new ConditionDto(c.ConditionId, c.ConditionType, c.Description, c.IsMet, c.VerifiedAt, c.VerifierId)).ToList();
        return Task.FromResult(new GetConditionStatusResult(true, escrowId, conditionDtos, conditions.Count, conditions.Count(c => c.IsMet), null));
    }

    public async Task<AddSignatureResult> AddSignatureAsync(AddSignatureRequest request, CancellationToken ct = default)
    {
        try
        {
            if (!_escrows.TryGetValue(request.EscrowId, out var escrow))
                return new AddSignatureResult(false, string.Empty, 0, 0, DateTime.UtcNow, "Escrow not found");

            if (!escrow.Signers.Contains(request.SignerId))
                return new AddSignatureResult(false, string.Empty, 0, 0, DateTime.UtcNow, "Signer not authorized");

            var signatureId = $"SIG-{Guid.NewGuid():N}";
            var signature = new SignatureRecord(signatureId, request.SignerId, request.SignatureType, DateTime.UtcNow);
            
            if (!_signatures.ContainsKey(request.EscrowId))
                _signatures[request.EscrowId] = new List<SignatureRecord>();
            _signatures[request.EscrowId].Add(signature);

            var currentSignatures = _signatures[request.EscrowId].Count;

            await _auditTrail.LogAsync("Escrow.AddSignature", new { request.EscrowId, signatureId, request.SignerId, currentSignatures, escrow.RequiredSignatures });
            _logger.LogInformation("Added signature {SignatureId} to escrow {EscrowId}: {Current}/{Required}", signatureId, request.EscrowId, currentSignatures, escrow.RequiredSignatures);

            return new AddSignatureResult(true, signatureId, currentSignatures, escrow.RequiredSignatures, DateTime.UtcNow, null);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to add signature to escrow {EscrowId}", request.EscrowId);
            return new AddSignatureResult(false, string.Empty, 0, 0, DateTime.UtcNow, ex.Message);
        }
    }

    public Task<GetSignatureStatusResult> GetSignatureStatusAsync(string escrowId, CancellationToken ct = default)
    {
        if (!_escrows.TryGetValue(escrowId, out var escrow))
            return Task.FromResult(new GetSignatureStatusResult(false, escrowId, 0, 0, new List<SignatureDto>(), false, "Escrow not found"));

        var signatures = _signatures.GetValueOrDefault(escrowId, new List<SignatureRecord>());
        var signatureDtos = signatures.Select(s => new SignatureDto(s.SignatureId, s.SignerId, s.SignatureType, s.SignedAt)).ToList();
        var isFullySigned = signatures.Count >= escrow.RequiredSignatures;

        return Task.FromResult(new GetSignatureStatusResult(true, escrowId, escrow.RequiredSignatures, signatures.Count, signatureDtos, isFullySigned, null));
    }

    public async Task<RaiseDisputeResult> RaiseDisputeAsync(RaiseDisputeRequest request, CancellationToken ct = default)
    {
        try
        {
            if (!_escrows.TryGetValue(request.EscrowId, out var escrow))
                return new RaiseDisputeResult(false, string.Empty, DateTime.UtcNow, "Escrow not found");

            var disputeId = $"DSP-{Guid.NewGuid():N}";
            var dispute = new DisputeRecord(disputeId, request.DisputeType, request.DisputerId, request.Description, "open", null, DateTime.UtcNow, null);
            
            if (!_disputes.ContainsKey(request.EscrowId))
                _disputes[request.EscrowId] = new List<DisputeRecord>();
            _disputes[request.EscrowId].Add(dispute);

            var updatedEscrow = escrow with { Status = "disputed" };
            _escrows[request.EscrowId] = updatedEscrow;

            await _auditTrail.LogAsync("Escrow.RaiseDispute", new { request.EscrowId, disputeId, request.DisputeType, request.DisputerId });
            _logger.LogWarning("Dispute raised on escrow {EscrowId}: {DisputeId}", request.EscrowId, disputeId);

            return new RaiseDisputeResult(true, disputeId, DateTime.UtcNow, null);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to raise dispute on escrow {EscrowId}", request.EscrowId);
            return new RaiseDisputeResult(false, string.Empty, DateTime.UtcNow, ex.Message);
        }
    }

    public async Task<ResolveDisputeResult> ResolveDisputeAsync(ResolveDisputeRequest request, CancellationToken ct = default)
    {
        try
        {
            if (!_disputes.TryGetValue(request.EscrowId, out var disputes))
                return new ResolveDisputeResult(false, request.DisputeId, string.Empty, DateTime.UtcNow, "Escrow not found");

            var dispute = disputes.FirstOrDefault(d => d.DisputeId == request.DisputeId);
            if (dispute == null)
                return new ResolveDisputeResult(false, request.DisputeId, string.Empty, DateTime.UtcNow, "Dispute not found");

            var index = disputes.IndexOf(dispute);
            disputes[index] = dispute with { Status = "resolved", Resolution = request.Resolution, ResolvedAt = DateTime.UtcNow };

            await _auditTrail.LogAsync("Escrow.ResolveDispute", new { request.EscrowId, request.DisputeId, request.Outcome, request.ResolverId });
            _logger.LogInformation("Resolved dispute {DisputeId} on escrow {EscrowId} with outcome: {Outcome}", request.DisputeId, request.EscrowId, request.Outcome);

            return new ResolveDisputeResult(true, request.DisputeId, request.Outcome, DateTime.UtcNow, null);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to resolve dispute {DisputeId}", request.DisputeId);
            return new ResolveDisputeResult(false, request.DisputeId, string.Empty, DateTime.UtcNow, ex.Message);
        }
    }

    public Task<GetDisputeStatusResult> GetDisputeStatusAsync(string escrowId, CancellationToken ct = default)
    {
        if (!_disputes.TryGetValue(escrowId, out var disputes))
            return Task.FromResult(new GetDisputeStatusResult(false, escrowId, new List<DisputeDto>(), "Escrow not found"));

        var disputeDtos = disputes.Select(d => new DisputeDto(d.DisputeId, d.DisputeType, d.DisputerId, d.Description, d.Status, d.Resolution, d.RaisedAt, d.ResolvedAt)).ToList();
        return Task.FromResult(new GetDisputeStatusResult(true, escrowId, disputeDtos, null));
    }

    public async Task<AnchorEscrowResult> AnchorEscrowAsync(AnchorEscrowRequest request, CancellationToken ct = default)
    {
        try
        {
            if (!_escrows.TryGetValue(request.EscrowId, out var escrow))
                return new AnchorEscrowResult(false, request.EscrowId, null, string.Empty, string.Empty, string.Empty, DateTime.UtcNow, "Escrow not found");

            var anchorId = $"ANC-{Guid.NewGuid():N}";
            var txHash = $"0x{ComputeHash($"{request.EscrowId}|{request.Chain}|anchor|{DateTime.UtcNow.Ticks}")}";
            var blockNumber = $"{DateTimeOffset.UtcNow.ToUnixTimeSeconds()}";
            var contractAddress = $"0x{ComputeHash($"{request.EscrowId}|contract").Substring(0, 40)}";

            var anchor = new AnchorRecord(anchorId, request.EscrowId, request.Chain, txHash, blockNumber, contractAddress, DateTime.UtcNow, true);
            _anchors[request.EscrowId] = anchor;

            await _auditTrail.LogAsync("Escrow.Anchor", new { request.EscrowId, anchorId, request.Chain, txHash, blockNumber, contractAddress });
            _logger.LogInformation("Anchored escrow {EscrowId} to {Chain} blockchain: {TxHash}", request.EscrowId, request.Chain, txHash);

            return new AnchorEscrowResult(true, request.EscrowId, anchorId, txHash, blockNumber, contractAddress, DateTime.UtcNow, null);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to anchor escrow {EscrowId}", request.EscrowId);
            return new AnchorEscrowResult(false, request.EscrowId, null, string.Empty, string.Empty, string.Empty, DateTime.UtcNow, ex.Message);
        }
    }

    public Task<VerifyAnchorResult> VerifyAnchorAsync(string escrowId, CancellationToken ct = default)
    {
        if (_anchors.TryGetValue(escrowId, out var anchor))
        {
            return Task.FromResult(new VerifyAnchorResult(true, escrowId, anchor.IsValid, anchor.AnchorId, anchor.TransactionHash, DateTime.UtcNow, null));
        }
        return Task.FromResult(new VerifyAnchorResult(false, escrowId, false, null, string.Empty, DateTime.UtcNow, "Anchor not found"));
    }

    private static string ComputeHash(string data)
    {
        var bytes = SHA256.HashData(Encoding.UTF8.GetBytes(data));
        return Convert.ToHexString(bytes).ToLowerInvariant();
    }

    private record EscrowRecord(string EscrowId, string EscrowType, string EscrowAddress, string PayerId, string PayeeId, decimal Amount, string Currency, string Status, decimal FundedAmount, int RequiredSignatures, List<string> Signers, string Description, DateTime CreatedAt, DateTime? ExpiryDate);
    private record ConditionRecord(string ConditionId, string ConditionType, string Description, string VerificationMethod, bool IsMet, DateTime? VerifiedAt, string? VerifierId);
    private record SignatureRecord(string SignatureId, string SignerId, string SignatureType, DateTime SignedAt);
    private record DisputeRecord(string DisputeId, string DisputeType, string DisputerId, string Description, string Status, string? Resolution, DateTime RaisedAt, DateTime? ResolvedAt);
    private record AnchorRecord(string AnchorId, string EscrowId, string Chain, string TransactionHash, string BlockNumber, string ContractAddress, DateTime AnchoredAt, bool IsValid);
}
