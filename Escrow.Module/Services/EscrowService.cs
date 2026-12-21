using System.Security.Cryptography;
using System.Text;
using Common.Fabric.Audit;
using Common.Fabric.Clients;
using Common.Fabric.Logging;
using Common.Fabric.SettlementTruth;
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

        // TRUTH CONTROL: this entrypoint previously returned "Processed
        // successfully" for ANY operation with no processing having
        // occurred — a canned success. A completion claim requires a
        // settlement-truth decision record; none can exist here because no
        // execution channel is wired. Fail closed and report the missing
        // dependency truthfully.
        var decision = PaymentTruthControls.EvaluateCompletionClaim(
            scope: "CompletionClaim",
            paymentIdentity: request.Operation ?? "unknown",
            evidenceRef: string.Empty,
            decider: "ESCROW_MODULE",
            suppliedDecision: null);

        await _auditTrail.LogAsync("Escrow.Operation.Blocked", new
        {
            request.Operation,
            Success = false,
            decision.DecisionRecordId,
            Decision = decision.Decision.ToString(),
            decision.RuleId,
            decision.RuleVersion,
            decision.Reason
        });

        return new ServiceResult(false,
            $"blocked: escrow-execution-pipeline — operation '{request.Operation}' has no execution channel or decision record; it is not claimed complete. Next authorised action: {decision.NextAuthorisedAction}.",
            new Dictionary<string, object>
            {
                ["decisionRecordId"] = decision.DecisionRecordId,
                ["decision"] = decision.Decision.ToString(),
                ["ruleId"] = decision.RuleId,
                ["ruleVersion"] = decision.RuleVersion,
                ["nextAuthorisedAction"] = decision.NextAuthorisedAction,
                ["timestamp"] = DateTime.UtcNow
            });
    }

    public Task<HealthCheckResult> GetHealthAsync() => Task.FromResult(new HealthCheckResult(true, "7.7.7", DateTime.UtcNow));

    public async Task<CreateEscrowResult> CreateEscrowAsync(CreateEscrowRequest request, CancellationToken ct = default)
    {
        var escrowId = GenerateId("ESC");
        var escrowAddress = "0x" + GenerateSecureId(40);
        // TRUTH CONTROL: no transaction has occurred at creation — a generated
        // hex string is never recorded as a transaction hash. The anchorHash is
        // a genuine internal commitment hash over the escrow parameters.
        string? txHash = null;
        var anchorHash = ComputeSha256Hash(escrowId + escrowAddress + request.Amount);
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
        var escrow = await _db.Escrows.FindAsync(new object?[] { request.EscrowId }, ct);
        if (escrow is null)
            return new FundEscrowResult(false, request.EscrowId, null, 0, 0, "NOT_FOUND", DateTime.UtcNow, "Escrow not found");

        // TRUTH CONTROL (MQSGA ESCROW-008): funded state may never advance on
        // caller-supplied values alone. The caller must carry a reference to
        // independent authenticated funding evidence (bank-originated UETR /
        // camt.054 / pacs.002 / authenticated attestation identifier). Absent
        // evidence fails closed: nothing is recorded as funded.
        if (string.IsNullOrWhiteSpace(request.FundingEvidenceRef))
        {
            await _auditTrail.LogAsync("Escrow.Fund.Blocked", new
            {
                request.EscrowId,
                request.Amount,
                guardCode = "FUNDING_EVIDENCE_REQUIRED",
                detail = "funding evidence reference absent — caller-supplied values alone never advance funded state"
            });
            return new FundEscrowResult(false, request.EscrowId, null, 0, escrow.FundedAmount,
                escrow.Status, DateTime.UtcNow,
                "Funding refused: independent authenticated funding evidence reference is required (MQSGA ESCROW-008).");
        }

        // TRUTH CONTROL: even with an evidence reference, what is recorded here
        // is an INTERNALLY-RECORDED funding expectation classified by provenance —
        // external evidence referenced, not independently verified by this module.
        // It is never represented as bank-confirmed funding; verification is a
        // separate institutional gate.
        var recordedFunded = escrow.FundedAmount + request.Amount;
        var evidenceRef = request.FundingEvidenceRef.Trim();
        var fundingClassification = "EXTERNAL_EVIDENCE_REFERENCED_NOT_INDEPENDENTLY_VERIFIED";
        var internalStatus = recordedFunded >= escrow.Amount ? "FULLY_FUNDED_UNVERIFIED" : "PARTIALLY_FUNDED_UNVERIFIED";

        var instructionHash = EscrowTruthGuards.InstructionHash(
            $"escrow-fund|{escrow.EscrowId}|{request.Amount}|{escrow.Currency}|{evidenceRef}");
        var executionId = $"ESC-FUND-{Guid.NewGuid():N}";
        var execGate = await EscrowTruthGuards.DuplicateExecutions.TryBeginAsync(
            new PaymentExecutionIdentity(escrow.EscrowId, instructionHash), executionId, "ESCROW-MODULE", ct);
        if (!execGate.Granted)
        {
            await _auditTrail.LogAsync("Escrow.Fund.Blocked", new
            {
                request.EscrowId, guardCode = execGate.Code, guardDetail = execGate.Detail
            });
            return new FundEscrowResult(false, request.EscrowId, null, 0, escrow.FundedAmount,
                escrow.Status, DateTime.UtcNow, $"Funding blocked by duplicate-execution guard: {execGate.Code} — {execGate.Detail}");
        }

        escrow.FundedAmount = recordedFunded;
        escrow.Status = internalStatus;
        await _db.SaveChangesAsync(ct);
        await EscrowTruthGuards.DuplicateExecutions.MarkCompletedAsync(executionId, evidenceRef, ct);
        await _auditTrail.LogAsync("Escrow.Fund", new
        {
            request.EscrowId,
            request.Amount,
            recordedFunded,
            evidenceRef,
            provenance = fundingClassification,
            classification = fundingClassification
        });
        return new FundEscrowResult(true, request.EscrowId, null, request.Amount, recordedFunded, internalStatus, DateTime.UtcNow,
            $"Recorded as internally-posted funding expectation ({fundingClassification}); evidence ref {evidenceRef}. Not bank-confirmed funding.");
    }

    public async Task<ReleaseEscrowResult> ReleaseEscrowAsync(ReleaseEscrowRequest request, CancellationToken ct = default)
    {
        var escrow = await _db.Escrows.FindAsync(new object?[] { request.EscrowId }, ct);
        if (escrow is null)
            return new ReleaseEscrowResult(false, request.EscrowId, null, null, 0, "NOT_FOUND", DateTime.UtcNow, "Escrow not found");

        // TRUTH CONTROL: a terminal escrow can never release again —
        // release is a one-way money movement.
        if (escrow.Status is "RELEASED" or "REFUNDED" or "CANCELLED")
        {
            return new ReleaseEscrowResult(false, request.EscrowId, null, null, escrow.FundedAmount,
                escrow.Status, DateTime.UtcNow, $"Escrow already {escrow.Status}; release refused");
        }

        var fundedAmount = escrow.FundedAmount;
        var settlementId = GenerateId("SET");
        var anchorHash = ComputeSha256Hash(escrow.EscrowId + escrow.PayeeId + fundedAmount + settlementId);

        // TRUTH CONTROL: payment-identity dedupe — the same release
        // instruction (escrow + payee + amount + currency) can never
        // execute twice across retries, concurrent callers, delayed
        // callbacks or failover.
        var instructionHash = EscrowTruthGuards.InstructionHash(
            $"escrow-release|{escrow.PayeeId}|{fundedAmount}|{escrow.Currency}|{escrow.EscrowId}");
        var executionId = $"ESC-REL-{Guid.NewGuid():N}";
        var execGate = await EscrowTruthGuards.DuplicateExecutions.TryBeginAsync(
            new PaymentExecutionIdentity(escrow.EscrowId, instructionHash), executionId, "ESCROW-MODULE", ct);
        if (!execGate.Granted)
        {
            await _auditTrail.LogAsync("Escrow.Release.Blocked", new
            {
                request.EscrowId, guardCode = execGate.Code, guardDetail = execGate.Detail
            });
            return new ReleaseEscrowResult(false, request.EscrowId, null, null, fundedAmount,
                escrow.Status, DateTime.UtcNow, $"Release blocked by duplicate-execution guard: {execGate.Code} — {execGate.Detail}");
        }

        // TRUTH CONTROL: advancing the escrow to RELEASED is an internal
        // outcome — a durable internal-outcome decision must authorise
        // MARK_RELEASED before the irreversible Fabric credit is attempted.
        // Absent, conflicting or ambiguous authority fails closed: no money
        // moves.
        var truthVerdict = await EscrowTruthGuards.AuthorizeReleaseAsync(
            escrow.EscrowId, anchorHash, request.ReleaserId, ct);
        if (!truthVerdict.Allowed)
        {
            await EscrowTruthGuards.DuplicateExecutions.MarkFailedAsync(executionId, ct);
            await _auditTrail.LogAsync("Escrow.Release.Blocked", new
            {
                request.EscrowId,
                guardCode = truthVerdict.Code,
                guardDetail = truthVerdict.Detail
            });
            return new ReleaseEscrowResult(false, request.EscrowId, null, null, fundedAmount,
                escrow.Status, DateTime.UtcNow, $"Release blocked by settlement-truth guard: {truthVerdict.Code} — {truthVerdict.Detail}");
        }

        // Money movement is routed through the Fabric settlement layer (system of record).
        // The module never credits another service directly — it isolates via IFabricClient.
        // Fail-closed: if the ledger credit does not confirm, the escrow is NOT marked released.
        var credit = await _fabricClient.CreditAccountAsync(
            escrow.PayeeId, fundedAmount, escrow.Currency, settlementId, "ESCROW_RELEASE", request.ReleaserId, ct);
        if (!credit.Success)
        {
            await EscrowTruthGuards.DuplicateExecutions.MarkFailedAsync(executionId, ct);
            _logger.LogError("Escrow release credit failed via Fabric for {EscrowId}: {Message}", escrow.EscrowId, credit.Message);
            await _auditTrail.LogAsync("Escrow.Release.Failed", new { request.EscrowId, request.ReleaserId, settlementId, reason = credit.Message });
            return new ReleaseEscrowResult(false, request.EscrowId, null, null, fundedAmount, escrow.Status, DateTime.UtcNow, $"Fabric settlement failed: {credit.Message}");
        }

        // TRUTH CONTROL: the confirmed Fabric credit is recorded as a
        // DestinationPosting fact — an internal ledger posting, never
        // beneficiary credit.
        await EscrowTruthGuards.RecordDestinationPostingAsync(
            escrow.EscrowId, fundedAmount, escrow.Currency, "FABRIC-SETTLEMENT",
            credit.TransactionId ?? settlementId, settlementId, ct);

        // Anchor the release for immutable audit (best-effort — the credit above is authoritative).
        var anchor = await _fabricClient.AnchorToBlockchainAsync(
            escrow.EscrowId, "KORECHAIN", anchorHash, "ESCROW_RELEASE", request.ReleaserId, ct);
        var txHash = anchor.Success && !string.IsNullOrEmpty(anchor.TransactionHash)
            ? anchor.TransactionHash
            : credit.TransactionId;

        escrow.Status = "RELEASED";
        await _db.SaveChangesAsync(ct);
        await EscrowTruthGuards.DuplicateExecutions.MarkCompletedAsync(
            executionId, txHash ?? settlementId, ct);
        await _auditTrail.LogAsync("Escrow.Release", new { request.EscrowId, request.ReleaserId, settlementId, txHash, fabricTxId = credit.TransactionId, anchored = anchor.Success });
        return new ReleaseEscrowResult(true, request.EscrowId, txHash, settlementId, fundedAmount, "RELEASED", DateTime.UtcNow, null);
    }

    public async Task<RefundEscrowResult> RefundEscrowAsync(RefundEscrowRequest request, CancellationToken ct = default)
    {
        var escrow = await _db.Escrows.FindAsync(new object?[] { request.EscrowId }, ct);
        if (escrow is null)
            return new RefundEscrowResult(false, request.EscrowId, 0, "", DateTime.UtcNow, "Escrow not found");
        // TRUTH CONTROL (MQSGA ESCROW-009): a refund is money movement back to
        // the payer. It must never be recorded as executed using a generated
        // transaction hash. It routes through the Fabric settlement layer like
        // release does, and only a confirmed Fabric posting may mark the escrow
        // refunded — the reference is the real posting id, never a self-made hash.
        if (escrow.Status is "RELEASED" or "REFUNDED" or "CANCELLED")
        {
            return new RefundEscrowResult(false, request.EscrowId, 0, "", DateTime.UtcNow,
                $"Escrow already {escrow.Status}; refund refused");
        }

        var refundedAmount = escrow.FundedAmount;
        var settlementId = GenerateId("SET");
        var instructionHash = EscrowTruthGuards.InstructionHash(
            $"escrow-refund|{escrow.PayerId}|{refundedAmount}|{escrow.Currency}|{escrow.EscrowId}");
        var executionId = $"ESC-REF-{Guid.NewGuid():N}";
        var execGate = await EscrowTruthGuards.DuplicateExecutions.TryBeginAsync(
            new PaymentExecutionIdentity(escrow.EscrowId, instructionHash), executionId, "ESCROW-MODULE", ct);
        if (!execGate.Granted)
        {
            await _auditTrail.LogAsync("Escrow.Refund.Blocked", new
            {
                request.EscrowId, guardCode = execGate.Code, guardDetail = execGate.Detail
            });
            return new RefundEscrowResult(false, request.EscrowId, 0, "", DateTime.UtcNow,
                $"Refund blocked by duplicate-execution guard: {execGate.Code} — {execGate.Detail}");
        }

        // Money movement back to the payer, double-entry through the system of
        // record. Fail-closed: no confirmed posting, no refund state.
        var credit = await _fabricClient.CreditAccountAsync(
            escrow.PayerId, refundedAmount, escrow.Currency, settlementId, "ESCROW_REFUND", request.RefunderId, ct);
        if (!credit.Success)
        {
            await EscrowTruthGuards.DuplicateExecutions.MarkFailedAsync(executionId, ct);
            _logger.LogError("Escrow refund credit failed via Fabric for {EscrowId}: {Message}", escrow.EscrowId, credit.Message);
            await _auditTrail.LogAsync("Escrow.Refund.Failed", new { request.EscrowId, request.RefunderId, settlementId, reason = credit.Message });
            return new RefundEscrowResult(false, request.EscrowId, 0, "", DateTime.UtcNow, $"Fabric settlement failed: {credit.Message}");
        }

        // TRUTH CONTROL: the confirmed Fabric credit is recorded as a
        // DestinationPosting fact — an internal ledger posting, never a
        // representation that the payer's bank account was externally credited.
        await EscrowTruthGuards.RecordDestinationPostingAsync(
            escrow.EscrowId, refundedAmount, escrow.Currency, "FABRIC-SETTLEMENT",
            credit.TransactionId ?? settlementId, settlementId, ct);

        escrow.Status = "REFUNDED";
        escrow.FundedAmount = 0;
        await _db.SaveChangesAsync(ct);
        await EscrowTruthGuards.DuplicateExecutions.MarkCompletedAsync(
            executionId, credit.TransactionId ?? settlementId, ct);
        await _auditTrail.LogAsync("Escrow.Refund", new { request.EscrowId, request.RefunderId, request.RefundReason, settlementId, fabricTxId = credit.TransactionId });
        return new RefundEscrowResult(true, request.EscrowId, refundedAmount, credit.TransactionId ?? settlementId, DateTime.UtcNow, null);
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
        // TRUTH CONTROL (MQSGA ESCROW-009 class): an anchor record may only be
        // created from a real chain submission — never from generated hex or a
        // ticks-derived block number. Route through the Fabric anchor channel;
        // fail closed when no confirmed transaction hash comes back.
        var anchorHash = ComputeSha256Hash(anchorId + request.EscrowId + request.Chain);
        var anchor = await _fabricClient.AnchorToBlockchainAsync(
            request.EscrowId, request.Chain, anchorHash, "ESCROW_ANCHOR", "escrow-module", ct);
        if (!anchor.Success || string.IsNullOrEmpty(anchor.TransactionHash))
        {
            await _auditTrail.LogAsync("Escrow.Anchor.Failed", new { anchorId, request.EscrowId, request.Chain, reason = "no confirmed chain transaction hash" });
            return new AnchorEscrowResult(false, request.EscrowId, anchorId, null, null, null, DateTime.UtcNow,
                "Anchor refused: the chain submission returned no confirmed transaction hash; no anchor record was created.");
        }
        var txHash = anchor.TransactionHash;
        var blockNumber = "";
        var contractAddress = "";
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
