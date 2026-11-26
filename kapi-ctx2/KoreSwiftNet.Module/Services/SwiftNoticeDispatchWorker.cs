using System.Text;
using System.Text.Json;
using System.Text.Json.Nodes;
using Common.Fabric.Messaging;
using Common.Fabric.Security;
using KoreNet.Common.Persistence;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Hosting;
using Microsoft.Extensions.Logging;

namespace KoreSwiftNet.Module.Services
{
    /// <summary>
    /// Outbound notice dispatcher. Drains committed SWIFT-MT199-MESSAGES rows
    /// from fabric.StagedTransactions and transmits them through
    /// <see cref="SwiftNetGatewayService.SendNoticeAsync"/> — the gated,
    /// fail-closed channel that posts the stored notice body to the
    /// configured SWIFT outbound endpoint.
    ///
    /// Staging (State=Committed) only means the row exists in the estate;
    /// this worker is what moves it onto the wire. Dispatch state is marked
    /// back into MetadataJson ("dispatch": {...}) so restarts are idempotent.
    /// When no outbound endpoint is configured the worker keeps rows pending
    /// and reports PENDING honestly — it never marks a notice sent that
    /// wasn't.
    /// </summary>
    public sealed class SwiftNoticeDispatchWorker : BackgroundService
    {
        private const string SelectSql = """
            SELECT Id, MetadataJson
            FROM fabric.StagedTransactions
            WHERE VaultId = 'SWIFT-MT199-MESSAGES'
              AND MetadataJson IS NOT NULL
              AND MetadataJson NOT LIKE '%"dispatch"%"status"%"TRANSMITTED"%'
              AND MetadataJson NOT LIKE '%"dispatch"%"status"%"DISPATCHED"%'
            """;

        private const string UpdateSql = """
            UPDATE fabric.StagedTransactions
            SET MetadataJson = @meta
            WHERE Id = @id
            """;

        private readonly IServiceScopeFactory _scopeFactory;
        private readonly ILogger<SwiftNoticeDispatchWorker> _logger;
        private readonly IConfiguration _configuration;
        private readonly ILickSigner _lickSigner;
        private readonly TimeSpan _interval;
        private readonly int _maxAttempts;

        public SwiftNoticeDispatchWorker(
            IServiceScopeFactory scopeFactory,
            IConfiguration configuration,
            ILickSigner lickSigner,
            ILogger<SwiftNoticeDispatchWorker> logger)
        {
            _scopeFactory = scopeFactory;
            _configuration = configuration;
            _lickSigner = lickSigner;
            _logger = logger;
            _interval = TimeSpan.FromSeconds(
                double.TryParse(configuration["SwiftNet:NoticeDispatch:IntervalSeconds"], out var s) ? s : 60);
            _maxAttempts = int.TryParse(configuration["SwiftNet:NoticeDispatch:MaxAttempts"], out var m) ? m : 100;
        }

        protected override async Task ExecuteAsync(CancellationToken stoppingToken)
        {
            _logger.LogInformation("swift notice dispatch worker started: interval={Interval}s", _interval.TotalSeconds);
            while (!stoppingToken.IsCancellationRequested)
            {
                try
                {
                    await SweepAsync(stoppingToken);
                }
                catch (OperationCanceledException) when (stoppingToken.IsCancellationRequested) { }
                catch (Exception ex)
                {
                    _logger.LogError(ex, "notice dispatch sweep failed");
                }
                try { await Task.Delay(_interval, stoppingToken); }
                catch (OperationCanceledException) { }
            }
        }

        private async Task SweepAsync(CancellationToken ct)
        {
            // pass cfg + csName through — ResolvedString ignores the legacy
            // first arg and resolves ConnectionStrings:FabricSqlDb itself.
            await using var conn = KoreDb.CreateResolved(null, _configuration, "FabricSqlDb");
            await conn.OpenAsync(ct);
            if (!await KoreDb.RelationExistsAsync(conn, "fabric", "StagedTransactions", ct)) return;

            var pending = new List<(Guid Id, string Meta)>();
            await using (var cmd = conn.Command(SelectSql))
            await using (var rd = await cmd.ExecuteReaderAsync(ct))
            {
                while (await rd.ReadAsync(ct))
                    pending.Add((rd.GetGuid(0), rd.GetString(1)));
            }

            foreach (var (id, metaJson) in pending)
            {
                JsonObject? meta;
                try { meta = JsonNode.Parse(metaJson) as JsonObject; }
                catch { continue; }
                if (meta is null) continue;

                var dispatch = meta["dispatch"] as JsonObject;
                var attempts = dispatch?["attempts"]?.GetValue<int>() ?? 0;
                if (attempts >= _maxAttempts) continue;

                var ts = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
                var req = new SwiftNetNoticeRequest
                {
                    SenderBic = Str(meta, "senderBic"),
                    ReceiverBic = Str(meta, "receiverBic"),
                    Reference20 = Str(meta, "messageId"),
                    RelatedReference21 = Str(meta, "relatedReference"),
                    Narrative79 = Narrative(meta),
                    CorrelationId = Str(meta, "transactionId"),
                    LickTimestamp = ts,
                };
                // self-signed — the worker proves the same verified LICK path
                // external callers must use; no bypass.
                req.LickSignature = _lickSigner.Sign(
                    $"{req.SenderBic}|{req.ReceiverBic}|{req.Reference20}|{req.RelatedReference21}|{req.Uetr}|{req.LickTimestamp}", ts);

                SwiftNetResponse result;
                using (var scope = _scopeFactory.CreateScope())
                {
                    var gateway = scope.ServiceProvider.GetRequiredService<ISwiftNetGatewayService>();
                    result = await gateway.SendNoticeAsync(req);
                }

                dispatch ??= new JsonObject();
                dispatch["attempts"] = attempts + 1;
                dispatch["lastAttemptAt"] = DateTime.UtcNow.ToString("O");
                dispatch["status"] = result.Status ?? (result.Success ? "TRANSMITTED" : "FAILED");
                if (result.Success)
                {
                    dispatch["swiftMessageId"] = result.MessageId;
                    dispatch["transmittedAt"] = DateTime.UtcNow.ToString("O");
                }
                else
                {
                    dispatch["lastError"] = result.ErrorMessage;
                }
                meta["dispatch"] = dispatch;

                try
                {
                    await using var up = conn.Command(UpdateSql);
                    up.AddParam("@meta", meta.ToJsonString());
                    up.AddParam("@id", id);
                    await up.ExecuteNonQueryAsync(ct);
                }
                catch (Exception ex)
                {
                    _logger.LogWarning(ex, "dispatch marker write failed id={Id}", id);
                }

                if (result.Success)
                    _logger.LogInformation("MT199 notice {Status} ref={Ref} swiftMsgId={MsgId}",
                        result.Status, req.Reference20, result.MessageId);
                else
                    _logger.LogWarning("MT199 notice {Status} ref={Ref}: {Err}",
                        result.Status, req.Reference20, result.ErrorMessage);
            }
        }

        private static string Str(JsonObject meta, string key)
            => meta.TryGetPropertyValue(key, out var n) && n is JsonValue v ? v.ToString() : "";

        private static string Narrative(JsonObject meta)
        {
            if (!meta.TryGetPropertyValue("narrative", out var n) || n is null) return "";
            if (n is JsonArray arr)
                return string.Join("\r\n", arr.Select(x => x?.ToString()));
            return n.ToString();
        }
    }
}
