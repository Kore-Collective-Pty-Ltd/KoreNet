using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using Common.Fabric.Security;
using StackExchange.Redis;

namespace Common.Fabric.SettlementTruth;

public enum OmegaStateDomain { TRANSACTION, SETTLEMENT, VAULT, SYSTEM }
public enum TransactionState { RECEIVED, VALIDATED, AUTHORIZED, APPROVED, SUBMITTED, ACKNOWLEDGED, CONFIRMED, RECONCILED, FINAL }
public enum SettlementState { NOT_VISIBLE, VISIBLE, DEPENDABLE, AVAILABLE, SPENDABLE }
public enum VaultState { INITIALIZING, ACTIVE, RESTRICTED, QUARANTINED, FROZEN, RECOVERY }
public enum SystemState { BOOT, INITIALIZING, OPERATIONAL, DEGRADED, CONTAINMENT, RECOVERY }
public enum EvidenceType
{
    CRYPTOGRAPHIC_PROOF,
    EXTERNAL_ACKNOWLEDGEMENT,
    BANK_CONFIRMATION,
    PAYMENT_REFERENCE,
    LEDGER_RECORD,
    CUSTODY_RECORD,
    AUTHORIZED_API_RESPONSE,
    RECONCILIATION_RESULT,
    OPERATOR_APPROVAL,
    GOVERNANCE_DECISION
}
public enum EvidenceSourceClass { INTERNAL, EXTERNAL, INDEPENDENT, HUMAN, AUTOMATED }
public enum EvidenceEnvironment { PRODUCTION, SIMULATION }

public sealed record ConsequentialCommand(
    string IdempotencyKey,
    string RequestId,
    string Nonce,
    DateTimeOffset Timestamp,
    DateTimeOffset Expiration,
    string CredentialId,
    long Sequence,
    string Signature);

public sealed record StatePromotionRequest(
    string SubjectId,
    OmegaStateDomain Domain,
    string FromState,
    string ToState,
    ConsequentialCommand Command,
    IReadOnlyList<string> EvidenceIds,
    string CorrelationId,
    string CausationId);

public sealed record EvidenceSubmission(
    string EvidenceId,
    EvidenceType Type,
    EvidenceSourceClass SourceClass,
    EvidenceEnvironment Environment,
    string Issuer,
    string SubjectId,
    string PayloadHash,
    DateTimeOffset ObservedAt,
    DateTimeOffset ExpiresAt,
    bool SignatureValid,
    bool CredentialRevoked,
    string CorrelationId);

public sealed record EvidenceRecord(EvidenceSubmission Evidence, string PreviousHash, string ChainHash);

public sealed record EvidenceVerificationResult(bool Accepted, string Code, string Detail)
{
    public static EvidenceVerificationResult Pass() => new(true, "EVIDENCE_VERIFIED", "Evidence passed integrity and authenticity checks.");
    public static EvidenceVerificationResult Reject(string code, string detail) => new(false, code, detail);
}

public sealed record TruthGuardDecision(bool Allowed, string Code, string Detail)
{
    public static TruthGuardDecision Permit() => new(true, "TRUTH_GUARD_PASSED", "Promotion is supported by the required evidence classes.");
    public static TruthGuardDecision Deny(string code, string detail) => new(false, code, detail);
}

public sealed record StatePromotionResult(
    string OperationId,
    bool Promoted,
    string State,
    string Code,
    string Detail,
    string IdempotencyKey,
    DateTimeOffset CompletedAt);

public sealed record StoredOmegaOperation(string RequestFingerprint, StatePromotionResult Result);
public sealed record CommandReservation(bool Accepted, string Code, string Detail);

public interface IEvidenceProvider
{
    Task<IReadOnlyList<EvidenceSubmission>> GetAsync(IReadOnlyList<string> evidenceIds, CancellationToken cancellationToken = default);
}

public interface IEvidenceVerifier
{
    EvidenceVerificationResult Verify(EvidenceSubmission evidence, DateTimeOffset now);
}

public interface IEvidenceStore : IEvidenceProvider
{
    Task<EvidenceRecord> AppendAsync(EvidenceSubmission evidence, CancellationToken cancellationToken = default);
    Task<IReadOnlyList<EvidenceRecord>> GetChainAsync(CancellationToken cancellationToken = default);
}

public interface IEvidencePolicy
{
    EvidenceVerificationResult Evaluate(StatePromotionRequest request, IReadOnlyList<EvidenceSubmission> evidence);
}

public interface IEvidenceChain
{
    string ComputeHash(EvidenceSubmission evidence, string previousHash);
    bool Verify(IReadOnlyList<EvidenceRecord> chain);
}

public interface ITruthGuard
{
    TruthGuardDecision Evaluate(StatePromotionRequest request, IReadOnlyList<EvidenceSubmission> evidence);
}

public interface ICommandSignatureVerifier
{
    bool Verify(ConsequentialCommand command, StatePromotionRequest request);
    bool IsCredentialRevoked(string credentialId);
}

public interface ICredentialRevocationRegistry
{
    bool IsRevoked(string credentialId);
}

public interface IOmegaStateStore
{
    Task<StoredOmegaOperation?> GetOperationAsync(string idempotencyKey, CancellationToken cancellationToken = default);
    Task StoreOperationAsync(string idempotencyKey, StoredOmegaOperation operation, CancellationToken cancellationToken = default);
    Task<CommandReservation> ReserveCommandAsync(ConsequentialCommand command, string fingerprint, CancellationToken cancellationToken = default);
    Task<string?> GetStateAsync(string stateKey, CancellationToken cancellationToken = default);
    Task SetStateAsync(string stateKey, string state, CancellationToken cancellationToken = default);
}

public interface IOmegaMasterStateMachine
{
    Task<StatePromotionResult> PromoteAsync(StatePromotionRequest request, CancellationToken cancellationToken = default);
}

public sealed class EvidenceChain : IEvidenceChain
{
    public string ComputeHash(EvidenceSubmission evidence, string previousHash)
    {
        var canonical = JsonSerializer.Serialize(new { evidence, previousHash });
        return Convert.ToHexString(SHA256.HashData(Encoding.UTF8.GetBytes(canonical))).ToLowerInvariant();
    }

    public bool Verify(IReadOnlyList<EvidenceRecord> chain)
    {
        var previousHash = "GENESIS";
        foreach (var record in chain)
        {
            if (!string.Equals(record.PreviousHash, previousHash, StringComparison.Ordinal) ||
                !CryptographicOperations.FixedTimeEquals(
                    Encoding.ASCII.GetBytes(record.ChainHash),
                    Encoding.ASCII.GetBytes(ComputeHash(record.Evidence, previousHash))))
            {
                return false;
            }

            previousHash = record.ChainHash;
        }

        return true;
    }
}

public sealed class InMemoryEvidenceStore(IEvidenceChain evidenceChain) : IEvidenceStore
{
    private readonly object _gate = new();
    private readonly List<EvidenceRecord> _records = [];

    public Task<EvidenceRecord> AppendAsync(EvidenceSubmission evidence, CancellationToken cancellationToken = default)
    {
        cancellationToken.ThrowIfCancellationRequested();
        lock (_gate)
        {
            if (_records.Any(record => record.Evidence.EvidenceId == evidence.EvidenceId))
            {
                throw new InvalidOperationException($"Evidence {evidence.EvidenceId} already exists.");
            }

            var previousHash = _records.Count == 0 ? "GENESIS" : _records[^1].ChainHash;
            var record = new EvidenceRecord(evidence, previousHash, evidenceChain.ComputeHash(evidence, previousHash));
            _records.Add(record);
            return Task.FromResult(record);
        }
    }

    public Task<IReadOnlyList<EvidenceSubmission>> GetAsync(IReadOnlyList<string> evidenceIds, CancellationToken cancellationToken = default)
    {
        cancellationToken.ThrowIfCancellationRequested();
        lock (_gate)
        {
            var requested = evidenceIds.ToHashSet(StringComparer.Ordinal);
            return Task.FromResult<IReadOnlyList<EvidenceSubmission>>(
                _records.Where(record => requested.Contains(record.Evidence.EvidenceId)).Select(record => record.Evidence).ToArray());
        }
    }

    public Task<IReadOnlyList<EvidenceRecord>> GetChainAsync(CancellationToken cancellationToken = default)
    {
        cancellationToken.ThrowIfCancellationRequested();
        lock (_gate)
        {
            return Task.FromResult<IReadOnlyList<EvidenceRecord>>(_records.ToArray());
        }
    }
}

public sealed class RedisEvidenceStore(IConnectionMultiplexer redis, IEvidenceChain evidenceChain) : IEvidenceStore
{
    private const string ChainKey = "omega:evidence:chain";
    private const string IndexKey = "omega:evidence:index";
    private const string AppendLockKey = "omega:evidence:append-lock";
    private static readonly JsonSerializerOptions JsonOptions = new(JsonSerializerDefaults.Web);

    public async Task<EvidenceRecord> AppendAsync(EvidenceSubmission evidence, CancellationToken cancellationToken = default)
    {
        cancellationToken.ThrowIfCancellationRequested();
        var database = redis.GetDatabase();
        var lockToken = Guid.NewGuid().ToString("N");
        if (!await database.LockTakeAsync(AppendLockKey, lockToken, TimeSpan.FromSeconds(15)))
        {
            throw new InvalidOperationException("The durable evidence-chain append lock is unavailable.");
        }

        try
        {
            var tailJson = await database.ListGetByIndexAsync(ChainKey, -1);
            var previousHash = tailJson.IsNullOrEmpty
                ? "GENESIS"
                : Deserialize<EvidenceRecord>(tailJson).ChainHash;
            var record = new EvidenceRecord(evidence, previousHash, evidenceChain.ComputeHash(evidence, previousHash));
            var serialized = JsonSerializer.Serialize(record, JsonOptions);
            var transaction = database.CreateTransaction();
            transaction.AddCondition(Condition.HashNotExists(IndexKey, evidence.EvidenceId));
            var indexWrite = transaction.HashSetAsync(IndexKey, evidence.EvidenceId, serialized);
            var chainAppend = transaction.ListRightPushAsync(ChainKey, serialized);
            if (!await transaction.ExecuteAsync())
            {
                throw new InvalidOperationException($"Evidence {evidence.EvidenceId} already exists.");
            }

            var indexWritten = await indexWrite;
            var chainLength = await chainAppend;
            if (!indexWritten || chainLength <= 0)
            {
                throw new InvalidOperationException($"Evidence {evidence.EvidenceId} was not durably acknowledged.");
            }

            return record;
        }
        finally
        {
            await database.LockReleaseAsync(AppendLockKey, lockToken);
        }
    }

    public async Task<IReadOnlyList<EvidenceSubmission>> GetAsync(
        IReadOnlyList<string> evidenceIds,
        CancellationToken cancellationToken = default)
    {
        cancellationToken.ThrowIfCancellationRequested();
        var values = await redis.GetDatabase().HashGetAsync(
            IndexKey, evidenceIds.Select(id => (RedisValue)id).ToArray());
        return values
            .Where(value => !value.IsNullOrEmpty)
            .Select(value => Deserialize<EvidenceRecord>(value).Evidence)
            .ToArray();
    }

    public async Task<IReadOnlyList<EvidenceRecord>> GetChainAsync(CancellationToken cancellationToken = default)
    {
        cancellationToken.ThrowIfCancellationRequested();
        var values = await redis.GetDatabase().ListRangeAsync(ChainKey);
        return values.Select(Deserialize<EvidenceRecord>).ToArray();
    }

    private static T Deserialize<T>(RedisValue value) =>
        JsonSerializer.Deserialize<T>(value.ToString(), JsonOptions)
        ?? throw new InvalidOperationException("Durable evidence contains an invalid record.");
}

public static class OmegaCommandSignature
{
    public static string CanonicalPayload(StatePromotionRequest request) => JsonSerializer.Serialize(new
    {
        request.SubjectId,
        Domain = request.Domain.ToString(),
        request.FromState,
        request.ToState,
        request.Command.IdempotencyKey,
        request.Command.RequestId,
        request.Command.Nonce,
        request.Command.Timestamp,
        request.Command.Expiration,
        request.Command.CredentialId,
        request.Command.Sequence,
        EvidenceIds = request.EvidenceIds.OrderBy(value => value, StringComparer.Ordinal),
        request.CorrelationId,
        request.CausationId
    });
}

public sealed class RedisCredentialRevocationRegistry(IConnectionMultiplexer redis) : ICredentialRevocationRegistry
{
    public bool IsRevoked(string credentialId) =>
        redis.GetDatabase().SetContains("omega:credentials:revoked", credentialId);
}

public sealed class LickCommandSignatureVerifier(
    ILickSigner lickSigner,
    ICredentialRevocationRegistry revocationRegistry) : ICommandSignatureVerifier
{
    public bool Verify(ConsequentialCommand command, StatePromotionRequest request) =>
        lickSigner.Verify(
            OmegaCommandSignature.CanonicalPayload(request),
            command.Timestamp.ToUnixTimeSeconds(),
            command.Signature);

    public bool IsCredentialRevoked(string credentialId) => revocationRegistry.IsRevoked(credentialId);
}

public sealed class InMemoryOmegaStateStore : IOmegaStateStore
{
    private readonly object _gate = new();
    private readonly Dictionary<string, StoredOmegaOperation> _operations = new(StringComparer.Ordinal);
    private readonly HashSet<string> _reservations = new(StringComparer.Ordinal);
    private readonly HashSet<string> _nonces = new(StringComparer.Ordinal);
    private readonly HashSet<string> _signatures = new(StringComparer.Ordinal);
    private readonly Dictionary<string, long> _sequences = new(StringComparer.Ordinal);
    private readonly Dictionary<string, string> _states = new(StringComparer.Ordinal);

    public Task<StoredOmegaOperation?> GetOperationAsync(string idempotencyKey, CancellationToken cancellationToken = default)
    {
        lock (_gate) return Task.FromResult(_operations.GetValueOrDefault(idempotencyKey));
    }

    public Task StoreOperationAsync(string idempotencyKey, StoredOmegaOperation operation, CancellationToken cancellationToken = default)
    {
        lock (_gate) _operations.TryAdd(idempotencyKey, operation);
        return Task.CompletedTask;
    }

    public Task<CommandReservation> ReserveCommandAsync(ConsequentialCommand command, string fingerprint, CancellationToken cancellationToken = default)
    {
        lock (_gate)
        {
            if (!_reservations.Add(command.IdempotencyKey))
                return Task.FromResult(new CommandReservation(false, "IDEMPOTENCY_IN_PROGRESS", "The original operation is still in progress."));
            if (!_nonces.Add($"{command.CredentialId}:{command.Nonce}"))
                return Task.FromResult(new CommandReservation(false, "NONCE_REUSED", "The command nonce has already been used."));
            if (!_signatures.Add($"{command.CredentialId}:{command.Signature}"))
                return Task.FromResult(new CommandReservation(false, "SIGNED_PAYLOAD_REPLAYED", "The signed payload has already been processed."));
            if (_sequences.TryGetValue(command.CredentialId, out var sequence) && command.Sequence <= sequence)
                return Task.FromResult(new CommandReservation(false, "SEQUENCE_INVALID", "The command sequence must increase monotonically."));
            _sequences[command.CredentialId] = command.Sequence;
            return Task.FromResult(new CommandReservation(true, "COMMAND_RESERVED", "Command replay identifiers were reserved."));
        }
    }

    public Task<string?> GetStateAsync(string stateKey, CancellationToken cancellationToken = default)
    {
        lock (_gate) return Task.FromResult(_states.GetValueOrDefault(stateKey));
    }

    public Task SetStateAsync(string stateKey, string state, CancellationToken cancellationToken = default)
    {
        lock (_gate) _states[stateKey] = state;
        return Task.CompletedTask;
    }
}

public sealed class RedisOmegaStateStore(IConnectionMultiplexer redis) : IOmegaStateStore
{
    private const string OperationsKey = "omega:operations";
    private const string ReservationsKey = "omega:idempotency:reservations";
    private const string NoncesKey = "omega:replay:nonces";
    private const string SignaturesKey = "omega:replay:signatures";
    private const string SequencesKey = "omega:replay:sequences";
    private const string StatesKey = "omega:states";
    private static readonly JsonSerializerOptions JsonOptions = new(JsonSerializerDefaults.Web);
    private const string ReserveScript = """
        if redis.call('HEXISTS', KEYS[1], ARGV[1]) == 1 then return 'IDEMPOTENCY_IN_PROGRESS' end
        if redis.call('HEXISTS', KEYS[2], ARGV[2]) == 1 then return 'NONCE_REUSED' end
        if redis.call('HEXISTS', KEYS[3], ARGV[3]) == 1 then return 'SIGNED_PAYLOAD_REPLAYED' end
        local current = redis.call('HGET', KEYS[4], ARGV[4])
        if current and tonumber(ARGV[5]) <= tonumber(current) then return 'SEQUENCE_INVALID' end
        redis.call('HSET', KEYS[1], ARGV[1], ARGV[6])
        redis.call('HSET', KEYS[2], ARGV[2], ARGV[6])
        redis.call('HSET', KEYS[3], ARGV[3], ARGV[6])
        redis.call('HSET', KEYS[4], ARGV[4], ARGV[5])
        return 'COMMAND_RESERVED'
        """;

    public async Task<StoredOmegaOperation?> GetOperationAsync(string idempotencyKey, CancellationToken cancellationToken = default)
    {
        var value = await redis.GetDatabase().HashGetAsync(OperationsKey, idempotencyKey);
        return value.IsNullOrEmpty ? null : JsonSerializer.Deserialize<StoredOmegaOperation>(value.ToString(), JsonOptions);
    }

    public Task StoreOperationAsync(string idempotencyKey, StoredOmegaOperation operation, CancellationToken cancellationToken = default) =>
        redis.GetDatabase().HashSetAsync(OperationsKey, idempotencyKey, JsonSerializer.Serialize(operation, JsonOptions));

    public async Task<CommandReservation> ReserveCommandAsync(ConsequentialCommand command, string fingerprint, CancellationToken cancellationToken = default)
    {
        var result = (string?)await redis.GetDatabase().ScriptEvaluateAsync(
            ReserveScript,
            [ReservationsKey, NoncesKey, SignaturesKey, SequencesKey],
            [command.IdempotencyKey, $"{command.CredentialId}:{command.Nonce}",
                $"{command.CredentialId}:{command.Signature}", command.CredentialId,
                command.Sequence, fingerprint]);
        return result switch
        {
            "COMMAND_RESERVED" => new(true, result, "Command replay identifiers were durably reserved."),
            "NONCE_REUSED" => new(false, result, "The command nonce has already been used."),
            "SIGNED_PAYLOAD_REPLAYED" => new(false, result, "The signed payload has already been processed."),
            "SEQUENCE_INVALID" => new(false, result, "The command sequence must increase monotonically."),
            _ => new(false, "IDEMPOTENCY_IN_PROGRESS", "The original operation is still in progress.")
        };
    }

    public async Task<string?> GetStateAsync(string stateKey, CancellationToken cancellationToken = default)
    {
        var value = await redis.GetDatabase().HashGetAsync(StatesKey, stateKey);
        return value.IsNullOrEmpty ? null : value.ToString();
    }

    public Task SetStateAsync(string stateKey, string state, CancellationToken cancellationToken = default) =>
        redis.GetDatabase().HashSetAsync(StatesKey, stateKey, state);
}

public sealed class EvidenceVerifier : IEvidenceVerifier
{
    public EvidenceVerificationResult Verify(EvidenceSubmission evidence, DateTimeOffset now)
    {
        if (string.IsNullOrWhiteSpace(evidence.EvidenceId) || string.IsNullOrWhiteSpace(evidence.SubjectId) ||
            string.IsNullOrWhiteSpace(evidence.Issuer) || string.IsNullOrWhiteSpace(evidence.PayloadHash))
        {
            return EvidenceVerificationResult.Reject("EVIDENCE_INCOMPLETE", "Evidence identity, subject, issuer, and payload hash are required.");
        }
        if (evidence.Environment != EvidenceEnvironment.PRODUCTION)
        {
            return EvidenceVerificationResult.Reject("SIMULATION_EVIDENCE", "Simulation evidence cannot promote production state.");
        }
        if (evidence.CredentialRevoked)
        {
            return EvidenceVerificationResult.Reject("EVIDENCE_CREDENTIAL_REVOKED", "The evidence credential is revoked.");
        }
        if (!evidence.SignatureValid)
        {
            return EvidenceVerificationResult.Reject("EVIDENCE_SIGNATURE_INVALID", "The evidence signature is invalid.");
        }
        if (evidence.ObservedAt > now || evidence.ExpiresAt <= now)
        {
            return EvidenceVerificationResult.Reject("EVIDENCE_EXPIRED", "Evidence is not within its validity window.");
        }
        return EvidenceVerificationResult.Pass();
    }
}

public sealed class EvidencePolicy : IEvidencePolicy
{
    public EvidenceVerificationResult Evaluate(StatePromotionRequest request, IReadOnlyList<EvidenceSubmission> evidence)
    {
        if (evidence.Count == 0 || evidence.Count != request.EvidenceIds.Distinct(StringComparer.Ordinal).Count())
        {
            return EvidenceVerificationResult.Reject("EVIDENCE_MISSING", "Every referenced evidence record must exist.");
        }
        if (evidence.Any(item => !string.Equals(item.SubjectId, request.SubjectId, StringComparison.Ordinal)))
        {
            return EvidenceVerificationResult.Reject("EVIDENCE_SUBJECT_MISMATCH", "Evidence subject does not match the promoted subject.");
        }
        return EvidenceVerificationResult.Pass();
    }
}

public sealed class TruthGuard : ITruthGuard
{
    public TruthGuardDecision Evaluate(StatePromotionRequest request, IReadOnlyList<EvidenceSubmission> evidence)
    {
        if (evidence.Any(item => item.Environment == EvidenceEnvironment.SIMULATION))
        {
            return TruthGuardDecision.Deny("SIMULATION_TO_PRODUCTION_BLOCKED", "Simulation output is never production evidence.");
        }

        if (request.Domain == OmegaStateDomain.SETTLEMENT && Enum.TryParse<SettlementState>(request.ToState, out var settlementTarget))
        {
            var hasExternalTruth = evidence.Any(item => item.SourceClass is EvidenceSourceClass.EXTERNAL or EvidenceSourceClass.INDEPENDENT);
            var hasBankTruth = evidence.Any(item => item.Type is EvidenceType.BANK_CONFIRMATION or EvidenceType.EXTERNAL_ACKNOWLEDGEMENT);
            var hasReconciliation = evidence.Any(item => item.Type == EvidenceType.RECONCILIATION_RESULT && item.SourceClass == EvidenceSourceClass.INDEPENDENT);

            if (settlementTarget >= SettlementState.VISIBLE && (!hasExternalTruth || !hasBankTruth))
            {
                return TruthGuardDecision.Deny("FALSE_EXTERNAL_SETTLEMENT", "Internal ledger, API, human, or automated assertions cannot establish external settlement visibility.");
            }
            if (settlementTarget >= SettlementState.AVAILABLE && !hasReconciliation)
            {
                return TruthGuardDecision.Deny("INDEPENDENT_RECONCILIATION_REQUIRED", "Availability and spendability require independent reconciliation evidence.");
            }
        }

        if (request.Domain == OmegaStateDomain.VAULT && request.ToState == nameof(VaultState.ACTIVE) &&
            !evidence.Any(item => item.Type == EvidenceType.CUSTODY_RECORD && item.SourceClass is EvidenceSourceClass.EXTERNAL or EvidenceSourceClass.INDEPENDENT))
        {
            return TruthGuardDecision.Deny("FALSE_ASSET_CUSTODY", "A token or internal ledger record cannot establish external asset custody.");
        }

        return TruthGuardDecision.Permit();
    }
}

public sealed class OmegaMasterStateMachine(
    IEvidenceProvider evidenceProvider,
    IEvidenceVerifier evidenceVerifier,
    IEvidencePolicy evidencePolicy,
    ITruthGuard truthGuard,
    ICommandSignatureVerifier signatureVerifier,
    IOmegaStateStore stateStore,
    TimeProvider timeProvider) : IOmegaMasterStateMachine
{
    public async Task<StatePromotionResult> PromoteAsync(StatePromotionRequest request, CancellationToken cancellationToken = default)
    {
        ValidateRequiredFields(request);
        var fingerprint = Fingerprint(request);
        var original = await stateStore.GetOperationAsync(request.Command.IdempotencyKey, cancellationToken);
        if (original is not null)
        {
            return original.RequestFingerprint == fingerprint
                ? original.Result
                : Reject(request, "IDEMPOTENCY_CONFLICT", "The idempotency key belongs to a different request.");
        }

        var now = timeProvider.GetUtcNow();
        var rejection = await ValidateReplayProtectionAsync(request, fingerprint, now, cancellationToken);
        if (rejection is not null)
        {
            return await StoreAsync(request, fingerprint, rejection, cancellationToken);
        }

        if (!IsValidTransition(request.Domain, request.FromState, request.ToState))
        {
            return await StoreAsync(request, fingerprint, Reject(request, "INVALID_STATE_TRANSITION", "The requested transition is not an allowed adjacent state transition."), cancellationToken);
        }

        var stateKey = $"{request.Domain}:{request.SubjectId}";
        var currentState = await stateStore.GetStateAsync(stateKey, cancellationToken);
        if (currentState is not null && currentState != request.FromState)
        {
            return await StoreAsync(request, fingerprint, Reject(request, "STATE_CONFLICT", $"Current state is {currentState}, not {request.FromState}."), cancellationToken);
        }

        var evidence = await evidenceProvider.GetAsync(request.EvidenceIds, cancellationToken);
        var policy = evidencePolicy.Evaluate(request, evidence);
        if (!policy.Accepted)
        {
            return await StoreAsync(request, fingerprint, Reject(request, policy.Code, policy.Detail), cancellationToken);
        }
        foreach (var item in evidence)
        {
            var verification = evidenceVerifier.Verify(item, now);
            if (!verification.Accepted)
            {
                return await StoreAsync(request, fingerprint, Reject(request, verification.Code, verification.Detail), cancellationToken);
            }
        }

        var truthDecision = truthGuard.Evaluate(request, evidence);
        if (!truthDecision.Allowed)
        {
            return await StoreAsync(request, fingerprint, Reject(request, truthDecision.Code, truthDecision.Detail), cancellationToken);
        }

        await stateStore.SetStateAsync(stateKey, request.ToState, cancellationToken);
        var result = new StatePromotionResult(
            $"OMEGA-{Guid.NewGuid():N}", true, request.ToState, "STATE_PROMOTED",
            "State promotion completed with verified evidence.", request.Command.IdempotencyKey, now);
        return await StoreAsync(request, fingerprint, result, cancellationToken);
    }

    private async Task<StatePromotionResult?> ValidateReplayProtectionAsync(
        StatePromotionRequest request,
        string fingerprint,
        DateTimeOffset now,
        CancellationToken cancellationToken)
    {
        var command = request.Command;
        if (command.Expiration <= now || command.Timestamp > now || command.Expiration <= command.Timestamp)
            return Reject(request, "REQUEST_EXPIRED", "The command validity window is invalid or expired.");
        if (signatureVerifier.IsCredentialRevoked(command.CredentialId))
            return Reject(request, "CREDENTIAL_REVOKED", "The signing credential is revoked.");
        if (!signatureVerifier.Verify(command, request))
            return Reject(request, "SIGNATURE_INVALID", "The command signature is invalid.");
        var reservation = await stateStore.ReserveCommandAsync(command, fingerprint, cancellationToken);
        return reservation.Accepted ? null : Reject(request, reservation.Code, reservation.Detail);
    }

    private async Task<StatePromotionResult> StoreAsync(
        StatePromotionRequest request,
        string fingerprint,
        StatePromotionResult result,
        CancellationToken cancellationToken)
    {
        await stateStore.StoreOperationAsync(
            request.Command.IdempotencyKey,
            new StoredOmegaOperation(fingerprint, result),
            cancellationToken);
        return result;
    }

    private StatePromotionResult Reject(StatePromotionRequest request, string code, string detail) =>
        new($"OMEGA-{Guid.NewGuid():N}", false, request.FromState, code, detail, request.Command.IdempotencyKey, timeProvider.GetUtcNow());

    private static bool IsValidTransition(OmegaStateDomain domain, string from, string to) => domain switch
    {
        OmegaStateDomain.TRANSACTION => Adjacent<TransactionState>(from, to),
        OmegaStateDomain.SETTLEMENT => Adjacent<SettlementState>(from, to),
        OmegaStateDomain.VAULT => VaultTransition(from, to),
        OmegaStateDomain.SYSTEM => SystemTransition(from, to),
        _ => false
    };

    private static bool Adjacent<T>(string from, string to) where T : struct, Enum =>
        Enum.TryParse<T>(from, out var parsedFrom) && Enum.TryParse<T>(to, out var parsedTo) &&
        Convert.ToInt32(parsedTo) == Convert.ToInt32(parsedFrom) + 1;

    private static bool VaultTransition(string from, string to) => (from, to) switch
    {
        (nameof(VaultState.INITIALIZING), nameof(VaultState.ACTIVE)) or
        (nameof(VaultState.ACTIVE), nameof(VaultState.RESTRICTED)) or
        (nameof(VaultState.RESTRICTED), nameof(VaultState.QUARANTINED)) or
        (nameof(VaultState.QUARANTINED), nameof(VaultState.FROZEN)) or
        (nameof(VaultState.FROZEN), nameof(VaultState.RECOVERY)) or
        (nameof(VaultState.RECOVERY), nameof(VaultState.ACTIVE)) => true,
        _ => false
    };

    private static bool SystemTransition(string from, string to) => (from, to) switch
    {
        (nameof(SystemState.BOOT), nameof(SystemState.INITIALIZING)) or
        (nameof(SystemState.INITIALIZING), nameof(SystemState.OPERATIONAL)) or
        (nameof(SystemState.OPERATIONAL), nameof(SystemState.DEGRADED)) or
        (nameof(SystemState.DEGRADED), nameof(SystemState.CONTAINMENT)) or
        (nameof(SystemState.CONTAINMENT), nameof(SystemState.RECOVERY)) or
        (nameof(SystemState.RECOVERY), nameof(SystemState.OPERATIONAL)) => true,
        _ => false
    };

    private static void ValidateRequiredFields(StatePromotionRequest request)
    {
        ArgumentException.ThrowIfNullOrWhiteSpace(request.SubjectId);
        ArgumentException.ThrowIfNullOrWhiteSpace(request.FromState);
        ArgumentException.ThrowIfNullOrWhiteSpace(request.ToState);
        ArgumentException.ThrowIfNullOrWhiteSpace(request.CorrelationId);
        ArgumentException.ThrowIfNullOrWhiteSpace(request.CausationId);
        ArgumentException.ThrowIfNullOrWhiteSpace(request.Command.IdempotencyKey);
        ArgumentException.ThrowIfNullOrWhiteSpace(request.Command.RequestId);
        ArgumentException.ThrowIfNullOrWhiteSpace(request.Command.Nonce);
        ArgumentException.ThrowIfNullOrWhiteSpace(request.Command.CredentialId);
        ArgumentException.ThrowIfNullOrWhiteSpace(request.Command.Signature);
    }

    private static string Fingerprint(StatePromotionRequest request) =>
        Convert.ToHexString(SHA256.HashData(JsonSerializer.SerializeToUtf8Bytes(request))).ToLowerInvariant();
}