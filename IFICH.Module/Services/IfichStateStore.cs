using System;
using System.Collections.Generic;
using System.Linq;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Fabric.Data.Data;
using Fabric.Data.Entities;
using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Storage;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Logging;

namespace IFICH.Module.Services
{
    /// <summary>
    /// Operations available inside an ExecuteSerializedAsync transaction.
    /// Same surface as IIfichStateStore but bound to a single open
    /// FabricDbContext so all writes commit atomically.
    /// </summary>
    public interface IIfichStoreTx
    {
        Task<T?> GetAsync<T>(string store, string key, CancellationToken ct = default)
            where T : class;

        Task PutAsync<T>(string store, string key, T value, CancellationToken ct = default)
            where T : class;

        Task AddIndexAsync(
            string store, string indexName, string indexValue, string entryKey,
            CancellationToken ct = default);

        Task<List<T>> GetByIndexAsync<T>(
            string store, string indexName, string indexValue, CancellationToken ct = default)
            where T : class;

        /// <summary>Increment the named sequence inside the open transaction.</summary>
        Task<long> IncrementSequenceAsync(string sequenceName, CancellationToken ct = default);
    }

    /// <summary>
    /// Durable key/value state store backing the IFICH services. Replaces the
    /// static ConcurrentDictionary state that previously evaporated on pod
    /// restart. Implemented over FabricDbContext; singletons use
    /// IServiceScopeFactory so the scoped context is resolved per operation.
    /// </summary>
    public interface IIfichStateStore
    {
        /// <summary>Get a record by key, or null if absent.</summary>
        Task<T?> GetAsync<T>(string store, string key, CancellationToken ct = default)
            where T : class;

        /// <summary>Insert or overwrite a record by key.</summary>
        Task PutAsync<T>(string store, string key, T value, CancellationToken ct = default)
            where T : class;

        /// <summary>Remove a record and its index rows. Returns true if it existed.</summary>
        Task<bool> RemoveAsync(string store, string key, CancellationToken ct = default);

        /// <summary>All records in a store (dictionary .Values semantics).</summary>
        Task<List<T>> GetAllAsync<T>(string store, CancellationToken ct = default)
            where T : class;

        /// <summary>Add a secondary-index entry pointing at an existing record key.</summary>
        Task AddIndexAsync(
            string store, string indexName, string indexValue, string entryKey,
            CancellationToken ct = default);

        /// <summary>All records reachable through a secondary-index lookup.</summary>
        Task<List<T>> GetByIndexAsync<T>(
            string store, string indexName, string indexValue, CancellationToken ct = default)
            where T : class;

        /// <summary>
        /// Atomically increment and return a durable monotonic sequence value.
        /// Replaces Interlocked.Increment over static longs; safe across pods
        /// (row-level lock in the database).
        /// </summary>
        Task<long> NextSequenceAsync(string sequenceName, CancellationToken ct = default);

        /// <summary>
        /// Execute work inside a database transaction serialized on a named
        /// lock row (SELECT ... FOR UPDATE). Replaces the static object locks
        /// the in-memory services used to keep chain-consistent appends —
        /// and extends the guarantee across replicas.
        /// </summary>
        Task<TResult> ExecuteSerializedAsync<TResult>(
            string lockName,
            Func<IIfichStoreTx, CancellationToken, Task<TResult>> work,
            CancellationToken ct = default);
    }

    /// <summary>
    /// EF-backed IIfichStateStore. Registered as a singleton; creates a DI
    /// scope per operation so it can use the scoped FabricDbContext.
    /// </summary>
    public class EfIfichStateStore : IIfichStateStore
    {
        private static readonly JsonSerializerOptions JsonOptions = new()
        {
            PropertyNamingPolicy = JsonNamingPolicy.CamelCase,
            WriteIndented = false
        };

        private readonly IServiceScopeFactory _scopeFactory;
        private readonly ILogger<EfIfichStateStore> _logger;

        public EfIfichStateStore(
            IServiceScopeFactory scopeFactory,
            ILogger<EfIfichStateStore> logger)
        {
            _scopeFactory = scopeFactory;
            _logger = logger;
        }

        public async Task<T?> GetAsync<T>(string store, string key, CancellationToken ct = default)
            where T : class
        {
            await using var scope = _scopeFactory.CreateAsyncScope();
            var db = scope.ServiceProvider.GetRequiredService<FabricDbContext>();
            return await GetOnContextAsync<T>(db, store, key, ct);
        }

        public async Task PutAsync<T>(string store, string key, T value, CancellationToken ct = default)
            where T : class
        {
            await using var scope = _scopeFactory.CreateAsyncScope();
            var db = scope.ServiceProvider.GetRequiredService<FabricDbContext>();
            await PutOnContextAsync(db, store, key, value, ct);
            await db.SaveChangesAsync(ct);
        }

        public async Task<bool> RemoveAsync(string store, string key, CancellationToken ct = default)
        {
            await using var scope = _scopeFactory.CreateAsyncScope();
            var db = scope.ServiceProvider.GetRequiredService<FabricDbContext>();

            var row = await db.IfichStateEntries
                .FirstOrDefaultAsync(e => e.StoreName == store && e.EntryKey == key, ct);

            if (row == null)
                return false;

            db.IfichStateEntries.Remove(row);

            var indexRows = await db.IfichStateIndexes
                .Where(i => i.StoreName == store && i.EntryKey == key)
                .ToListAsync(ct);
            db.IfichStateIndexes.RemoveRange(indexRows);

            await db.SaveChangesAsync(ct);
            return true;
        }

        public async Task<List<T>> GetAllAsync<T>(string store, CancellationToken ct = default)
            where T : class
        {
            await using var scope = _scopeFactory.CreateAsyncScope();
            var db = scope.ServiceProvider.GetRequiredService<FabricDbContext>();
            return await GetAllOnContextAsync<T>(db, store, ct);
        }

        public async Task AddIndexAsync(
            string store, string indexName, string indexValue, string entryKey,
            CancellationToken ct = default)
        {
            await using var scope = _scopeFactory.CreateAsyncScope();
            var db = scope.ServiceProvider.GetRequiredService<FabricDbContext>();
            await AddIndexOnContextAsync(db, store, indexName, indexValue, entryKey, ct);
            await db.SaveChangesAsync(ct);
        }

        public async Task<List<T>> GetByIndexAsync<T>(
            string store, string indexName, string indexValue, CancellationToken ct = default)
            where T : class
        {
            await using var scope = _scopeFactory.CreateAsyncScope();
            var db = scope.ServiceProvider.GetRequiredService<FabricDbContext>();
            return await GetByIndexOnContextAsync<T>(db, store, indexName, indexValue, ct);
        }

        public async Task<long> NextSequenceAsync(string sequenceName, CancellationToken ct = default)
        {
            return await ExecuteSerializedAsync(
                sequenceName,
                async (tx, innerCt) => await tx.IncrementSequenceAsync(sequenceName, innerCt),
                ct);
        }

        public async Task<TResult> ExecuteSerializedAsync<TResult>(
            string lockName,
            Func<IIfichStoreTx, CancellationToken, Task<TResult>> work,
            CancellationToken ct = default)
        {
            await using var scope = _scopeFactory.CreateAsyncScope();
            var db = scope.ServiceProvider.GetRequiredService<FabricDbContext>();

            await using var tx = await db.Database.BeginTransactionAsync(ct);
            try
            {
                // Lock the sequence row for the whole transaction — serializes
                // the enclosed work across replicas, mirroring (and exceeding)
                // the static object locks in the in-memory services.
                await EnsureSequenceRowLockedAsync(db, lockName, ct);

                var storeTx = new IfichStoreTx(db);
                var result = await work(storeTx, ct);

                await db.SaveChangesAsync(ct);
                await tx.CommitAsync(ct);
                return result;
            }
            catch
            {
                await tx.RollbackAsync(CancellationToken.None);
                throw;
            }
        }

        /// <summary>
        /// Lock (creating if absent) the named IfichSequences row via
        /// SELECT ... FOR UPDATE so concurrent callers serialize here.
        /// </summary>
        internal static async Task EnsureSequenceRowLockedAsync(
            FabricDbContext db, string sequenceName, CancellationToken ct)
        {
            var row = db.Database.IsSqlServer()
                ? await db.IfichSequences
                    .FromSqlInterpolated(
                        $"SELECT \"SequenceName\", \"Value\" FROM \"IfichSequences\" WITH (UPDLOCK, HOLDLOCK) WHERE \"SequenceName\" = {sequenceName}")
                    .FirstOrDefaultAsync(ct)
                : await db.IfichSequences
                    .FromSqlInterpolated(
                        $"SELECT \"SequenceName\", \"Value\" FROM \"IfichSequences\" WHERE \"SequenceName\" = {sequenceName} FOR UPDATE")
                    .FirstOrDefaultAsync(ct);

            if (row == null)
            {
                db.IfichSequences.Add(new IfichSequenceEntity
                {
                    SequenceName = sequenceName,
                    Value = 0
                });
                await db.SaveChangesAsync(ct);
            }
        }

        internal static async Task<T?> GetOnContextAsync<T>(
            FabricDbContext db, string store, string key, CancellationToken ct)
            where T : class
        {
            var row = await db.IfichStateEntries
                .FirstOrDefaultAsync(e => e.StoreName == store && e.EntryKey == key, ct);
            return row == null ? null : JsonSerializer.Deserialize<T>(row.PayloadJson, JsonOptions);
        }

        internal static async Task PutOnContextAsync<T>(
            FabricDbContext db, string store, string key, T value, CancellationToken ct)
            where T : class
        {
            var row = await db.IfichStateEntries
                .FirstOrDefaultAsync(e => e.StoreName == store && e.EntryKey == key, ct);

            var now = DateTime.UtcNow;
            if (row == null)
            {
                db.IfichStateEntries.Add(new IfichStateEntryEntity
                {
                    StoreName = store,
                    EntryKey = key,
                    PayloadJson = JsonSerializer.Serialize(value, JsonOptions),
                    CreatedAtUtc = now,
                    UpdatedAtUtc = now
                });
            }
            else
            {
                row.PayloadJson = JsonSerializer.Serialize(value, JsonOptions);
                row.UpdatedAtUtc = now;
            }
        }

        internal static async Task AddIndexOnContextAsync(
            FabricDbContext db,
            string store, string indexName, string indexValue, string entryKey,
            CancellationToken ct)
        {
            var exists = await db.IfichStateIndexes.AnyAsync(i =>
                i.StoreName == store && i.IndexName == indexName &&
                i.IndexValue == indexValue && i.EntryKey == entryKey, ct);

            if (exists)
                return;

            db.IfichStateIndexes.Add(new IfichStateIndexEntity
            {
                StoreName = store,
                IndexName = indexName,
                IndexValue = indexValue,
                EntryKey = entryKey
            });
        }

        internal static async Task<List<T>> GetAllOnContextAsync<T>(
            FabricDbContext db, string store, CancellationToken ct)
            where T : class
        {
            var rows = await db.IfichStateEntries
                .Where(e => e.StoreName == store)
                .ToListAsync(ct);

            return rows
                .Select(r => JsonSerializer.Deserialize<T>(r.PayloadJson, JsonOptions))
                .Where(v => v != null)
                .Cast<T>()
                .ToList();
        }

        internal static async Task<List<T>> GetByIndexOnContextAsync<T>(
            FabricDbContext db, string store, string indexName, string indexValue,
            CancellationToken ct)
            where T : class
        {
            var keys = await db.IfichStateIndexes
                .Where(i => i.StoreName == store && i.IndexName == indexName && i.IndexValue == indexValue)
                .Select(i => i.EntryKey)
                .ToListAsync(ct);

            if (keys.Count == 0)
                return new List<T>();

            var rows = await db.IfichStateEntries
                .Where(e => e.StoreName == store && keys.Contains(e.EntryKey))
                .ToListAsync(ct);

            return rows
                .Select(r => JsonSerializer.Deserialize<T>(r.PayloadJson, JsonOptions))
                .Where(v => v != null)
                .Cast<T>()
                .ToList();
        }

        private sealed class IfichStoreTx : IIfichStoreTx
        {
            private readonly FabricDbContext _db;

            public IfichStoreTx(FabricDbContext db)
            {
                _db = db;
            }

            public Task<T?> GetAsync<T>(string store, string key, CancellationToken ct = default)
                where T : class =>
                GetOnContextAsync<T>(_db, store, key, ct);

            public Task PutAsync<T>(string store, string key, T value, CancellationToken ct = default)
                where T : class =>
                PutOnContextAsync(_db, store, key, value, ct);

            public Task AddIndexAsync(
                string store, string indexName, string indexValue, string entryKey,
                CancellationToken ct = default) =>
                AddIndexOnContextAsync(_db, store, indexName, indexValue, entryKey, ct);

            public Task<List<T>> GetByIndexAsync<T>(
                string store, string indexName, string indexValue, CancellationToken ct = default)
                where T : class =>
                GetByIndexOnContextAsync<T>(_db, store, indexName, indexValue, ct);

            public async Task<long> IncrementSequenceAsync(string sequenceName, CancellationToken ct = default)
            {
                var row = await _db.IfichSequences
                    .FirstOrDefaultAsync(s => s.SequenceName == sequenceName, ct);

                if (row == null)
                {
                    row = new IfichSequenceEntity { SequenceName = sequenceName, Value = 0 };
                    _db.IfichSequences.Add(row);
                    await _db.SaveChangesAsync(ct);
                }

                row.Value += 1;
                return row.Value;
            }
        }
    }
}
