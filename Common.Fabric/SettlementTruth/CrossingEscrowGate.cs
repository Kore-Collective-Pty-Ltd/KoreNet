using System.Collections.Concurrent;
using System.Net.Http.Json;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;

namespace Common.Fabric.SettlementTruth;

/// <summary>Escrow request for one rail crossing, keyed by its crossing reference (KoreId).</summary>
public sealed record CrossingEscrowRequest(
    string CrossingReference,
    decimal Amount,
    string Currency,
    string SourceAccount,
    string DestinationAccount,
    string CorrelationId);

/// <summary>Escrow service receipt for a lock or a lock verification.</summary>
public sealed record EscrowLockReceipt(
    bool Success, string? LockId, decimal LockedAmount, string Currency, DateTime ExpiresAt, string Status, string? Error);

/// <summary>Escrow service receipt for releasing a lock into settlement.</summary>
public sealed record EscrowReleaseReceipt(
    bool Success, string? SettlementId, decimal SettledAmount, string Currency, DateTime SettledAt, string? Error);

/// <summary>Transport to the AtomicSettlement.Module escrow endpoints.</summary>
public interface ICrossingEscrowClient
{
    Task<EscrowLockReceipt> LockAsync(CrossingEscrowRequest request, TimeSpan duration, CancellationToken ct = default);
    Task<EscrowLockReceipt> VerifyAsync(string lockId, string correlationId, CancellationToken ct = default);
    Task<EscrowReleaseReceipt> ReleaseAsync(string lockId, string releaseEvidenceHash, string correlationId, CancellationToken ct = default);
    Task<bool> RollbackAsync(string lockId, string reason, string correlationId, CancellationToken ct = default);
}

public sealed record CrossingEscrowLock(string CrossingReference, string LockId, decimal Amount, string Currency, DateTime ExpiresAt);

public sealed record CrossingEscrowRelease(
    string CrossingReference, string LockId, string SettlementId, string RailSettlementReference, DateTime ReleasedAt);

public sealed record EscrowGateDecision(
    bool Allowed, string? Error, CrossingEscrowLock? Lock = null, CrossingEscrowRelease? Release = null)
{
    public static EscrowGateDecision Deny(string error) => new(false, error);
}

/// <summary>
/// Process-wide record of escrow evidence per crossing. Register as a singleton.
/// </summary>
public sealed class CrossingEscrowEvidenceStore
{
    internal ConcurrentDictionary<string, CrossingEscrowLock> Locks { get; } = new(StringComparer.OrdinalIgnoreCase);
    internal ConcurrentDictionary<string, CrossingEscrowRelease> Releases { get; } = new(StringComparer.OrdinalIgnoreCase);
}

/// <summary>
/// A crossing may only be submitted to a rail once the escrow service has locked and verified
/// the exact amount and currency. It may only reach SETTLED, NODE_DESK_CROSSED or COMPLETED once
/// the escrow service has released that lock into a settlement whose amount and currency match.
/// Any missing, mismatched or unreachable evidence denies the transition. This class never
/// fabricates evidence.
/// </summary>
public sealed class CrossingEscrowGate
{
    public static readonly TimeSpan DefaultLockDuration = TimeSpan.FromHours(24);

    private readonly ICrossingEscrowClient _client;
    private readonly CrossingEscrowEvidenceStore _store;
    private readonly ILogger<CrossingEscrowGate> _logger;
    private readonly TimeProvider _clock;

    public CrossingEscrowGate(
        ICrossingEscrowClient client,
        CrossingEscrowEvidenceStore store,
        ILogger<CrossingEscrowGate> logger,
        TimeProvider? clock = null)
    {
        _client = client;
        _store = store;
        _logger = logger;
        _clock = clock ?? TimeProvider.System;
    }

    private DateTime UtcNow => _clock.GetUtcNow().UtcDateTime;

    public async Task<EscrowGateDecision> LockBeforeSubmissionAsync(CrossingEscrowRequest request, CancellationToken ct = default)
    {
        if (string.IsNullOrWhiteSpace(request.CrossingReference))
            return Deny(request.CrossingReference, "Escrow requires a crossing reference");
        if (request.Amount <= 0 || string.IsNullOrWhiteSpace(request.Currency))
            return Deny(request.CrossingReference, "Escrow requires a positive amount and a currency");
        if (_store.Locks.ContainsKey(request.CrossingReference))
            return Deny(request.CrossingReference, "Escrow already locked for this crossing; resolve it before resubmission");

        EscrowLockReceipt locked;
        try
        {
            locked = await _client.LockAsync(request, DefaultLockDuration, ct);
        }
        catch (Exception ex) when (ex is not OperationCanceledException)
        {
            return Deny(request.CrossingReference, $"Escrow lock unavailable: {ex.Message}");
        }

        if (!locked.Success || string.IsNullOrWhiteSpace(locked.LockId))
            return Deny(request.CrossingReference, $"Escrow lock refused: {locked.Error ?? locked.Status}");

        var verified = await VerifyAsync(locked.LockId!, request.Amount, request.Currency, request.CorrelationId, ct);
        if (verified is not null)
        {
            await RollbackQuietlyAsync(locked.LockId!, "lock verification failed", request.CorrelationId);
            return Deny(request.CrossingReference, verified);
        }

        var evidence = new CrossingEscrowLock(
            request.CrossingReference, locked.LockId!, request.Amount, request.Currency, locked.ExpiresAt);
        if (!_store.Locks.TryAdd(request.CrossingReference, evidence))
        {
            await RollbackQuietlyAsync(locked.LockId!, "concurrent lock for crossing", request.CorrelationId);
            return Deny(request.CrossingReference, "Escrow already locked for this crossing; resolve it before resubmission");
        }

        _logger.LogInformation("Escrow lock {LockId} verified for crossing {Crossing}", evidence.LockId, evidence.CrossingReference);
        return new EscrowGateDecision(true, null, evidence);
    }

    /// <summary>Releases a lock back to source after a definitive rail rejection; never after an ambiguous outcome.</summary>
    public async Task<bool> AbortAsync(string crossingReference, string reason, string correlationId, CancellationToken ct = default)
    {
        if (_store.Releases.ContainsKey(crossingReference) || !_store.Locks.TryGetValue(crossingReference, out var evidence))
            return false;
        bool rolledBack;
        try
        {
            rolledBack = await _client.RollbackAsync(evidence.LockId, reason, correlationId, ct);
        }
        catch (Exception ex) when (ex is not OperationCanceledException)
        {
            _logger.LogError(ex, "Escrow rollback failed for crossing {Crossing}; lock {LockId} retained", crossingReference, evidence.LockId);
            return false;
        }
        if (rolledBack)
            _store.Locks.TryRemove(crossingReference, out _);
        else
            _logger.LogError("Escrow rollback refused for crossing {Crossing}; lock {LockId} retained", crossingReference, evidence.LockId);
        return rolledBack;
    }

    public async Task<EscrowGateDecision> ReleaseForSettlementAsync(
        string crossingReference, string? railSettlementReference, string correlationId, CancellationToken ct = default)
    {
        if (string.IsNullOrWhiteSpace(railSettlementReference))
            return Deny(crossingReference, "Rail settlement reference required to release escrow");
        if (!_store.Locks.TryGetValue(crossingReference ?? string.Empty, out var evidence))
            return Deny(crossingReference, "No escrow lock evidence for this crossing");
        if (_store.Releases.TryGetValue(crossingReference!, out var existing))
        {
            return string.Equals(existing.RailSettlementReference, railSettlementReference, StringComparison.Ordinal)
                ? new EscrowGateDecision(true, null, evidence, existing)
                : Deny(crossingReference, "Escrow already released against a different rail settlement reference");
        }

        var verified = await VerifyAsync(evidence.LockId, evidence.Amount, evidence.Currency, correlationId, ct);
        if (verified is not null)
            return Deny(crossingReference, verified);

        EscrowReleaseReceipt released;
        try
        {
            released = await _client.ReleaseAsync(
                evidence.LockId, ReleaseEvidenceHash(crossingReference!, evidence.LockId, railSettlementReference!), correlationId, ct);
        }
        catch (Exception ex) when (ex is not OperationCanceledException)
        {
            return Deny(crossingReference, $"Escrow release unavailable: {ex.Message}");
        }

        if (!released.Success || string.IsNullOrWhiteSpace(released.SettlementId))
            return Deny(crossingReference, $"Escrow release refused: {released.Error ?? "no settlement id"}");
        if (released.SettledAmount != evidence.Amount
            || !string.Equals(released.Currency, evidence.Currency, StringComparison.OrdinalIgnoreCase))
            return Deny(crossingReference, "Escrow release amount/currency does not match the locked crossing");

        var release = new CrossingEscrowRelease(
            crossingReference!, evidence.LockId, released.SettlementId!, railSettlementReference!, released.SettledAt);
        release = _store.Releases.GetOrAdd(crossingReference!, release);
        _logger.LogInformation("Escrow lock {LockId} released into settlement {SettlementId} for crossing {Crossing}",
            release.LockId, release.SettlementId, crossingReference);
        return new EscrowGateDecision(true, null, evidence, release);
    }

    public bool HasSettlementEvidence(string? crossingReference) =>
        !string.IsNullOrWhiteSpace(crossingReference)
        && _store.Locks.ContainsKey(crossingReference)
        && _store.Releases.ContainsKey(crossingReference);

    public static string ReleaseEvidenceHash(string crossingReference, string lockId, string railSettlementReference) =>
        Convert.ToHexString(SHA256.HashData(Encoding.UTF8.GetBytes($"{crossingReference}|{lockId}|{railSettlementReference}")))
            .ToLowerInvariant();

    private async Task<string?> VerifyAsync(string lockId, decimal amount, string currency, string correlationId, CancellationToken ct)
    {
        EscrowLockReceipt verify;
        try
        {
            verify = await _client.VerifyAsync(lockId, correlationId, ct);
        }
        catch (Exception ex) when (ex is not OperationCanceledException)
        {
            return $"Escrow lock verification unavailable: {ex.Message}";
        }
        if (!verify.Success || !string.Equals(verify.LockId, lockId, StringComparison.Ordinal))
            return $"Escrow lock {lockId} is not valid ({verify.Status})";
        if (verify.LockedAmount != amount || !string.Equals(verify.Currency, currency, StringComparison.OrdinalIgnoreCase))
            return $"Escrow lock {lockId} does not hold {amount} {currency}";
        if (verify.ExpiresAt <= UtcNow)
            return $"Escrow lock {lockId} has expired";
        return null;
    }

    private async Task RollbackQuietlyAsync(string lockId, string reason, string correlationId)
    {
        try
        {
            await _client.RollbackAsync(lockId, reason, correlationId, CancellationToken.None);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Escrow rollback of unverified lock {LockId} failed", lockId);
        }
    }

    private EscrowGateDecision Deny(string? crossingReference, string error)
    {
        _logger.LogError("FAIL-CLOSED escrow gate for crossing {Crossing}: {Error}", crossingReference, error);
        return EscrowGateDecision.Deny(error);
    }
}

/// <summary>
/// HTTP client for the AtomicSettlement.Module escrow endpoints (<c>/api/v1/atomic/escrow/*</c>).
/// Without <c>AtomicSettlement:BaseUrl</c> / <c>ATOMIC_SETTLEMENT_BASE_URL</c> every call is refused.
/// </summary>
public sealed class AtomicSettlementEscrowClient : ICrossingEscrowClient
{
    private static readonly JsonSerializerOptions Json = new(JsonSerializerDefaults.Web);
    private readonly HttpClient _http;
    private readonly string? _baseUrl;

    public AtomicSettlementEscrowClient(HttpClient http, IConfiguration configuration)
    {
        _http = http;
        _baseUrl = (configuration["AtomicSettlement:BaseUrl"]
                    ?? Environment.GetEnvironmentVariable("ATOMIC_SETTLEMENT_BASE_URL"))?.TrimEnd('/');
    }

    public async Task<EscrowLockReceipt> LockAsync(CrossingEscrowRequest request, TimeSpan duration, CancellationToken ct = default)
    {
        if (_baseUrl is null) return LockRefused(null);
        var body = await PostAsync<LockDto>("escrow/lock", new
        {
            sourceAccountId = request.SourceAccount,
            destinationAccountId = request.DestinationAccount,
            amount = request.Amount,
            currency = request.Currency,
            correlationId = request.CorrelationId,
            lockDuration = duration,
            corridorId = request.CrossingReference,
        }, ct);
        return body is null
            ? LockRefused(null, "Escrow lock response unreadable")
            : new EscrowLockReceipt(body.Success, body.LockId, request.Amount, request.Currency, body.ExpiresAt, body.Status ?? "Unknown", body.ErrorMessage);
    }

    public async Task<EscrowLockReceipt> VerifyAsync(string lockId, string correlationId, CancellationToken ct = default)
    {
        if (_baseUrl is null) return LockRefused(lockId);
        var body = await PostAsync<VerifyDto>("escrow/verify", new { lockId, correlationId }, ct);
        return body is null
            ? LockRefused(lockId, "Escrow verify response unreadable")
            : new EscrowLockReceipt(body.IsValid, body.LockId, body.LockedAmount, body.Currency ?? string.Empty, body.ExpiresAt, body.Status ?? "Unknown", null);
    }

    public async Task<EscrowReleaseReceipt> ReleaseAsync(string lockId, string releaseEvidenceHash, string correlationId, CancellationToken ct = default)
    {
        if (_baseUrl is null) return new(false, null, 0, string.Empty, default, NotConfigured);
        var body = await PostAsync<ReleaseDto>("escrow/settle", new { lockId, preimageHash = releaseEvidenceHash, correlationId }, ct);
        return body is null
            ? new(false, null, 0, string.Empty, default, "Escrow settle response unreadable")
            : new(body.Success, body.SettlementId, body.SettledAmount, body.Currency ?? string.Empty, body.SettledAt, body.ErrorMessage);
    }

    public async Task<bool> RollbackAsync(string lockId, string reason, string correlationId, CancellationToken ct = default)
    {
        if (_baseUrl is null) return false;
        var body = await PostAsync<RollbackDto>($"escrow/{Uri.EscapeDataString(lockId)}/rollback", new { reason, correlationId }, ct);
        return body?.Success == true;
    }

    private const string NotConfigured = "AtomicSettlement escrow endpoint not configured. Fail closed.";

    private static EscrowLockReceipt LockRefused(string? lockId, string error = NotConfigured) =>
        new(false, lockId, 0, string.Empty, default, "NotConfigured", error);

    private async Task<T?> PostAsync<T>(string path, object payload, CancellationToken ct) where T : class
    {
        using var response = await _http.PostAsJsonAsync($"{_baseUrl}/api/v1/atomic/{path}", payload, Json, ct);
        if (!response.IsSuccessStatusCode) return null;
        try
        {
            return await response.Content.ReadFromJsonAsync<T>(Json, ct);
        }
        catch (JsonException)
        {
            return null;
        }
    }

    private sealed record LockDto(bool Success, string? LockId, DateTime ExpiresAt, string? Status, string? ErrorMessage);
    private sealed record VerifyDto(bool IsValid, string? LockId, decimal LockedAmount, string? Currency, DateTime ExpiresAt, string? Status);
    private sealed record ReleaseDto(bool Success, string? SettlementId, decimal SettledAmount, string? Currency, DateTime SettledAt, string? ErrorMessage);
    private sealed record RollbackDto(bool Success);
}

/// <summary>Escrow transition policy shared by every rail-crossing callback handler.</summary>
public static class PasaCrossingEscrowPolicy
{
    /// <summary>
    /// SETTLED releases the escrow lock (denied without a verified lock and a matching release);
    /// NODE_DESK_CROSSED / COMPLETED require prior release evidence; FAILED / REJECTED roll the
    /// lock back. Returns a denial result, or null when the transition may proceed.
    /// </summary>
    public static async Task<PasaRailCallbackResult?> ApplyCallbackAsync(
        CrossingEscrowGate gate, PasaRailCallback callback, CancellationToken ct = default)
    {
        var error = await GateTransitionAsync(
            gate, callback.KoreId, callback.RailReference,
            callback.CallbackType switch
            {
                PasaRailCallbackType.SETTLED => EscrowTransition.Settle,
                PasaRailCallbackType.NODE_DESK_CROSSED or PasaRailCallbackType.COMPLETED => EscrowTransition.RequireSettled,
                PasaRailCallbackType.FAILED or PasaRailCallbackType.REJECTED => EscrowTransition.Abort,
                _ => EscrowTransition.None,
            },
            callback.CallbackType.ToString(), ct);
        return error is null
            ? null
            : new PasaRailCallbackResult
            {
                Success = false,
                KoreId = callback.KoreId,
                NewStatus = PasaRailCrossingStatusEnum.SETTLING,
                NodeDeskCrossed = false,
                ErrorMessage = error,
            };
    }

    public enum EscrowTransition { None, Settle, RequireSettled, Abort }

    /// <summary>Returns an error when the transition is denied, otherwise null.</summary>
    public static async Task<string?> GateTransitionAsync(
        CrossingEscrowGate gate, string crossingReference, string? railReference,
        EscrowTransition transition, string callbackType, CancellationToken ct = default)
    {
        switch (transition)
        {
            case EscrowTransition.Settle:
                var release = await gate.ReleaseForSettlementAsync(crossingReference, railReference, crossingReference, ct);
                return release.Allowed ? null : $"SETTLED refused — escrow release evidence missing: {release.Error}";
            case EscrowTransition.RequireSettled:
                return gate.HasSettlementEvidence(crossingReference)
                    ? null
                    : $"{callbackType} refused — no escrow lock + release evidence for this crossing";
            case EscrowTransition.Abort:
                await gate.AbortAsync(crossingReference, $"rail reported {callbackType}", crossingReference, CancellationToken.None);
                return null;
            default:
                return null;
        }
    }
}
