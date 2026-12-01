using System.Collections.Concurrent;
using System.Text.Json;

namespace Common.Fabric.SettlementTruth
{
    /// <summary>
    /// SHARED SETTLEMENT-FACT JOURNAL (W5 evidence bus).
    ///
    /// Cross-module settlement-evidence exchange. Every module that records
    /// settlement facts through an <see cref="ISettlementEvidenceRegister"/>
    /// resolved via <see cref="PaymentTruthStores"/> writes accepted facts into
    /// this journal; every consumer reads the journal fresh on each query, so
    /// a fact produced by module A (rail module, RTN projection, escrow
    /// settler, ...) is visible to module B (ledger promotion engine, finality
    /// processors, ...) WITHOUT sharing a process or a register instance.
    ///
    /// Storage:
    ///   * Durable mode — one append-only JSONL file per
    ///     <see cref="SettlementEvidenceClass"/> under
    ///     <c>&lt;store-base&gt;/payment-truth/evidence-journal/facts-{Class}.jsonl</c>,
    ///     written through the same <see cref="JsonlAppendStore"/> semantics as
    ///     the other durable guards (fsync per append, cross-process lockfile,
    ///     torn-trailing-line tolerance). The store base is the SAME directory
    ///     resolved by <see cref="PaymentTruthStores.ResolveBaseDirectory"/>
    ///     (<c>PaymentTruth:StoreDirectory</c> / <c>KORENET_PAYMENT_TRUTH_STORE_DIR</c>
    ///     etc.) — no new configuration surface.
    ///   * In-memory mode — <see cref="SharedInMemory"/>, a process-wide
    ///     singleton OPT-IN for single-process hosts/tests that explicitly
    ///     resolve it via <see cref="PaymentTruthStores.ResolveEvidenceJournal"/>.
    ///     <see cref="PaymentTruthStores.ResolveEvidenceRegister"/> does NOT
    ///     auto-wrap registers with it: with no durable path configured the
    ///     register keeps its prior per-resolution isolation (non-production
    ///     dev posture; Production without a durable path already fails
    ///     closed in <see cref="PaymentTruthStores"/>).
    ///
    /// TRUST BOUNDARY (read before relying on this):
    ///   A journal fact is a CLAIM recorded by the producing module, stamped
    ///   with that module's <see cref="SettlementEvidenceFact.Issuer"/>. The
    ///   journal authenticates nothing itself — it inherits the trust of the
    ///   durable store directory (filesystem access is already the trust
    ///   domain of every other payment-truth store). Facts enter the journal
    ///   only after the producing register ACCEPTED them (full validation:
    ///   PRODUCTION environment, payment-identity match, and for
    ///   BeneficiaryCredit/EndToEndCompletion the authenticated + authoritative
    ///   + amount + currency match). Downstream consumers MUST still apply
    ///   the beneficiary-credit rule set — a journaled RailSettlement or
    ///   DestinationPosting fact is evidence for an INTERNAL settlement
    ///   outcome only and is never, by itself, beneficiary credit.
    /// </summary>
    public sealed class SettlementFactJournal
    {
        /// <summary>Subdirectory (under the configured store base) holding the per-class journals.</summary>
        public const string JournalSubdirectory = "evidence-journal";

        private static readonly ConcurrentDictionary<string, SettlementFactJournal> DurableInstances =
            new(StringComparer.OrdinalIgnoreCase);

        /// <summary>Process-wide in-memory journal shared by all non-durable resolutions.</summary>
        public static SettlementFactJournal SharedInMemory { get; } = new();

        private static readonly string WriterId = $"{Environment.MachineName}:{Environment.ProcessId}";

        private readonly object _gate = new();
        private readonly string? _directory;
        private readonly Dictionary<SettlementEvidenceClass, JsonlAppendStore> _stores = new();
        private readonly Dictionary<SettlementEvidenceClass, CachedClassLog> _cache = new();

        // In-memory backing (only when _directory is null).
        private readonly List<SettlementEvidenceFact> _memoryFacts = new();
        private readonly HashSet<string> _memoryFactIds = new(StringComparer.Ordinal);

        private SettlementFactJournal(string? directory = null)
        {
            _directory = directory;
        }

        /// <summary>
        /// Resolve the journal for a durable store base directory. Returns the
        /// shared in-memory journal when <paramref name="baseDirectory"/> is
        /// null/empty (non-production fallback only). Durable instances are
        /// cached per directory so every register in the process shares one
        /// journal view.
        /// </summary>
        public static SettlementFactJournal ForBaseDirectory(string? baseDirectory)
        {
            if (string.IsNullOrWhiteSpace(baseDirectory))
            {
                return SharedInMemory;
            }

            var full = Path.GetFullPath(baseDirectory);
            return DurableInstances.GetOrAdd(full, dir => new SettlementFactJournal(dir));
        }

        /// <summary>
        /// Uncached durable instance — used by tests to simulate a process
        /// restart (cold caches, replay purely from the JSONL files).
        /// </summary>
        internal static SettlementFactJournal Uncached(string baseDirectory)
            => new(Path.GetFullPath(baseDirectory));

        /// <summary>True when this journal is backed by durable JSONL files.</summary>
        public bool IsDurable => _directory is not null;

        /// <summary>Directory holding the per-class journal files (null in memory mode).</summary>
        public string? Directory => _directory;

        /// <summary>
        /// Append an ACCEPTED settlement-evidence fact to the journal. Only
        /// facts that passed <see cref="MemorySettlementEvidenceRegister"/>
        /// validation may be appended — callers must go through
        /// <see cref="JournalSettlementEvidenceRegister.RecordAsync"/> (or an
        /// equivalent validated path); this method does not re-validate.
        /// </summary>
        public void Append(SettlementEvidenceFact fact)
        {
            ArgumentNullException.ThrowIfNull(fact);

            var envelope = new SettlementFactJournalEnvelope
            {
                SchemaVersion = 1,
                RecordedAtUtc = DateTimeOffset.UtcNow,
                Writer = WriterId,
                Fact = fact
            };

            if (_directory is null)
            {
                lock (_gate)
                {
                    if (_memoryFactIds.Add(fact.FactId))
                    {
                        _memoryFacts.Add(fact);
                    }
                }
                return;
            }

            StoreFor(fact.Class).WithLock(store =>
            {
                store.AppendRaw(envelope);
                return true;
            });
        }

        /// <summary>
        /// Read every journaled fact (all classes, all payments), deduplicated
        /// by <see cref="SettlementEvidenceFact.FactId"/> (first record wins —
        /// the journal is append-only evidence, replays of the same fact id
        /// are the same fact). Durable reads are served from a per-class cache
        /// invalidated on file write-time/length change, so cross-process
        /// appends become visible without a restart. Unparseable lines are
        /// skipped with the same torn-line tolerance as the other durable
        /// stores.
        /// </summary>
        public IReadOnlyList<SettlementEvidenceFact> ReadAll()
        {
            if (_directory is null)
            {
                lock (_gate)
                {
                    return _memoryFacts.ToArray();
                }
            }

            var seen = new HashSet<string>(StringComparer.Ordinal);
            var result = new List<SettlementEvidenceFact>();
            foreach (SettlementEvidenceClass cls in Enum.GetValues<SettlementEvidenceClass>())
            {
                foreach (var fact in ReadClass(cls))
                {
                    if (seen.Add(fact.FactId))
                    {
                        result.Add(fact);
                    }
                }
            }
            return result;
        }

        /// <summary>Read journaled facts for one payment identity (ordinal match, register semantics).</summary>
        public IReadOnlyList<SettlementEvidenceFact> ReadForPayment(string paymentId)
        {
            ArgumentException.ThrowIfNullOrWhiteSpace(paymentId);
            return ReadAll().Where(f => f.PaymentId == paymentId).ToArray();
        }

        private JsonlAppendStore StoreFor(SettlementEvidenceClass cls)
        {
            lock (_gate)
            {
                if (!_stores.TryGetValue(cls, out var store))
                {
                    store = new JsonlAppendStore(JournalFilePath(cls));
                    _stores[cls] = store;
                }
                return store;
            }
        }

        private string JournalFilePath(SettlementEvidenceClass cls)
            => Path.Combine(_directory!, PaymentTruthStores.DefaultSubdirectory, JournalSubdirectory, $"facts-{cls}.jsonl");

        private IReadOnlyList<SettlementEvidenceFact> ReadClass(SettlementEvidenceClass cls)
        {
            var store = StoreFor(cls);
            var path = store.Path;
            var stamp = FileStamp(path);

            lock (_gate)
            {
                if (_cache.TryGetValue(cls, out var cached) &&
                    cached.WriteUtc == stamp.WriteUtc && cached.Length == stamp.Length)
                {
                    return cached.Facts;
                }

                var facts = new List<SettlementEvidenceFact>();
                foreach (var line in store.ReadLines())
                {
                    SettlementFactJournalEnvelope? envelope;
                    try
                    {
                        envelope = JsonlCodec.Deserialize<SettlementFactJournalEnvelope>(line);
                    }
                    catch (JsonException)
                    {
                        continue; // corrupt line — same tolerance as the durable stores
                    }

                    if (envelope?.Fact is { } fact && !string.IsNullOrWhiteSpace(fact.FactId))
                    {
                        facts.Add(fact);
                    }
                }

                _cache[cls] = new CachedClassLog(stamp.WriteUtc, stamp.Length, facts);
                return facts;
            }
        }

        private static (DateTime WriteUtc, long Length) FileStamp(string path)
        {
            try
            {
                var info = new FileInfo(path);
                return info.Exists ? (info.LastWriteTimeUtc, info.Length) : (DateTime.MinValue, -1);
            }
            catch (IOException)
            {
                return (DateTime.MinValue, -1);
            }
            catch (UnauthorizedAccessException)
            {
                return (DateTime.MinValue, -1);
            }
        }

        private sealed record CachedClassLog(DateTime WriteUtc, long Length, IReadOnlyList<SettlementEvidenceFact> Facts);
    }

    /// <summary>Wire envelope for one journaled fact (audit metadata around the fact record).</summary>
    internal sealed class SettlementFactJournalEnvelope
    {
        public int SchemaVersion { get; set; } = 1;
        public DateTimeOffset RecordedAtUtc { get; set; }
        /// <summary>Producing host/process — a claim stamp, not authentication.</summary>
        public string Writer { get; set; } = string.Empty;
        public SettlementEvidenceFact? Fact { get; set; }
    }

    /// <summary>
    /// <see cref="ISettlementEvidenceRegister"/> decorator that makes the
    /// settlement-evidence register CROSS-MODULE: every fact ACCEPTED by the
    /// inner register is appended to the shared <see cref="SettlementFactJournal"/>,
    /// and reads merge inner (process-local/durable) facts with journaled facts
    /// from every other module on the same store directory.
    ///
    /// Evidence-class separation is preserved exactly: facts remain independent
    /// per <see cref="SettlementEvidenceClass"/>; a RailSettlement fact recorded
    /// by a rail module satisfies only the rail-settlement leg of a consumer's
    /// projection and is never promoted to beneficiary credit — credit-class
    /// facts still required authenticated + authoritative + amount/currency
    /// match at record time, and downstream beneficiary-credit rules are
    /// unchanged.
    /// </summary>
    public sealed class JournalSettlementEvidenceRegister : ISettlementEvidenceRegister
    {
        private readonly ISettlementEvidenceRegister _inner;
        private readonly SettlementFactJournal _journal;

        public JournalSettlementEvidenceRegister(ISettlementEvidenceRegister inner, SettlementFactJournal journal)
        {
            _inner = inner ?? throw new ArgumentNullException(nameof(inner));
            _journal = journal ?? throw new ArgumentNullException(nameof(journal));
        }

        /// <summary>The wrapped process-local/durable register (validation + own store).</summary>
        public ISettlementEvidenceRegister Inner => _inner;

        /// <summary>The shared cross-module journal backing this register.</summary>
        public SettlementFactJournal Journal => _journal;

        public async Task<EvidenceAcceptanceResult> RecordAsync(
            SettlementEvidenceFact fact, PaymentIdentity expected, CancellationToken cancellationToken = default)
        {
            var result = await _inner.RecordAsync(fact, expected, cancellationToken).ConfigureAwait(false);
            if (result.Accepted)
            {
                // Only validated, accepted facts enter the shared journal —
                // rejected claims never become cross-module evidence.
                _journal.Append(fact);
            }
            return result;
        }

        public async Task<IReadOnlyList<SettlementEvidenceFact>> GetFactsAsync(
            string paymentId, CancellationToken cancellationToken = default)
        {
            cancellationToken.ThrowIfCancellationRequested();
            var local = await _inner.GetFactsAsync(paymentId, cancellationToken).ConfigureAwait(false);
            var merged = new List<SettlementEvidenceFact>(local);
            var seen = new HashSet<string>(local.Select(f => f.FactId), StringComparer.Ordinal);
            foreach (var fact in _journal.ReadForPayment(paymentId))
            {
                if (seen.Add(fact.FactId))
                {
                    merged.Add(fact);
                }
            }
            return merged;
        }

        public async Task<PaymentOutcomeProjection> ProjectAsync(
            string paymentId, CancellationToken cancellationToken = default)
        {
            cancellationToken.ThrowIfCancellationRequested();

            // Project over the MERGED fact set (local + journal) using the
            // register's own projection semantics — the journal adds facts,
            // it never changes how classes combine into an outcome.
            var merged = await GetFactsAsync(paymentId, cancellationToken).ConfigureAwait(false);
            var scratch = new MemorySettlementEvidenceRegister();
            foreach (var fact in merged)
            {
                scratch.RestoreFact(fact);
            }
            return await scratch.ProjectAsync(paymentId, cancellationToken).ConfigureAwait(false);
        }
    }
}
