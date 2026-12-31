using System.Text.Json;
using Common.Fabric.LedgerLayers.Models;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging;

namespace Common.Fabric.LedgerLayers.Persistence
{
    /// <summary>
    /// Durable backing store for the SLT/DLT/BEL ledger layers. Layers keep
    /// their in-memory dictionaries as the working set but hydrate from and
    /// write through to this store, so state survives process restarts.
    /// When no store is registered (tests, hosts without a SQL connection)
    /// the layers run memory-only exactly as before.
    /// </summary>
    public interface ILedgerLayerStore
    {
        Task<LedgerLayerSnapshot> LoadSnapshotAsync(LedgerLayerType layer, CancellationToken ct = default);
        Task AppendEntriesAsync(LedgerLayerType layer, IEnumerable<LedgerEntry> entries, CancellationToken ct = default);
        Task UpdateEntriesAsync(LedgerLayerType layer, IEnumerable<LedgerEntry> entries, CancellationToken ct = default);
        Task UpsertBalanceAsync(LedgerLayerType layer, string accountId, string currency, decimal balance, CancellationToken ct = default);
        Task SaveBlockAsync(LedgerLayerType layer, PersistedBlock block, CancellationToken ct = default);
        Task SaveAnchorAsync(LedgerLayerType layer, PersistedAnchor anchor, CancellationToken ct = default);
        Task SaveContractAsync(LedgerLayerType layer, PersistedContract contract, CancellationToken ct = default);
        Task SaveHeadAsync(LedgerLayerType layer, long headNumber, string headHash, CancellationToken ct = default);
    }

    public class SqlLedgerLayerStore : ILedgerLayerStore
    {
        private static readonly JsonSerializerOptions JsonOptions = new(JsonSerializerDefaults.Web);
        private static readonly SemaphoreSlim SchemaGate = new(1, 1);
        private static bool _schemaEnsured;

        private readonly LedgerLayerDbContext _db;
        private readonly ILogger<SqlLedgerLayerStore> _logger;

        public SqlLedgerLayerStore(LedgerLayerDbContext db, ILogger<SqlLedgerLayerStore> logger)
        {
            _db = db;
            _logger = logger;
        }

        private async Task EnsureSchemaAsync(CancellationToken ct)
        {
            if (_schemaEnsured) return;
            await SchemaGate.WaitAsync(ct);
            try
            {
                if (_schemaEnsured) return;
                await _db.Database.MigrateAsync(ct);
                _schemaEnsured = true;
                _logger.LogInformation("LEDGER-LAYERS: schema ledger_layers ensured via EF migrations");
            }
            finally
            {
                SchemaGate.Release();
            }
        }

        private static string LayerName(LedgerLayerType layer) => layer.ToString();

        public async Task<LedgerLayerSnapshot> LoadSnapshotAsync(LedgerLayerType layer, CancellationToken ct = default)
        {
            await EnsureSchemaAsync(ct);
            var name = LayerName(layer);
            var snapshot = new LedgerLayerSnapshot();

            var entryRows = await _db.Entries.AsNoTracking()
                .Where(e => e.Layer == name)
                .OrderBy(e => e.CreatedAt)
                .ToListAsync(ct);
            snapshot.Entries = entryRows.Select(ToEntry).ToList();

            var balanceRows = await _db.Balances.AsNoTracking()
                .Where(b => b.Layer == name)
                .ToListAsync(ct);
            foreach (var b in balanceRows)
                snapshot.Balances[$"{b.AccountId}|{b.Currency}"] = b.Balance;

            var blockRows = await _db.Blocks.AsNoTracking()
                .Where(b => b.Layer == name)
                .OrderBy(b => b.BlockNumber)
                .ToListAsync(ct);
            foreach (var b in blockRows)
            {
                var entries = JsonSerializer.Deserialize<List<string>>(b.EntriesJson, JsonOptions) ?? new();
                var consensus = Enum.TryParse<ConsensusState>(b.ConsensusState, out var cs) ? cs : ConsensusState.PENDING;
                snapshot.Blocks.Add(new PersistedBlock
                {
                    BlockKey = b.BlockKey,
                    BlockNumber = b.BlockNumber,
                    PreviousHash = b.PreviousHash,
                    BlockHash = b.BlockHash,
                    MerkleRoot = b.MerkleRoot,
                    TransactionId = b.TransactionId,
                    Entries = entries,
                    ConsensusState = consensus,
                    Timestamp = b.Timestamp
                });
                if (!string.IsNullOrEmpty(b.TransactionId))
                    snapshot.ConsensusStates[b.TransactionId] = consensus;
            }

            var anchorRows = await _db.Anchors.AsNoTracking()
                .Where(a => a.Layer == name)
                .ToListAsync(ct);
            foreach (var a in anchorRows)
            {
                snapshot.Anchors.Add(new PersistedAnchor
                {
                    TransactionId = a.TransactionId,
                    DataHash = a.DataHash,
                    AnchorHash = a.AnchorHash,
                    ChainId = a.ChainId,
                    BlockNumber = a.BlockNumber,
                    Confirmations = a.Confirmations,
                    AnchoredAt = a.AnchoredAt,
                    CrossChainAnchors = JsonSerializer.Deserialize<Dictionary<string, string>>(a.CrossChainJson, JsonOptions) ?? new()
                });
            }

            var contractRows = await _db.Contracts.AsNoTracking()
                .Where(c => c.Layer == name)
                .ToListAsync(ct);
            foreach (var c in contractRows)
            {
                snapshot.Contracts.Add(new PersistedContract
                {
                    ContractAddress = c.ContractAddress,
                    ContractId = c.ContractId,
                    ContractType = c.ContractType,
                    Parameters = JsonSerializer.Deserialize<Dictionary<string, object>>(c.ParametersJson, JsonOptions) ?? new(),
                    ChainId = c.ChainId,
                    DeployedAt = c.DeployedAt,
                    Status = c.Status
                });
            }

            var head = await _db.Heads.AsNoTracking()
                .FirstOrDefaultAsync(h => h.Layer == name, ct);
            if (head != null)
            {
                snapshot.HeadNumber = head.HeadNumber;
                snapshot.HeadHash = head.HeadHash ?? string.Empty;
            }

            return snapshot;
        }

        public async Task AppendEntriesAsync(LedgerLayerType layer, IEnumerable<LedgerEntry> entries, CancellationToken ct = default)
        {
            await EnsureSchemaAsync(ct);
            var name = LayerName(layer);
            var now = DateTime.UtcNow;
            foreach (var e in entries)
            {
                _db.Entries.Add(new LedgerLayerEntryRow
                {
                    EntryId = e.EntryId,
                    Layer = name,
                    TransactionId = e.TransactionId,
                    KoreId = e.KoreId,
                    AccountId = e.AccountId,
                    VaultId = e.VaultId,
                    EntryType = e.EntryType.ToString(),
                    Amount = e.Amount,
                    Currency = e.Currency,
                    State = e.State.ToString(),
                    Description = e.Description ?? string.Empty,
                    CounterpartyAccountId = e.CounterpartyAccountId ?? string.Empty,
                    SourceLayer = e.SourceLayer.ToString(),
                    LickSignature = e.LickSignature ?? string.Empty,
                    LickVariant = e.LickVariant ?? string.Empty,
                    MetadataJson = JsonSerializer.Serialize(e.Metadata ?? new Dictionary<string, object>(), JsonOptions),
                    CreatedAt = e.CreatedAt == default ? now : e.CreatedAt,
                    UpdatedAt = e.UpdatedAt == default ? now : e.UpdatedAt
                });
            }
            await _db.SaveChangesAsync(ct);
        }

        public async Task UpdateEntriesAsync(LedgerLayerType layer, IEnumerable<LedgerEntry> entries, CancellationToken ct = default)
        {
            await EnsureSchemaAsync(ct);
            var name = LayerName(layer);
            var ids = entries.Select(e => e.EntryId).ToList();
            var rows = await _db.Entries
                .Where(e => e.Layer == name && ids.Contains(e.EntryId))
                .ToListAsync(ct);
            var byId = entries.ToDictionary(e => e.EntryId);
            var now = DateTime.UtcNow;
            foreach (var row in rows)
            {
                if (!byId.TryGetValue(row.EntryId, out var e)) continue;
                row.State = e.State.ToString();
                row.UpdatedAt = e.UpdatedAt == default ? now : e.UpdatedAt;
                row.MetadataJson = JsonSerializer.Serialize(e.Metadata ?? new Dictionary<string, object>(), JsonOptions);
            }
            await _db.SaveChangesAsync(ct);
        }

        public async Task UpsertBalanceAsync(LedgerLayerType layer, string accountId, string currency, decimal balance, CancellationToken ct = default)
        {
            await EnsureSchemaAsync(ct);
            var name = LayerName(layer);
            var row = await _db.Balances.FirstOrDefaultAsync(
                b => b.Layer == name && b.AccountId == accountId && b.Currency == currency, ct);
            if (row == null)
            {
                _db.Balances.Add(new LedgerLayerBalanceRow
                {
                    Layer = name,
                    AccountId = accountId,
                    Currency = currency,
                    Balance = balance,
                    UpdatedAt = DateTime.UtcNow
                });
            }
            else
            {
                row.Balance = balance;
                row.UpdatedAt = DateTime.UtcNow;
            }
            await _db.SaveChangesAsync(ct);
        }

        public async Task SaveBlockAsync(LedgerLayerType layer, PersistedBlock block, CancellationToken ct = default)
        {
            await EnsureSchemaAsync(ct);
            var name = LayerName(layer);
            var row = await _db.Blocks.FirstOrDefaultAsync(
                b => b.Layer == name && b.BlockKey == block.BlockKey, ct);
            if (row == null)
            {
                _db.Blocks.Add(ToBlockRow(name, block));
            }
            else
            {
                row.PreviousHash = block.PreviousHash;
                row.BlockHash = block.BlockHash;
                row.MerkleRoot = block.MerkleRoot;
                row.TransactionId = block.TransactionId;
                row.EntriesJson = JsonSerializer.Serialize(block.Entries, JsonOptions);
                row.ConsensusState = block.ConsensusState.ToString();
                row.Timestamp = block.Timestamp;
            }
            await _db.SaveChangesAsync(ct);
        }

        public async Task SaveAnchorAsync(LedgerLayerType layer, PersistedAnchor anchor, CancellationToken ct = default)
        {
            await EnsureSchemaAsync(ct);
            var name = LayerName(layer);
            var row = await _db.Anchors.FirstOrDefaultAsync(
                a => a.Layer == name && a.TransactionId == anchor.TransactionId, ct);
            if (row == null)
            {
                _db.Anchors.Add(new LedgerLayerAnchorRow
                {
                    Layer = name,
                    TransactionId = anchor.TransactionId,
                    DataHash = anchor.DataHash,
                    AnchorHash = anchor.AnchorHash,
                    ChainId = anchor.ChainId,
                    BlockNumber = anchor.BlockNumber,
                    Confirmations = anchor.Confirmations,
                    AnchoredAt = anchor.AnchoredAt,
                    CrossChainJson = JsonSerializer.Serialize(anchor.CrossChainAnchors, JsonOptions)
                });
            }
            else
            {
                row.DataHash = anchor.DataHash;
                row.AnchorHash = anchor.AnchorHash;
                row.ChainId = anchor.ChainId;
                row.BlockNumber = anchor.BlockNumber;
                row.Confirmations = anchor.Confirmations;
                row.AnchoredAt = anchor.AnchoredAt;
                row.CrossChainJson = JsonSerializer.Serialize(anchor.CrossChainAnchors, JsonOptions);
            }
            await _db.SaveChangesAsync(ct);
        }

        public async Task SaveContractAsync(LedgerLayerType layer, PersistedContract contract, CancellationToken ct = default)
        {
            await EnsureSchemaAsync(ct);
            var name = LayerName(layer);
            var row = await _db.Contracts.FirstOrDefaultAsync(
                c => c.Layer == name && c.ContractAddress == contract.ContractAddress, ct);
            if (row == null)
            {
                _db.Contracts.Add(new LedgerLayerContractRow
                {
                    Layer = name,
                    ContractAddress = contract.ContractAddress,
                    ContractId = contract.ContractId,
                    ContractType = contract.ContractType,
                    ParametersJson = JsonSerializer.Serialize(contract.Parameters, JsonOptions),
                    ChainId = contract.ChainId,
                    DeployedAt = contract.DeployedAt,
                    Status = contract.Status
                });
            }
            else
            {
                row.ContractId = contract.ContractId;
                row.ContractType = contract.ContractType;
                row.ParametersJson = JsonSerializer.Serialize(contract.Parameters, JsonOptions);
                row.ChainId = contract.ChainId;
                row.DeployedAt = contract.DeployedAt;
                row.Status = contract.Status;
            }
            await _db.SaveChangesAsync(ct);
        }

        public async Task SaveHeadAsync(LedgerLayerType layer, long headNumber, string headHash, CancellationToken ct = default)
        {
            await EnsureSchemaAsync(ct);
            var name = LayerName(layer);
            var row = await _db.Heads.FirstOrDefaultAsync(h => h.Layer == name, ct);
            if (row == null)
            {
                _db.Heads.Add(new LedgerLayerHeadRow
                {
                    Layer = name,
                    HeadNumber = headNumber,
                    HeadHash = headHash ?? string.Empty,
                    UpdatedAt = DateTime.UtcNow
                });
            }
            else
            {
                row.HeadNumber = headNumber;
                row.HeadHash = headHash ?? string.Empty;
                row.UpdatedAt = DateTime.UtcNow;
            }
            await _db.SaveChangesAsync(ct);
        }

        private static LedgerLayerBlockRow ToBlockRow(string layer, PersistedBlock block) => new()
        {
            Layer = layer,
            BlockKey = block.BlockKey,
            BlockNumber = block.BlockNumber,
            PreviousHash = block.PreviousHash,
            BlockHash = block.BlockHash,
            MerkleRoot = block.MerkleRoot,
            TransactionId = block.TransactionId,
            EntriesJson = JsonSerializer.Serialize(block.Entries, JsonOptions),
            ConsensusState = block.ConsensusState.ToString(),
            Timestamp = block.Timestamp
        };

        private static LedgerEntry ToEntry(LedgerLayerEntryRow r)
        {
            var metadata = new Dictionary<string, object>();
            try
            {
                var parsed = JsonSerializer.Deserialize<Dictionary<string, JsonElement>>(r.MetadataJson, JsonOptions);
                if (parsed != null)
                    foreach (var kv in parsed)
                        metadata[kv.Key] = kv.Value;
            }
            catch (JsonException)
            {
                // Corrupt metadata must not silently drop the entry; keep it empty.
            }

            return new LedgerEntry
            {
                EntryId = r.EntryId,
                TransactionId = r.TransactionId,
                KoreId = r.KoreId,
                AccountId = r.AccountId,
                VaultId = r.VaultId,
                EntryType = Enum.TryParse<LedgerEntryType>(r.EntryType, out var et) ? et : LedgerEntryType.Debit,
                Amount = r.Amount,
                Currency = r.Currency,
                State = Enum.TryParse<LedgerLayerState>(r.State, out var st) ? st : LedgerLayerState.INITIATED,
                Description = r.Description,
                CounterpartyAccountId = r.CounterpartyAccountId,
                SourceLayer = Enum.TryParse<LedgerLayerType>(r.SourceLayer, out var sl) ? sl : LedgerLayerType.SLT,
                LickSignature = r.LickSignature,
                LickVariant = r.LickVariant,
                Metadata = metadata,
                CreatedAt = r.CreatedAt,
                UpdatedAt = r.UpdatedAt
            };
        }
    }
}
