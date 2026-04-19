using System;
using System.Collections.Generic;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using StackExchange.Redis;

namespace RailSync.Module.Services
{
    /// <summary>
    /// Persistent (pod-restart-surviving) backing store for the Universal
    /// Visibility service. Without this, UV state lives only in static
    /// <see cref="System.Collections.Concurrent.ConcurrentDictionary{TKey,TValue}"/>
    /// instances inside <see cref="UniversalVisibilityService"/> and is wiped
    /// every time the RailSync / KoreNet.API pod restarts — causing
    /// <c>GET /api/v1/railsync/uv/uetr/{uetr}/status</c> to return
    /// <c>UETR_NOT_FOUND</c> on a UETR that was previously registered via
    /// <c>POST /api/v1/railsync/uv/{transactionId}/transition</c>.
    /// </summary>
    public interface IUvPersistentStore
    {
        bool IsAvailable { get; }

        Task SaveRecordAsync(UvStatusRecord record, CancellationToken ct = default);

        /// <summary>
        /// Thread-safe pre-serialized overload. Callers that fire-and-forget
        /// persistence MUST use this path — it avoids a race where the
        /// background Task.Run serializer enumerates a <see cref="UvStatusRecord"/>
        /// reference while another request is mutating it (e.g.
        /// <c>ApplyHoldAsync</c> appending to <c>ActiveHolds</c>), which would
        /// otherwise throw <see cref="InvalidOperationException"/> mid-
        /// enumeration and silently drop the Redis write.
        /// </summary>
        Task SaveRecordJsonAsync(string transactionId, string preSerializedJson, CancellationToken ct = default);

        Task<UvStatusRecord?> LoadRecordAsync(string transactionId, CancellationToken ct = default);

        Task SaveUetrMappingAsync(Guid uetr, string transactionId, CancellationToken ct = default);
        Task<string?> LoadUetrMappingAsync(Guid uetr, CancellationToken ct = default);

        Task AppendAuditAsync(string transactionId, UvAuditEntry entry, CancellationToken ct = default);

        /// <summary>
        /// Thread-safe pre-serialized overload for audit entries. See
        /// <see cref="SaveRecordJsonAsync"/> for rationale.
        /// </summary>
        Task AppendAuditJsonAsync(string transactionId, string preSerializedJson, CancellationToken ct = default);

        Task<List<UvAuditEntry>> LoadAuditAsync(string transactionId, CancellationToken ct = default);

        /// <summary>
        /// JSON options used by callers to pre-serialize records and audit
        /// entries on their own thread before fire-and-forget persistence.
        /// Exposed on the interface so the serialization format is guaranteed
        /// to match the store's own reader.
        /// </summary>
        JsonSerializerOptions JsonOptions { get; }

        /// <summary>
        /// Called once at UV-service construction. Populates the in-memory
        /// caches with everything previously persisted so that lookups after
        /// a pod restart resolve without requiring the caller to re-register
        /// the UETR via the APO walk.
        /// </summary>
        Task RehydrateAsync(
            Action<UvStatusRecord> recordSink,
            Action<Guid, string> uetrMappingSink,
            Action<string, List<UvAuditEntry>> auditSink,
            CancellationToken ct = default);
    }

    /// <summary>
    /// No-op fallback used when no Redis connection is configured. All
    /// writes succeed silently and reads return null — preserves the
    /// pre-persistence in-memory-only behaviour without forcing callers to
    /// branch on <c>Redis != null</c>.
    /// </summary>
    public sealed class NoOpUvPersistentStore : IUvPersistentStore
    {
        private static readonly JsonSerializerOptions _jsonOpts = new()
        {
            PropertyNamingPolicy = JsonNamingPolicy.CamelCase,
            WriteIndented = false,
        };

        public bool IsAvailable => false;
        public JsonSerializerOptions JsonOptions => _jsonOpts;

        public Task SaveRecordAsync(UvStatusRecord record, CancellationToken ct = default) => Task.CompletedTask;
        public Task SaveRecordJsonAsync(string transactionId, string preSerializedJson, CancellationToken ct = default) => Task.CompletedTask;
        public Task<UvStatusRecord?> LoadRecordAsync(string transactionId, CancellationToken ct = default) => Task.FromResult<UvStatusRecord?>(null);

        public Task SaveUetrMappingAsync(Guid uetr, string transactionId, CancellationToken ct = default) => Task.CompletedTask;
        public Task<string?> LoadUetrMappingAsync(Guid uetr, CancellationToken ct = default) => Task.FromResult<string?>(null);

        public Task AppendAuditAsync(string transactionId, UvAuditEntry entry, CancellationToken ct = default) => Task.CompletedTask;
        public Task AppendAuditJsonAsync(string transactionId, string preSerializedJson, CancellationToken ct = default) => Task.CompletedTask;
        public Task<List<UvAuditEntry>> LoadAuditAsync(string transactionId, CancellationToken ct = default) => Task.FromResult(new List<UvAuditEntry>());

        public Task RehydrateAsync(
            Action<UvStatusRecord> recordSink,
            Action<Guid, string> uetrMappingSink,
            Action<string, List<UvAuditEntry>> auditSink,
            CancellationToken ct = default) => Task.CompletedTask;
    }

    /// <summary>
    /// Azure Cache for Redis-backed persistent store for Universal Visibility
    /// state. Keys:
    /// <list type="bullet">
    ///   <item><c>uv:v1:record:{transactionId}</c> → JSON of <see cref="UvStatusRecord"/></item>
    ///   <item><c>uv:v1:uetr:{uetr}</c> → <c>transactionId</c> string</item>
    ///   <item><c>uv:v1:audit:{transactionId}</c> → Redis list of JSON <see cref="UvAuditEntry"/></item>
    ///   <item><c>uv:v1:txids</c> → Redis set of every transactionId ever persisted (used for rehydrate)</item>
    ///   <item><c>uv:v1:uetrs</c> → Redis set of every UETR ever persisted (used for rehydrate)</item>
    /// </list>
    /// Write-through semantics: every mutation on <see cref="UniversalVisibilityService"/>
    /// is mirrored here. On service construction, <see cref="RehydrateAsync"/>
    /// repopulates the in-memory dictionaries so UETRs that were registered
    /// prior to the pod restart remain searchable and spendable.
    /// </summary>
    public sealed class RedisUvPersistentStore : IUvPersistentStore
    {
        private const string KeyPrefix = "uv:v1";
        private const string TxIdsSetKey = KeyPrefix + ":txids";
        private const string UetrsSetKey = KeyPrefix + ":uetrs";

        private readonly IConnectionMultiplexer _redis;
        private readonly ILogger<RedisUvPersistentStore> _logger;

        private static readonly JsonSerializerOptions _jsonOpts = new()
        {
            PropertyNamingPolicy = JsonNamingPolicy.CamelCase,
            WriteIndented = false,
        };

        public RedisUvPersistentStore(IConnectionMultiplexer redis, ILogger<RedisUvPersistentStore> logger)
        {
            _redis = redis ?? throw new ArgumentNullException(nameof(redis));
            _logger = logger;
        }

        public bool IsAvailable => _redis.IsConnected;

        public JsonSerializerOptions JsonOptions => _jsonOpts;

        private IDatabase Db => _redis.GetDatabase();

        public async Task SaveRecordAsync(UvStatusRecord record, CancellationToken ct = default)
        {
            ct.ThrowIfCancellationRequested();
            if (record == null || string.IsNullOrEmpty(record.TransactionId)) return;
            try
            {
                var json = JsonSerializer.Serialize(record, _jsonOpts);
                await SaveRecordJsonAsync(record.TransactionId, json, ct).ConfigureAwait(false);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "UV-persist: failed to SaveRecord for {TxId}", record.TransactionId);
            }
        }

        public async Task SaveRecordJsonAsync(string transactionId, string preSerializedJson, CancellationToken ct = default)
        {
            ct.ThrowIfCancellationRequested();
            if (string.IsNullOrEmpty(transactionId) || preSerializedJson == null) return;
            try
            {
                var db = Db;
                await db.StringSetAsync(RecordKey(transactionId), preSerializedJson).ConfigureAwait(false);
                await db.SetAddAsync(TxIdsSetKey, transactionId).ConfigureAwait(false);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "UV-persist: failed to SaveRecordJson for {TxId}", transactionId);
            }
        }

        public async Task<UvStatusRecord?> LoadRecordAsync(string transactionId, CancellationToken ct = default)
        {
            ct.ThrowIfCancellationRequested();
            if (string.IsNullOrEmpty(transactionId)) return null;
            try
            {
                var val = await Db.StringGetAsync(RecordKey(transactionId)).ConfigureAwait(false);
                if (val.IsNullOrEmpty) return null;
                return JsonSerializer.Deserialize<UvStatusRecord>((string)val!, _jsonOpts);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "UV-persist: failed to LoadRecord for {TxId}", transactionId);
                return null;
            }
        }

        public async Task SaveUetrMappingAsync(Guid uetr, string transactionId, CancellationToken ct = default)
        {
            ct.ThrowIfCancellationRequested();
            if (uetr == Guid.Empty || string.IsNullOrEmpty(transactionId)) return;
            try
            {
                var db = Db;
                await db.StringSetAsync(UetrKey(uetr), transactionId).ConfigureAwait(false);
                await db.SetAddAsync(UetrsSetKey, uetr.ToString()).ConfigureAwait(false);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "UV-persist: failed to SaveUetrMapping {Uetr} → {TxId}", uetr, transactionId);
            }
        }

        public async Task<string?> LoadUetrMappingAsync(Guid uetr, CancellationToken ct = default)
        {
            ct.ThrowIfCancellationRequested();
            if (uetr == Guid.Empty) return null;
            try
            {
                var val = await Db.StringGetAsync(UetrKey(uetr)).ConfigureAwait(false);
                return val.IsNullOrEmpty ? null : (string?)val;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "UV-persist: failed to LoadUetrMapping for {Uetr}", uetr);
                return null;
            }
        }

        public async Task AppendAuditAsync(string transactionId, UvAuditEntry entry, CancellationToken ct = default)
        {
            ct.ThrowIfCancellationRequested();
            if (string.IsNullOrEmpty(transactionId) || entry == null) return;
            try
            {
                var json = JsonSerializer.Serialize(entry, _jsonOpts);
                await AppendAuditJsonAsync(transactionId, json, ct).ConfigureAwait(false);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "UV-persist: failed to AppendAudit for {TxId}", transactionId);
            }
        }

        public async Task AppendAuditJsonAsync(string transactionId, string preSerializedJson, CancellationToken ct = default)
        {
            ct.ThrowIfCancellationRequested();
            if (string.IsNullOrEmpty(transactionId) || preSerializedJson == null) return;
            try
            {
                await Db.ListRightPushAsync(AuditKey(transactionId), preSerializedJson).ConfigureAwait(false);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "UV-persist: failed to AppendAuditJson for {TxId}", transactionId);
            }
        }

        public async Task<List<UvAuditEntry>> LoadAuditAsync(string transactionId, CancellationToken ct = default)
        {
            ct.ThrowIfCancellationRequested();
            var result = new List<UvAuditEntry>();
            if (string.IsNullOrEmpty(transactionId)) return result;
            try
            {
                var vals = await Db.ListRangeAsync(AuditKey(transactionId)).ConfigureAwait(false);
                foreach (var v in vals)
                {
                    if (v.IsNullOrEmpty) continue;
                    var entry = JsonSerializer.Deserialize<UvAuditEntry>((string)v!, _jsonOpts);
                    if (entry != null) result.Add(entry);
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "UV-persist: failed to LoadAudit for {TxId}", transactionId);
            }
            return result;
        }

        public async Task RehydrateAsync(
            Action<UvStatusRecord> recordSink,
            Action<Guid, string> uetrMappingSink,
            Action<string, List<UvAuditEntry>> auditSink,
            CancellationToken ct = default)
        {
            ct.ThrowIfCancellationRequested();
            var db = Db;
            int loadedRecords = 0, loadedUetrs = 0, loadedAudits = 0;
            try
            {
                var txIds = await db.SetMembersAsync(TxIdsSetKey).ConfigureAwait(false);
                foreach (var tx in txIds)
                {
                    ct.ThrowIfCancellationRequested();
                    if (tx.IsNullOrEmpty) continue;
                    var txId = (string)tx!;
                    var record = await LoadRecordAsync(txId, ct).ConfigureAwait(false);
                    if (record != null)
                    {
                        recordSink(record);
                        loadedRecords++;
                    }
                    var audit = await LoadAuditAsync(txId, ct).ConfigureAwait(false);
                    if (audit.Count > 0)
                    {
                        auditSink(txId, audit);
                        loadedAudits += audit.Count;
                    }
                }

                var uetrs = await db.SetMembersAsync(UetrsSetKey).ConfigureAwait(false);
                foreach (var u in uetrs)
                {
                    ct.ThrowIfCancellationRequested();
                    if (u.IsNullOrEmpty) continue;
                    if (!Guid.TryParse((string)u!, out var uetr)) continue;
                    var txId = await LoadUetrMappingAsync(uetr, ct).ConfigureAwait(false);
                    if (!string.IsNullOrEmpty(txId))
                    {
                        uetrMappingSink(uetr, txId!);
                        loadedUetrs++;
                    }
                }

                _logger.LogInformation(
                    "UV-persist: rehydrated {Records} records, {Uetrs} UETR mappings, {AuditEntries} audit entries from Redis",
                    loadedRecords, loadedUetrs, loadedAudits);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "UV-persist: rehydrate failed — continuing with whatever we loaded ({Records}/{Uetrs}/{Audits})", loadedRecords, loadedUetrs, loadedAudits);
            }
        }

        private static string RecordKey(string txId) => $"{KeyPrefix}:record:{txId}";
        private static string UetrKey(Guid uetr) => $"{KeyPrefix}:uetr:{uetr}";
        private static string AuditKey(string txId) => $"{KeyPrefix}:audit:{txId}";
    }
}
