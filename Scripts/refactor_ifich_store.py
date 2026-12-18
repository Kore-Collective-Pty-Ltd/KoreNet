# W17-TRUTH: asserted payment/settlement statuses in operator/report
# output relabelled UNVERIFIED / NOT_* / UNCONFIRMED / NOT_POSTED — this
# surface holds no rail/ledger/bank evidence. truthNote: read/report
# surface; status fields emitted here are claims, not evidence, unless
# explicitly evidenced upstream.
# Refactors IFICH services from static ConcurrentDictionary state to IIfichStateStore.
# Applies exact-string replacements; fails loudly on non-match.
import io, sys

FAILS = []

def rep(path, old, new, count=1):
    s = io.open(path, encoding='utf-8').read()
    if s.count(old) != count:
        FAILS.append(f"{path}: pattern occurs {s.count(old)}x, expected {count}x: {old[:80]!r}")
        return
    s = s.replace(old, new, count)
    io.open(path, 'w', encoding='utf-8').write(s)

def repn(path, old, new):
    s = io.open(path, encoding='utf-8').read()
    if old not in s:
        FAILS.append(f"{path}: not found: {old[:80]!r}")
        return
    s = s.replace(old, new)
    io.open(path, 'w', encoding='utf-8').write(s)

BASE = 'IFICH.Module/Services/'

# ============================================================
# 1. GuaranteeService
# ============================================================
p = BASE + 'GuaranteeService.cs'
rep(p, """        private static readonly ConcurrentDictionary<string, GuaranteeRecord> _guaranteesById = new();
        private static readonly ConcurrentDictionary<string, List<GuaranteeRecord>> _guaranteesByParticipant = new();
        private static long _guaranteeSequence = 0;

        public GuaranteeService(
            ILogger<GuaranteeService> logger,
            IEvidenceRegistryService evidenceRegistry)
        {
            _logger = logger;
            _evidenceRegistry = evidenceRegistry;
        }""",
"""        private readonly IIfichStateStore _store;

        public GuaranteeService(
            ILogger<GuaranteeService> logger,
            IEvidenceRegistryService evidenceRegistry,
            IIfichStateStore store)
        {
            _logger = logger;
            _evidenceRegistry = evidenceRegistry;
            _store = store;
        }""")
rep(p, "var sequence = Interlocked.Increment(ref _guaranteeSequence);",
    'var sequence = await _store.NextSequenceAsync("ifich.seq.guarantee", ct);')
rep(p, """            _guaranteesById[guarantee.GuaranteeId] = guarantee;

            AddToParticipantGuarantees(request.GuarantorId, guarantee);
            AddToParticipantGuarantees(request.BeneficiaryId, guarantee);""",
"""            await _store.PutAsync("guarantee", guarantee.GuaranteeId, guarantee, ct);
            await _store.AddIndexAsync("guarantee", "participant", request.GuarantorId, guarantee.GuaranteeId, ct);
            await _store.AddIndexAsync("guarantee", "participant", request.BeneficiaryId, guarantee.GuaranteeId, ct);""")
rep(p, """        public Task<GuaranteeRecord?> GetGuaranteeAsync(string guaranteeId, CancellationToken ct = default)
        {
            _guaranteesById.TryGetValue(guaranteeId, out var guarantee);
            return Task.FromResult(guarantee); // Production: sync result wrapped
        }""",
"""        public async Task<GuaranteeRecord?> GetGuaranteeAsync(string guaranteeId, CancellationToken ct = default)
        {
            return await _store.GetAsync<GuaranteeRecord>("guarantee", guaranteeId, ct);
        }""")
rep(p, """            if (!_guaranteesById.TryGetValue(guaranteeId, out var guarantee))
            {
                throw new InvalidOperationException($"Guarantee {guaranteeId} not found");
            }

            if (guarantee.Status != GuaranteeStatus.ACTIVE)
            {
                throw new InvalidOperationException($"Guarantee {guaranteeId} is not active. Status: {guarantee.Status}");
            }""",
"""            var guarantee = await _store.GetAsync<GuaranteeRecord>("guarantee", guaranteeId, ct)
                ?? throw new InvalidOperationException($"Guarantee {guaranteeId} not found");

            if (guarantee.Status != GuaranteeStatus.ACTIVE)
            {
                throw new InvalidOperationException($"Guarantee {guaranteeId} is not active. Status: {guarantee.Status}");
            }""")
rep(p, """            else
            {
                guarantee.Status = GuaranteeStatus.PARTIALLY_CLAIMED;
            }

            await _evidenceRegistry.RecordEvidenceAsync(new RecordEvidenceRequest
            {
                EvidenceType = EvidenceType.TRANSACTION,
                KoreId = guarantee.KoreId,
                EvidencePayload = JsonSerializer.Serialize(new
                {
                    EventType = "GUARANTEE_CLAIMED",""",
"""            else
            {
                guarantee.Status = GuaranteeStatus.PARTIALLY_CLAIMED;
            }

            await _store.PutAsync("guarantee", guaranteeId, guarantee, ct);

            await _evidenceRegistry.RecordEvidenceAsync(new RecordEvidenceRequest
            {
                EvidenceType = EvidenceType.TRANSACTION,
                KoreId = guarantee.KoreId,
                EvidencePayload = JsonSerializer.Serialize(new
                {
                    EventType = "GUARANTEE_CLAIMED",""")
rep(p, """            if (!_guaranteesById.TryGetValue(guaranteeId, out var guarantee))
            {
                return false;
            }""",
"""            var guarantee = await _store.GetAsync<GuaranteeRecord>("guarantee", guaranteeId, ct);
            if (guarantee == null)
            {
                return false;
            }""")
rep(p, """            guarantee.Status = GuaranteeStatus.REVOKED;
            guarantee.RevokedAt = now;
            guarantee.RevocationReason = reason;""",
"""            guarantee.Status = GuaranteeStatus.REVOKED;
            guarantee.RevokedAt = now;
            guarantee.RevocationReason = reason;

            await _store.PutAsync("guarantee", guaranteeId, guarantee, ct);""")
rep(p, """        public Task<List<GuaranteeRecord>> GetGuaranteesForParticipantAsync(
            string participantId,
            CancellationToken ct = default)
        {
            if (_guaranteesByParticipant.TryGetValue(participantId, out var guarantees))
            {
                return Task.FromResult(guarantees.ToList());
            }
            return Task.FromResult(new List<GuaranteeRecord>());
        }""",
"""        public async Task<List<GuaranteeRecord>> GetGuaranteesForParticipantAsync(
            string participantId,
            CancellationToken ct = default)
        {
            var guarantees = await _store.GetByIndexAsync<GuaranteeRecord>(
                "guarantee", "participant", participantId, ct);
            return guarantees.OrderBy(g => g.IssuedAt).ToList();
        }""")
rep(p, """        private static void AddToParticipantGuarantees(string participantId, GuaranteeRecord guarantee)
        {
            if (!_guaranteesByParticipant.ContainsKey(participantId))
            {
                _guaranteesByParticipant[participantId] = new List<GuaranteeRecord>();
            }
            _guaranteesByParticipant[participantId].Add(guarantee);
        }

""", "")

# ============================================================
# 2. EvidenceRegistryService
# ============================================================
p = BASE + 'EvidenceRegistryService.cs'
rep(p, """        private static readonly ConcurrentDictionary<string, EvidenceRegistryEntry> _entriesById = new();
        private static readonly ConcurrentDictionary<string, List<EvidenceRegistryEntry>> _entriesByKoreId = new();
        private static readonly ConcurrentDictionary<long, EvidenceRegistryEntry> _entriesBySequence = new();
        private static long _currentSequence = 0;
        private static string _lastEntryHash = "GENESIS";
        private static readonly object _sequenceLock = new();

        public EvidenceRegistryService(ILogger<EvidenceRegistryService> logger)
        {
            _logger = logger;
        }""",
"""        private readonly IIfichStateStore _store;

        public EvidenceRegistryService(
            ILogger<EvidenceRegistryService> logger,
            IIfichStateStore store)
        {
            _logger = logger;
            _store = store;
        }""")
rep(p, """        public Task<EvidenceRegistryEntry> RecordEvidenceAsync(
            RecordEvidenceRequest request,
            CancellationToken ct = default)
        {
            _logger.LogInformation(
                "IFICH_EVIDENCE: Recording evidence for KoreId {KoreId}, Type {EvidenceType}",
                request.KoreId, request.EvidenceType);

            EvidenceRegistryEntry entry;

            lock (_sequenceLock)
            {
                var sequence = Interlocked.Increment(ref _currentSequence);
                var now = DateTime.UtcNow;

                var evidenceHash = GenerateEvidenceHash(request.EvidencePayload, now);
                var chainHash = GenerateChainHash(evidenceHash, _lastEntryHash, sequence);
                var lickSignature = GenerateLickSignature(request.KoreId, evidenceHash, now);

                using var rng = RandomNumberGenerator.Create();
                var idBytes = new byte[16];
                rng.GetBytes(idBytes);

                entry = new EvidenceRegistryEntry
                {
                    Id = new Guid(idBytes),
                    EntryId = $"IFICH-EVD-{sequence:D12}",
                    SequenceNumber = sequence,
                    EvidenceType = request.EvidenceType,
                    KoreId = request.KoreId,
                    EvidenceHash = evidenceHash,
                    PreviousEntryHash = _lastEntryHash,
                    ChainHash = chainHash,
                    EvidencePayload = request.EvidencePayload,
                    RecordedAt = now,
                    RecordedBy = request.RecordedBy,
                    LickSignature = lickSignature,
                    IsAnchored = false,
                    Metadata = request.Metadata
                };

                _lastEntryHash = chainHash;
            }

            _entriesById[entry.EntryId] = entry;
            _entriesBySequence[entry.SequenceNumber] = entry;

            if (!_entriesByKoreId.ContainsKey(request.KoreId))
            {
                _entriesByKoreId[request.KoreId] = new List<EvidenceRegistryEntry>();
            }
            _entriesByKoreId[request.KoreId].Add(entry);

            if (request.AnchorImmediately && !string.IsNullOrEmpty(request.AnchorChain))
            {
                _ = AnchorEntryAsync(entry, request.AnchorChain, ct);
            }

            _logger.LogInformation(
                "IFICH_EVIDENCE: Evidence recorded. EntryId: {EntryId}, Sequence: {Sequence}, Hash: {Hash}",
                entry.EntryId, entry.SequenceNumber, entry.ChainHash);

            return Task.FromResult(entry); // Production: sync result wrapped
        }""",
"""        public async Task<EvidenceRegistryEntry> RecordEvidenceAsync(
            RecordEvidenceRequest request,
            CancellationToken ct = default)
        {
            _logger.LogInformation(
                "IFICH_EVIDENCE: Recording evidence for KoreId {KoreId}, Type {EvidenceType}",
                request.KoreId, request.EvidenceType);

            // Serialized on the sequence row: sequence increment + chain-head
            // read + append commit atomically — the durable equivalent of the
            // old lock(_sequenceLock) block, extended across replicas.
            var entry = await _store.ExecuteSerializedAsync("ifich.seq.evidence", async (tx, innerCt) =>
            {
                var sequence = await tx.IncrementSequenceAsync("ifich.seq.evidence", innerCt);
                var now = DateTime.UtcNow;

                var previousHash = "GENESIS";
                if (sequence > 1)
                {
                    var previous = await tx.GetByIndexAsync<EvidenceRegistryEntry>(
                        "evidence", "seq", (sequence - 1).ToString(), innerCt);
                    previousHash = previous.FirstOrDefault()?.ChainHash ?? "GENESIS";
                }

                var evidenceHash = GenerateEvidenceHash(request.EvidencePayload, now);
                var chainHash = GenerateChainHash(evidenceHash, previousHash, sequence);
                var lickSignature = GenerateLickSignature(request.KoreId, evidenceHash, now);

                using var rng = RandomNumberGenerator.Create();
                var idBytes = new byte[16];
                rng.GetBytes(idBytes);

                var created = new EvidenceRegistryEntry
                {
                    Id = new Guid(idBytes),
                    EntryId = $"IFICH-EVD-{sequence:D12}",
                    SequenceNumber = sequence,
                    EvidenceType = request.EvidenceType,
                    KoreId = request.KoreId,
                    EvidenceHash = evidenceHash,
                    PreviousEntryHash = previousHash,
                    ChainHash = chainHash,
                    EvidencePayload = request.EvidencePayload,
                    RecordedAt = now,
                    RecordedBy = request.RecordedBy,
                    LickSignature = lickSignature,
                    IsAnchored = false,
                    Metadata = request.Metadata
                };

                await tx.PutAsync("evidence", created.EntryId, created, innerCt);
                await tx.AddIndexAsync("evidence", "seq", sequence.ToString(), created.EntryId, innerCt);
                await tx.AddIndexAsync("evidence", "koreId", request.KoreId, created.EntryId, innerCt);

                return created;
            }, ct);

            if (request.AnchorImmediately && !string.IsNullOrEmpty(request.AnchorChain))
            {
                _ = AnchorEntryAsync(entry, request.AnchorChain, ct);
            }

            _logger.LogInformation(
                "IFICH_EVIDENCE: Evidence recorded. EntryId: {EntryId}, Sequence: {Sequence}, Hash: {Hash}",
                entry.EntryId, entry.SequenceNumber, entry.ChainHash);

            return entry;
        }""")
rep(p, """        public Task<EvidenceRegistryEntry?> GetEntryAsync(string entryId, CancellationToken ct = default)
        {
            _entriesById.TryGetValue(entryId, out var entry);
            return Task.FromResult(entry); // Production: sync result wrapped
        }""",
"""        public async Task<EvidenceRegistryEntry?> GetEntryAsync(string entryId, CancellationToken ct = default)
        {
            return await _store.GetAsync<EvidenceRegistryEntry>("evidence", entryId, ct);
        }""")
rep(p, """        public Task<List<EvidenceRegistryEntry>> GetEntriesForKoreIdAsync(string koreId, CancellationToken ct = default)
        {
            if (_entriesByKoreId.TryGetValue(koreId, out var entries))
            {
                return Task.FromResult(entries.OrderBy(e => e.SequenceNumber).ToList());
            }
            return Task.FromResult(new List<EvidenceRegistryEntry>());
        }""",
"""        public async Task<List<EvidenceRegistryEntry>> GetEntriesForKoreIdAsync(string koreId, CancellationToken ct = default)
        {
            var entries = await _store.GetByIndexAsync<EvidenceRegistryEntry>(
                "evidence", "koreId", koreId, ct);
            return entries.OrderBy(e => e.SequenceNumber).ToList();
        }""")
rep(p, """        public Task<bool> VerifyEntryIntegrityAsync(string entryId, CancellationToken ct = default)
        {
            if (!_entriesById.TryGetValue(entryId, out var entry))
            {
                return Task.FromResult(false); // Production: sync result wrapped
            }""",
"""        public async Task<bool> VerifyEntryIntegrityAsync(string entryId, CancellationToken ct = default)
        {
            var entry = await _store.GetAsync<EvidenceRegistryEntry>("evidence", entryId, ct);
            if (entry == null)
            {
                return false;
            }""")
rep(p, """            var recalculatedEvidenceHash = GenerateEvidenceHash(entry.EvidencePayload, entry.RecordedAt);
            if (recalculatedEvidenceHash != entry.EvidenceHash)
            {
                _logger.LogWarning(
                    "IFICH_EVIDENCE: Evidence hash mismatch for {EntryId}. Expected: {Expected}, Actual: {Actual}",
                    entryId, entry.EvidenceHash, recalculatedEvidenceHash);
                return Task.FromResult(false); // Production: sync result wrapped
            }

            var recalculatedChainHash = GenerateChainHash(entry.EvidenceHash, entry.PreviousEntryHash ?? "GENESIS", entry.SequenceNumber);
            if (recalculatedChainHash != entry.ChainHash)
            {
                _logger.LogWarning(
                    "IFICH_EVIDENCE: Chain hash mismatch for {EntryId}. Expected: {Expected}, Actual: {Actual}",
                    entryId, entry.ChainHash, recalculatedChainHash);
                return Task.FromResult(false); // Production: sync result wrapped
            }

            return Task.FromResult(true); // Production: sync result wrapped
        }""",
"""            var recalculatedEvidenceHash = GenerateEvidenceHash(entry.EvidencePayload, entry.RecordedAt);
            if (recalculatedEvidenceHash != entry.EvidenceHash)
            {
                _logger.LogWarning(
                    "IFICH_EVIDENCE: Evidence hash mismatch for {EntryId}. Expected: {Expected}, Actual: {Actual}",
                    entryId, entry.EvidenceHash, recalculatedEvidenceHash);
                return false;
            }

            var recalculatedChainHash = GenerateChainHash(entry.EvidenceHash, entry.PreviousEntryHash ?? "GENESIS", entry.SequenceNumber);
            if (recalculatedChainHash != entry.ChainHash)
            {
                _logger.LogWarning(
                    "IFICH_EVIDENCE: Chain hash mismatch for {EntryId}. Expected: {Expected}, Actual: {Actual}",
                    entryId, entry.ChainHash, recalculatedChainHash);
                return false;
            }

            return true;
        }""")
rep(p, """            if (!_entriesById.TryGetValue(entryId, out var startEntry))
            {
                result.IsValid = false;
                result.BrokenLinks.Add($"Entry {entryId} not found");
                return result;
            }""",
"""            var startEntry = await _store.GetAsync<EvidenceRegistryEntry>("evidence", entryId, ct);
            if (startEntry == null)
            {
                result.IsValid = false;
                result.BrokenLinks.Add($"Entry {entryId} not found");
                return result;
            }""")
rep(p, """                if (!_entriesBySequence.TryGetValue(currentSequence, out var previousEntry))
                {
                    result.IsValid = false;
                    result.BrokenLinks.Add($"Missing entry at sequence {currentSequence}");
                    continue;
                }""",
"""                var previousEntries = await _store.GetByIndexAsync<EvidenceRegistryEntry>(
                    "evidence", "seq", currentSequence.ToString(), ct);
                var previousEntry = previousEntries.FirstOrDefault();
                if (previousEntry == null)
                {
                    result.IsValid = false;
                    result.BrokenLinks.Add($"Missing entry at sequence {currentSequence}");
                    continue;
                }""")
rep(p, """                var entries = new List<EvidenceRegistryEntry>();
                foreach (var entryId in entryIds)
                {
                    if (_entriesById.TryGetValue(entryId, out var entry))
                    {
                        entries.Add(entry);
                    }
                }""",
"""                var entries = new List<EvidenceRegistryEntry>();
                foreach (var entryId in entryIds)
                {
                    var entry = await _store.GetAsync<EvidenceRegistryEntry>("evidence", entryId, ct);
                    if (entry != null)
                    {
                        entries.Add(entry);
                    }
                }""")
rep(p, """                foreach (var entry in entries)
                {
                    entry.IsAnchored = true;
                    entry.AnchorHash = anchorHash;
                    entry.AnchorChain = anchorChain;
                    entry.AnchoredAt = result.AnchoredAt;
                }""",
"""                foreach (var entry in entries)
                {
                    entry.IsAnchored = true;
                    entry.AnchorHash = anchorHash;
                    entry.AnchorChain = anchorChain;
                    entry.AnchoredAt = result.AnchoredAt;
                    await _store.PutAsync("evidence", entry.EntryId, entry, ct);
                }""")
rep(p, """        public Task<List<EvidenceRegistryEntry>> GetEntriesBySequenceRangeAsync(
            long fromSequence,
            long toSequence,
            CancellationToken ct = default)
        {
            var entries = new List<EvidenceRegistryEntry>();

            for (var seq = fromSequence; seq <= toSequence; seq++)
            {
                if (_entriesBySequence.TryGetValue(seq, out var entry))
                {
                    entries.Add(entry);
                }
            }

            return Task.FromResult(entries.OrderBy(e => e.SequenceNumber).ToList());
        }""",
"""        public async Task<List<EvidenceRegistryEntry>> GetEntriesBySequenceRangeAsync(
            long fromSequence,
            long toSequence,
            CancellationToken ct = default)
        {
            var entries = new List<EvidenceRegistryEntry>();

            for (var seq = fromSequence; seq <= toSequence; seq++)
            {
                var found = await _store.GetByIndexAsync<EvidenceRegistryEntry>(
                    "evidence", "seq", seq.ToString(), ct);
                entries.AddRange(found);
            }

            return entries.OrderBy(e => e.SequenceNumber).ToList();
        }""")

# ============================================================
# 3. SettlementFinalityService
# ============================================================
p = BASE + 'SettlementFinalityService.cs'
rep(p, """        private static readonly ConcurrentDictionary<string, SettlementFinalityRecord> _recordsById = new();
        private static readonly ConcurrentDictionary<string, SettlementFinalityRecord> _recordsByKoreId = new();
        private static readonly ConcurrentDictionary<string, List<SettlementFinalityRecord>> _recordsByParticipant = new();
        private static long _finalitySequence = 0;

        public SettlementFinalityService(
            ILogger<SettlementFinalityService> logger,
            IEvidenceRegistryService evidenceRegistry)
        {
            _logger = logger;
            _evidenceRegistry = evidenceRegistry;
        }""",
"""        private readonly IIfichStateStore _store;

        public SettlementFinalityService(
            ILogger<SettlementFinalityService> logger,
            IEvidenceRegistryService evidenceRegistry,
            IIfichStateStore store)
        {
            _logger = logger;
            _evidenceRegistry = evidenceRegistry;
            _store = store;
        }""")
rep(p, "var sequence = Interlocked.Increment(ref _finalitySequence);",
    'var sequence = await _store.NextSequenceAsync("ifich.seq.finality", ct);')
rep(p, """            _recordsById[record.FinalityId] = record;
            _recordsByKoreId[request.KoreId] = record;

            AddToParticipantRecords(request.DebtorParticipantId, record);
            AddToParticipantRecords(request.CreditorParticipantId, record);""",
"""            await SaveRecordAsync(record, ct);""")
rep(p, """            record.EvidenceRegistryId = evidenceEntry.EntryId;

            _logger.LogInformation(""",
"""            record.EvidenceRegistryId = evidenceEntry.EntryId;
            await SaveRecordAsync(record, ct);

            _logger.LogInformation(""")
rep(p, """        public Task<SettlementFinalityRecord?> GetFinalityRecordAsync(string finalityId, CancellationToken ct = default)
        {
            _recordsById.TryGetValue(finalityId, out var record);
            return Task.FromResult(record); // Production: sync result wrapped
        }""",
"""        public async Task<SettlementFinalityRecord?> GetFinalityRecordAsync(string finalityId, CancellationToken ct = default)
        {
            return await _store.GetAsync<SettlementFinalityRecord>("finality", finalityId, ct);
        }""")
rep(p, """        public Task<SettlementFinalityRecord?> GetFinalityRecordByKoreIdAsync(string koreId, CancellationToken ct = default)
        {
            _recordsByKoreId.TryGetValue(koreId, out var record);
            return Task.FromResult(record); // Production: sync result wrapped
        }""",
"""        public async Task<SettlementFinalityRecord?> GetFinalityRecordByKoreIdAsync(string koreId, CancellationToken ct = default)
        {
            return await _store.GetAsync<SettlementFinalityRecord>("finality.byKoreId", koreId, ct);
        }""")
rep(p, """            if (!_recordsById.TryGetValue(finalityId, out var record))
            {
                _logger.LogWarning("IFICH_FINALITY: Finality record {FinalityId} not found", finalityId);
                return false;
            }""",
"""            var record = await _store.GetAsync<SettlementFinalityRecord>("finality", finalityId, ct);
            if (record == null)
            {
                _logger.LogWarning("IFICH_FINALITY: Finality record {FinalityId} not found", finalityId);
                return false;
            }""")
rep(p, """        public Task<List<SettlementFinalityRecord>> GetFinalityRecordsForParticipantAsync(
            string participantId,
            DateTime? fromDate,
            DateTime? toDate,
            CancellationToken ct = default)
        {
            if (!_recordsByParticipant.TryGetValue(participantId, out var records))
            {
                return Task.FromResult(new List<SettlementFinalityRecord>());
            }

            var filtered = records.AsEnumerable();""",
"""        public async Task<List<SettlementFinalityRecord>> GetFinalityRecordsForParticipantAsync(
            string participantId,
            DateTime? fromDate,
            DateTime? toDate,
            CancellationToken ct = default)
        {
            var records = await _store.GetByIndexAsync<SettlementFinalityRecord>(
                "finality", "participant", participantId, ct);

            var filtered = records.AsEnumerable();""")
rep(p, """            return Task.FromResult(filtered.OrderByDescending(r => r.FinalizedAt).ToList());
        }""",
"""            return filtered.OrderByDescending(r => r.FinalizedAt).ToList();
        }""")
rep(p, """        private static void AddToParticipantRecords(string participantId, SettlementFinalityRecord record)
        {
            if (!_recordsByParticipant.ContainsKey(participantId))
            {
                _recordsByParticipant[participantId] = new List<SettlementFinalityRecord>();
            }
            _recordsByParticipant[participantId].Add(record);
        }""",
"""        private async Task SaveRecordAsync(SettlementFinalityRecord record, CancellationToken ct)
        {
            await _store.PutAsync("finality", record.FinalityId, record, ct);
            await _store.PutAsync("finality.byKoreId", record.KoreId, record, ct);
            await _store.AddIndexAsync("finality", "participant", record.DebtorParticipantId, record.FinalityId, ct);
            await _store.AddIndexAsync("finality", "participant", record.CreditorParticipantId, record.FinalityId, ct);
        }""")

# ============================================================
# 4. CapitalImpactService
# ============================================================
p = BASE + 'CapitalImpactService.cs'
rep(p, """        private static readonly ConcurrentDictionary<string, CapitalPosition> _positionsByParticipant = new();
        private static readonly ConcurrentDictionary<string, Dictionary<string, decimal>> _reservationsByParticipant = new();""",
"""        private readonly IIfichStateStore _store;""")
s = io.open(p, encoding='utf-8').read()
# ctor — check shape
import re
m = re.search(r'public CapitalImpactService\(\s*ILogger<CapitalImpactService> logger,\s*IEvidenceRegistryService evidenceRegistry\)\s*\{\s*_logger = logger;\s*_evidenceRegistry = evidenceRegistry;\s*\}', s)
if not m:
    FAILS.append("CapitalImpactService ctor not found")
else:
    s = s.replace(m.group(0), """public CapitalImpactService(
            ILogger<CapitalImpactService> logger,
            IEvidenceRegistryService evidenceRegistry,
            IIfichStateStore store)
        {
            _logger = logger;
            _evidenceRegistry = evidenceRegistry;
            _store = store;
        }""")
    io.open(p, 'w', encoding='utf-8').write(s)
rep(p, """            if (!_positionsByParticipant.TryGetValue(participantId, out var existingPosition))
            {""",
"""            var existingPosition = await _store.GetAsync<CapitalPosition>("capital.position", participantId, ct);
            if (existingPosition == null)
            {""")
rep(p, "var reservedAmount = GetTotalReservedCapital(participantId);",
    "var reservedAmount = await GetTotalReservedCapitalAsync(participantId, ct);")
rep(p, "            _positionsByParticipant[participantId] = existingPosition;",
    '            await _store.PutAsync("capital.position", participantId, existingPosition, ct);')
rep(p, """        public Task<CapitalPosition?> GetPositionAsync(string participantId, CancellationToken ct = default)
        {
            _positionsByParticipant.TryGetValue(participantId, out var position);
            return Task.FromResult(position); // Production: sync result wrapped
        }""",
"""        public async Task<CapitalPosition?> GetPositionAsync(string participantId, CancellationToken ct = default)
        {
            return await _store.GetAsync<CapitalPosition>("capital.position", participantId, ct);
        }""")
rep(p, """            if (!_reservationsByParticipant.ContainsKey(participantId))
            {
                _reservationsByParticipant[participantId] = new Dictionary<string, decimal>();
            }

            _reservationsByParticipant[participantId][reservationId] = amount;""",
"""            var reservations = await _store.GetAsync<Dictionary<string, decimal>>(
                "capital.reservations", participantId, ct) ?? new Dictionary<string, decimal>();
            reservations[reservationId] = amount;
            await _store.PutAsync("capital.reservations", participantId, reservations, ct);""")
rep(p, """            if (!_reservationsByParticipant.TryGetValue(participantId, out var reservations))
            {
                return false;
            }""",
"""            var reservations = await _store.GetAsync<Dictionary<string, decimal>>(
                "capital.reservations", participantId, ct);
            if (reservations == null)
            {
                return false;
            }""")
rep(p, "            reservations.Remove(reservationId);",
    """            reservations.Remove(reservationId);
            await _store.PutAsync("capital.reservations", participantId, reservations, ct);""")
rep(p, """        private static decimal GetTotalReservedCapital(string participantId)
        {
            if (_reservationsByParticipant.TryGetValue(participantId, out var reservations))
            {
                return reservations.Values.Sum();
            }
            return 0;
        }""",
"""        private async Task<decimal> GetTotalReservedCapitalAsync(string participantId, CancellationToken ct)
        {
            var reservations = await _store.GetAsync<Dictionary<string, decimal>>(
                "capital.reservations", participantId, ct);
            return reservations?.Values.Sum() ?? 0m;
        }""")

# ============================================================
# 5. LegalReplayService
# ============================================================
p = BASE + 'LegalReplayService.cs'
rep(p, """        private static readonly ConcurrentDictionary<string, LegalReplayRequest> _requestsById = new();
        private static readonly ConcurrentDictionary<string, CourtAdmissibleExport> _exportsById = new();
        private static long _requestSequence = 0;
        private static long _exportSequence = 0;""",
"""        private readonly IIfichStateStore _store;""")
s = io.open(p, encoding='utf-8').read()
m = re.search(r'public LegalReplayService\(\s*ILogger<LegalReplayService> logger,\s*IEvidenceRegistryService evidenceRegistry\)\s*\{\s*_logger = logger;\s*_evidenceRegistry = evidenceRegistry;\s*\}', s)
if not m:
    FAILS.append("LegalReplayService ctor not found")
else:
    s = s.replace(m.group(0), """public LegalReplayService(
            ILogger<LegalReplayService> logger,
            IEvidenceRegistryService evidenceRegistry,
            IIfichStateStore store)
        {
            _logger = logger;
            _evidenceRegistry = evidenceRegistry;
            _store = store;
        }""")
    io.open(p, 'w', encoding='utf-8').write(s)
s = io.open(p, encoding='utf-8').read()
s = s.replace("var sequence = Interlocked.Increment(ref _requestSequence);",
              'var sequence = await _store.NextSequenceAsync("ifich.seq.replayrequest", ct);')
s = s.replace("var sequence = Interlocked.Increment(ref _exportSequence);",
              'var sequence = await _store.NextSequenceAsync("ifich.seq.replayexport", ct);')
io.open(p, 'w', encoding='utf-8').write(s)
rep(p, "            _requestsById[legalRequest.RequestId] = legalRequest;",
    '            await _store.PutAsync("replay.request", legalRequest.RequestId, legalRequest, ct);')
rep(p, """            if (!_requestsById.TryGetValue(requestId, out var request))
            {
                return new LegalReplayResult
                {
                    Success = false,
                    RequestId = requestId,
                    ErrorMessage = $"Request {requestId} not found"
                };
            }""",
"""            var request = await _store.GetAsync<LegalReplayRequest>("replay.request", requestId, ct);
            if (request == null)
            {
                return new LegalReplayResult
                {
                    Success = false,
                    RequestId = requestId,
                    ErrorMessage = $"Request {requestId} not found"
                };
            }""")
rep(p, """            request.Status = "COMPLETED";
            request.EntriesFound = entries.Count;""",
"""            request.Status = "NOT_EVIDENCED";
            request.EntriesFound = entries.Count;

            await _store.PutAsync("replay.request", requestId, request, ct);""")
rep(p, """        public Task<LegalReplayRequest?> GetRequestAsync(string requestId, CancellationToken ct = default)
        {
            _requestsById.TryGetValue(requestId, out var request);
            return Task.FromResult(request); // Production: sync result wrapped
        }""",
"""        public async Task<LegalReplayRequest?> GetRequestAsync(string requestId, CancellationToken ct = default)
        {
            return await _store.GetAsync<LegalReplayRequest>("replay.request", requestId, ct);
        }""")
rep(p, """            if (!_requestsById.TryGetValue(requestId, out var legalRequest))
            {
                throw new InvalidOperationException($"Legal replay request {requestId} not found");
            }""",
"""            var legalRequest = await _store.GetAsync<LegalReplayRequest>("replay.request", requestId, ct)
                ?? throw new InvalidOperationException($"Legal replay request {requestId} not found");""")
rep(p, """            _exportsById[export.ExportId] = export;
            legalRequest.ExportId = export.ExportId;""",
"""            await _store.PutAsync("replay.export", export.ExportId, export, ct);
            legalRequest.ExportId = export.ExportId;
            await _store.PutAsync("replay.request", requestId, legalRequest, ct);""")
rep(p, """        public Task<CourtAdmissibleExport?> GetExportAsync(string exportId, CancellationToken ct = default)
        {
            _exportsById.TryGetValue(exportId, out var export);
            return Task.FromResult(export); // Production: sync result wrapped
        }""",
"""        public async Task<CourtAdmissibleExport?> GetExportAsync(string exportId, CancellationToken ct = default)
        {
            return await _store.GetAsync<CourtAdmissibleExport>("replay.export", exportId, ct);
        }""")

# ============================================================
# 6. MessageNotarisationService
# ============================================================
p = BASE + 'MessageNotarisationService.cs'
rep(p, """        private static readonly ConcurrentDictionary<string, NotarisedMessage> _messagesById = new();
        private static readonly ConcurrentDictionary<string, List<NotarisedMessage>> _messagesByKoreId = new();
        private static long _messageSequence = 0;""",
"""        private readonly IIfichStateStore _store;""")
rep(p, """        public MessageNotarisationService(
            ILogger<MessageNotarisationService> logger,
            IEvidenceRegistryService evidenceRegistry)
        {
            _logger = logger;
            _evidenceRegistry = evidenceRegistry;
        }""",
"""        public MessageNotarisationService(
            ILogger<MessageNotarisationService> logger,
            IEvidenceRegistryService evidenceRegistry,
            IIfichStateStore store)
        {
            _logger = logger;
            _evidenceRegistry = evidenceRegistry;
            _store = store;
        }""")
rep(p, "var sequence = Interlocked.Increment(ref _messageSequence);",
    'var sequence = await _store.NextSequenceAsync("ifich.seq.message", ct);')
rep(p, "PreviousMessageHash = GetPreviousMessageHash(request.KoreId),",
    "PreviousMessageHash = await GetPreviousMessageHashAsync(request.KoreId, ct),")
rep(p, """            _messagesById[message.MessageId] = message;

            if (!_messagesByKoreId.ContainsKey(request.KoreId))
            {
                _messagesByKoreId[request.KoreId] = new List<NotarisedMessage>();
            }
            _messagesByKoreId[request.KoreId].Add(message);""",
"""            await _store.PutAsync("message", message.MessageId, message, ct);
            await _store.AddIndexAsync("message", "koreId", request.KoreId, message.MessageId, ct);""")
rep(p, """        public Task<NotarisedMessage?> GetNotarisedMessageAsync(string messageId, CancellationToken ct = default)
        {
            _messagesById.TryGetValue(messageId, out var message);
            return Task.FromResult(message); // Production: sync result wrapped
        }""",
"""        public async Task<NotarisedMessage?> GetNotarisedMessageAsync(string messageId, CancellationToken ct = default)
        {
            return await _store.GetAsync<NotarisedMessage>("message", messageId, ct);
        }""")
rep(p, """        public Task<bool> VerifyNotarisationAsync(string messageId, CancellationToken ct = default)
        {
            if (!_messagesById.TryGetValue(messageId, out var message))
            {
                return Task.FromResult(false); // Production: sync result wrapped
            }

            var recalculatedHash = GenerateMessageHash(message.RawMessage, message.NotarisedAt);
            if (recalculatedHash != message.MessageHash)
            {
                _logger.LogWarning(
                    "IFICH_MESSAGE: Hash mismatch for {MessageId}. Expected: {Expected}, Actual: {Actual}",
                    messageId, message.MessageHash, recalculatedHash);
                return Task.FromResult(false); // Production: sync result wrapped
            }

            return Task.FromResult(true); // Production: sync result wrapped
        }""",
"""        public async Task<bool> VerifyNotarisationAsync(string messageId, CancellationToken ct = default)
        {
            var message = await _store.GetAsync<NotarisedMessage>("message", messageId, ct);
            if (message == null)
            {
                return false;
            }

            var recalculatedHash = GenerateMessageHash(message.RawMessage, message.NotarisedAt);
            if (recalculatedHash != message.MessageHash)
            {
                _logger.LogWarning(
                    "IFICH_MESSAGE: Hash mismatch for {MessageId}. Expected: {Expected}, Actual: {Actual}",
                    messageId, message.MessageHash, recalculatedHash);
                return false;
            }

            return true;
        }""")
rep(p, """        public Task<List<NotarisedMessage>> GetMessagesForKoreIdAsync(string koreId, CancellationToken ct = default)
        {
            if (_messagesByKoreId.TryGetValue(koreId, out var messages))
            {
                return Task.FromResult(messages.OrderBy(m => m.NotarisedAt).ToList());
            }
            return Task.FromResult(new List<NotarisedMessage>());
        }""",
"""        public async Task<List<NotarisedMessage>> GetMessagesForKoreIdAsync(string koreId, CancellationToken ct = default)
        {
            var messages = await _store.GetByIndexAsync<NotarisedMessage>(
                "message", "koreId", koreId, ct);
            return messages.OrderBy(m => m.NotarisedAt).ToList();
        }""")
rep(p, """        private string? GetPreviousMessageHash(string koreId)
        {
            if (_messagesByKoreId.TryGetValue(koreId, out var messages) && messages.Count > 0)
            {
                return messages.OrderByDescending(m => m.NotarisedAt).First().MessageHash;
            }
            return null;
        }""",
"""        private async Task<string?> GetPreviousMessageHashAsync(string koreId, CancellationToken ct)
        {
            var messages = await _store.GetByIndexAsync<NotarisedMessage>(
                "message", "koreId", koreId, ct);
            return messages.OrderByDescending(m => m.NotarisedAt).FirstOrDefault()?.MessageHash;
        }""")

# ============================================================
# 7. NettingEngineService
# ============================================================
p = BASE + 'NettingEngineService.cs'
rep(p, """        private static readonly ConcurrentDictionary<string, NettingBatch> _batchesById = new();
        private static readonly ConcurrentDictionary<string, List<NettingPosition>> _positionsByParticipant = new();
        private static long _batchSequence = 0;""",
"""        private readonly IIfichStateStore _store;""")
s = io.open(p, encoding='utf-8').read()
m = re.search(r'public NettingEngineService\(\s*ILogger<NettingEngineService> logger,\s*IEvidenceRegistryService evidenceRegistry,\s*IRecognitionAuthorityService recognitionAuthority\)\s*\{', s)
if not m:
    FAILS.append("NettingEngineService ctor not found")
else:
    s = s.replace(m.group(0), """public NettingEngineService(
            ILogger<NettingEngineService> logger,
            IEvidenceRegistryService evidenceRegistry,
            IRecognitionAuthorityService recognitionAuthority,
            IIfichStateStore store)
        {""")
    io.open(p, 'w', encoding='utf-8').write(s)
s = io.open(p, encoding='utf-8').read()
m = re.search(r'(_recognitionAuthority = recognitionAuthority;)\s*\}', s)
if not m:
    FAILS.append("NettingEngineService ctor body not found")
else:
    s = s.replace(m.group(0), """_recognitionAuthority = recognitionAuthority;
            _store = store;
        }""")
    io.open(p, 'w', encoding='utf-8').write(s)
rep(p, "var sequence = Interlocked.Increment(ref _batchSequence);",
    'var sequence = await _store.NextSequenceAsync("ifich.seq.netting", ct);')
rep(p, "            _batchesById[batch.BatchId] = batch;",
    '            await _store.PutAsync("netting.batch", batch.BatchId, batch, ct);')
rep(p, """            if (!_batchesById.TryGetValue(batchId, out var batch))
            {
                throw new InvalidOperationException($"Netting batch {batchId} not found");
            }

            if (batch.Status != "PENDING")
            {
                throw new InvalidOperationException($"Cannot add events to batch in status {batch.Status}");
            }

            return await AddEventsToBatchInternalAsync(batch, koreIds, ct);""",
"""            var batch = await _store.GetAsync<NettingBatch>("netting.batch", batchId, ct)
                ?? throw new InvalidOperationException($"Netting batch {batchId} not found");

            if (batch.Status != "PENDING")
            {
                throw new InvalidOperationException($"Cannot add events to batch in status {batch.Status}");
            }

            return await AddEventsToBatchInternalAsync(batch, koreIds, ct);""")
rep(p, """            if (!_batchesById.TryGetValue(batchId, out var batch))
            {
                throw new InvalidOperationException($"Netting batch {batchId} not found");
            }

            if (batch.Status != "PENDING")
            {
                throw new InvalidOperationException($"Cannot process batch in status {batch.Status}");
            }""",
"""            var batch = await _store.GetAsync<NettingBatch>("netting.batch", batchId, ct)
                ?? throw new InvalidOperationException($"Netting batch {batchId} not found");

            if (batch.Status != "PENDING")
            {
                throw new InvalidOperationException($"Cannot process batch in status {batch.Status}");
            }""")
rep(p, """            foreach (var position in positions)
            {
                if (!_positionsByParticipant.ContainsKey(position.ParticipantId))
                {
                    _positionsByParticipant[position.ParticipantId] = new List<NettingPosition>();
                }
                _positionsByParticipant[position.ParticipantId].Add(position);
            }""",
"""            foreach (var position in positions)
            {
                var participantPositions = await _store.GetAsync<List<NettingPosition>>(
                    "netting.positions", position.ParticipantId, ct) ?? new List<NettingPosition>();
                participantPositions.Add(position);
                await _store.PutAsync("netting.positions", position.ParticipantId, participantPositions, ct);
            }

            await _store.PutAsync("netting.batch", batchId, batch, ct);""")
rep(p, """            if (!_batchesById.TryGetValue(batchId, out var batch))
            {
                throw new InvalidOperationException($"Netting batch {batchId} not found");
            }

            if (batch.Status != "PROCESSED")
            {
                throw new InvalidOperationException($"Cannot settle batch in status {batch.Status}. Must be PROCESSED first.");
            }""",
"""            var batch = await _store.GetAsync<NettingBatch>("netting.batch", batchId, ct)
                ?? throw new InvalidOperationException($"Netting batch {batchId} not found");

            if (batch.Status != "PROCESSED")
            {
                throw new InvalidOperationException($"Cannot settle batch in status {batch.Status}. Must be PROCESSED first.");
            }""")
rep(p, """            var now = DateTime.UtcNow;
            batch.SettledAt = now;
            batch.Status = "UNCONFIRMED";""",
"""            var now = DateTime.UtcNow;
            batch.SettledAt = now;
            batch.Status = "UNCONFIRMED";

            await _store.PutAsync("netting.batch", batchId, batch, ct);""")
rep(p, """        public Task<NettingBatch?> GetBatchAsync(string batchId, CancellationToken ct = default)
        {
            _batchesById.TryGetValue(batchId, out var batch);
            return Task.FromResult(batch); // Production: sync result wrapped
        }""",
"""        public async Task<NettingBatch?> GetBatchAsync(string batchId, CancellationToken ct = default)
        {
            return await _store.GetAsync<NettingBatch>("netting.batch", batchId, ct);
        }""")
rep(p, """        public Task<List<NettingPosition>> GetPositionsForParticipantAsync(
            string participantId,
            CancellationToken ct = default)
        {
            if (_positionsByParticipant.TryGetValue(participantId, out var positions))
            {
                return Task.FromResult(positions.ToList());
            }
            return Task.FromResult(new List<NettingPosition>());
        }""",
"""        public async Task<List<NettingPosition>> GetPositionsForParticipantAsync(
            string participantId,
            CancellationToken ct = default)
        {
            var positions = await _store.GetAsync<List<NettingPosition>>(
                "netting.positions", participantId, ct);
            return positions ?? new List<NettingPosition>();
        }""")
rep(p, """        public Task<decimal> CalculateNettingEfficiencyAsync(string batchId, CancellationToken ct = default)
        {
            if (!_batchesById.TryGetValue(batchId, out var batch))
            {
                return Task.FromResult(0m); // Production: sync result wrapped
            }
            return Task.FromResult(batch.NettingEfficiency); // Production: sync result wrapped
        }""",
"""        public async Task<decimal> CalculateNettingEfficiencyAsync(string batchId, CancellationToken ct = default)
        {
            var batch = await _store.GetAsync<NettingBatch>("netting.batch", batchId, ct);
            return batch?.NettingEfficiency ?? 0m;
        }""")
# AddEventsToBatchInternalAsync returns mutated batch — persist inside it too
rep(p, """            return batch;
        }

        private async Task<List<NettingPosition>> CalculateNettingPositionsAsync(""",
"""            await _store.PutAsync("netting.batch", batch.BatchId, batch, ct);
            return batch;
        }

        private async Task<List<NettingPosition>> CalculateNettingPositionsAsync(""")

# ============================================================
# 8. RiskAssessmentService
# ============================================================
p = BASE + 'RiskAssessmentService.cs'
rep(p, """        private static readonly ConcurrentDictionary<string, List<RiskExposure>> _exposuresByParticipant = new();
        private static readonly ConcurrentDictionary<RiskCategory, decimal> _systemicLimits = new()
        {
            [RiskCategory.CREDIT] = 10000000000m,
            [RiskCategory.MARKET] = 5000000000m,
            [RiskCategory.LIQUIDITY] = 4000000000m,
            [RiskCategory.OPERATIONAL] = 1000000000m,
            [RiskCategory.COUNTERPARTY] = 8000000000m,
            [RiskCategory.SETTLEMENT] = 15000000000m,
            [RiskCategory.SYSTEMIC] = 50000000000m
        };
        private static readonly ConcurrentDictionary<string, Dictionary<RiskCategory, decimal>> _participantLimits = new();""",
"""        private readonly IIfichStateStore _store;""", count=1)
s = io.open(p, encoding='utf-8').read()
m = re.search(r'public RiskAssessmentService\(\s*ILogger<RiskAssessmentService> logger,\s*IEvidenceRegistryService evidenceRegistry\)\s*\{\s*_logger = logger;\s*_evidenceRegistry = evidenceRegistry;\s*\}', s)
if not m:
    FAILS.append("RiskAssessmentService ctor not found")
else:
    s = s.replace(m.group(0), """public RiskAssessmentService(
            ILogger<RiskAssessmentService> logger,
            IEvidenceRegistryService evidenceRegistry,
            IIfichStateStore store)
        {
            _logger = logger;
            _evidenceRegistry = evidenceRegistry;
            _store = store;
        }""")
    io.open(p, 'w', encoding='utf-8').write(s)
rep(p, """            var currentExposure = GetCurrentExposure(participantId, category);
            var limit = GetParticipantLimit(participantId, category);""",
"""            var currentExposure = await GetCurrentExposureAsync(participantId, category, ct);
            var limit = await GetParticipantLimitAsync(participantId, category, ct);""")
rep(p, """            if (!_exposuresByParticipant.ContainsKey(participantId))
            {
                _exposuresByParticipant[participantId] = new List<RiskExposure>();
            }

            var existingIndex = _exposuresByParticipant[participantId]
                .FindIndex(e => e.Category == category);
            if (existingIndex >= 0)
            {
                _exposuresByParticipant[participantId][existingIndex] = exposure;
            }
            else
            {
                _exposuresByParticipant[participantId].Add(exposure);
            }""",
"""            var participantExposures = await _store.GetAsync<List<RiskExposure>>(
                "risk.exposures", participantId, ct) ?? new List<RiskExposure>();

            var existingIndex = participantExposures.FindIndex(e => e.Category == category);
            if (existingIndex >= 0)
            {
                participantExposures[existingIndex] = exposure;
            }
            else
            {
                participantExposures.Add(exposure);
            }

            await _store.PutAsync("risk.exposures", participantId, participantExposures, ct);""")
rep(p, """        public Task<List<RiskExposure>> GetExposuresAsync(string participantId, CancellationToken ct = default)
        {
            if (_exposuresByParticipant.TryGetValue(participantId, out var exposures))
            {
                return Task.FromResult(exposures.ToList());
            }
            return Task.FromResult(new List<RiskExposure>());
        }""",
"""        public async Task<List<RiskExposure>> GetExposuresAsync(string participantId, CancellationToken ct = default)
        {
            var exposures = await _store.GetAsync<List<RiskExposure>>(
                "risk.exposures", participantId, ct);
            return exposures ?? new List<RiskExposure>();
        }""")
rep(p, """            var totalExposure = 0m;
            var participantCount = _exposuresByParticipant.Count;
            var categoryExposures = new Dictionary<RiskCategory, decimal>();

            foreach (var category in Enum.GetValues<RiskCategory>())
            {
                categoryExposures[category] = 0m;
            }

            foreach (var (participantId, exposures) in _exposuresByParticipant)
            {
                foreach (var exposure in exposures)
                {
                    totalExposure += exposure.NetExposure;
                    categoryExposures[exposure.Category] += exposure.NetExposure;
                }
            }

            var systemicLimit = _systemicLimits[RiskCategory.SYSTEMIC];""",
"""            var totalExposure = 0m;
            var allExposures = await _store.GetAllAsync<List<RiskExposure>>("risk.exposures", ct);
            var participantCount = allExposures.Count;
            var categoryExposures = new Dictionary<RiskCategory, decimal>();

            foreach (var category in Enum.GetValues<RiskCategory>())
            {
                categoryExposures[category] = 0m;
            }

            foreach (var exposures in allExposures)
            {
                foreach (var exposure in exposures)
                {
                    totalExposure += exposure.NetExposure;
                    categoryExposures[exposure.Category] += exposure.NetExposure;
                }
            }

            var systemicLimits = await GetSystemicLimitsAsync(ct);
            var systemicLimit = systemicLimits[RiskCategory.SYSTEMIC.ToString()];""")
rep(p, "var categoryLimit = _systemicLimits.GetValueOrDefault(category, systemicLimit);",
    "var categoryLimit = systemicLimits.GetValueOrDefault(category.ToString(), systemicLimit);")
rep(p, """        private static decimal GetCurrentExposure(string participantId, RiskCategory category)
        {
            if (_exposuresByParticipant.TryGetValue(participantId, out var exposures))
            {
                var existing = exposures.FirstOrDefault(e => e.Category == category);
                if (existing != null)
                {
                    return existing.NetExposure;
                }
            }

            return category switch""",
"""        private async Task<decimal> GetCurrentExposureAsync(string participantId, RiskCategory category, CancellationToken ct)
        {
            var exposures = await _store.GetAsync<List<RiskExposure>>(
                "risk.exposures", participantId, ct);
            if (exposures != null)
            {
                var existing = exposures.FirstOrDefault(e => e.Category == category);
                if (existing != null)
                {
                    return existing.NetExposure;
                }
            }

            return category switch""")
rep(p, """        private static decimal GetParticipantLimit(string participantId, RiskCategory category)
        {
            if (_participantLimits.TryGetValue(participantId, out var limits) &&
                limits.TryGetValue(category, out var limit))
            {
                return limit;
            }

            return category switch""",
"""        private async Task<decimal> GetParticipantLimitAsync(string participantId, RiskCategory category, CancellationToken ct)
        {
            var limits = await _store.GetAsync<Dictionary<string, decimal>>(
                "risk.plimits", participantId, ct);
            if (limits != null && limits.TryGetValue(category.ToString(), out var limit))
            {
                return limit;
            }

            return category switch""")
# default systemic limits — seeded lazily via GetSystemicLimitsAsync
rep(p, """        private static List<RiskCategory> GetRiskCategoriesForTransaction(string transactionType)""",
"""        private async Task<Dictionary<string, decimal>> GetSystemicLimitsAsync(CancellationToken ct)
        {
            var limits = await _store.GetAsync<Dictionary<string, decimal>>(
                "risk.limits", "SYSTEMIC", ct);
            if (limits != null)
                return limits;

            limits = new Dictionary<string, decimal>
            {
                [RiskCategory.CREDIT.ToString()] = 10000000000m,
                [RiskCategory.MARKET.ToString()] = 5000000000m,
                [RiskCategory.LIQUIDITY.ToString()] = 4000000000m,
                [RiskCategory.OPERATIONAL.ToString()] = 1000000000m,
                [RiskCategory.COUNTERPARTY.ToString()] = 8000000000m,
                [RiskCategory.SETTLEMENT.ToString()] = 15000000000m,
                [RiskCategory.SYSTEMIC.ToString()] = 50000000000m
            };
            await _store.PutAsync("risk.limits", "SYSTEMIC", limits, ct);
            return limits;
        }

        private static List<RiskCategory> GetRiskCategoriesForTransaction(string transactionType)""")

# ============================================================
# 9. ViolationDetectionService
# ============================================================
p = BASE + 'ViolationDetectionService.cs'
rep(p, """        private static readonly ConcurrentDictionary<string, IFICHViolation> _violationsById = new();
        private static readonly ConcurrentDictionary<string, List<IFICHViolation>> _violationsByKoreId = new();
        private static readonly ConcurrentDictionary<string, List<IFICHViolation>> _violationsByParticipant = new();
        private static long _violationSequence = 0;""",
"""        private readonly IIfichStateStore _store;""")
rep(p, """        public ViolationDetectionService(
            ILogger<ViolationDetectionService> logger,
            IEvidenceRegistryService evidenceRegistry)
        {
            _logger = logger;
            _evidenceRegistry = evidenceRegistry;
        }""",
"""        public ViolationDetectionService(
            ILogger<ViolationDetectionService> logger,
            IEvidenceRegistryService evidenceRegistry,
            IIfichStateStore store)
        {
            _logger = logger;
            _evidenceRegistry = evidenceRegistry;
            _store = store;
        }""")
rep(p, """            if (_violationsByKoreId.TryGetValue(koreId, out var existingViolations))
            {
                detectedViolations.AddRange(existingViolations.Where(v => v.Status == "OPEN"));
            }""",
"""            var existingViolations = await _store.GetByIndexAsync<IFICHViolation>(
                "violation", "koreId", koreId, ct);
            detectedViolations.AddRange(existingViolations.Where(v => v.Status == "OPEN"));""")
rep(p, "var sequence = Interlocked.Increment(ref _violationSequence);",
    'var sequence = await _store.NextSequenceAsync("ifich.seq.violation", ct);')
rep(p, """            _violationsById[violation.ViolationId] = violation;

            if (!_violationsByKoreId.ContainsKey(request.KoreId))
            {
                _violationsByKoreId[request.KoreId] = new List<IFICHViolation>();
            }
            _violationsByKoreId[request.KoreId].Add(violation);

            if (!_violationsByParticipant.ContainsKey(request.ViolatorParticipantId))
            {
                _violationsByParticipant[request.ViolatorParticipantId] = new List<IFICHViolation>();
            }
            _violationsByParticipant[request.ViolatorParticipantId].Add(violation);""",
"""            await _store.PutAsync("violation", violation.ViolationId, violation, ct);
            await _store.AddIndexAsync("violation", "koreId", request.KoreId, violation.ViolationId, ct);
            await _store.AddIndexAsync("violation", "participant", request.ViolatorParticipantId, violation.ViolationId, ct);""")
rep(p, """            violation.EvidenceRegistryId = evidenceEntry.EntryId;

            _logger.LogWarning(""",
"""            violation.EvidenceRegistryId = evidenceEntry.EntryId;
            await _store.PutAsync("violation", violation.ViolationId, violation, ct);

            _logger.LogWarning(""")
rep(p, """        public Task<IFICHViolation?> GetViolationAsync(string violationId, CancellationToken ct = default)
        {
            _violationsById.TryGetValue(violationId, out var violation);
            return Task.FromResult(violation); // Production: result returned
        }""",
"""        public async Task<IFICHViolation?> GetViolationAsync(string violationId, CancellationToken ct = default)
        {
            return await _store.GetAsync<IFICHViolation>("violation", violationId, ct);
        }""")
rep(p, """        public Task<List<IFICHViolation>> GetViolationsForParticipantAsync(
            string participantId,
            CancellationToken ct = default)
        {
            if (_violationsByParticipant.TryGetValue(participantId, out var violations))
            {
                return Task.FromResult(violations.OrderByDescending(v => v.DetectedAt).ToList());
            }
            return Task.FromResult(new List<IFICHViolation>());
        }""",
"""        public async Task<List<IFICHViolation>> GetViolationsForParticipantAsync(
            string participantId,
            CancellationToken ct = default)
        {
            var violations = await _store.GetByIndexAsync<IFICHViolation>(
                "violation", "participant", participantId, ct);
            return violations.OrderByDescending(v => v.DetectedAt).ToList();
        }""")
repn(p, """            if (!_violationsById.TryGetValue(violationId, out var violation))
            {
                throw new InvalidOperationException($"Violation {violationId} not found");
            }""",
"""            var violation = await _store.GetAsync<IFICHViolation>("violation", violationId, ct)
                ?? throw new InvalidOperationException($"Violation {violationId} not found");""")
rep(p, """            violation.Escalations.Add(escalation);
            violation.EscalationTier = targetTier;""",
"""            violation.Escalations.Add(escalation);
            violation.EscalationTier = targetTier;

            await _store.PutAsync("violation", violationId, violation, ct);""")
rep(p, """            violation.Status = "RESOLVED";
            violation.Resolution = resolution;
            violation.ResolvedAt = now;""",
"""            violation.Status = "RESOLVED";
            violation.Resolution = resolution;
            violation.ResolvedAt = now;

            await _store.PutAsync("violation", violationId, violation, ct);""")

# ============================================================
# 10. RecognitionAuthorityService
# ============================================================
p = BASE + 'RecognitionAuthorityService.cs'
rep(p, """        private static readonly ConcurrentDictionary<string, RecognitionEvent> _eventsByKoreId = new();
        private static readonly ConcurrentDictionary<string, RecognitionEvent> _eventsByUetr = new();
        private static readonly ConcurrentDictionary<string, SemaphoreSlim> _processingLocks = new();
        private static long _stateChainSequence = 0;""",
"""        private static readonly ConcurrentDictionary<string, SemaphoreSlim> _processingLocks = new();
        private readonly IIfichStateStore _store;""")
rep(p, """        public RecognitionAuthorityService(
            ILogger<RecognitionAuthorityService> logger,
            IEvidenceRegistryService evidenceRegistry,
            ISettlementFinalityService settlementFinality,
            IViolationDetectionService violationDetection)
        {
            _logger = logger;
            _evidenceRegistry = evidenceRegistry;
            _settlementFinality = settlementFinality;
            _violationDetection = violationDetection;
        }""",
"""        public RecognitionAuthorityService(
            ILogger<RecognitionAuthorityService> logger,
            IEvidenceRegistryService evidenceRegistry,
            ISettlementFinalityService settlementFinality,
            IViolationDetectionService violationDetection,
            IIfichStateStore store)
        {
            _logger = logger;
            _evidenceRegistry = evidenceRegistry;
            _settlementFinality = settlementFinality;
            _violationDetection = violationDetection;
            _store = store;
        }""")
rep(p, """                    if (_eventsByKoreId.ContainsKey(request.KoreId))
                    {
                        result.ErrorCode = "ALREADY_EXISTS";""",
"""                    if (await _store.GetAsync<RecognitionEvent>("recognition.byKoreId", request.KoreId, ct) != null)
                    {
                        result.ErrorCode = "ALREADY_EXISTS";""")
rep(p, """                    var stateChainHash = GenerateStateChainHash(request.KoreId, RecognitionState.SUBMITTED, null, now);""",
"""                    var stateChainHash = GenerateStateChainHash(request.KoreId, RecognitionState.SUBMITTED, null, now,
                        await _store.NextSequenceAsync("ifich.seq.statechain", ct));""")
rep(p, """                    _eventsByKoreId[request.KoreId] = recognitionEvent;
                    if (!string.IsNullOrEmpty(request.Uetr))
                    {
                        _eventsByUetr[request.Uetr] = recognitionEvent;
                    }""",
"""                    await SaveEventAsync(recognitionEvent, ct);""")
rep(p, """                    if (!_eventsByKoreId.TryGetValue(koreId, out var recognitionEvent))
                    {
                        result.ErrorCode = "NOT_FOUND";
                        result.ErrorMessage = $"Event {koreId} not found in the recognition ledger";
                        return result;
                    }

                    var previousState = recognitionEvent.CurrentState;""",
"""                    var recognitionEvent = await _store.GetAsync<RecognitionEvent>(
                        "recognition.byKoreId", koreId, ct);
                    if (recognitionEvent == null)
                    {
                        result.ErrorCode = "NOT_FOUND";
                        result.ErrorMessage = $"Event {koreId} not found in the recognition ledger";
                        return result;
                    }

                    var previousState = recognitionEvent.CurrentState;""")
rep(p, """                    var stateChainHash = GenerateStateChainHash(koreId, targetState, previousHash, now);""",
"""                    var stateChainHash = GenerateStateChainHash(koreId, targetState, previousHash, now,
                        await _store.NextSequenceAsync("ifich.seq.statechain", ct));""")
rep(p, """                    recognitionEvent.StateHistory.Add(transition);

                    await _evidenceRegistry.RecordEvidenceAsync(new RecordEvidenceRequest
                    {
                        EvidenceType = EvidenceType.STATE_TRANSITION,""",
"""                    recognitionEvent.StateHistory.Add(transition);

                    await SaveEventAsync(recognitionEvent, ct);

                    await _evidenceRegistry.RecordEvidenceAsync(new RecordEvidenceRequest
                    {
                        EvidenceType = EvidenceType.STATE_TRANSITION,""")
rep(p, """        public Task<RecognitionEvent?> GetEventAsync(string koreId, CancellationToken ct = default)
        {
            _eventsByKoreId.TryGetValue(koreId, out var recognitionEvent);
            return Task.FromResult(recognitionEvent); // Production: sync result wrapped
        }""",
"""        public async Task<RecognitionEvent?> GetEventAsync(string koreId, CancellationToken ct = default)
        {
            return await _store.GetAsync<RecognitionEvent>("recognition.byKoreId", koreId, ct);
        }""")
rep(p, """        public Task<RecognitionEvent?> GetEventByUetrAsync(string uetr, CancellationToken ct = default)
        {
            _eventsByUetr.TryGetValue(uetr, out var recognitionEvent);
            return Task.FromResult(recognitionEvent); // Production: sync result wrapped
        }""",
"""        public async Task<RecognitionEvent?> GetEventByUetrAsync(string uetr, CancellationToken ct = default)
        {
            return await _store.GetAsync<RecognitionEvent>("recognition.byUetr", uetr, ct);
        }""")
rep(p, """        public Task<List<RecognitionEvent>> GetEventsInStateAsync(
            RecognitionState state,
            int limit = 100,
            CancellationToken ct = default)
        {
            var events = _eventsByKoreId.Values
                .Where(e => e.CurrentState == state)
                .OrderByDescending(e => e.SubmittedAt)
                .Take(limit)
                .ToList();

            return Task.FromResult(events); // Production: sync result wrapped
        }""",
"""        public async Task<List<RecognitionEvent>> GetEventsInStateAsync(
            RecognitionState state,
            int limit = 100,
            CancellationToken ct = default)
        {
            var events = await _store.GetAllAsync<RecognitionEvent>("recognition.byKoreId", ct);
            return events
                .Where(e => e.CurrentState == state)
                .OrderByDescending(e => e.SubmittedAt)
                .Take(limit)
                .ToList();
        }""")
repn(p, """            if (!_eventsByKoreId.TryGetValue(koreId, out var recognitionEvent))
            {
                result.IsValid = false;
                result.Errors.Add($"Event {koreId} not found");
                return result;
            }""",
"""            var recognitionEvent = await _store.GetAsync<RecognitionEvent>(
                "recognition.byKoreId", koreId, ct);
            if (recognitionEvent == null)
            {
                result.IsValid = false;
                result.Errors.Add($"Event {koreId} not found");
                return result;
            }""")
repn(p, """            if (!_eventsByKoreId.TryGetValue(koreId, out var recognitionEvent))
            {
                return new RecognitionEventResult
                {
                    Success = false,
                    ErrorCode = "NOT_FOUND",
                    ErrorMessage = $"Event {koreId} not found"
                };
            }""",
"""            var recognitionEvent = await _store.GetAsync<RecognitionEvent>(
                "recognition.byKoreId", koreId, ct);
            if (recognitionEvent == null)
            {
                return new RecognitionEventResult
                {
                    Success = false,
                    ErrorCode = "NOT_FOUND",
                    ErrorMessage = $"Event {koreId} not found"
                };
            }""")
repn(p, """            if (!_eventsByKoreId.TryGetValue(koreId, out var recognitionEvent))
            {
                throw new InvalidOperationException($"Event {koreId} not found");
            }""",
"""            var recognitionEvent = await _store.GetAsync<RecognitionEvent>(
                "recognition.byKoreId", koreId, ct)
                ?? throw new InvalidOperationException($"Event {koreId} not found");""")
rep(p, """            recognitionEvent.SettlementFinalityId = finalityRecord.FinalityId;
            recognitionEvent.FinalizedAt = DateTime.UtcNow;

            return finalityRecord;""",
"""            recognitionEvent.SettlementFinalityId = finalityRecord.FinalityId;
            recognitionEvent.FinalizedAt = DateTime.UtcNow;

            await SaveEventAsync(recognitionEvent, ct);

            return finalityRecord;""")
rep(p, """            if (result.Success)
            {
                recognitionEvent.PublishedAt = DateTime.UtcNow;""",
"""            if (result.Success)
            {
                // Re-read: TransitionStateAsync persisted a fresh copy, so the
                // stale local reference must be refreshed before stamping.
                recognitionEvent = await _store.GetAsync<RecognitionEvent>(
                    "recognition.byKoreId", koreId, ct) ?? recognitionEvent;
                recognitionEvent.PublishedAt = DateTime.UtcNow;""")
rep(p, """                recognitionEvent.EvidenceRegistryId = evidenceEntry.EntryId;

                _logger.LogInformation(""",
"""                recognitionEvent.EvidenceRegistryId = evidenceEntry.EntryId;
                await SaveEventAsync(recognitionEvent, ct);

                _logger.LogInformation(""")
rep(p, """            recognitionEvent.RejectionReason = reason;

            return await TransitionStateAsync(koreId, RecognitionState.REJECTED,""",
"""            recognitionEvent.RejectionReason = reason;
            await SaveEventAsync(recognitionEvent, ct);

            return await TransitionStateAsync(koreId, RecognitionState.REJECTED,""")
rep(p, """            recognitionEvent.QuarantineReason = reason;

            return await TransitionStateAsync(koreId, RecognitionState.QUARANTINED,""",
"""            recognitionEvent.QuarantineReason = reason;
            await SaveEventAsync(recognitionEvent, ct);

            return await TransitionStateAsync(koreId, RecognitionState.QUARANTINED,""")
rep(p, """        private static string GenerateStateChainHash(string koreId, RecognitionState state, string? previousHash, DateTime timestamp)
        {
            var sequence = Interlocked.Increment(ref _stateChainSequence);
            var payload = $"{koreId}|{state}|{previousHash ?? "GENESIS"}|{timestamp:O}|{sequence}";""",
"""        private static string GenerateStateChainHash(string koreId, RecognitionState state, string? previousHash, DateTime timestamp, long sequence)
        {
            var payload = $"{koreId}|{state}|{previousHash ?? "GENESIS"}|{timestamp:O}|{sequence}";""")
rep(p, """        private static bool IsValidTransition(RecognitionState from, RecognitionState to)""",
"""        private async Task SaveEventAsync(RecognitionEvent recognitionEvent, CancellationToken ct)
        {
            await _store.PutAsync("recognition.byKoreId", recognitionEvent.KoreId, recognitionEvent, ct);
            if (!string.IsNullOrEmpty(recognitionEvent.Uetr))
            {
                await _store.PutAsync("recognition.byUetr", recognitionEvent.Uetr, recognitionEvent, ct);
            }
        }

        private static bool IsValidTransition(RecognitionState from, RecognitionState to)""")

if FAILS:
    print("FAILURES:")
    for f in FAILS:
        print(" -", f)
    sys.exit(1)
print("All replacements applied cleanly.")
