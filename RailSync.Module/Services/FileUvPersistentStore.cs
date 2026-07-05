using System;
using System.Collections.Concurrent;
using System.Collections.Generic;
using System.IO;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;

namespace RailSync.Module.Services
{
    /// <summary>
    /// File-backed UV persistent store used when Redis is not configured.
    /// Survives pod restarts via JSON files under a configurable directory
    /// (default: data/uv-persist). Production should prefer Redis; this store
    /// is a real persistence layer, not a no-op stub.
    /// </summary>
    public sealed class FileUvPersistentStore : IUvPersistentStore
    {
        private static readonly JsonSerializerOptions JsonOpts = new()
        {
            PropertyNamingPolicy = JsonNamingPolicy.CamelCase,
            WriteIndented = false,
        };

        private readonly string _root;
        private readonly ILogger<FileUvPersistentStore> _logger;
        private readonly SemaphoreSlim _ioLock = new(1, 1);

        public FileUvPersistentStore(ILogger<FileUvPersistentStore> logger)
        {
            _logger = logger;
            _root = Environment.GetEnvironmentVariable("UV_PERSIST_DIR")
                ?? Path.Combine(AppContext.BaseDirectory, "data", "uv-persist");
            Directory.CreateDirectory(_root);
            Directory.CreateDirectory(RecordsDir);
            Directory.CreateDirectory(AuditDir);
            Directory.CreateDirectory(MappingDir);
        }

        public bool IsAvailable => true;
        public JsonSerializerOptions JsonOptions => JsonOpts;

        private string RecordsDir => Path.Combine(_root, "records");
        private string AuditDir => Path.Combine(_root, "audit");
        private string MappingDir => Path.Combine(_root, "uetr");
        private string TxIdsFile => Path.Combine(_root, "txids.txt");
        private string UetrsFile => Path.Combine(_root, "uetrs.txt");

        public async Task SaveRecordAsync(UvStatusRecord record, CancellationToken ct = default)
        {
            ct.ThrowIfCancellationRequested();
            if (record == null || string.IsNullOrEmpty(record.TransactionId)) return;
            var json = JsonSerializer.Serialize(record, JsonOpts);
            await SaveRecordJsonAsync(record.TransactionId, json, ct).ConfigureAwait(false);
        }

        public async Task SaveRecordJsonAsync(string transactionId, string preSerializedJson, CancellationToken ct = default)
        {
            ct.ThrowIfCancellationRequested();
            if (string.IsNullOrEmpty(transactionId) || preSerializedJson == null) return;
            await _ioLock.WaitAsync(ct).ConfigureAwait(false);
            try
            {
                var path = Path.Combine(RecordsDir, Sanitize(transactionId) + ".json");
                await File.WriteAllTextAsync(path, preSerializedJson, ct).ConfigureAwait(false);
                await AppendIndexAsync(TxIdsFile, transactionId, ct).ConfigureAwait(false);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "UV file-persist: SaveRecordJson failed for {TxId}", transactionId);
            }
            finally
            {
                _ioLock.Release();
            }
        }

        public async Task<UvStatusRecord?> LoadRecordAsync(string transactionId, CancellationToken ct = default)
        {
            ct.ThrowIfCancellationRequested();
            if (string.IsNullOrEmpty(transactionId)) return null;
            var path = Path.Combine(RecordsDir, Sanitize(transactionId) + ".json");
            if (!File.Exists(path)) return null;
            try
            {
                var json = await File.ReadAllTextAsync(path, ct).ConfigureAwait(false);
                return JsonSerializer.Deserialize<UvStatusRecord>(json, JsonOpts);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "UV file-persist: LoadRecord failed for {TxId}", transactionId);
                return null;
            }
        }

        public async Task SaveUetrMappingAsync(Guid uetr, string transactionId, CancellationToken ct = default)
        {
            ct.ThrowIfCancellationRequested();
            if (uetr == Guid.Empty || string.IsNullOrEmpty(transactionId)) return;
            await _ioLock.WaitAsync(ct).ConfigureAwait(false);
            try
            {
                var path = Path.Combine(MappingDir, uetr.ToString("D") + ".txt");
                await File.WriteAllTextAsync(path, transactionId, ct).ConfigureAwait(false);
                await AppendIndexAsync(UetrsFile, uetr.ToString("D"), ct).ConfigureAwait(false);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "UV file-persist: SaveUetrMapping failed {Uetr}", uetr);
            }
            finally
            {
                _ioLock.Release();
            }
        }

        public async Task<string?> LoadUetrMappingAsync(Guid uetr, CancellationToken ct = default)
        {
            ct.ThrowIfCancellationRequested();
            if (uetr == Guid.Empty) return null;
            var path = Path.Combine(MappingDir, uetr.ToString("D") + ".txt");
            if (!File.Exists(path)) return null;
            try
            {
                return await File.ReadAllTextAsync(path, ct).ConfigureAwait(false);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "UV file-persist: LoadUetrMapping failed {Uetr}", uetr);
                return null;
            }
        }

        public async Task AppendAuditAsync(string transactionId, UvAuditEntry entry, CancellationToken ct = default)
        {
            ct.ThrowIfCancellationRequested();
            if (string.IsNullOrEmpty(transactionId) || entry == null) return;
            var json = JsonSerializer.Serialize(entry, JsonOpts);
            await AppendAuditJsonAsync(transactionId, json, ct).ConfigureAwait(false);
        }

        public async Task AppendAuditJsonAsync(string transactionId, string preSerializedJson, CancellationToken ct = default)
        {
            ct.ThrowIfCancellationRequested();
            if (string.IsNullOrEmpty(transactionId) || preSerializedJson == null) return;
            await _ioLock.WaitAsync(ct).ConfigureAwait(false);
            try
            {
                var path = Path.Combine(AuditDir, Sanitize(transactionId) + ".jsonl");
                await File.AppendAllTextAsync(path, preSerializedJson + Environment.NewLine, ct).ConfigureAwait(false);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "UV file-persist: AppendAuditJson failed for {TxId}", transactionId);
            }
            finally
            {
                _ioLock.Release();
            }
        }

        public async Task<List<UvAuditEntry>> LoadAuditAsync(string transactionId, CancellationToken ct = default)
        {
            ct.ThrowIfCancellationRequested();
            var result = new List<UvAuditEntry>();
            if (string.IsNullOrEmpty(transactionId)) return result;
            var path = Path.Combine(AuditDir, Sanitize(transactionId) + ".jsonl");
            if (!File.Exists(path)) return result;
            try
            {
                var lines = await File.ReadAllLinesAsync(path, ct).ConfigureAwait(false);
                foreach (var line in lines)
                {
                    if (string.IsNullOrWhiteSpace(line)) continue;
                    var entry = JsonSerializer.Deserialize<UvAuditEntry>(line, JsonOpts);
                    if (entry != null) result.Add(entry);
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "UV file-persist: LoadAudit failed for {TxId}", transactionId);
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
            var loadedRecords = 0;
            var loadedUetrs = 0;
            var loadedAudits = 0;
            try
            {
                foreach (var file in Directory.EnumerateFiles(RecordsDir, "*.json"))
                {
                    ct.ThrowIfCancellationRequested();
                    var txId = Path.GetFileNameWithoutExtension(file);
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

                foreach (var file in Directory.EnumerateFiles(MappingDir, "*.txt"))
                {
                    ct.ThrowIfCancellationRequested();
                    if (!Guid.TryParse(Path.GetFileNameWithoutExtension(file), out var uetr)) continue;
                    var txId = await LoadUetrMappingAsync(uetr, ct).ConfigureAwait(false);
                    if (!string.IsNullOrEmpty(txId))
                    {
                        uetrMappingSink(uetr, txId!);
                        loadedUetrs++;
                    }
                }

                _logger.LogInformation(
                    "UV file-persist: rehydrated {Records} records, {Uetrs} UETR mappings, {AuditEntries} audit entries",
                    loadedRecords, loadedUetrs, loadedAudits);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "UV file-persist: rehydrate failed ({Records}/{Uetrs}/{Audits})",
                    loadedRecords, loadedUetrs, loadedAudits);
            }
        }

        private static string Sanitize(string value) =>
            string.Concat(value.Split(Path.GetInvalidFileNameChars(), StringSplitOptions.RemoveEmptyEntries));

        private static async Task AppendIndexAsync(string indexFile, string value, CancellationToken ct)
        {
            var existing = File.Exists(indexFile)
                ? await File.ReadAllLinesAsync(indexFile, ct).ConfigureAwait(false)
                : Array.Empty<string>();
            foreach (var line in existing)
            {
                if (line == value) return;
            }
            await File.AppendAllTextAsync(indexFile, value + Environment.NewLine, ct).ConfigureAwait(false);
        }
    }
}
