using System.Text.Json;
using Microsoft.Extensions.Configuration;

namespace Common.Fabric.SettlementTruth
{
    /// <summary>
    /// DURABLE PAYMENT-TRUTH GUARD STORES (W4 remediation).
    ///
    /// The wave-3 wiring consumes the guard contracts through the concrete
    /// <c>InMemory*</c> classes. Those classes are now thin facades that resolve
    /// their backing store through <see cref="PaymentTruthStores"/>:
    ///
    ///   * A durable JSONL store is used whenever a base directory is configured
    ///     (<c>PaymentTruth:StoreDirectory</c> / <c>SettlementTruth:StoreDirectory</c>
    ///     configuration keys or the <c>KORENET_PAYMENT_TRUTH_STORE_DIR</c> /
    ///     <c>SETTLEMENT_TRUTH_STORE_DIR</c> / <c>PAYMENT_TRUTH_STORE_DIR</c>
    ///     environment variables).
    ///   * In-memory backing is used ONLY when no durable path is configured AND
    ///     the environment is non-production.
    ///   * In Production, absence of a durable path fails closed — resolution
    ///     throws <see cref="InvalidOperationException"/> so the host cannot
    ///     start unguarded (lost dedupe ⇒ double-execution risk).
    ///
    /// Durable stores mirror services/shared/payment_truth.py JsonlDedupeStore:
    /// append-only JSONL, fsync on every write, a cross-process lockfile on
    /// <c>&lt;path&gt;.lock</c>, reload-on-init, fail-closed on lock timeout.
    /// </summary>
    public static class PaymentTruthStores
    {
        /// <summary>Configuration keys checked for the durable base directory (first wins).</summary>
        public static readonly string[] StoreDirectoryConfigKeys =
        {
            "PaymentTruth:StoreDirectory",
            "SettlementTruth:DurableStoreDirectory",
            "PaymentTruth:DurableStoreDirectory"
        };

        /// <summary>Environment variables checked for the durable base directory (first wins).</summary>
        public static readonly string[] StoreDirectoryEnvVars =
        {
            "KORENET_PAYMENT_TRUTH_STORE_DIR",
            "SETTLEMENT_TRUTH_STORE_DIR",
            "PAYMENT_TRUTH_STORE_DIR"
        };

        /// <summary>Environment variables that mark the host as Production.</summary>
        public static readonly string[] ProductionEnvVars =
        {
            "ASPNETCORE_ENVIRONMENT",
            "DOTNET_ENVIRONMENT",
            "KORENET_ENVIRONMENT"
        };

        /// <summary>Default subdirectory under the configured base directory.</summary>
        public const string DefaultSubdirectory = "payment-truth";

        /// <summary>Resolve the configured durable base directory, or null when unset.</summary>
        public static string? ResolveBaseDirectory(IConfiguration? configuration = null)
        {
            if (configuration is not null)
            {
                foreach (var key in StoreDirectoryConfigKeys)
                {
                    var value = configuration[key];
                    if (!string.IsNullOrWhiteSpace(value))
                    {
                        return value;
                    }
                }
            }

            foreach (var name in StoreDirectoryEnvVars)
            {
                var value = Environment.GetEnvironmentVariable(name);
                if (!string.IsNullOrWhiteSpace(value))
                {
                    return value;
                }
            }

            return null;
        }

        /// <summary>Resolve the environment name (ASPNETCORE/DOTNET/KORENET env or config).</summary>
        public static string? ResolveEnvironmentName(IConfiguration? configuration = null)
        {
            if (configuration is not null)
            {
                var configured = configuration["PaymentTruth:Environment"]
                    ?? configuration["SettlementTruth:Environment"];
                if (!string.IsNullOrWhiteSpace(configured))
                {
                    return configured;
                }
            }

            foreach (var name in ProductionEnvVars)
            {
                var value = Environment.GetEnvironmentVariable(name);
                if (!string.IsNullOrWhiteSpace(value))
                {
                    return value;
                }
            }

            return null;
        }

        /// <summary>True when the resolved environment denotes Production.</summary>
        public static bool IsProduction(IConfiguration? configuration = null)
            => string.Equals(ResolveEnvironmentName(configuration), "Production", StringComparison.OrdinalIgnoreCase);

        /// <summary>
        /// Resolve a durable base directory or fail closed in Production.
        /// Returns null only for non-production hosts with no durable path
        /// configured (the in-memory fallback case).
        /// </summary>
        public static string? RequireOrFallbackBaseDirectory(IConfiguration? configuration = null)
        {
            var directory = ResolveBaseDirectory(configuration);
            if (!string.IsNullOrWhiteSpace(directory))
            {
                return directory;
            }

            if (IsProduction(configuration))
            {
                throw new InvalidOperationException(
                    "Payment-truth guard stores require a durable directory in Production. " +
                    "Configure 'PaymentTruth:StoreDirectory' (or 'SettlementTruth:DurableStoreDirectory') " +
                    "or set KORENET_PAYMENT_TRUTH_STORE_DIR / SETTLEMENT_TRUTH_STORE_DIR. " +
                    "In-memory guard state is not permitted in Production — lost dedupe state permits " +
                    "double execution. Failing closed.");
            }

            return null;
        }

        private static string StorePath(string baseDirectory, string fileName, string? subdirectory = null)
            => Path.Combine(baseDirectory, subdirectory ?? DefaultSubdirectory, fileName);

        /// <summary>
        /// Resolve the shared settlement-fact journal (W5 evidence bus). Durable
        /// JSONL journals under the configured store base when a directory is
        /// configured; the process-wide in-memory journal otherwise (non-production
        /// only — Production without a durable path fails closed).
        /// </summary>
        public static SettlementFactJournal ResolveEvidenceJournal(IConfiguration? configuration = null)
            => SettlementFactJournal.ForBaseDirectory(RequireOrFallbackBaseDirectory(configuration));

        /// <summary>
        /// Resolve the settlement-evidence register (durable when configured),
        /// wrapped in a <see cref="JournalSettlementEvidenceRegister"/> so every
        /// accepted fact also enters the shared cross-module fact journal and
        /// reads merge local + journaled facts. This is what makes a
        /// RailSettlement/DestinationPosting fact recorded by one module
        /// visible to consumers in other modules/processes on the same store
        /// directory — without it each module's register is an isolated silo.
        /// </summary>
        public static ISettlementEvidenceRegister ResolveEvidenceRegister(IConfiguration? configuration = null)
        {
            var directory = RequireOrFallbackBaseDirectory(configuration);
            var inner = new MemorySettlementEvidenceRegister();
            ISettlementEvidenceRegister resolved = directory is null
                ? inner
                : new DurableSettlementEvidenceRegister(inner, StorePath(directory, "settlement-evidence.jsonl"));

            // Cross-module evidence bus (W5): only when a durable store
            // directory is configured. The journal shares facts across
            // modules/processes on that directory. With no durable path the
            // register keeps its prior per-resolution isolation — the
            // in-memory fallback is a non-production dev posture, and
            // silently sharing facts between unrelated registers would
            // change evidence semantics for existing consumers.
            return directory is null
                ? resolved
                : new JournalSettlementEvidenceRegister(resolved, SettlementFactJournal.ForBaseDirectory(directory));
        }

        /// <summary>Resolve the internal-outcome decision ledger (durable when configured).</summary>
        public static IInternalOutcomeDecisionLedger ResolveDecisionLedger(
            TimeProvider? timeProvider = null, IConfiguration? configuration = null)
        {
            var directory = RequireOrFallbackBaseDirectory(configuration);
            var inner = new MemoryInternalOutcomeDecisionLedger(timeProvider);
            return directory is null
                ? inner
                : new DurableInternalOutcomeDecisionLedger(inner, StorePath(directory, "outcome-decisions.jsonl"));
        }

        /// <summary>Resolve the atomicity guard (durable when configured).</summary>
        public static IAtomicityGuard ResolveAtomicityGuard(
            TimeProvider? timeProvider = null, IConfiguration? configuration = null)
        {
            var directory = RequireOrFallbackBaseDirectory(configuration);
            var inner = new MemoryAtomicityGuard(timeProvider);
            return directory is null
                ? inner
                : new DurableAtomicityGuard(inner, StorePath(directory, "atomicity.jsonl"));
        }

        /// <summary>Resolve the duplicate-execution guard (durable when configured).</summary>
        public static IDuplicateExecutionGuard ResolveDuplicateExecutionGuard(
            TimeProvider? timeProvider = null, IConfiguration? configuration = null)
        {
            var directory = RequireOrFallbackBaseDirectory(configuration);
            var inner = new MemoryDuplicateExecutionGuard(timeProvider);
            return directory is null
                ? inner
                : new DurableDuplicateExecutionGuard(inner, StorePath(directory, "duplicate-executions.jsonl"));
        }

        /// <summary>Resolve the settlement execution guard (durable when configured).</summary>
        public static ISettlementExecutionGuard ResolveExecutionGuard(IConfiguration? configuration = null)
        {
            var directory = RequireOrFallbackBaseDirectory(configuration);
            var inner = new MemorySettlementExecutionGuard();
            return directory is null
                ? inner
                : new DurableSettlementExecutionGuard(inner, StorePath(directory, "execution-guard.jsonl"));
        }
    }

    /// <summary>
    /// Append-only JSONL store with fsync-per-write and a cross-process lockfile.
    /// Mirrors services/shared/payment_truth.py JsonlDedupeStore semantics:
    /// every mutation happens inside <see cref="WithLock"/>, lines are flushed
    /// to disk before the lock is released, and the store reloads on construction.
    /// </summary>
    internal sealed class JsonlAppendStore
    {
        private readonly string _path;
        private readonly string _lockPath;
        private readonly object _gate = new();
        private readonly TimeSpan _lockTimeout;

        public JsonlAppendStore(string path, TimeSpan? lockTimeout = null)
        {
            ArgumentException.ThrowIfNullOrWhiteSpace(path);
            _path = path;
            _lockPath = path + ".lock";
            _lockTimeout = lockTimeout ?? TimeSpan.FromSeconds(30);
            var directory = System.IO.Path.GetDirectoryName(System.IO.Path.GetFullPath(path));
            if (!string.IsNullOrEmpty(directory))
            {
                Directory.CreateDirectory(directory);
            }
        }

        public string Path => _path;

        /// <summary>
        /// Run <paramref name="action"/> while holding the in-process gate and the
        /// cross-process lockfile. The action receives this store and may call
        /// <see cref="AppendRaw"/> to persist a line inside the same critical
        /// section. Lock timeout fails closed with <see cref="TimeoutException"/>.
        /// </summary>
        public T WithLock<T>(Func<JsonlAppendStore, T> action)
        {
            lock (_gate)
            {
                using var fileLock = AcquireFileLock();
                return action(this);
            }
        }

        /// <summary>Append one serialized record. MUST be called inside <see cref="WithLock"/>.</summary>
        public void AppendRaw(object record)
        {
            var line = JsonSerializer.Serialize(record);
            AppendLine(line);
        }

        /// <summary>Append one pre-serialized JSON line. MUST be called inside <see cref="WithLock"/>.</summary>
        public void AppendLine(string line)
        {
            var bytes = System.Text.Encoding.UTF8.GetBytes(line + "\n");
            using var stream = new FileStream(_path, FileMode.Append, FileAccess.Write, FileShare.Read);
            stream.Write(bytes, 0, bytes.Length);
            stream.Flush(flushToDisk: true);
        }

        /// <summary>Read all non-empty lines (tolerates a torn trailing line on crash).</summary>
        public IReadOnlyList<string> ReadLines()
        {
            if (!File.Exists(_path))
            {
                return Array.Empty<string>();
            }

            var lines = File.ReadAllLines(_path);
            var result = new List<string>(lines.Length);
            for (var i = 0; i < lines.Length; i++)
            {
                var line = lines[i];
                if (string.IsNullOrWhiteSpace(line))
                {
                    continue;
                }
                if (i == lines.Length - 1)
                {
                    // A crash mid-append can leave a torn final line; it carries no
                    // committed state, so it is safe to ignore.
                    try
                    {
                        using var doc = JsonDocument.Parse(line);
                    }
                    catch (JsonException)
                    {
                        continue;
                    }
                }
                result.Add(line);
            }
            return result;
        }

        private FileStream AcquireFileLock()
        {
            var deadline = DateTime.UtcNow + _lockTimeout;
            while (true)
            {
                try
                {
                    // FileShare.None: only one process may hold the lockfile at a time.
                    return new FileStream(_lockPath, FileMode.OpenOrCreate, FileAccess.ReadWrite, FileShare.None);
                }
                catch (IOException) when (DateTime.UtcNow < deadline)
                {
                    Thread.Sleep(25);
                }
                catch (UnauthorizedAccessException) when (DateTime.UtcNow < deadline)
                {
                    Thread.Sleep(25);
                }
            }
        }
    }

    /// <summary>Shared JSONL (de)serialization helpers for the durable decorators.</summary>
    internal static class JsonlCodec
    {
        private static readonly JsonSerializerOptions Options = new()
        {
            WriteIndented = false
        };

        public static string Serialize<T>(T value) => JsonSerializer.Serialize(value, Options);

        public static T? Deserialize<T>(string line) => JsonSerializer.Deserialize<T>(line, Options);
    }

    #region Durable decorators — JSONL-backed, semantics delegated to the memory cores

    /// <summary>
    /// Durable <see cref="ISettlementEvidenceRegister"/>: every accepted evidence
    /// fact is appended to a JSONL file (fsync) and replayed on construction, so
    /// dedupe of fact ids and the independent-facts projection survive restart.
    /// </summary>
    public sealed class DurableSettlementEvidenceRegister : ISettlementEvidenceRegister
    {
        private readonly MemorySettlementEvidenceRegister _inner;
        private readonly JsonlAppendStore _store;

        public DurableSettlementEvidenceRegister(MemorySettlementEvidenceRegister inner, string path)
        {
            _inner = inner ?? throw new ArgumentNullException(nameof(inner));
            _store = new JsonlAppendStore(path);
            Restore();
        }

        private void Restore()
        {
            foreach (var line in _store.ReadLines())
            {
                var fact = JsonlCodec.Deserialize<SettlementEvidenceFact>(line);
                if (fact is not null)
                {
                    _inner.RestoreFact(fact);
                }
            }
        }

        public Task<EvidenceAcceptanceResult> RecordAsync(
            SettlementEvidenceFact fact, PaymentIdentity expected, CancellationToken cancellationToken = default)
        {
            cancellationToken.ThrowIfCancellationRequested();
            return Task.FromResult(_store.WithLock(store =>
            {
                var result = _inner.RecordAsync(fact, expected, cancellationToken).GetAwaiter().GetResult();
                if (result.Accepted)
                {
                    store.AppendRaw(fact);
                }
                return result;
            }));
        }

        public Task<IReadOnlyList<SettlementEvidenceFact>> GetFactsAsync(
            string paymentId, CancellationToken cancellationToken = default)
            => _inner.GetFactsAsync(paymentId, cancellationToken);

        public Task<PaymentOutcomeProjection> ProjectAsync(
            string paymentId, CancellationToken cancellationToken = default)
            => _inner.ProjectAsync(paymentId, cancellationToken);
    }

    /// <summary>
    /// Durable <see cref="IInternalOutcomeDecisionLedger"/>: every newly produced
    /// <see cref="PaymentTruthDecisionRecord"/> is appended to JSONL and replayed
    /// on construction — fail-closed decisions and accepted decisions both persist.
    /// </summary>
    public sealed class DurableInternalOutcomeDecisionLedger : IInternalOutcomeDecisionLedger
    {
        private readonly MemoryInternalOutcomeDecisionLedger _inner;
        private readonly JsonlAppendStore _store;
        private readonly HashSet<string> _persistedIds = new(StringComparer.Ordinal);

        public DurableInternalOutcomeDecisionLedger(MemoryInternalOutcomeDecisionLedger inner, string path)
        {
            _inner = inner ?? throw new ArgumentNullException(nameof(inner));
            _store = new JsonlAppendStore(path);
            Restore();
        }

        private void Restore()
        {
            foreach (var line in _store.ReadLines())
            {
                var record = JsonlCodec.Deserialize<PaymentTruthDecisionRecord>(line);
                if (record is not null)
                {
                    _inner.RestoreDecision(record);
                    _persistedIds.Add(record.DecisionRecordId);
                }
            }
        }

        public Task<PaymentTruthDecisionRecord> DecideAsync(
            InternalOutcomeDecisionRequest request, CancellationToken cancellationToken = default)
        {
            cancellationToken.ThrowIfCancellationRequested();
            return Task.FromResult(_store.WithLock(store =>
            {
                var record = _inner.DecideAsync(request, cancellationToken).GetAwaiter().GetResult();
                // Identical-replay returns the existing record — only newly minted
                // decisions carry a DecisionRecordId not yet persisted.
                if (_persistedIds.Add(record.DecisionRecordId))
                {
                    store.AppendRaw(record);
                }
                return record;
            }));
        }

        public Task<AdvancementVerdict> AuthorizeAdvancementAsync(
            string paymentId, string scope, string requestedAction, CancellationToken cancellationToken = default)
            => _inner.AuthorizeAdvancementAsync(paymentId, scope, requestedAction, cancellationToken);

        public Task<IReadOnlyList<PaymentTruthDecisionRecord>> GetDecisionsAsync(
            string paymentId, CancellationToken cancellationToken = default)
            => _inner.GetDecisionsAsync(paymentId, cancellationToken);
    }

    /// <summary>Atomicity event kinds persisted to the JSONL log.</summary>
    internal enum AtomicStoreEventKind { Register = 0, LegState = 1 }

    /// <summary>One append-only atomicity event.</summary>
    internal sealed class AtomicStoreEvent
    {
        public AtomicStoreEventKind Kind { get; set; }
        public AtomicOperationPlan? Plan { get; set; }
        public string? OperationId { get; set; }
        public string? LegId { get; set; }
        public AtomicLegState? State { get; set; }
        public string? EvidenceRef { get; set; }
    }

    /// <summary>
    /// Durable <see cref="IAtomicityGuard"/>: operation registrations and accepted
    /// leg transitions are appended as events and replayed on construction, so
    /// partial/indeterminate outcomes survive restart for recovery coordination.
    /// </summary>
    public sealed class DurableAtomicityGuard : IAtomicityGuard
    {
        private readonly MemoryAtomicityGuard _inner;
        private readonly JsonlAppendStore _store;

        public DurableAtomicityGuard(MemoryAtomicityGuard inner, string path)
        {
            _inner = inner ?? throw new ArgumentNullException(nameof(inner));
            _store = new JsonlAppendStore(path);
            Restore();
        }

        private void Restore()
        {
            foreach (var line in _store.ReadLines())
            {
                var ev = JsonlCodec.Deserialize<AtomicStoreEvent>(line);
                if (ev is null)
                {
                    continue;
                }
                if (ev.Kind == AtomicStoreEventKind.Register && ev.Plan is not null)
                {
                    _inner.RegisterOperationAsync(ev.Plan).GetAwaiter().GetResult();
                }
                else if (ev.Kind == AtomicStoreEventKind.LegState &&
                         ev.OperationId is not null && ev.LegId is not null && ev.State is not null)
                {
                    _inner.RecordLegStateAsync(ev.OperationId, ev.LegId, ev.State.Value, ev.EvidenceRef)
                        .GetAwaiter().GetResult();
                }
            }
        }

        public Task RegisterOperationAsync(AtomicOperationPlan plan, CancellationToken cancellationToken = default)
        {
            cancellationToken.ThrowIfCancellationRequested();
            _store.WithLock(store =>
            {
                _inner.RegisterOperationAsync(plan, cancellationToken).GetAwaiter().GetResult();
                store.AppendRaw(new AtomicStoreEvent { Kind = AtomicStoreEventKind.Register, Plan = plan });
                return true;
            });
            return Task.CompletedTask;
        }

        public Task<LegTransitionResult> RecordLegStateAsync(
            string operationId, string legId, AtomicLegState state, string? evidenceRef = null,
            CancellationToken cancellationToken = default)
        {
            cancellationToken.ThrowIfCancellationRequested();
            return Task.FromResult(_store.WithLock(store =>
            {
                var result = _inner.RecordLegStateAsync(operationId, legId, state, evidenceRef, cancellationToken)
                    .GetAwaiter().GetResult();
                if (result.Accepted)
                {
                    store.AppendRaw(new AtomicStoreEvent
                    {
                        Kind = AtomicStoreEventKind.LegState,
                        OperationId = operationId,
                        LegId = legId,
                        State = state,
                        EvidenceRef = evidenceRef
                    });
                }
                return result;
            }));
        }

        public Task<AtomicOperationOutcome> EvaluateAsync(string operationId, CancellationToken cancellationToken = default)
            => _inner.EvaluateAsync(operationId, cancellationToken);
    }

    /// <summary>Duplicate-execution event kinds persisted to the JSONL log.</summary>
    internal enum DuplicateExecutionEventKind
    {
        Begin = 0,
        Completed = 1,
        Failed = 2,
        Indeterminate = 3,
        ResolveIndeterminate = 4
    }

    /// <summary>One append-only duplicate-execution event.</summary>
    internal sealed class DuplicateExecutionEvent
    {
        public DuplicateExecutionEventKind Kind { get; set; }
        public string PaymentId { get; set; } = string.Empty;
        public string InstructionHash { get; set; } = string.Empty;
        public string ExecutionId { get; set; } = string.Empty;
        public string AgentId { get; set; } = string.Empty;
        public string? EvidenceRef { get; set; }
        public IndeterminateResolution Resolution { get; set; }
    }

    /// <summary>
    /// Durable <see cref="IDuplicateExecutionGuard"/>: granted executions and every
    /// accepted status transition are appended to JSONL under the cross-process
    /// lockfile and replayed on construction. A restart can never lose a granted
    /// execution or an indeterminate block — the double-submit protection is
    /// identical to the in-memory semantics.
    /// </summary>
    public sealed class DurableDuplicateExecutionGuard : IDuplicateExecutionGuard
    {
        private readonly MemoryDuplicateExecutionGuard _inner;
        private readonly JsonlAppendStore _store;

        public DurableDuplicateExecutionGuard(MemoryDuplicateExecutionGuard inner, string path)
        {
            _inner = inner ?? throw new ArgumentNullException(nameof(inner));
            _store = new JsonlAppendStore(path);
            Restore();
        }

        private void Restore()
        {
            foreach (var line in _store.ReadLines())
            {
                var ev = JsonlCodec.Deserialize<DuplicateExecutionEvent>(line);
                if (ev is null)
                {
                    continue;
                }
                switch (ev.Kind)
                {
                    case DuplicateExecutionEventKind.Begin:
                        _inner.TryBeginAsync(
                            new PaymentExecutionIdentity(ev.PaymentId, ev.InstructionHash),
                            ev.ExecutionId, ev.AgentId).GetAwaiter().GetResult();
                        break;
                    case DuplicateExecutionEventKind.Completed:
                        _inner.MarkCompletedAsync(ev.ExecutionId, ev.EvidenceRef ?? string.Empty).GetAwaiter().GetResult();
                        break;
                    case DuplicateExecutionEventKind.Failed:
                        _inner.MarkFailedAsync(ev.ExecutionId).GetAwaiter().GetResult();
                        break;
                    case DuplicateExecutionEventKind.Indeterminate:
                        _inner.MarkIndeterminateAsync(ev.ExecutionId).GetAwaiter().GetResult();
                        break;
                    case DuplicateExecutionEventKind.ResolveIndeterminate:
                        _inner.ResolveIndeterminateAsync(ev.ExecutionId, ev.Resolution, ev.EvidenceRef ?? string.Empty)
                            .GetAwaiter().GetResult();
                        break;
                }
            }
        }

        public Task<ExecutionGateResult> TryBeginAsync(
            PaymentExecutionIdentity identity, string executionId, string agentId,
            CancellationToken cancellationToken = default)
        {
            cancellationToken.ThrowIfCancellationRequested();
            ArgumentNullException.ThrowIfNull(identity);
            ArgumentException.ThrowIfNullOrWhiteSpace(executionId);
            return Task.FromResult(_store.WithLock(store =>
            {
                var result = _inner.TryBeginAsync(identity, executionId, agentId, cancellationToken)
                    .GetAwaiter().GetResult();
                // Only granted begins mutate durable dedupe state; denied attempts
                // (duplicate/in-flight/indeterminate/replay) are already covered by
                // the originally persisted record.
                if (result.Granted)
                {
                    store.AppendRaw(new DuplicateExecutionEvent
                    {
                        Kind = DuplicateExecutionEventKind.Begin,
                        PaymentId = identity.PaymentId,
                        InstructionHash = identity.InstructionHash,
                        ExecutionId = executionId,
                        AgentId = agentId
                    });
                }
                return result;
            }));
        }

        public Task<bool> MarkCompletedAsync(string executionId, string evidenceRef, CancellationToken cancellationToken = default)
            => MarkAsync(executionId, DuplicateExecutionEventKind.Completed, evidenceRef, null, cancellationToken);

        public Task<bool> MarkFailedAsync(string executionId, CancellationToken cancellationToken = default)
            => MarkAsync(executionId, DuplicateExecutionEventKind.Failed, null, null, cancellationToken);

        public Task<bool> MarkIndeterminateAsync(string executionId, CancellationToken cancellationToken = default)
            => MarkAsync(executionId, DuplicateExecutionEventKind.Indeterminate, null, null, cancellationToken);

        public Task<bool> ResolveIndeterminateAsync(
            string executionId, IndeterminateResolution resolution, string evidenceRef,
            CancellationToken cancellationToken = default)
            => MarkAsync(executionId, DuplicateExecutionEventKind.ResolveIndeterminate, evidenceRef, resolution, cancellationToken);

        private Task<bool> MarkAsync(
            string executionId, DuplicateExecutionEventKind kind, string? evidenceRef,
            IndeterminateResolution? resolution, CancellationToken cancellationToken)
        {
            cancellationToken.ThrowIfCancellationRequested();
            return Task.FromResult(_store.WithLock(store =>
            {
                var ok = kind switch
                {
                    DuplicateExecutionEventKind.Completed => _inner.MarkCompletedAsync(executionId, evidenceRef ?? string.Empty, cancellationToken).GetAwaiter().GetResult(),
                    DuplicateExecutionEventKind.Failed => _inner.MarkFailedAsync(executionId, cancellationToken).GetAwaiter().GetResult(),
                    DuplicateExecutionEventKind.Indeterminate => _inner.MarkIndeterminateAsync(executionId, cancellationToken).GetAwaiter().GetResult(),
                    _ => _inner.ResolveIndeterminateAsync(executionId, resolution ?? IndeterminateResolution.ConfirmedNotExecuted, evidenceRef ?? string.Empty, cancellationToken).GetAwaiter().GetResult()
                };
                if (ok)
                {
                    store.AppendRaw(new DuplicateExecutionEvent
                    {
                        Kind = kind,
                        ExecutionId = executionId,
                        EvidenceRef = evidenceRef,
                        Resolution = resolution ?? IndeterminateResolution.ConfirmedNotExecuted
                    });
                }
                return ok;
            }));
        }
    }

    /// <summary>
    /// Durable <see cref="ISettlementExecutionGuard"/>: a snapshot of the
    /// execution record is appended after every mutation and the latest snapshot
    /// per payment identity wins on reload.
    /// </summary>
    public sealed class DurableSettlementExecutionGuard : ISettlementExecutionGuard
    {
        private readonly MemorySettlementExecutionGuard _inner;
        private readonly JsonlAppendStore _store;

        public DurableSettlementExecutionGuard(MemorySettlementExecutionGuard inner, string path)
        {
            _inner = inner ?? throw new ArgumentNullException(nameof(inner));
            _store = new JsonlAppendStore(path);
            Restore();
        }

        private void Restore()
        {
            foreach (var line in _store.ReadLines())
            {
                var record = JsonlCodec.Deserialize<SettlementExecutionRecord>(line);
                if (record is not null && !string.IsNullOrWhiteSpace(record.PaymentIdentity))
                {
                    _inner.Restore(record);
                }
            }
        }

        public bool TryBegin(string paymentIdentity, out SettlementExecutionRecord record)
        {
            SettlementExecutionRecord? captured = null;
            var granted = _store.WithLock(store =>
            {
                var ok = _inner.TryBegin(paymentIdentity, out var rec);
                captured = rec;
                if (rec is not null)
                {
                    store.AppendRaw(rec);
                }
                return ok;
            });
            record = captured!;
            return granted;
        }

        public void MarkCompleted(string paymentIdentity)
            => Mutate(paymentIdentity, () => _inner.MarkCompleted(paymentIdentity));

        public void MarkFailed(string paymentIdentity, string reason)
            => Mutate(paymentIdentity, () => _inner.MarkFailed(paymentIdentity, reason));

        public SettlementExecutionRecord? Get(string paymentIdentity) => _inner.Get(paymentIdentity);

        private void Mutate(string paymentIdentity, Action mutation)
        {
            _store.WithLock(store =>
            {
                mutation();
                var record = _inner.Get(paymentIdentity);
                if (record is not null)
                {
                    store.AppendRaw(record);
                }
                return true;
            });
        }
    }

    #endregion
}
