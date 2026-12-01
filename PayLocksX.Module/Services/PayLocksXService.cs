using System.Text.Json;
using Common.Fabric.Audit;
using Common.Fabric.Logging;
using Common.Fabric.Services;
using Fabric.Data.Data;
using Fabric.Data.Entities;
using KoreNet.Messaging.Abstractions;
using KoreNet.Messaging.Models;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging;

namespace PayLocksX.Module.Services;

/// <summary>
/// PRODUCTION PayLocksX payment-lock service.
///
/// Persistence: FabricDbContext (PayLockXLocks / PayLockXApprovals /
/// PayLockXDisputes / PayLockXAuditEvents). Every state transition is written
/// in the same unit of work as its audit event.
///
/// Signature verification: every mutating operation requires a LICK
/// signature validated through <see cref="IUniversalLickService"/>
/// (HMAC-SHA256 with optional RS256 dual-verify, keys resolved from
/// environment / Azure Key Vault). Verification is fail-closed: an
/// unverifiable or absent signature rejects the operation.
///
/// Signed payload convention (canonical, pipe-delimited, UTF-8):
///   paylockx.lock.create|{owner}|{beneficiary}|{amount}|{currency}|{chain}|{expiresAt:O}|{correlationId}
///   paylockx.lock.update|{lockId}|{releaseCondition}|{approversCsv}|{reason}
///   paylockx.lock.extend|{lockId}|{additionalHours}
///   paylockx.lock.release|{lockId}|{correlationId}
///   paylockx.lock.refund|{lockId}
///   paylockx.lock.force|{lockId}|{reason}
///   paylockx.lock.approve|{lockId}|{approverAddress}
///   paylockx.dispute.raise|{lockId}|{disputant}|{reason}
///   paylockx.dispute.resolve|{lockId}|{outcome}|{resolution}
///   paylockx.escrow.link|{lockId}|{escrowId}
///   paylockx.escrow.settle|{lockId}|{escrowId}
/// The signer id is the acting address (owner / beneficiary / approver /
/// disputant); authority and arbiter operations use the fixed signer ids
/// "PayLocksX-Authority" and "PayLocksX-Arbiter".
/// </summary>
public class PayLocksXService : IPayLocksXService
{
    private const string AuthoritySignerId = "PayLocksX-Authority";
    private const string ArbiterSignerId = "PayLocksX-Arbiter";

    private readonly FabricDbContext _db;
    private readonly IAuditTrail _auditTrail;
    private readonly IStructuredLogger _structuredLogger;
    private readonly IUniversalLickService _lickService;
    private readonly IEventPublisher _eventPublisher;
    private readonly ILogger<PayLocksXService> _logger;

    public PayLocksXService(
        FabricDbContext db,
        IAuditTrail auditTrail,
        IStructuredLogger structuredLogger,
        IUniversalLickService lickService,
        IEventPublisher eventPublisher,
        ILogger<PayLocksXService> logger)
    {
        _db = db ?? throw new ArgumentNullException(nameof(db));
        _auditTrail = auditTrail ?? throw new ArgumentNullException(nameof(auditTrail));
        _structuredLogger = structuredLogger ?? throw new ArgumentNullException(nameof(structuredLogger));
        _lickService = lickService ?? throw new ArgumentNullException(nameof(lickService));
        _eventPublisher = eventPublisher ?? throw new ArgumentNullException(nameof(eventPublisher));
        _logger = logger ?? throw new ArgumentNullException(nameof(logger));
    }

    // ─────────────────────────────────────────────────────────────────────
    // Payment Locks
    // ─────────────────────────────────────────────────────────────────────

    public async Task<LockResultDto> CreatePaymentLockAsync(CreateLockRequestDto request, CancellationToken ct = default)
    {
        if (request is null) return Fail(string.Empty, "INVALID_REQUEST", "Request is required.");
        if (string.IsNullOrWhiteSpace(request.OwnerAddress)) return Fail(string.Empty, "INVALID_REQUEST", "OwnerAddress is required.");
        if (string.IsNullOrWhiteSpace(request.BeneficiaryAddress)) return Fail(string.Empty, "INVALID_REQUEST", "BeneficiaryAddress is required.");
        if (request.Amount <= 0) return Fail(string.Empty, "INVALID_REQUEST", "Amount must be greater than zero.");
        if (string.IsNullOrWhiteSpace(request.Currency)) return Fail(string.Empty, "INVALID_REQUEST", "Currency is required.");
        if (string.IsNullOrWhiteSpace(request.Chain)) return Fail(string.Empty, "INVALID_REQUEST", "Chain is required.");
        if (request.ExpiresAt <= DateTime.UtcNow) return Fail(string.Empty, "INVALID_REQUEST", "ExpiresAt must be in the future.");

        var approvers = (request.RequiredApprovers ?? Enumerable.Empty<string>())
            .Where(a => !string.IsNullOrWhiteSpace(a))
            .Select(a => a.Trim())
            .Distinct(StringComparer.OrdinalIgnoreCase)
            .ToList();

        var payload = string.Join('|',
            "paylockx.lock.create",
            request.OwnerAddress, request.BeneficiaryAddress,
            request.Amount.ToString(System.Globalization.CultureInfo.InvariantCulture),
            request.Currency, request.Chain,
            request.ExpiresAt.ToUniversalTime().ToString("O"),
            request.CorrelationId ?? string.Empty);

        var sig = await VerifyAsync(payload, request.LickSignature, request.OwnerAddress, "lock.create", ct);
        if (!sig.IsValid)
            return Fail(string.Empty, "SIGNATURE_INVALID", $"LICK signature verification failed: {sig.ErrorMessage ?? "invalid signature"}");

        var lockId = $"PLX-{Guid.NewGuid():N}".ToUpperInvariant();
        var entity = new PayLockXLockEntity
        {
            LockId = lockId,
            OwnerAddress = request.OwnerAddress.Trim(),
            BeneficiaryAddress = request.BeneficiaryAddress.Trim(),
            Amount = request.Amount,
            Currency = request.Currency.Trim().ToUpperInvariant(),
            Chain = request.Chain.Trim(),
            Status = "Active",
            CreatedAtUtc = DateTime.UtcNow,
            ExpiresAtUtc = request.ExpiresAt.ToUniversalTime(),
            RequiredApprovals = Math.Max(1, approvers.Count),
            RequiredApproversJson = approvers.Count > 0 ? JsonSerializer.Serialize(approvers) : null,
            ReleaseCondition = request.ReleaseCondition,
            Reference = request.Reference,
            CorrelationId = request.CorrelationId,
            CreationSignature = request.LickSignature
        };

        _db.PayLockXLocks.Add(entity);
        await AddAuditAsync(lockId, "LockCreated", request.OwnerAddress,
            $"Payment lock created: {request.Amount} {entity.Currency} on {entity.Chain} to {entity.BeneficiaryAddress}, expires {entity.ExpiresAtUtc:O}",
            ct, details: new Dictionary<string, string>
            {
                ["amount"] = request.Amount.ToString(System.Globalization.CultureInfo.InvariantCulture),
                ["currency"] = entity.Currency,
                ["chain"] = entity.Chain,
                ["expiresAt"] = entity.ExpiresAtUtc.ToString("O"),
                ["requiredApprovals"] = entity.RequiredApprovals.ToString(),
                ["correlationId"] = request.CorrelationId ?? string.Empty
            });
        await _db.SaveChangesAsync(ct);

        await PublishLockEventAsync("paylockx.lock.created", lockId, request.CorrelationId,
            new { entity.Amount, entity.Currency, entity.Chain, entity.ExpiresAtUtc }, ct);
        await AuditTrailAsync("PayLockXLockCreated", new { lockId, request.OwnerAddress, request.Amount, request.Currency, request.Chain });

        _logger.LogInformation("PayLocksX lock created: {LockId} amount={Amount} {Currency}", lockId, request.Amount, entity.Currency);
        return Ok(lockId, "Active", request.Amount, entity.Currency, entity.ExpiresAtUtc);
    }

    public async Task<LockResultDto> UpdateLockConditionsAsync(string lockId, UpdateLockRequestDto update, CancellationToken ct = default)
    {
        var lockEntity = await LoadLockAsync(lockId, ct);
        if (lockEntity is null) return Fail(lockId, "NOT_FOUND", "Lock not found.");
        if (lockEntity.Status != "Active") return Fail(lockId, "INVALID_STATE", $"Lock is {lockEntity.Status}; only Active locks can be updated.");
        if (await HasOpenDisputeAsync(lockId, ct)) return Fail(lockId, "DISPUTED", "Lock is under dispute; conditions cannot be changed.");
        if (string.IsNullOrWhiteSpace(update?.Reason)) return Fail(lockId, "INVALID_REQUEST", "Reason is required.");

        var approvers = (update.RequiredApprovers ?? Enumerable.Empty<string>())
            .Where(a => !string.IsNullOrWhiteSpace(a))
            .Select(a => a.Trim())
            .Distinct(StringComparer.OrdinalIgnoreCase)
            .ToList();
        var approversCsv = string.Join(',', approvers);

        var payload = string.Join('|',
            "paylockx.lock.update", lockId,
            update.ReleaseCondition ?? string.Empty, approversCsv, update.Reason);

        var sig = await VerifyAsync(payload, update.LickSignature, lockEntity.OwnerAddress, "lock.update", ct);
        if (!sig.IsValid)
            return Fail(lockId, "SIGNATURE_INVALID", $"LICK signature verification failed: {sig.ErrorMessage ?? "invalid signature"}");

        lockEntity.ReleaseCondition = update.ReleaseCondition;
        lockEntity.RequiredApproversJson = approvers.Count > 0 ? JsonSerializer.Serialize(approvers) : null;
        lockEntity.RequiredApprovals = Math.Max(1, approvers.Count);

        await AddAuditAsync(lockId, "LockConditionsUpdated", lockEntity.OwnerAddress,
            $"Lock conditions updated: {update.Reason}", ct,
            details: new Dictionary<string, string>
            {
                ["reason"] = update.Reason,
                ["releaseCondition"] = update.ReleaseCondition ?? string.Empty,
                ["requiredApprovers"] = approversCsv
            });
        await _db.SaveChangesAsync(ct);
        await AuditTrailAsync("PayLockXLockUpdated", new { lockId, update.Reason });

        return Ok(lockId, lockEntity.Status, lockEntity.Amount, lockEntity.Currency, lockEntity.ExpiresAtUtc);
    }

    public async Task<LockResultDto> ExtendLockTimelockAsync(string lockId, int additionalHours, string lickSignature, CancellationToken ct = default)
    {
        var lockEntity = await LoadLockAsync(lockId, ct);
        if (lockEntity is null) return Fail(lockId, "NOT_FOUND", "Lock not found.");
        if (additionalHours <= 0) return Fail(lockId, "INVALID_REQUEST", "additionalHours must be greater than zero.");

        var now = DateTime.UtcNow;
        if (lockEntity.Status != "Active") return Fail(lockId, "INVALID_STATE", $"Lock is {lockEntity.Status}; only Active locks can be extended.");
        if (lockEntity.ExpiresAtUtc <= now)
        {
            // Real time enforcement: the timelock has already elapsed.
            lockEntity.Status = "Expired";
            await AddAuditAsync(lockId, "LockExpired", "system", "Timelock elapsed; lock auto-expired on extension attempt.", ct);
            await _db.SaveChangesAsync(ct);
            return Fail(lockId, "LOCK_EXPIRED", "Lock timelock has elapsed; the lock is now Expired and cannot be extended.");
        }

        var payload = string.Join('|', "paylockx.lock.extend", lockId, additionalHours.ToString());
        var sig = await VerifyAsync(payload, lickSignature, lockEntity.OwnerAddress, "lock.extend", ct);
        if (!sig.IsValid)
            return Fail(lockId, "SIGNATURE_INVALID", $"LICK signature verification failed: {sig.ErrorMessage ?? "invalid signature"}");

        var previousExpiry = lockEntity.ExpiresAtUtc;
        lockEntity.ExpiresAtUtc = lockEntity.ExpiresAtUtc.AddHours(additionalHours);

        await AddAuditAsync(lockId, "LockExtended", lockEntity.OwnerAddress,
            $"Timelock extended by {additionalHours}h: {previousExpiry:O} -> {lockEntity.ExpiresAtUtc:O}", ct,
            details: new Dictionary<string, string>
            {
                ["previousExpiresAt"] = previousExpiry.ToString("O"),
                ["newExpiresAt"] = lockEntity.ExpiresAtUtc.ToString("O"),
                ["additionalHours"] = additionalHours.ToString()
            });
        await _db.SaveChangesAsync(ct);
        await AuditTrailAsync("PayLockXLockExtended", new { lockId, additionalHours });

        return Ok(lockId, lockEntity.Status, lockEntity.Amount, lockEntity.Currency, lockEntity.ExpiresAtUtc);
    }

    public async Task<LockInfoDto?> GetLockAsync(string lockId, CancellationToken ct = default)
    {
        var entity = await LoadLockAsync(lockId, ct);
        if (entity is null) return null;
        var approvalCount = await _db.PayLockXApprovals.CountAsync(a => a.LockId == lockId, ct);
        var disputed = await HasOpenDisputeAsync(lockId, ct);
        var requiredApprovers = ParseApprovers(entity.RequiredApproversJson);
        return ToInfo(entity, requiredApprovers.Count, approvalCount, disputed);
    }

    public async Task<IEnumerable<LockInfoDto>> GetActiveLocksByOwnerAsync(string ownerAddress, CancellationToken ct = default)
    {
        var now = DateTime.UtcNow;
        var rows = await _db.PayLockXLocks
            .Where(l => l.OwnerAddress == ownerAddress && l.Status == "Active" && l.ExpiresAtUtc > now)
            .OrderByDescending(l => l.CreatedAtUtc)
            .ToListAsync(ct);

        var result = new List<LockInfoDto>(rows.Count);
        foreach (var row in rows)
        {
            var approvalCount = await _db.PayLockXApprovals.CountAsync(a => a.LockId == row.LockId, ct);
            var disputed = await HasOpenDisputeAsync(row.LockId, ct);
            var approvers = ParseApprovers(row.RequiredApproversJson);
            result.Add(ToInfo(row, approvers.Count, approvalCount, disputed));
        }
        return result;
    }

    public async Task<IEnumerable<LockInfoDto>> GetExpiredLocksAsync(CancellationToken ct = default)
    {
        var now = DateTime.UtcNow;
        // Enforce the timelock: locks past ExpiresAtUtc are transitioned to
        // Expired so no downstream path can treat them as spendable.
        var stale = await _db.PayLockXLocks
            .Where(l => l.Status == "Active" && l.ExpiresAtUtc <= now)
            .ToListAsync(ct);

        foreach (var entity in stale)
        {
            entity.Status = "Expired";
            await AddAuditAsync(entity.LockId, "LockExpired", "system",
                $"Timelock elapsed at {entity.ExpiresAtUtc:O}; lock expired by sweep.", ct);
        }
        if (stale.Count > 0) await _db.SaveChangesAsync(ct);

        var rows = await _db.PayLockXLocks
            .Where(l => l.Status == "Expired")
            .OrderByDescending(l => l.ExpiresAtUtc)
            .ToListAsync(ct);

        var result = new List<LockInfoDto>(rows.Count);
        foreach (var row in rows)
        {
            var approvalCount = await _db.PayLockXApprovals.CountAsync(a => a.LockId == row.LockId, ct);
            var disputed = await HasOpenDisputeAsync(row.LockId, ct);
            var approvers = ParseApprovers(row.RequiredApproversJson);
            result.Add(ToInfo(row, approvers.Count, approvalCount, disputed));
        }
        return result;
    }

    // ─────────────────────────────────────────────────────────────────────
    // Lock Release / Refund
    // ─────────────────────────────────────────────────────────────────────

    public async Task<LockResultDto> ReleasePaymentLockAsync(ReleaseLockRequestDto request, CancellationToken ct = default)
    {
        var lockEntity = await LoadLockAsync(request?.LockId, ct);
        if (lockEntity is null) return Fail(request?.LockId ?? string.Empty, "NOT_FOUND", "Lock not found.");
        if (lockEntity.Status != "Active") return Fail(lockEntity.LockId, "INVALID_STATE", $"Lock is {lockEntity.Status}; only Active locks can be released.");
        if (lockEntity.ExpiresAtUtc <= DateTime.UtcNow)
        {
            lockEntity.Status = "Expired";
            await AddAuditAsync(lockEntity.LockId, "LockExpired", "system", "Release attempted after timelock elapsed.", ct);
            await _db.SaveChangesAsync(ct);
            return Fail(lockEntity.LockId, "LOCK_EXPIRED", "Lock timelock has elapsed; the lock is now Expired.");
        }
        if (await HasOpenDisputeAsync(lockEntity.LockId, ct))
            return Fail(lockEntity.LockId, "DISPUTED", "Lock is under dispute; release is blocked until resolution.");

        var requiredApprovers = ParseApprovers(lockEntity.RequiredApproversJson);
        // Quorum applies to named-approver sets only. A lock created without
        // named approvers is single-party: release authority is the
        // beneficiary's LICK signature.
        var required = requiredApprovers.Count;

        if (required == 0 && string.IsNullOrWhiteSpace(request.LickSignature))
            return Fail(lockEntity.LockId, "SIGNATURE_REQUIRED",
                "Release requires the beneficiary LICK signature (no named approver set configured).");

        if (!string.IsNullOrWhiteSpace(request.LickSignature))
        {
            var releasePayload = string.Join('|', "paylockx.lock.release", lockEntity.LockId, request.CorrelationId ?? string.Empty);
            var sig = await VerifyAsync(releasePayload, request.LickSignature, lockEntity.BeneficiaryAddress, "lock.release", ct);
            if (!sig.IsValid)
                return Fail(lockEntity.LockId, "SIGNATURE_INVALID", $"LICK signature verification failed: {sig.ErrorMessage ?? "invalid signature"}");
        }

        // Multi-sig path: when approver signatures are supplied they must each
        // verify against the LICK key service and reach quorum.
        if (request.ApproverSignatures is not null)
        {
            var approvals = await _db.PayLockXApprovals
                .Where(a => a.LockId == lockEntity.LockId)
                .ToListAsync(ct);
            var approvedSet = approvals.Select(a => a.ApproverAddress)
                .ToHashSet(StringComparer.OrdinalIgnoreCase);

            var supplied = request.ApproverSignatures
                .Where(s => !string.IsNullOrWhiteSpace(s))
                .Select(s => s.Trim())
                .Distinct(StringComparer.OrdinalIgnoreCase)
                .ToList();

            var authorized = requiredApprovers.Count > 0
                ? requiredApprovers.Select(a => a.Trim()).ToHashSet(StringComparer.OrdinalIgnoreCase)
                : null;

            // ApproverSignatures entries use the canonical "approverAddress:signature"
            // form so each collected signature can be verified against the LICK key
            // service for its own signer. Entries without the separator are rejected.
            foreach (var entry in supplied)
            {
                var sep = entry.IndexOf(':');
                if (sep <= 0 || sep == entry.Length - 1)
                    return Fail(lockEntity.LockId, "SIGNATURE_INVALID",
                        "ApproverSignatures entries must be in 'approverAddress:signature' form.");
                var signer = entry[..sep].Trim();
                var signature = entry[(sep + 1)..].Trim();

                if (approvedSet.Contains(signer)) continue; // already counted
                if (authorized is not null && !authorized.Contains(signer))
                    return Fail(lockEntity.LockId, "APPROVER_NOT_AUTHORIZED", $"Approver {signer} is not in the required approver set.");

                var approvePayload = string.Join('|', "paylockx.lock.approve", lockEntity.LockId, signer);
                var approveSig = await VerifyAsync(approvePayload, signature, signer, "lock.approve", ct);
                if (!approveSig.IsValid)
                    return Fail(lockEntity.LockId, "SIGNATURE_INVALID", $"Approval signature for {signer} failed verification.");

                _db.PayLockXApprovals.Add(new PayLockXApprovalEntity
                {
                    LockId = lockEntity.LockId,
                    ApproverAddress = signer,
                    Signature = signature,
                    ApprovedAtUtc = DateTime.UtcNow
                });
                approvedSet.Add(signer);
            }
        }

        // Persist any approvals collected above before counting final state.
        await _db.SaveChangesAsync(ct);
        var approvalCount = await _db.PayLockXApprovals.CountAsync(a => a.LockId == lockEntity.LockId, ct);

        if (approvalCount < required)
            return new LockResultDto(false, lockEntity.LockId, lockEntity.Status, null,
                lockEntity.Amount, lockEntity.Currency, lockEntity.ExpiresAtUtc, DateTime.UtcNow,
                "QUORUM_NOT_REACHED", $"Approval quorum not reached: {approvalCount}/{required}.");

        if (!string.IsNullOrWhiteSpace(lockEntity.ReleaseCondition) && string.IsNullOrWhiteSpace(request.ProofOfCondition))
            return Fail(lockEntity.LockId, "CONDITION_UNPROVEN", "ReleaseCondition is set; ProofOfCondition is required.");

        lockEntity.Status = "Released";
        lockEntity.ReleasedAtUtc = DateTime.UtcNow;

        await AddAuditAsync(lockEntity.LockId, "LockReleased", lockEntity.BeneficiaryAddress,
            $"Payment lock released: {lockEntity.Amount} {lockEntity.Currency}", ct,
            txHash: null,
            details: new Dictionary<string, string>
            {
                ["approvals"] = approvalCount.ToString(),
                ["requiredApprovals"] = required.ToString(),
                ["correlationId"] = request.CorrelationId ?? string.Empty,
                ["proofOfCondition"] = request.ProofOfCondition ?? string.Empty
            });
        await _db.SaveChangesAsync(ct);

        await PublishLockEventAsync("paylockx.lock.released", lockEntity.LockId, request.CorrelationId,
            new { lockEntity.Amount, lockEntity.Currency, lockEntity.ReleasedAtUtc }, ct);
        await AuditTrailAsync("PayLockXLockReleased", new { lockEntity.LockId, lockEntity.Amount, lockEntity.Currency });

        return Ok(lockEntity.LockId, "Released", lockEntity.Amount, lockEntity.Currency, lockEntity.ExpiresAtUtc);
    }

    public async Task<LockResultDto> RefundExpiredLockAsync(string lockId, string lickSignature, CancellationToken ct = default)
    {
        var lockEntity = await LoadLockAsync(lockId, ct);
        if (lockEntity is null) return Fail(lockId, "NOT_FOUND", "Lock not found.");
        if (lockEntity.Status != "Active") return Fail(lockId, "INVALID_STATE", $"Lock is {lockEntity.Status}; only Active locks can be refunded.");
        if (lockEntity.ExpiresAtUtc > DateTime.UtcNow)
            return Fail(lockId, "LOCK_NOT_EXPIRED", "Lock timelock has not elapsed; refund is only permitted after expiry.");

        var payload = string.Join('|', "paylockx.lock.refund", lockEntity.LockId);
        var sig = await VerifyAsync(payload, lickSignature, lockEntity.OwnerAddress, "lock.refund", ct);
        if (!sig.IsValid)
            return Fail(lockId, "SIGNATURE_INVALID", $"LICK signature verification failed: {sig.ErrorMessage ?? "invalid signature"}");

        lockEntity.Status = "Refunded";
        lockEntity.ReleasedAtUtc = DateTime.UtcNow;

        await AddAuditAsync(lockEntity.LockId, "LockRefunded", lockEntity.OwnerAddress,
            $"Expired lock refunded to owner: {lockEntity.Amount} {lockEntity.Currency}", ct);
        await _db.SaveChangesAsync(ct);

        await PublishLockEventAsync("paylockx.lock.refunded", lockEntity.LockId, lockEntity.CorrelationId,
            new { lockEntity.Amount, lockEntity.Currency }, ct);
        await AuditTrailAsync("PayLockXLockRefunded", new { lockEntity.LockId });

        return Ok(lockEntity.LockId, "Refunded", lockEntity.Amount, lockEntity.Currency, lockEntity.ExpiresAtUtc);
    }

    public async Task<LockResultDto> ForceReleaseLockAsync(string lockId, string authorityLickSignature, string reason, CancellationToken ct = default)
    {
        var lockEntity = await LoadLockAsync(lockId, ct);
        if (lockEntity is null) return Fail(lockId, "NOT_FOUND", "Lock not found.");
        if (lockEntity.Status is "Released" or "Refunded" or "Settled")
            return Fail(lockId, "INVALID_STATE", $"Lock is already {lockEntity.Status}.");
        if (string.IsNullOrWhiteSpace(reason)) return Fail(lockId, "INVALID_REQUEST", "A reason is required for force release.");

        var payload = string.Join('|', "paylockx.lock.force", lockEntity.LockId, reason);
        var sig = await VerifyAsync(payload, authorityLickSignature, AuthoritySignerId, "lock.force", ct);
        if (!sig.IsValid)
            return Fail(lockId, "SIGNATURE_INVALID", $"Authority LICK signature verification failed: {sig.ErrorMessage ?? "invalid signature"}");

        var previous = lockEntity.Status;
        lockEntity.Status = "ForceReleased";
        lockEntity.ReleasedAtUtc = DateTime.UtcNow;

        await AddAuditAsync(lockEntity.LockId, "LockForceReleased", AuthoritySignerId,
            $"Lock force-released by authority: {reason}", ct,
            details: new Dictionary<string, string> { ["reason"] = reason, ["previousStatus"] = previous });
        await _db.SaveChangesAsync(ct);

        await PublishLockEventAsync("paylockx.lock.forceReleased", lockEntity.LockId, lockEntity.CorrelationId,
            new { lockEntity.Amount, lockEntity.Currency, reason }, ct);
        await AuditTrailAsync("PayLockXLockForceReleased", new { lockEntity.LockId, reason });

        return Ok(lockEntity.LockId, "ForceReleased", lockEntity.Amount, lockEntity.Currency, lockEntity.ExpiresAtUtc);
    }

    // ─────────────────────────────────────────────────────────────────────
    // Multi-Party Approval
    // ─────────────────────────────────────────────────────────────────────

    public async Task<ApprovalResultDto> SubmitApprovalSignatureAsync(string lockId, string approverAddress, string signature, CancellationToken ct = default)
    {
        var now = DateTime.UtcNow;
        if (string.IsNullOrWhiteSpace(lockId))
            return new ApprovalResultDto(false, lockId ?? string.Empty, approverAddress ?? string.Empty, 0, 0, false, now);
        if (string.IsNullOrWhiteSpace(approverAddress) || string.IsNullOrWhiteSpace(signature))
            return new ApprovalResultDto(false, lockId, approverAddress ?? string.Empty, 0, 0, false, now);

        var lockEntity = await LoadLockAsync(lockId, ct);
        if (lockEntity is null)
            return new ApprovalResultDto(false, lockId, approverAddress, 0, 0, false, now);
        if (lockEntity.Status != "Active")
            return new ApprovalResultDto(false, lockId, approverAddress, 0, 0, false, now);

        var requiredApprovers = ParseApprovers(lockEntity.RequiredApproversJson);
        var authorized = requiredApprovers.Count > 0
            ? requiredApprovers.Select(a => a.Trim()).ToHashSet(StringComparer.OrdinalIgnoreCase)
            : null;
        if (authorized is not null && !authorized.Contains(approverAddress.Trim()))
            return new ApprovalResultDto(false, lockId, approverAddress, 0, 0, false, now);

        var existing = await _db.PayLockXApprovals.FindAsync(
            new object[] { lockEntity.LockId, approverAddress.Trim() }, ct);
        if (existing is not null)
        {
            var countExisting = await _db.PayLockXApprovals.CountAsync(a => a.LockId == lockEntity.LockId, ct);
            var requiredExisting = requiredApprovers.Count;
            return new ApprovalResultDto(true, lockEntity.LockId, approverAddress.Trim(),
                countExisting, requiredExisting, requiredExisting == 0 || countExisting >= requiredExisting, now);
        }

        var payload = string.Join('|', "paylockx.lock.approve", lockEntity.LockId, approverAddress.Trim());
        var sig = await VerifyAsync(payload, signature, approverAddress.Trim(), "lock.approve", ct);
        if (!sig.IsValid)
            return new ApprovalResultDto(false, lockEntity.LockId, approverAddress.Trim(), 0, 0, false, now);

        _db.PayLockXApprovals.Add(new PayLockXApprovalEntity
        {
            LockId = lockEntity.LockId,
            ApproverAddress = approverAddress.Trim(),
            Signature = signature,
            ApprovedAtUtc = now
        });
        await AddAuditAsync(lockEntity.LockId, "ApprovalRecorded", approverAddress.Trim(),
            $"Approval signature recorded for lock {lockEntity.LockId}.", ct);
        await _db.SaveChangesAsync(ct);

        var total = await _db.PayLockXApprovals.CountAsync(a => a.LockId == lockEntity.LockId, ct);
        var required = requiredApprovers.Count;
        var quorum = required == 0 || total >= required;

        await PublishLockEventAsync("paylockx.lock.approval", lockEntity.LockId, lockEntity.CorrelationId,
            new { approver = approverAddress.Trim(), total, required, quorumReached = quorum }, ct);

        return new ApprovalResultDto(true, lockEntity.LockId, approverAddress.Trim(), total, required, quorum, now);
    }

    public async Task<ApprovalStatusDto> GetApprovalStatusAsync(string lockId, CancellationToken ct = default)
    {
        var lockEntity = await LoadLockAsync(lockId, ct);
        if (lockEntity is null)
            return new ApprovalStatusDto(lockId, 0, 0, true, Array.Empty<string>(), Array.Empty<string>());

        var requiredApprovers = ParseApprovers(lockEntity.RequiredApproversJson);
        // No named approver set => single-party lock; quorum is satisfied by
        // the beneficiary/owner signature path and is reported as reached.
        var required = requiredApprovers.Count;
        var approvals = await _db.PayLockXApprovals
            .Where(a => a.LockId == lockEntity.LockId)
            .Select(a => a.ApproverAddress)
            .ToListAsync(ct);

        var approvedSet = approvals.ToHashSet(StringComparer.OrdinalIgnoreCase);
        var pending = requiredApprovers
            .Where(a => !approvedSet.Contains(a.Trim()))
            .Select(a => a.Trim())
            .ToList();

        return new ApprovalStatusDto(
            lockEntity.LockId, required, approvals.Count,
            required == 0 || approvals.Count >= required,
            approvals, pending);
    }

    public async Task<IEnumerable<string>> GetRequiredApproversAsync(string lockId, CancellationToken ct = default)
    {
        var lockEntity = await LoadLockAsync(lockId, ct);
        if (lockEntity is null) return Array.Empty<string>();
        return ParseApprovers(lockEntity.RequiredApproversJson);
    }

    public async Task<bool> IsQuorumReachedAsync(string lockId, CancellationToken ct = default)
    {
        var lockEntity = await LoadLockAsync(lockId, ct);
        if (lockEntity is null) return false;
        var requiredApprovers = ParseApprovers(lockEntity.RequiredApproversJson);
        if (requiredApprovers.Count == 0) return true; // single-party: signature path
        var count = await _db.PayLockXApprovals.CountAsync(a => a.LockId == lockEntity.LockId, ct);
        return count >= requiredApprovers.Count;
    }

    // ─────────────────────────────────────────────────────────────────────
    // Dispute Resolution
    // ─────────────────────────────────────────────────────────────────────

    public async Task<DisputeResultDto> RaiseDisputeAsync(RaiseDisputeRequestDto request, CancellationToken ct = default)
    {
        var now = DateTime.UtcNow;
        if (request is null || string.IsNullOrWhiteSpace(request.LockId))
            return new DisputeResultDto(false, request?.LockId ?? string.Empty, string.Empty, "InvalidRequest", now, "LockId is required.");
        if (string.IsNullOrWhiteSpace(request.DisputantAddress) || string.IsNullOrWhiteSpace(request.Reason))
            return new DisputeResultDto(false, request.LockId, string.Empty, "InvalidRequest", now, "DisputantAddress and Reason are required.");

        var lockEntity = await LoadLockAsync(request.LockId, ct);
        if (lockEntity is null)
            return new DisputeResultDto(false, request.LockId, string.Empty, "NotFound", now, "Lock not found.");
        if (lockEntity.Status != "Active")
            return new DisputeResultDto(false, request.LockId, string.Empty, "InvalidState", now, $"Lock is {lockEntity.Status}; disputes require an Active lock.");

        var openDispute = await _db.PayLockXDisputes
            .Where(d => d.LockId == lockEntity.LockId && d.Status == "Open")
            .FirstOrDefaultAsync(ct);
        if (openDispute is not null)
            return new DisputeResultDto(false, request.LockId, openDispute.DisputeId, "AlreadyOpen", now, "An open dispute already exists for this lock.");

        var payload = string.Join('|', "paylockx.dispute.raise", lockEntity.LockId, request.DisputantAddress.Trim(), request.Reason);
        var sig = await VerifyAsync(payload, request.LickSignature, request.DisputantAddress.Trim(), "dispute.raise", ct);
        if (!sig.IsValid)
            return new DisputeResultDto(false, request.LockId, string.Empty, "SignatureInvalid", now, $"LICK signature verification failed: {sig.ErrorMessage ?? "invalid signature"}");

        var dispute = new PayLockXDisputeEntity
        {
            DisputeId = $"DSP-{Guid.NewGuid():N}".ToUpperInvariant(),
            LockId = lockEntity.LockId,
            DisputantAddress = request.DisputantAddress.Trim(),
            Reason = request.Reason,
            Evidence = request.Evidence ?? string.Empty,
            Status = "Open",
            RaisedAtUtc = now
        };
        _db.PayLockXDisputes.Add(dispute);

        await AddAuditAsync(lockEntity.LockId, "DisputeRaised", dispute.DisputantAddress,
            $"Dispute raised: {request.Reason}", ct,
            details: new Dictionary<string, string> { ["disputeId"] = dispute.DisputeId, ["correlationId"] = request.CorrelationId ?? string.Empty });
        await _db.SaveChangesAsync(ct);

        await PublishLockEventAsync("paylockx.dispute.raised", lockEntity.LockId, request.CorrelationId,
            new { dispute.DisputeId, dispute.DisputantAddress, dispute.Reason }, ct);
        await AuditTrailAsync("PayLockXDisputeRaised", new { lockEntity.LockId, dispute.DisputeId });

        return new DisputeResultDto(true, lockEntity.LockId, dispute.DisputeId, "Open", now, null);
    }

    public async Task<DisputeResultDto> ResolveDisputeAsync(string lockId, string arbiterLickSignature, DisputeOutcome outcome, string resolution, CancellationToken ct = default)
    {
        var now = DateTime.UtcNow;
        if (string.IsNullOrWhiteSpace(lockId))
            return new DisputeResultDto(false, lockId ?? string.Empty, string.Empty, "InvalidRequest", now, "LockId is required.");
        if (string.IsNullOrWhiteSpace(resolution))
            return new DisputeResultDto(false, lockId, string.Empty, "InvalidRequest", now, "Resolution text is required.");

        var lockEntity = await LoadLockAsync(lockId, ct);
        if (lockEntity is null)
            return new DisputeResultDto(false, lockId, string.Empty, "NotFound", now, "Lock not found.");

        var dispute = await _db.PayLockXDisputes
            .Where(d => d.LockId == lockEntity.LockId && d.Status == "Open")
            .OrderByDescending(d => d.RaisedAtUtc)
            .FirstOrDefaultAsync(ct);
        if (dispute is null)
            return new DisputeResultDto(false, lockId, string.Empty, "NoOpenDispute", now, "No open dispute exists for this lock.");

        var payload = string.Join('|', "paylockx.dispute.resolve", lockEntity.LockId, outcome.ToString(), resolution);
        var sig = await VerifyAsync(payload, arbiterLickSignature, ArbiterSignerId, "dispute.resolve", ct);
        if (!sig.IsValid)
            return new DisputeResultDto(false, lockId, dispute.DisputeId, "SignatureInvalid", now, $"Arbiter LICK signature verification failed: {sig.ErrorMessage ?? "invalid signature"}");

        dispute.ResolvedAtUtc = now;
        dispute.Resolution = resolution;
        dispute.Outcome = outcome.ToString();
        dispute.ArbiterAddress = ArbiterSignerId;

        switch (outcome)
        {
            case DisputeOutcome.ReleaseToBeneficiary:
                dispute.Status = "Resolved";
                lockEntity.Status = "Released";
                lockEntity.ReleasedAtUtc = now;
                break;
            case DisputeOutcome.RefundToOwner:
                dispute.Status = "Resolved";
                lockEntity.Status = "Refunded";
                lockEntity.ReleasedAtUtc = now;
                break;
            case DisputeOutcome.SplitPartial:
                // Partial settlement requires explicit split instructions that
                // this contract does not carry; the lock stays Active and the
                // resolution text records the agreed split for manual execution.
                dispute.Status = "Resolved";
                break;
            case DisputeOutcome.EscalateToArbitration:
                dispute.Status = "Escalated";
                break;
        }

        await AddAuditAsync(lockEntity.LockId, "DisputeResolved", ArbiterSignerId,
            $"Dispute {dispute.DisputeId} resolved with outcome {outcome}: {resolution}", ct,
            details: new Dictionary<string, string>
            {
                ["disputeId"] = dispute.DisputeId,
                ["outcome"] = outcome.ToString(),
                ["disputeStatus"] = dispute.Status
            });
        await _db.SaveChangesAsync(ct);

        await PublishLockEventAsync("paylockx.dispute.resolved", lockEntity.LockId, lockEntity.CorrelationId,
            new { dispute.DisputeId, outcome = outcome.ToString(), dispute.Status }, ct);
        await AuditTrailAsync("PayLockXDisputeResolved", new { lockEntity.LockId, dispute.DisputeId, outcome = outcome.ToString() });

        return new DisputeResultDto(true, lockEntity.LockId, dispute.DisputeId, dispute.Status, now, null);
    }

    public async Task<DisputeInfoDto?> GetDisputeAsync(string lockId, CancellationToken ct = default)
    {
        var dispute = await _db.PayLockXDisputes
            .Where(d => d.LockId == lockId)
            .OrderByDescending(d => d.RaisedAtUtc)
            .FirstOrDefaultAsync(ct);
        if (dispute is null) return null;
        return new DisputeInfoDto(
            dispute.DisputeId, dispute.LockId, dispute.DisputantAddress,
            dispute.Reason, dispute.Status, dispute.RaisedAtUtc,
            dispute.ResolvedAtUtc, dispute.Resolution, dispute.ArbiterAddress);
    }

    // ─────────────────────────────────────────────────────────────────────
    // Coordination with PayBlockX
    // ─────────────────────────────────────────────────────────────────────

    public async Task<LockResultDto> LinkToPayBlockXEscrowAsync(string lockId, string escrowId, CancellationToken ct = default)
    {
        var lockEntity = await LoadLockAsync(lockId, ct);
        if (lockEntity is null) return Fail(lockId, "NOT_FOUND", "Lock not found.");
        if (lockEntity.Status != "Active") return Fail(lockId, "INVALID_STATE", $"Lock is {lockEntity.Status}; only Active locks can be linked.");
        if (string.IsNullOrWhiteSpace(escrowId)) return Fail(lockId, "INVALID_REQUEST", "escrowId is required.");

        // The interface contract carries no fresh signature for the link
        // operation. Authorization is therefore derived from lock provenance:
        // the stored creation signature is re-verified over the canonical
        // create payload, proving this lock was created under a verified owner
        // LICK signature. The link itself moves no funds — the authoritative
        // authorization gate is SettleWithPayBlockXAsync, which requires a
        // fresh owner signature over the settle payload and enforces the
        // linked-escrow match. If the creation signature does not verify the
        // link is refused (fail closed).
        var createPayload = string.Join('|',
            "paylockx.lock.create",
            lockEntity.OwnerAddress, lockEntity.BeneficiaryAddress,
            lockEntity.Amount.ToString(System.Globalization.CultureInfo.InvariantCulture),
            lockEntity.Currency, lockEntity.Chain,
            lockEntity.ExpiresAtUtc.ToString("O"),
            lockEntity.CorrelationId ?? string.Empty);
        var provenance = await VerifyAsync(createPayload, lockEntity.CreationSignature ?? string.Empty,
            lockEntity.OwnerAddress, "escrow.link.provenance", ct);
        if (!provenance.IsValid)
            return Fail(lockId, "SIGNATURE_INVALID",
                "PayBlockX escrow link refused: lock creation signature could not be re-verified for owner provenance.");

        lockEntity.LinkedEscrowId = escrowId.Trim();

        await AddAuditAsync(lockEntity.LockId, "EscrowLinked", lockEntity.OwnerAddress,
            $"Lock linked to PayBlockX escrow {escrowId.Trim()}.", ct,
            details: new Dictionary<string, string> { ["escrowId"] = escrowId.Trim() });
        await _db.SaveChangesAsync(ct);

        await PublishLockEventAsync("paylockx.escrow.linked", lockEntity.LockId, lockEntity.CorrelationId,
            new { escrowId = escrowId.Trim() }, ct);
        await AuditTrailAsync("PayLockXEscrowLinked", new { lockEntity.LockId, escrowId });

        return Ok(lockEntity.LockId, lockEntity.Status, lockEntity.Amount, lockEntity.Currency, lockEntity.ExpiresAtUtc);
    }

    public async Task<CoordinatedSettlementResultDto> SettleWithPayBlockXAsync(string lockId, string escrowId, string lickSignature, CancellationToken ct = default)
    {
        var now = DateTime.UtcNow;
        var lockEntity = await LoadLockAsync(lockId, ct);
        if (lockEntity is null)
            return new CoordinatedSettlementResultDto(false, lockId, escrowId, "NotFound", null, 0, string.Empty, now, "Lock not found.");
        if (lockEntity.Status != "Active")
            return new CoordinatedSettlementResultDto(false, lockId, escrowId, lockEntity.Status, null, 0, lockEntity.Currency, now, $"Lock is {lockEntity.Status}.");
        if (string.IsNullOrWhiteSpace(escrowId))
            return new CoordinatedSettlementResultDto(false, lockId, escrowId, lockEntity.Status, null, 0, lockEntity.Currency, now, "escrowId is required.");
        if (!string.IsNullOrWhiteSpace(lockEntity.LinkedEscrowId) &&
            !string.Equals(lockEntity.LinkedEscrowId, escrowId.Trim(), StringComparison.Ordinal))
            return new CoordinatedSettlementResultDto(false, lockId, escrowId, lockEntity.Status, null, 0, lockEntity.Currency, now,
                $"Lock is linked to escrow {lockEntity.LinkedEscrowId}, not {escrowId}.");

        var payload = string.Join('|', "paylockx.escrow.settle", lockEntity.LockId, escrowId.Trim());
        var sig = await VerifyAsync(payload, lickSignature, lockEntity.OwnerAddress, "escrow.settle", ct);
        if (!sig.IsValid)
            return new CoordinatedSettlementResultDto(false, lockEntity.LockId, escrowId.Trim(), lockEntity.Status, null, 0, lockEntity.Currency, now,
                $"LICK signature verification failed: {sig.ErrorMessage ?? "invalid signature"}");

        // Quorum must be reached before coordinated settlement when a named
        // approver set is configured; single-party locks settle on the owner
        // signature verified above.
        var requiredApprovers = ParseApprovers(lockEntity.RequiredApproversJson);
        var required = requiredApprovers.Count;
        var approvals = await _db.PayLockXApprovals.CountAsync(a => a.LockId == lockEntity.LockId, ct);
        if (required > 0 && approvals < required)
            return new CoordinatedSettlementResultDto(false, lockEntity.LockId, escrowId.Trim(), lockEntity.Status, null, 0, lockEntity.Currency, now,
                $"Approval quorum not reached: {approvals}/{required}.");

        lockEntity.LinkedEscrowId = escrowId.Trim();
        lockEntity.Status = "Settled";
        lockEntity.SettledAtUtc = now;
        lockEntity.ReleasedAtUtc = now;
        // TxHash intentionally left null: no on-chain/rail transaction has been
        // executed by this service; a real rail reports the hash separately.

        await AddAuditAsync(lockEntity.LockId, "EscrowSettled", lockEntity.OwnerAddress,
            $"Coordinated settlement with PayBlockX escrow {escrowId.Trim()}: {lockEntity.Amount} {lockEntity.Currency}", ct,
            details: new Dictionary<string, string>
            {
                ["escrowId"] = escrowId.Trim(),
                ["approvals"] = approvals.ToString(),
                ["requiredApprovals"] = required.ToString()
            });
        await _db.SaveChangesAsync(ct);

        await PublishLockEventAsync("paylockx.escrow.settled", lockEntity.LockId, lockEntity.CorrelationId,
            new { escrowId = escrowId.Trim(), lockEntity.Amount, lockEntity.Currency }, ct);
        await AuditTrailAsync("PayLockXEscrowSettled", new { lockEntity.LockId, escrowId });

        return new CoordinatedSettlementResultDto(true, lockEntity.LockId, escrowId.Trim(), "Settled",
            null, lockEntity.Amount, lockEntity.Currency, now, null);
    }

    // ─────────────────────────────────────────────────────────────────────
    // Analytics
    // ─────────────────────────────────────────────────────────────────────

    public async Task<LockSummaryDto> GetLockSummaryAsync(DateTime from, DateTime to, CancellationToken ct = default)
    {
        var fromUtc = from.Kind == DateTimeKind.Utc ? from : from.ToUniversalTime();
        var toUtc = to.Kind == DateTimeKind.Utc ? to : to.ToUniversalTime();

        var locks = await _db.PayLockXLocks
            .Where(l => l.CreatedAtUtc >= fromUtc && l.CreatedAtUtc <= toUtc)
            .ToListAsync(ct);

        // Volume is only meaningful within a single currency. When the window
        // spans multiple currencies the volumes are summed for the dominant
        // currency and that code is reported; counts cover all locks.
        var byCurrency = locks
            .GroupBy(l => l.Currency)
            .Select(g => new { Currency = g.Key, Volume = g.Sum(x => x.Amount), Count = g.Count() })
            .OrderByDescending(x => x.Volume)
            .ToList();
        var dominant = byCurrency.FirstOrDefault();

        var released = locks.Count(l => l.Status == "Released");
        var expired = locks.Count(l => l.Status == "Expired");
        var settled = locks.Count(l => l.Status == "Settled");
        var forceReleased = locks.Count(l => l.Status == "ForceReleased");
        var active = locks.Count(l => l.Status == "Active");

        var disputedLockIds = await _db.PayLockXDisputes
            .Where(d => d.Status == "Open" && locks.Select(l => l.LockId).Contains(d.LockId))
            .Select(d => d.LockId)
            .Distinct()
            .ToListAsync(ct);

        var releasedVolume = dominant is null ? 0m
            : locks.Where(l => l.Currency == dominant.Currency && (l.Status == "Released" || l.Status == "Settled" || l.Status == "ForceReleased"))
                .Sum(l => l.Amount);

        return new LockSummaryDto(
            fromUtc, toUtc,
            TotalLocks: locks.Count,
            ReleasedLocks: released + settled + forceReleased,
            ExpiredLocks: expired,
            DisputedLocks: disputedLockIds.Count,
            ActiveLocks: active,
            TotalVolumeLocked: dominant?.Volume ?? 0m,
            TotalVolumeReleased: releasedVolume,
            Currency: dominant?.Currency ?? string.Empty);
    }

    public async Task<IEnumerable<LockAuditEventDto>> GetLockAuditTrailAsync(string lockId, CancellationToken ct = default)
    {
        var rows = await _db.PayLockXAuditEvents
            .Where(e => e.LockId == lockId)
            .OrderBy(e => e.TimestampUtc)
            .ToListAsync(ct);

        return rows.Select(e => new LockAuditEventDto(
            e.LockId, e.EventType, e.Actor, e.Description, e.TimestampUtc, e.TxHash,
            string.IsNullOrWhiteSpace(e.DetailsJson)
                ? null
                : JsonSerializer.Deserialize<Dictionary<string, string>>(e.DetailsJson)));
    }

    // ─────────────────────────────────────────────────────────────────────
    // Internals
    // ─────────────────────────────────────────────────────────────────────

    private async Task<PayLockXLockEntity?> LoadLockAsync(string? lockId, CancellationToken ct)
    {
        if (string.IsNullOrWhiteSpace(lockId)) return null;
        return await _db.PayLockXLocks.FirstOrDefaultAsync(l => l.LockId == lockId.Trim(), ct);
    }

    private async Task<bool> HasOpenDisputeAsync(string lockId, CancellationToken ct)
        => await _db.PayLockXDisputes.AnyAsync(d => d.LockId == lockId && d.Status == "Open", ct);

    private async Task<(bool IsValid, string? ErrorMessage)> VerifyAsync(
        string payload, string? signature, string signerId, string operation, CancellationToken ct)
    {
        if (string.IsNullOrWhiteSpace(signature))
            return (false, "missing signature");
        try
        {
            var result = await _lickService.ValidateLickSignatureAsync(payload, signature, signerId, ct);
            if (result is null || !result.IsValid)
            {
                await _structuredLogger.LogWarningAsync("PayLocksX signature rejected", new
                {
                    operation, signerId, error = result?.ErrorMessage
                });
                return (false, result?.ErrorMessage ?? "signature did not validate");
            }
            return (true, null);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "PayLocksX LICK validation error for {Operation} signer {SignerId}", operation, signerId);
            return (false, $"signature validation unavailable: {ex.Message}");
        }
    }

    private async Task AddAuditAsync(
        string lockId, string eventType, string actor, string description,
        CancellationToken ct, string? txHash = null, Dictionary<string, string>? details = null)
    {
        _db.PayLockXAuditEvents.Add(new PayLockXAuditEventEntity
        {
            LockId = lockId,
            EventType = eventType,
            Actor = actor,
            Description = description,
            TimestampUtc = DateTime.UtcNow,
            TxHash = txHash,
            DetailsJson = details is null ? null : JsonSerializer.Serialize(details)
        });
        await Task.CompletedTask;
    }

    private async Task PublishLockEventAsync(string eventType, string lockId, string? correlationId, object payload, CancellationToken ct)
    {
        try
        {
            var evt = new KoreNetEvent
            {
                Topic = "paylockx-events",
                EventType = eventType,
                CorrelationId = correlationId,
                Source = "PayLocksX",
                Payload = payload
            };
            evt.Metadata["lockId"] = lockId;
            await _eventPublisher.PublishAsync(evt, ct);
        }
        catch (Exception ex)
        {
            // Event publication must never roll back a persisted state change;
            // the durable audit row is the authoritative record.
            _logger.LogWarning(ex, "PayLocksX event publish failed for {EventType} lock {LockId}", eventType, lockId);
        }
    }

    private async Task AuditTrailAsync(string action, object data)
    {
        try { await _auditTrail.LogAsync(action, data); }
        catch (Exception ex) { _logger.LogWarning(ex, "PayLocksX audit trail write failed for {Action}", action); }
    }

    private static List<string> ParseApprovers(string? json)
    {
        if (string.IsNullOrWhiteSpace(json)) return new List<string>();
        try { return JsonSerializer.Deserialize<List<string>>(json) ?? new List<string>(); }
        catch { return new List<string>(); }
    }

    private static LockInfoDto ToInfo(PayLockXLockEntity e, int requiredApprovals, int currentApprovals, bool disputed)
        => new(e.LockId, e.OwnerAddress, e.BeneficiaryAddress, e.Amount, e.Currency, e.Chain,
            e.Status, e.CreatedAtUtc, e.ExpiresAtUtc, e.ReleasedAtUtc ?? e.SettledAtUtc,
            requiredApprovals, currentApprovals, disputed, e.CorrelationId ?? string.Empty);

    private static LockResultDto Ok(string lockId, string status, decimal amount, string currency, DateTime? expiresAt)
        => new(true, lockId, status, null, amount, currency, expiresAt, DateTime.UtcNow, null, null);

    private static LockResultDto Fail(string lockId, string code, string message)
        => new(false, lockId, string.Empty, null, 0m, string.Empty, null, DateTime.UtcNow, code, message);
}
