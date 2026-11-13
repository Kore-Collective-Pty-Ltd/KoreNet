using System.Data.Common;
using System.Security.Cryptography;
using System.Text;
using System.Text.RegularExpressions;
using Common.Fabric.Audit;
using Common.Fabric.Messaging;
using KoreNet.Common.Persistence;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Hosting;
using Microsoft.Extensions.Logging;
using Newtonsoft.Json;
using Rtn.Module.Validation;

namespace Rtn.Module.Services
{
    /// <summary>
    /// RTN acknowledgment watcher. Polls the estate's inbound bank-ack surfaces
    /// for responses to outbound x99 notices, classifies them through
    /// <see cref="SwiftNoticeParser"/> (x99 expected here — the settlement gate
    /// stays closed to free-format traffic), matches them to watched outbound
    /// references, writes canonical acknowledgement events and publishes
    /// rtn.ack.observed / rtn.ack.overdue decisions.
    ///
    /// Watched references are seeded from (a) config Rtn:AckWatch:Refs and
    /// (b) committed SWIFT-MT199-MESSAGES staged transactions whose narrative
    /// requests acknowledgment (/ACK/). Every observation is audit-trailed;
    /// the watcher attests to what it saw in the store, never to delivery.
    /// </summary>
    public sealed class RtnAckWatcherService : BackgroundService
    {
        public const string WatcherId = "rtn-ack-watcher";

        private const string SqlWatchedRefs = """
            SELECT CONVERT(nvarchar(40), Id), MetadataJson
            FROM fabric.StagedTransactions
            WHERE VaultId = 'SWIFT-MT199-MESSAGES' AND MetadataJson LIKE '%/ACK/%'
            """;

        // Each surface is (name, sql) — sql must return: rowKey, uetr, bankRef,
        // msgType, correlation, bankBic, receivedAt, payloadHint. Surfaces that
        // are absent are skipped per-loop (relation check), fail closed quietly.
        private static readonly (string Name, string Sql)[] AckSurfaces =
        {
            ("settlement.bank_acknowledgements", """
                SELECT CONVERT(nvarchar(40), acknowledgement_pk),
                       ISNULL(uetr,''), ISNULL(bank_reference,''), ISNULL(message_type,''),
                       ISNULL(correlation_id,''), ISNULL(bank_bic,''),
                       CONVERT(nvarchar(33), received_at, 127), ISNULL(source_file_name,'')
                FROM settlement.bank_acknowledgements
                WHERE received_at > @since AND is_internally_generated = 0
                """),
            ("settlement_authority.settlement_authority_bank_acks", """
                SELECT CONVERT(nvarchar(40), Id),
                       ISNULL(UETR,''), ISNULL(AckReference,''), ISNULL(MessageType,''),
                       ISNULL(KoreId,''), ISNULL(BankSwift,''),
                       CONVERT(nvarchar(33), AckReceivedAt, 127), ISNULL(LEFT(RawAckPayload,4000),'')
                FROM settlement_authority.settlement_authority_bank_acks
                WHERE AckReceivedAt > @since
                """),
            ("settlement.bank_ack", """
                SELECT CONVERT(nvarchar(40), id),
                       '', ISNULL(ack_ref,''), ISNULL(message_type,''),
                       ISNULL(CONVERT(nvarchar(40), payment_id),''), ISNULL(swift,''),
                       CONVERT(nvarchar(33), ack_at, 127), ISNULL(LEFT(metadata_json,4000),'')
                FROM settlement.bank_ack
                WHERE ack_at > @since
                """),
            ("invariants.acknowledgement_events", """
                SELECT CONVERT(nvarchar(40), id),
                       ISNULL(CONVERT(nvarchar(40), uetr),''), ISNULL(ack_id,''), ISNULL(ack_type,''),
                       ISNULL(CONVERT(nvarchar(40), correlation_id),''), ISNULL(CONVERT(nvarchar(40), kore_id),''),
                       CONVERT(nvarchar(33), acknowledged_at, 127), ISNULL(LEFT(raw_payload_json,4000),'')
                FROM invariants.acknowledgement_events
                WHERE acknowledged_at > @since
                """),
        };

        private sealed record WatchedRef(string Ref, string Uetr, string ReceiverBic,
                                         string OutboundMessageId, DateTimeOffset SentAt);
        private sealed record AckRow(string Surface, string RowKey, string Uetr,
                                     string BankRef, string MsgType, string Correlation,
                                     string BankBic, DateTimeOffset ReceivedAt, string PayloadHint);

        private readonly IMessageBus _bus;
        private readonly IAuditTrail _audit;
        private readonly ILogger<RtnAckWatcherService> _logger;
        private readonly IConfiguration _configuration;
        private readonly string _connectionString;
        private readonly TimeSpan _interval;
        private readonly TimeSpan _sla;
        private readonly List<WatchedRef> _seedRefs = new();

        private readonly Dictionary<string, WatchedRef> _watched = new(StringComparer.OrdinalIgnoreCase);
        private readonly HashSet<string> _seenAcks = new(StringComparer.OrdinalIgnoreCase);
        private readonly HashSet<string> _overdueNotified = new(StringComparer.OrdinalIgnoreCase);

        public RtnAckWatcherService(
            IServiceScopeFactory scopeFactory,
            IConfiguration configuration,
            ILogger<RtnAckWatcherService> logger)
        {
            var scope = scopeFactory.CreateScope();
            _bus = scope.ServiceProvider.GetRequiredService<IMessageBus>();
            _audit = scope.ServiceProvider.GetRequiredService<IAuditTrail>();
            _logger = logger;
            _configuration = configuration;
            _connectionString = KoreDb.ResolveConnectionString(configuration, "FabricDb")
                ?? throw new InvalidOperationException(
                    "[RtnAckWatcher] no SQL connection string (KORENET_SQL_CONNECTION_STRING / ConnectionStrings:FabricSqlDb).");
            _interval = TimeSpan.FromSeconds(
                double.TryParse(configuration["Rtn:AckWatch:IntervalSeconds"], out var s) ? s : 30);
            _sla = TimeSpan.FromHours(
                double.TryParse(configuration["Rtn:AckWatch:SlaHours"], out var h) ? h : 72);
            foreach (var r in configuration.GetSection("Rtn:AckWatch:Refs").Get<string[]>() ?? Array.Empty<string>())
                _seedRefs.Add(new WatchedRef(r, "", "", "", DateTimeOffset.MinValue));
        }

        protected override async Task ExecuteAsync(CancellationToken stoppingToken)
        {
            await _audit.LogAsync("RtnAckWatcherStarted",
                new { watcherId = WatcherId, intervalSeconds = _interval.TotalSeconds, slaHours = _sla.TotalHours });
            _logger.LogInformation("RTN ack watcher started: interval={Interval}s sla={Sla}h",
                _interval.TotalSeconds, _sla.TotalHours);

            while (!stoppingToken.IsCancellationRequested)
            {
                try
                {
                    await SweepAsync(stoppingToken);
                }
                catch (OperationCanceledException) when (stoppingToken.IsCancellationRequested) { }
                catch (Exception ex)
                {
                    _logger.LogError(ex, "ack watcher sweep failed");
                    await _audit.LogAsync("RtnAckWatcherError", new { error = ex.Message });
                }
                try { await Task.Delay(_interval, stoppingToken); }
                catch (OperationCanceledException) { }
            }
        }

        private async Task SweepAsync(CancellationToken ct)
        {
            // _connectionString is only a guard; resolution runs off cfg/env.
            await using var conn = KoreDb.CreateResolved(_connectionString, _configuration, "FabricDb");
            await conn.OpenAsync(ct);

            // 1. refresh watched refs from staged outbound notices
            if (await Exists(conn, "fabric", "StagedTransactions", ct))
            {
                await using var cmd = conn.Command(SqlWatchedRefs);
                await using var rd = await cmd.ExecuteReaderAsync(ct);
                while (await rd.ReadAsync(ct))
                {
                    var meta = rd.GetString(1);
                    var notice = SwiftNoticeParser.ParseLenient(meta);
                    var messageId = JsonMeta(meta, "messageId");
                    var relRef = JsonMeta(meta, "relatedReference");
                    var recv = JsonMeta(meta, "receiverBic");
                    var refs = new[] { messageId, relRef, notice?.Reference20 ?? "", notice?.RelatedReference21 ?? "" }
                        .Where(x => !string.IsNullOrWhiteSpace(x)).Distinct();
                    var uetr = notice?.Uetrs.FirstOrDefault() ?? "";
                    var sentAt = DateTimeOffset.TryParse(JsonMeta(meta, "processedAt"), out var ts)
                        ? ts : DateTimeOffset.UtcNow;
                    foreach (var r in refs)
                        _watched.TryAdd(r, new WatchedRef(r, uetr, recv, messageId, sentAt));
                    if (!string.IsNullOrWhiteSpace(uetr))
                        _watched.TryAdd(uetr, new WatchedRef(uetr, uetr, recv, messageId, sentAt));
                }
            }
            foreach (var s in _seedRefs) _watched.TryAdd(s.Ref, s);

            if (_watched.Count == 0) return;

            // 2. scan inbound surfaces — lookback is configurable so governed
            // replays can widen the window without code changes.
            var since = DateTimeOffset.UtcNow - TimeSpan.FromDays(
                double.TryParse(_configuration["Rtn:AckWatch:LookbackDays"], out var lb) && lb > 0 ? lb : 30);
            foreach (var (name, sql) in AckSurfaces)
            {
                var parts = name.Split('.');
                if (!await Exists(conn, parts[0], parts[1], ct)) continue;
                var rows = new List<AckRow>();
                try
                {
                    await using var cmd = conn.Command(sql);
                    cmd.AddParam("@since", since.UtcDateTime);
                    await using var rd = await cmd.ExecuteReaderAsync(ct);
                    while (await rd.ReadAsync(ct))
                    {
                        rows.Add(new AckRow(name, rd.GetString(0), rd.GetString(1), rd.GetString(2),
                            rd.GetString(3), rd.GetString(4), rd.GetString(5),
                            DateTimeOffset.TryParse(rd.GetString(6), out var ts) ? ts : DateTimeOffset.UtcNow,
                            rd.GetString(7)));
                    }
                }
                catch (Exception ex)
                {
                    _logger.LogWarning(ex, "ack surface {Surface} read failed — skipped", name);
                    continue;
                }

                foreach (var row in rows)
                {
                    var dedupeKey = $"ack:{row.Surface}:{row.RowKey}";
                    if (!_seenAcks.Add(dedupeKey) && !await IsNewCanonical(conn, dedupeKey, ct))
                        continue;

                    var hay = string.Join(" ", row.Uetr, row.BankRef, row.Correlation, row.PayloadHint);
                    var notice = SwiftNoticeParser.ParseLenient(row.PayloadHint);
                    var uetrs = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
                    if (!string.IsNullOrWhiteSpace(row.Uetr)) uetrs.Add(row.Uetr);
                    if (notice is not null) foreach (var u in notice.Uetrs) uetrs.Add(u);
                    foreach (Match m in Regex.Matches(hay,
                        @"\b[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}\b"))
                        uetrs.Add(m.Value);

                    WatchedRef? matched = null;
                    foreach (var key in uetrs.Concat(new[] { row.BankRef, row.Correlation, row.MsgType })
                                 .Where(x => !string.IsNullOrWhiteSpace(x)))
                    {
                        if (_watched.TryGetValue(key, out var w)) { matched = w; break; }
                    }
                    matched ??= _watched.Values.FirstOrDefault(w =>
                        hay.Contains(w.Ref, StringComparison.OrdinalIgnoreCase)
                        || (!string.IsNullOrWhiteSpace(w.Uetr) && uetrs.Contains(w.Uetr)));

                    if (matched is null) continue;
                    await ObserveAsync(conn, dedupeKey, matched, row, notice, ct);
                }
            }

            // 3. SLA: watched refs with no observed ack past deadline
            foreach (var w in _watched.Values.DistinctBy(w => w.Ref))
            {
                if (w.SentAt == DateTimeOffset.MinValue) continue;
                if (DateTimeOffset.UtcNow - w.SentAt <= _sla) continue;
                if (!_overdueNotified.Add(w.Ref)) continue;
                await _bus.PublishAsync("rtn.ack.overdue", new
                {
                    watchedRef = w.Ref, w.Uetr, w.ReceiverBic, w.OutboundMessageId,
                    sentAt = w.SentAt, slaHours = _sla.TotalHours,
                    watcher = WatcherId, observedAt = DateTimeOffset.UtcNow,
                });
                await _audit.LogAsync("RtnAckOverdue",
                    new { w.Ref, w.Uetr, w.ReceiverBic, w.OutboundMessageId, w.SentAt });
                _logger.LogWarning("RTN ack overdue: {Ref} sent {SentAt} to {Bic} — no acknowledgment",
                    w.Ref, w.SentAt, w.ReceiverBic);
            }
        }

        private async Task ObserveAsync(DbConnection conn, string dedupeKey, WatchedRef w,
            AckRow row, SwiftNoticeParser.ParsedNotice? notice, CancellationToken ct)
        {
            var evidenceHash = Convert.ToHexString(SHA256.HashData(
                Encoding.UTF8.GetBytes(JsonConvert.SerializeObject(row)))).ToLowerInvariant();
            var isNack = row.MsgType.Contains("RJCT", StringComparison.OrdinalIgnoreCase)
                || row.MsgType.Contains("NACK", StringComparison.OrdinalIgnoreCase)
                || (notice?.IsNack ?? false);
            var isAck = !isNack && (notice?.IsAck ?? true);

            // canonical acknowledgement event (idempotent on dedupeKey)
            if (await Exists(conn, "invariants", "acknowledgement_events", ct)
                && await IsNewCanonical(conn, dedupeKey, ct))
            {
                try
                {
                    await using var ins = conn.Command("""
                        INSERT INTO invariants.acknowledgement_events
                            (id, ack_id, ack_type, source, kore_id, uetr, amount, currency,
                             acknowledged_at, is_posted, posted_at, posting_sla_deadline,
                             posting_sla_breached, escalation_triggered, escalation_level,
                             raw_payload_json, evidence_hash, vault_id, beneficiary_account_ref,
                             correlation_id, metadata_json, created_at, updated_at)
                        VALUES (@id, @ackId, @ackType, @source, @koreId, @uetr, 0, 'XXX',
                                @ackAt, 0, NULL, NULL, 0, 0, 0,
                                @raw, @hash, @vaultId, NULL, @corr, @meta, SYSUTCDATETIME(), SYSUTCDATETIME())
                        """);
                    ins.AddParam("@id", Guid.NewGuid());
                    ins.AddParam("@ackId", dedupeKey);
                    ins.AddParam("@ackType", isNack ? "BANK_NOTICE_NACK" : "BANK_NOTICE_ACK");
                    ins.AddParam("@source", $"rtn-ack-watcher:{row.Surface}");
                    // kore_id is uniqueidentifier NOT NULL — deterministic GUID
                    // derived from the outbound reference keeps it traceable.
                    ins.AddParam("@koreId", DeterministicGuid(w.OutboundMessageId + "|" + w.Ref));
                    var uetrStr = string.IsNullOrWhiteSpace(w.Uetr) ? row.Uetr : w.Uetr;
                    ins.AddParam("@uetr", Guid.TryParse(uetrStr, out var ug) ? ug : DBNull.Value);
                    ins.AddParam("@ackAt", row.ReceivedAt.UtcDateTime);
                    ins.AddParam("@raw", (object?)row.PayloadHint ?? DBNull.Value);
                    ins.AddParam("@hash", evidenceHash);
                    ins.AddParam("@vaultId", "SWIFT-MT199-MESSAGES");
                    ins.AddParam("@corr", Guid.TryParse(row.Correlation, out var cg) ? cg : DBNull.Value);
                    ins.AddParam("@meta", JsonConvert.SerializeObject(new
                    {
                        watchedRef = w.Ref, row.BankBic, row.MsgType, row.BankRef,
                        outboundMessageId = w.OutboundMessageId, isNack,
                    }));
                    await ins.ExecuteNonQueryAsync(ct);
                }
                catch (Exception ex)
                {
                    _logger.LogWarning(ex, "canonical ack insert failed for {Ref} — continuing", w.Ref);
                }
            }

            var evt = new
            {
                watchedRef = w.Ref,
                outboundMessageId = w.OutboundMessageId,
                uetr = string.IsNullOrWhiteSpace(w.Uetr) ? row.Uetr : w.Uetr,
                outboundReceiverBic = w.ReceiverBic,
                ackSurface = row.Surface,
                ackRowKey = row.RowKey,
                ackBankBic = row.BankBic,
                ackMessageType = row.MsgType,
                ackReference = row.BankRef,
                isAck, isNack,
                receivedAt = row.ReceivedAt,
                evidenceHash,
                watcher = WatcherId,
                observedAt = DateTimeOffset.UtcNow,
            };
            await _bus.PublishAsync(isNack ? "rtn.ack.rejected" : "rtn.ack.observed", evt);
            await _audit.LogAsync(isNack ? "RtnAckRejected" : "RtnAckObserved", evt);
            _logger.LogInformation("RTN ack {Kind}: {Ref} <- {Surface} ({Bic})",
                isNack ? "REJECT" : "observed", w.Ref, row.Surface, row.BankBic);
        }

        private async Task<bool> Exists(DbConnection conn, string schema, string table, CancellationToken ct)
            => await KoreDb.RelationExistsAsync(conn, schema, table, ct);

        private static async Task<bool> IsNewCanonical(DbConnection conn, string dedupeKey, CancellationToken ct)
        {
            if (!await KoreDb.RelationExistsAsync(conn, "invariants", "acknowledgement_events", ct))
                return true;
            await using var cmd = conn.Command(
                "SELECT COUNT(*) FROM invariants.acknowledgement_events WHERE ack_id = @k");
            cmd.AddParam("@k", dedupeKey);
            return Convert.ToInt64(await cmd.ExecuteScalarAsync(ct)) == 0;
        }

        private static Guid DeterministicGuid(string seed)
        {
            var h = SHA256.HashData(Encoding.UTF8.GetBytes(seed));
            return new Guid(h.AsSpan(0, 16));
        }

        private static string JsonMeta(string json, string key)
        {
            try
            {
                var token = Newtonsoft.Json.Linq.JObject.Parse(json)[key];
                return token?.Type == Newtonsoft.Json.Linq.JTokenType.String
                    ? token.ToString() : token?.ToString() ?? "";
            }
            catch { return ""; }
        }
    }
}
