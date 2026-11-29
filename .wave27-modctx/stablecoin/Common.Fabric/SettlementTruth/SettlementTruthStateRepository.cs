using System;
using System.Collections.Generic;
using System.Linq;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using StackExchange.Redis;

namespace Common.Fabric.SettlementTruth
{
    public sealed class SettlementTruthDashboardCounters
    {
        public int RegulatorEscalationsIssued { get; set; }
        public int LegalNoticesSent { get; set; }
        public int TreasuryBypassActivations { get; set; }
    }

    public interface ISettlementTruthStateRepository
    {
        Task<TransactionSettlementState?> GetTransactionStateAsync(string koreId, CancellationToken ct = default);
        Task<List<TransactionSettlementState>> GetTransactionStatesAsync(CancellationToken ct = default);
        Task UpsertTransactionStateAsync(TransactionSettlementState state, CancellationToken ct = default);
        Task<DateTime?> GetSlaStartTimeAsync(string koreId, CancellationToken ct = default);
        Task EnsureSlaStartTimeAsync(string koreId, DateTime startTimeUtc, CancellationToken ct = default);
        Task<SettlementTruthDashboardCounters> GetDashboardCountersAsync(CancellationToken ct = default);
        Task IncrementRegulatorEscalationsAsync(CancellationToken ct = default);
        Task IncrementLegalNoticesAsync(CancellationToken ct = default);
        Task IncrementTreasuryBypassActivationsAsync(CancellationToken ct = default);
        Task AppendTreasuryBypassAsync(TreasuryBypassSummary summary, CancellationToken ct = default);
        Task<List<TreasuryBypassSummary>> GetTreasuryBypassesAsync(CancellationToken ct = default);
        Task AppendLegalIncidentAsync(LegalIncidentSummary incident, CancellationToken ct = default);
        Task<List<LegalIncidentSummary>> GetLegalIncidentsAsync(CancellationToken ct = default);
        Task<LedgerState> GetTruthLedgerStateAsync(string koreId, CancellationToken ct = default);
        Task SetTruthLedgerStateAsync(string koreId, LedgerState state, CancellationToken ct = default);
        Task<LedgerState> GetBankLedgerStateAsync(string koreId, string bankCode, CancellationToken ct = default);
        Task SetBankLedgerStateAsync(string koreId, string bankCode, LedgerState state, CancellationToken ct = default);
        Task<Dictionary<string, LedgerState>> GetAllBankLedgerStatesAsync(CancellationToken ct = default);
        Task AppendLedgerTransitionAsync(string koreId, LedgerStateTransition transition, CancellationToken ct = default);
        Task<NodeDeskState?> GetNodeDeskStateAsync(string koreId, CancellationToken ct = default);
        Task SetNodeDeskStateAsync(NodeDeskState state, CancellationToken ct = default);
        Task<LedgerTransaction?> GetLedgerTransactionAsync(string koreId, CancellationToken ct = default);
        Task SetLedgerTransactionAsync(LedgerTransaction transaction, CancellationToken ct = default);
    }

    public class RedisSettlementTruthStateRepository : ISettlementTruthStateRepository
    {
        private readonly IConnectionMultiplexer _redis;
        private readonly ILogger<RedisSettlementTruthStateRepository> _logger;
        private static readonly JsonSerializerOptions JsonOptions = new(JsonSerializerDefaults.Web);
        private const string Prefix = "settlement-truth";

        public RedisSettlementTruthStateRepository(
            IConnectionMultiplexer redis,
            ILogger<RedisSettlementTruthStateRepository> logger)
        {
            _redis = redis ?? throw new ArgumentNullException(nameof(redis));
            _logger = logger ?? throw new ArgumentNullException(nameof(logger));
        }

        public async Task<TransactionSettlementState?> GetTransactionStateAsync(string koreId, CancellationToken ct = default)
        {
            var json = await Db().StringGetAsync(TransactionStateKey(koreId));
            return Deserialize<TransactionSettlementState>(json);
        }

        public async Task<List<TransactionSettlementState>> GetTransactionStatesAsync(CancellationToken ct = default)
        {
            var members = await Db().SetMembersAsync(TransactionIndexKey());
            var results = new List<TransactionSettlementState>(members.Length);
            foreach (var member in members)
            {
                var state = await GetTransactionStateAsync(member.ToString(), ct);
                if (state != null)
                {
                    results.Add(state);
                }
            }

            return results;
        }

        public async Task UpsertTransactionStateAsync(TransactionSettlementState state, CancellationToken ct = default)
        {
            var db = Db();
            await db.StringSetAsync(TransactionStateKey(state.KoreId), Serialize(state));
            await db.SetAddAsync(TransactionIndexKey(), state.KoreId);
        }

        public async Task<DateTime?> GetSlaStartTimeAsync(string koreId, CancellationToken ct = default)
        {
            var json = await Db().StringGetAsync(SlaStartKey(koreId));
            return Deserialize<DateTime?>(json);
        }

        public Task EnsureSlaStartTimeAsync(string koreId, DateTime startTimeUtc, CancellationToken ct = default)
        {
            return Db().StringSetAsync(
                SlaStartKey(koreId),
                Serialize(startTimeUtc),
                when: When.NotExists);
        }

        public async Task<SettlementTruthDashboardCounters> GetDashboardCountersAsync(CancellationToken ct = default)
        {
            var db = Db();
            var entries = await db.HashGetAllAsync(CountersKey());
            var counters = new SettlementTruthDashboardCounters();

            foreach (var entry in entries)
            {
                var value = (int)entry.Value;
                switch (entry.Name.ToString())
                {
                    case nameof(SettlementTruthDashboardCounters.RegulatorEscalationsIssued):
                        counters.RegulatorEscalationsIssued = value;
                        break;
                    case nameof(SettlementTruthDashboardCounters.LegalNoticesSent):
                        counters.LegalNoticesSent = value;
                        break;
                    case nameof(SettlementTruthDashboardCounters.TreasuryBypassActivations):
                        counters.TreasuryBypassActivations = value;
                        break;
                }
            }

            return counters;
        }

        public Task IncrementRegulatorEscalationsAsync(CancellationToken ct = default)
        {
            return Db().HashIncrementAsync(CountersKey(), nameof(SettlementTruthDashboardCounters.RegulatorEscalationsIssued));
        }

        public Task IncrementLegalNoticesAsync(CancellationToken ct = default)
        {
            return Db().HashIncrementAsync(CountersKey(), nameof(SettlementTruthDashboardCounters.LegalNoticesSent));
        }

        public Task IncrementTreasuryBypassActivationsAsync(CancellationToken ct = default)
        {
            return Db().HashIncrementAsync(CountersKey(), nameof(SettlementTruthDashboardCounters.TreasuryBypassActivations));
        }

        public async Task AppendTreasuryBypassAsync(TreasuryBypassSummary summary, CancellationToken ct = default)
        {
            var items = await GetTreasuryBypassesAsync(ct);
            items.Add(summary);
            await Db().StringSetAsync(TreasuryBypassesKey(), Serialize(items));
        }

        public async Task<List<TreasuryBypassSummary>> GetTreasuryBypassesAsync(CancellationToken ct = default)
        {
            var json = await Db().StringGetAsync(TreasuryBypassesKey());
            return Deserialize<List<TreasuryBypassSummary>>(json) ?? new List<TreasuryBypassSummary>();
        }

        public async Task AppendLegalIncidentAsync(LegalIncidentSummary incident, CancellationToken ct = default)
        {
            var items = await GetLegalIncidentsAsync(ct);
            items.Add(incident);
            await Db().StringSetAsync(LegalIncidentsKey(), Serialize(items));
        }

        public async Task<List<LegalIncidentSummary>> GetLegalIncidentsAsync(CancellationToken ct = default)
        {
            var json = await Db().StringGetAsync(LegalIncidentsKey());
            return Deserialize<List<LegalIncidentSummary>>(json) ?? new List<LegalIncidentSummary>();
        }

        public async Task<LedgerState> GetTruthLedgerStateAsync(string koreId, CancellationToken ct = default)
        {
            var json = await Db().StringGetAsync(TruthLedgerStateKey(koreId));
            return Deserialize<LedgerState?>(json) ?? LedgerState.UNKNOWN;
        }

        public async Task SetTruthLedgerStateAsync(string koreId, LedgerState state, CancellationToken ct = default)
        {
            var db = Db();
            await db.StringSetAsync(TruthLedgerStateKey(koreId), Serialize(state));
            await db.SetAddAsync(TruthLedgerIndexKey(), koreId);
        }

        public async Task<LedgerState> GetBankLedgerStateAsync(string koreId, string bankCode, CancellationToken ct = default)
        {
            var json = await Db().StringGetAsync(BankLedgerStateKey(koreId, bankCode));
            return Deserialize<LedgerState?>(json) ?? LedgerState.UNKNOWN;
        }

        public async Task SetBankLedgerStateAsync(string koreId, string bankCode, LedgerState state, CancellationToken ct = default)
        {
            var db = Db();
            var compositeKey = BankIndexMember(koreId, bankCode);
            await db.StringSetAsync(BankLedgerStateKey(koreId, bankCode), Serialize(state));
            await db.SetAddAsync(BankLedgerIndexKey(), compositeKey);
        }

        public async Task<Dictionary<string, LedgerState>> GetAllBankLedgerStatesAsync(CancellationToken ct = default)
        {
            var members = await Db().SetMembersAsync(BankLedgerIndexKey());
            var states = new Dictionary<string, LedgerState>(StringComparer.OrdinalIgnoreCase);
            foreach (var member in members)
            {
                var composite = member.ToString();
                var parts = composite.Split(':', 2);
                if (parts.Length != 2)
                {
                    continue;
                }

                states[composite] = await GetBankLedgerStateAsync(parts[0], parts[1], ct);
            }

            return states;
        }

        public async Task AppendLedgerTransitionAsync(string koreId, LedgerStateTransition transition, CancellationToken ct = default)
        {
            var key = TransitionHistoryKey(koreId);
            var json = await Db().StringGetAsync(key);
            var items = Deserialize<List<LedgerStateTransition>>(json) ?? new List<LedgerStateTransition>();
            items.Add(transition);
            await Db().StringSetAsync(key, Serialize(items));
        }

        public async Task<NodeDeskState?> GetNodeDeskStateAsync(string koreId, CancellationToken ct = default)
        {
            var json = await Db().StringGetAsync(NodeDeskStateKey(koreId));
            return Deserialize<NodeDeskState>(json);
        }

        public Task SetNodeDeskStateAsync(NodeDeskState state, CancellationToken ct = default)
        {
            return Db().StringSetAsync(NodeDeskStateKey(state.KoreId), Serialize(state));
        }

        public async Task<LedgerTransaction?> GetLedgerTransactionAsync(string koreId, CancellationToken ct = default)
        {
            var json = await Db().StringGetAsync(LedgerTransactionKey(koreId));
            return Deserialize<LedgerTransaction>(json);
        }

        public Task SetLedgerTransactionAsync(LedgerTransaction transaction, CancellationToken ct = default)
        {
            return Db().StringSetAsync(LedgerTransactionKey(transaction.KoreId), Serialize(transaction));
        }

        private IDatabase Db() => _redis.GetDatabase();

        private static string Serialize<T>(T value) => JsonSerializer.Serialize(value, JsonOptions);

        private static T? Deserialize<T>(RedisValue value)
        {
            if (value.IsNullOrEmpty)
            {
                return default;
            }

            return JsonSerializer.Deserialize<T>(value.ToString(), JsonOptions);
        }

        private static string TransactionStateKey(string koreId) => $"{Prefix}:dashboard:tx:{koreId}";
        private static string TransactionIndexKey() => $"{Prefix}:dashboard:tx:index";
        private static string SlaStartKey(string koreId) => $"{Prefix}:dashboard:sla:{koreId}";
        private static string CountersKey() => $"{Prefix}:dashboard:counters";
        private static string TreasuryBypassesKey() => $"{Prefix}:dashboard:treasury-bypasses";
        private static string LegalIncidentsKey() => $"{Prefix}:dashboard:legal-incidents";
        private static string TruthLedgerStateKey(string koreId) => $"{Prefix}:sentinel:truth:{koreId}";
        private static string TruthLedgerIndexKey() => $"{Prefix}:sentinel:truth:index";
        private static string BankLedgerStateKey(string koreId, string bankCode) => $"{Prefix}:sentinel:bank:{koreId}:{bankCode}";
        private static string BankLedgerIndexKey() => $"{Prefix}:sentinel:bank:index";
        private static string TransitionHistoryKey(string koreId) => $"{Prefix}:sentinel:history:{koreId}";
        private static string NodeDeskStateKey(string koreId) => $"{Prefix}:node-desk:{koreId}";
        private static string LedgerTransactionKey(string koreId) => $"{Prefix}:credit-debit:{koreId}";
        private static string BankIndexMember(string koreId, string bankCode) => $"{koreId}:{bankCode}";
    }
}