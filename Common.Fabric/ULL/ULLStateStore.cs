using System;
using System.Collections.Generic;
using System.Globalization;
using System.Linq;
using System.Text.Json;
using System.Threading.Tasks;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;
using StackExchange.Redis;

namespace Common.Fabric.ULL
{
    /// <summary>
    /// Raised when the ULL durable store cannot be reached. ULL fails closed: callers surface
    /// UNAVAILABLE rather than reporting empty or default state as if it were real.
    /// </summary>
    public sealed class ULLStateUnavailableException : Exception
    {
        public ULLStateUnavailableException(string message, Exception? inner = null) : base(message, inner) { }
    }

    public sealed class ULLPosition
    {
        public string InstitutionId { get; set; } = string.Empty;
        public string Currency { get; set; } = string.Empty;
        public decimal NetPosition { get; set; }
        public decimal TotalCredits { get; set; }
        public decimal TotalDebits { get; set; }
        public long EntryCount { get; set; }
        public string LastTrn { get; set; } = string.Empty;
        public DateTime? LastAppliedAt { get; set; }
    }

    public sealed class ULLAccountPosition
    {
        public string InstitutionId { get; set; } = string.Empty;
        public string AccountId { get; set; } = string.Empty;
        public string Currency { get; set; } = string.Empty;
        public decimal Balance { get; set; }
    }

    public sealed class ULLInstitution
    {
        public string InstitutionId { get; set; } = string.Empty;
        public string Bic { get; set; } = string.Empty;
        public string Name { get; set; } = string.Empty;
        public string Region { get; set; } = string.Empty;
        public string Jurisdiction { get; set; } = string.Empty;
        public string Type { get; set; } = "BANK";
        public DateTime FirstSeenAt { get; set; }
    }

    public sealed class ULLJournalEntry
    {
        public string Trn { get; set; } = string.Empty;
        public string TransactionId { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string DebtorBank { get; set; } = string.Empty;
        public string CreditorBank { get; set; } = string.Empty;
        public string DebitAccountId { get; set; } = string.Empty;
        public string CreditAccountId { get; set; } = string.Empty;
        public string Source { get; set; } = string.Empty;
        public DateTime AppliedAt { get; set; }
    }

    public sealed class ULLValidatorRecord
    {
        public string ValidatorId { get; set; } = string.Empty;
        public string Region { get; set; } = string.Empty;
        public string Endpoint { get; set; } = string.Empty;
        public string Tier { get; set; } = string.Empty;
        public string Kind { get; set; } = "SELF";
        public List<string> Capabilities { get; set; } = new();
        public string ComplianceLevel { get; set; } = string.Empty;
        public DateTime RegisteredAt { get; set; }
        public DateTime? LastProbeAt { get; set; }
        public int? LastProbeStatus { get; set; }
        public double? LastProbeLatencyMs { get; set; }
        public string LastProbeDetail { get; set; } = string.Empty;
    }

    public sealed class ULLBankingConnection
    {
        public string BankId { get; set; } = string.Empty;
        public string Bic { get; set; } = string.Empty;
        public string Channel { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public bool EndpointConfigured { get; set; }
        public List<string> UnmetRequirements { get; set; } = new();
        public string Provenance { get; set; } = string.Empty;
        public DateTime ObservedAt { get; set; }
    }

    public sealed class ULLCbdcConnection
    {
        public string CentralBankId { get; set; } = string.Empty;
        public string CBDCType { get; set; } = string.Empty;
        public string ApiEndpoint { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public int? LastProbeStatus { get; set; }
        public DateTime ConnectedAt { get; set; }
        public DateTime? LastProbeAt { get; set; }
    }

    public sealed class ULLCircuitBreakerState
    {
        public string Jurisdiction { get; set; } = string.Empty;
        public string TriggerType { get; set; } = string.Empty;
        public List<string> AffectedSystems { get; set; } = new();
        public DateTime TriggeredAt { get; set; }
        public DateTime? AutoRecoverAt { get; set; }
        public string TriggeredBy { get; set; } = string.Empty;
    }

    public sealed class ULLIngestionStats
    {
        public long EntriesApplied { get; set; }
        public long DuplicatesSkipped { get; set; }
        public long EntriesRejected { get; set; }
        public DateTime? LastAppliedAt { get; set; }
        public string LastTrn { get; set; } = string.Empty;
        public long AppliedLastMinute { get; set; }
        public long AppliedLastHour { get; set; }
    }

    public enum ULLApplyOutcome { Applied, Duplicate }

    public interface IULLStateStore
    {
        bool IsAvailable { get; }
        Task PingAsync();
        Task<ULLApplyOutcome> ApplyLedgerEntryAsync(ULLJournalEntry entry);
        Task RecordRejectionAsync(string reason);
        Task<IReadOnlyList<ULLInstitution>> GetInstitutionsAsync();
        Task<ULLInstitution?> GetInstitutionAsync(string institutionId);
        Task UpsertInstitutionAsync(ULLInstitution institution);
        Task<IReadOnlyList<ULLPosition>> GetPositionsAsync(string? institutionId = null);
        Task<IReadOnlyList<ULLAccountPosition>> GetAccountPositionsAsync(string institutionId);
        Task<decimal?> GetAccountBalanceAsync(string accountId, string currency);
        Task<IReadOnlyList<ULLJournalEntry>> GetJournalAsync(int limit);
        Task<ULLIngestionStats> GetIngestionStatsAsync();
        Task UpsertValidatorAsync(ULLValidatorRecord validator);
        Task RemoveValidatorAsync(string validatorId);
        Task<IReadOnlyList<ULLValidatorRecord>> GetValidatorsAsync();
        Task HeartbeatValidatorAsync(string validatorId, TimeSpan ttl);
        Task<bool> IsValidatorAliveAsync(string validatorId);
        Task UpsertBankingConnectionAsync(ULLBankingConnection connection);
        Task<IReadOnlyList<ULLBankingConnection>> GetBankingConnectionsAsync();
        Task UpsertCbdcConnectionAsync(ULLCbdcConnection connection);
        Task<IReadOnlyList<ULLCbdcConnection>> GetCbdcConnectionsAsync();
        Task SetCircuitBreakerAsync(ULLCircuitBreakerState state);
        Task ClearCircuitBreakerAsync(string jurisdiction);
        Task<IReadOnlyList<ULLCircuitBreakerState>> GetCircuitBreakersAsync();
        Task AppendGovernanceRecordAsync(string ledger, string operationId, string payloadJson);
        Task<long> IncrementRequestCounterAsync(bool error);
        Task<(long Requests, long Errors)> GetRequestCountersAsync();
    }

    /// <summary>
    /// Redis-backed durable state for the Universal Liquidity Ledger. All ULL replicas share
    /// this state, so positions, validators and connections survive restarts and agree across
    /// pods. Amounts are stored as fixed-point integers (scale 10^4) so no floating point ever
    /// touches a balance. Ledger application is atomic and idempotent per TRN (Lua script).
    /// </summary>
    public sealed class RedisULLStateStore : IULLStateStore
    {
        private const long Scale = 10_000;
        private const string P = "ull:";
        private static readonly TimeSpan TrnRetention = TimeSpan.FromDays(400);
        private const int JournalMaxLength = 200_000;

        private static readonly JsonSerializerOptions Json = new(JsonSerializerDefaults.Web);

        // KEYS[1]=trn marker, KEYS[2]=institution set, KEYS[3]=debtor pos, KEYS[4]=creditor pos,
        // KEYS[5]=debtor acct, KEYS[6]=creditor acct, KEYS[7]=debtor ccy set, KEYS[8]=creditor ccy set,
        // KEYS[9]=stats, KEYS[10]=journal stream, KEYS[11]=minute bucket, KEYS[12]=hour bucket,
        // KEYS[13]=debtor acct index, KEYS[14]=creditor acct index, KEYS[15]=account balance index
        // ARGV: 1 amountScaled, 2 trn, 3 debtor, 4 creditor, 5 ccy, 6 nowIso, 7 retentionSec,
        //       8 journalJson, 9 journalMax, 10 debitAcct, 11 creditAcct
        private const string ApplyScript = @"
if redis.call('SET', KEYS[1], ARGV[6], 'NX', 'EX', ARGV[7]) == false then
  redis.call('HINCRBY', KEYS[9], 'duplicates', 1)
  return 0
end
local amt = tonumber(ARGV[1])
redis.call('SADD', KEYS[2], ARGV[3], ARGV[4])
redis.call('HINCRBY', KEYS[3], 'net', -amt)
redis.call('HINCRBY', KEYS[3], 'debits', amt)
redis.call('HINCRBY', KEYS[3], 'entries', 1)
redis.call('HSET', KEYS[3], 'lastTrn', ARGV[2], 'lastAt', ARGV[6])
redis.call('HINCRBY', KEYS[4], 'net', amt)
redis.call('HINCRBY', KEYS[4], 'credits', amt)
redis.call('HINCRBY', KEYS[4], 'entries', 1)
redis.call('HSET', KEYS[4], 'lastTrn', ARGV[2], 'lastAt', ARGV[6])
redis.call('HINCRBY', KEYS[5], ARGV[10], -amt)
redis.call('HINCRBY', KEYS[6], ARGV[11], amt)
redis.call('HINCRBY', KEYS[15], ARGV[10] .. '|' .. ARGV[5], -amt)
redis.call('HINCRBY', KEYS[15], ARGV[11] .. '|' .. ARGV[5], amt)
redis.call('SADD', KEYS[7], ARGV[5])
redis.call('SADD', KEYS[8], ARGV[5])
redis.call('SADD', KEYS[13], ARGV[5])
redis.call('SADD', KEYS[14], ARGV[5])
redis.call('HINCRBY', KEYS[9], 'applied', 1)
redis.call('HSET', KEYS[9], 'lastTrn', ARGV[2], 'lastAt', ARGV[6])
redis.call('XADD', KEYS[10], 'MAXLEN', '~', ARGV[9], '*', 'entry', ARGV[8])
redis.call('INCR', KEYS[11])
redis.call('EXPIRE', KEYS[11], 7200)
redis.call('INCR', KEYS[12])
redis.call('EXPIRE', KEYS[12], 172800)
return 1
";

        private readonly ILogger<RedisULLStateStore> _logger;
        private readonly Lazy<ConnectionMultiplexer?> _redis;
        private readonly string _connectionString;

        public RedisULLStateStore(IConfiguration configuration, ILogger<RedisULLStateStore> logger)
        {
            _logger = logger;
            _connectionString = new[]
            {
                configuration["ULL:Redis:ConnectionString"],
                configuration.GetConnectionString("Redis"),
                configuration["REDIS_CONNECTION_STRING"],
                Environment.GetEnvironmentVariable("REDIS_CONNECTION_STRING")
            }.FirstOrDefault(s => !string.IsNullOrWhiteSpace(s)) ?? string.Empty;

            _redis = new Lazy<ConnectionMultiplexer?>(() =>
            {
                if (string.IsNullOrWhiteSpace(_connectionString))
                {
                    _logger.LogError("ULL: no Redis connection string configured (ULL:Redis:ConnectionString / ConnectionStrings:Redis / REDIS_CONNECTION_STRING) — ULL state is UNAVAILABLE");
                    return null;
                }
                try
                {
                    var options = ConfigurationOptions.Parse(_connectionString);
                    options.AbortOnConnectFail = false;
                    options.ConnectRetry = 5;
                    options.ConnectTimeout = 10_000;
                    options.SyncTimeout = 10_000;
                    options.ClientName = "korenet-ull";
                    var mux = ConnectionMultiplexer.Connect(options);
                    _logger.LogInformation("ULL: Redis state store connected (endpoints={Endpoints})", string.Join(",", mux.GetEndPoints().Select(e => e.ToString())));
                    return mux;
                }
                catch (Exception ex)
                {
                    _logger.LogError(ex, "ULL: Redis connection failed — ULL state is UNAVAILABLE");
                    return null;
                }
            });
        }

        public bool IsAvailable => _redis.Value?.IsConnected == true;

        private IDatabase Db()
        {
            var mux = _redis.Value;
            if (mux == null || !mux.IsConnected)
                throw new ULLStateUnavailableException("ULL durable state (Redis) is not connected");
            return mux.GetDatabase();
        }

        public async Task PingAsync() => await Db().PingAsync();

        private static long ToScaled(decimal amount) => (long)decimal.Round(amount * Scale, 0, MidpointRounding.ToEven);
        private static decimal FromScaled(RedisValue v) => v.HasValue && long.TryParse(v.ToString(), out var l) ? (decimal)l / Scale : 0m;
        private static string Norm(string s) => (s ?? string.Empty).Trim().ToLowerInvariant();
        private static string Ccy(string s) => (s ?? string.Empty).Trim().ToUpperInvariant();

        public async Task<ULLApplyOutcome> ApplyLedgerEntryAsync(ULLJournalEntry entry)
        {
            var db = Db();
            var debtor = Norm(entry.DebtorBank);
            var creditor = Norm(entry.CreditorBank);
            var ccy = Ccy(entry.Currency);
            var now = DateTime.UtcNow;
            entry.AppliedAt = now;
            var nowIso = now.ToString("O", CultureInfo.InvariantCulture);

            var keys = new RedisKey[]
            {
                $"{P}trn:{entry.Trn}",
                $"{P}institutions",
                $"{P}pos:{debtor}:{ccy}",
                $"{P}pos:{creditor}:{ccy}",
                $"{P}acct:{debtor}:{ccy}",
                $"{P}acct:{creditor}:{ccy}",
                $"{P}inst:{debtor}:ccy",
                $"{P}inst:{creditor}:ccy",
                $"{P}stats:ingestion",
                $"{P}journal",
                $"{P}rate:m:{now:yyyyMMddHHmm}",
                $"{P}rate:h:{now:yyyyMMddHH}",
                $"{P}inst:{debtor}:acctccy",
                $"{P}inst:{creditor}:acctccy",
                $"{P}acctbal"
            };
            var args = new RedisValue[]
            {
                ToScaled(entry.Amount),
                entry.Trn,
                debtor,
                creditor,
                ccy,
                nowIso,
                (long)TrnRetention.TotalSeconds,
                JsonSerializer.Serialize(entry, Json),
                JournalMaxLength,
                entry.DebitAccountId ?? string.Empty,
                entry.CreditAccountId ?? string.Empty
            };

            var result = (long)await db.ScriptEvaluateAsync(ApplyScript, keys, args);
            return result == 1 ? ULLApplyOutcome.Applied : ULLApplyOutcome.Duplicate;
        }

        public async Task RecordRejectionAsync(string reason)
        {
            var db = Db();
            await db.HashIncrementAsync($"{P}stats:ingestion", "rejected");
            await db.HashSetAsync($"{P}stats:ingestion", "lastRejection", $"{DateTime.UtcNow:O} {reason}");
        }

        public async Task<IReadOnlyList<ULLInstitution>> GetInstitutionsAsync()
        {
            var db = Db();
            var ids = await db.SetMembersAsync($"{P}institutions");
            var list = new List<ULLInstitution>();
            foreach (var id in ids.Select(i => i.ToString()).Where(i => !string.IsNullOrEmpty(i)).OrderBy(i => i))
                list.Add(await GetInstitutionAsync(id) ?? new ULLInstitution { InstitutionId = id });
            return list;
        }

        public async Task<ULLInstitution?> GetInstitutionAsync(string institutionId)
        {
            var raw = await Db().StringGetAsync($"{P}instmeta:{Norm(institutionId)}");
            return raw.HasValue ? JsonSerializer.Deserialize<ULLInstitution>(raw.ToString(), Json) : null;
        }

        public async Task UpsertInstitutionAsync(ULLInstitution institution)
        {
            var db = Db();
            var id = Norm(institution.InstitutionId);
            institution.InstitutionId = id;
            var existing = await GetInstitutionAsync(id);
            if (existing != null && existing.FirstSeenAt != default)
                institution.FirstSeenAt = existing.FirstSeenAt;
            if (institution.FirstSeenAt == default)
                institution.FirstSeenAt = DateTime.UtcNow;
            await db.StringSetAsync($"{P}instmeta:{id}", JsonSerializer.Serialize(institution, Json));
        }

        public async Task<IReadOnlyList<ULLPosition>> GetPositionsAsync(string? institutionId = null)
        {
            var db = Db();
            IEnumerable<string> ids = institutionId != null
                ? new[] { Norm(institutionId) }
                : (await db.SetMembersAsync($"{P}institutions")).Select(v => v.ToString());

            var positions = new List<ULLPosition>();
            foreach (var id in ids.Where(i => !string.IsNullOrEmpty(i)))
            {
                foreach (var ccy in (await db.SetMembersAsync($"{P}inst:{id}:ccy")).Select(v => v.ToString()))
                {
                    var h = (await db.HashGetAllAsync($"{P}pos:{id}:{ccy}")).ToDictionary(e => e.Name.ToString(), e => e.Value);
                    positions.Add(new ULLPosition
                    {
                        InstitutionId = id,
                        Currency = ccy,
                        NetPosition = FromScaled(h.GetValueOrDefault("net")),
                        TotalCredits = FromScaled(h.GetValueOrDefault("credits")),
                        TotalDebits = FromScaled(h.GetValueOrDefault("debits")),
                        EntryCount = h.TryGetValue("entries", out var e) && long.TryParse(e.ToString(), out var n) ? n : 0,
                        LastTrn = h.TryGetValue("lastTrn", out var t) ? t.ToString() : string.Empty,
                        LastAppliedAt = h.TryGetValue("lastAt", out var a) && DateTime.TryParse(a.ToString(), CultureInfo.InvariantCulture, DateTimeStyles.RoundtripKind, out var at) ? at : null
                    });
                }
            }
            return positions;
        }

        public async Task<IReadOnlyList<ULLAccountPosition>> GetAccountPositionsAsync(string institutionId)
        {
            var db = Db();
            var id = Norm(institutionId);
            var list = new List<ULLAccountPosition>();
            foreach (var ccy in (await db.SetMembersAsync($"{P}inst:{id}:acctccy")).Select(v => v.ToString()))
            {
                foreach (var e in await db.HashGetAllAsync($"{P}acct:{id}:{ccy}"))
                {
                    list.Add(new ULLAccountPosition { InstitutionId = id, AccountId = e.Name.ToString(), Currency = ccy, Balance = FromScaled(e.Value) });
                }
            }
            return list;
        }

        public async Task<decimal?> GetAccountBalanceAsync(string accountId, string currency)
        {
            var v = await Db().HashGetAsync($"{P}acctbal", $"{accountId}|{Ccy(currency)}");
            return v.HasValue ? FromScaled(v) : null;
        }

        public async Task<IReadOnlyList<ULLJournalEntry>> GetJournalAsync(int limit)
        {
            var entries = await Db().StreamRangeAsync($"{P}journal", "-", "+", Math.Clamp(limit, 1, 1000), Order.Descending);
            return entries
                .Select(e => e.Values.FirstOrDefault(v => v.Name == "entry").Value)
                .Where(v => v.HasValue)
                .Select(v => JsonSerializer.Deserialize<ULLJournalEntry>(v.ToString(), Json)!)
                .ToList();
        }

        public async Task<ULLIngestionStats> GetIngestionStatsAsync()
        {
            var db = Db();
            var h = (await db.HashGetAllAsync($"{P}stats:ingestion")).ToDictionary(e => e.Name.ToString(), e => e.Value);
            long L(string k) => h.TryGetValue(k, out var v) && long.TryParse(v.ToString(), out var n) ? n : 0;
            var now = DateTime.UtcNow;
            var minute = await db.StringGetAsync($"{P}rate:m:{now.AddMinutes(-1):yyyyMMddHHmm}");
            long hour = 0;
            for (var i = 0; i < 60; i++)
            {
                var v = await db.StringGetAsync($"{P}rate:m:{now.AddMinutes(-i):yyyyMMddHHmm}");
                if (v.HasValue && long.TryParse(v.ToString(), out var n)) hour += n;
            }
            return new ULLIngestionStats
            {
                EntriesApplied = L("applied"),
                DuplicatesSkipped = L("duplicates"),
                EntriesRejected = L("rejected"),
                LastTrn = h.TryGetValue("lastTrn", out var t) ? t.ToString() : string.Empty,
                LastAppliedAt = h.TryGetValue("lastAt", out var a) && DateTime.TryParse(a.ToString(), CultureInfo.InvariantCulture, DateTimeStyles.RoundtripKind, out var at) ? at : null,
                AppliedLastMinute = minute.HasValue && long.TryParse(minute.ToString(), out var m) ? m : 0,
                AppliedLastHour = hour
            };
        }

        public Task UpsertValidatorAsync(ULLValidatorRecord validator) =>
            Db().HashSetAsync($"{P}validators", validator.ValidatorId, JsonSerializer.Serialize(validator, Json));

        public async Task RemoveValidatorAsync(string validatorId)
        {
            var db = Db();
            await db.HashDeleteAsync($"{P}validators", validatorId);
            await db.KeyDeleteAsync($"{P}validator:hb:{validatorId}");
        }

        public async Task<IReadOnlyList<ULLValidatorRecord>> GetValidatorsAsync() =>
            (await Db().HashGetAllAsync($"{P}validators"))
                .Select(e => JsonSerializer.Deserialize<ULLValidatorRecord>(e.Value.ToString(), Json)!)
                .OrderBy(v => v.Region).ThenBy(v => v.ValidatorId)
                .ToList();

        public Task HeartbeatValidatorAsync(string validatorId, TimeSpan ttl) =>
            Db().StringSetAsync($"{P}validator:hb:{validatorId}", DateTime.UtcNow.ToString("O"), ttl);

        public Task<bool> IsValidatorAliveAsync(string validatorId) =>
            Db().KeyExistsAsync($"{P}validator:hb:{validatorId}");

        public Task UpsertBankingConnectionAsync(ULLBankingConnection connection) =>
            Db().HashSetAsync($"{P}banking", Norm(connection.BankId), JsonSerializer.Serialize(connection, Json));

        public async Task<IReadOnlyList<ULLBankingConnection>> GetBankingConnectionsAsync() =>
            (await Db().HashGetAllAsync($"{P}banking"))
                .Select(e => JsonSerializer.Deserialize<ULLBankingConnection>(e.Value.ToString(), Json)!)
                .OrderBy(c => c.BankId)
                .ToList();

        public Task UpsertCbdcConnectionAsync(ULLCbdcConnection connection) =>
            Db().HashSetAsync($"{P}cbdc", Norm(connection.CentralBankId), JsonSerializer.Serialize(connection, Json));

        public async Task<IReadOnlyList<ULLCbdcConnection>> GetCbdcConnectionsAsync() =>
            (await Db().HashGetAllAsync($"{P}cbdc"))
                .Select(e => JsonSerializer.Deserialize<ULLCbdcConnection>(e.Value.ToString(), Json)!)
                .ToList();

        public Task SetCircuitBreakerAsync(ULLCircuitBreakerState state) =>
            Db().HashSetAsync($"{P}circuitbreakers", Norm(state.Jurisdiction), JsonSerializer.Serialize(state, Json));

        public Task ClearCircuitBreakerAsync(string jurisdiction) =>
            Db().HashDeleteAsync($"{P}circuitbreakers", Norm(jurisdiction));

        public async Task<IReadOnlyList<ULLCircuitBreakerState>> GetCircuitBreakersAsync()
        {
            var db = Db();
            var now = DateTime.UtcNow;
            var list = new List<ULLCircuitBreakerState>();
            foreach (var e in await db.HashGetAllAsync($"{P}circuitbreakers"))
            {
                var s = JsonSerializer.Deserialize<ULLCircuitBreakerState>(e.Value.ToString(), Json)!;
                if (s.AutoRecoverAt.HasValue && s.AutoRecoverAt.Value <= now)
                {
                    await db.HashDeleteAsync($"{P}circuitbreakers", e.Name);
                    continue;
                }
                list.Add(s);
            }
            return list;
        }

        public Task AppendGovernanceRecordAsync(string ledger, string operationId, string payloadJson) =>
            Db().StreamAddAsync($"{P}ledger:{Norm(ledger)}", new[]
            {
                new NameValueEntry("operationId", operationId),
                new NameValueEntry("payload", payloadJson),
                new NameValueEntry("recordedAt", DateTime.UtcNow.ToString("O"))
            }, maxLength: JournalMaxLength, useApproximateMaxLength: true);

        public async Task<long> IncrementRequestCounterAsync(bool error)
        {
            var db = Db();
            if (error) await db.HashIncrementAsync($"{P}stats:requests", "errors");
            return await db.HashIncrementAsync($"{P}stats:requests", "requests");
        }

        public async Task<(long Requests, long Errors)> GetRequestCountersAsync()
        {
            var h = (await Db().HashGetAllAsync($"{P}stats:requests")).ToDictionary(e => e.Name.ToString(), e => e.Value);
            long L(string k) => h.TryGetValue(k, out var v) && long.TryParse(v.ToString(), out var n) ? n : 0;
            return (L("requests"), L("errors"));
        }
    }
}
