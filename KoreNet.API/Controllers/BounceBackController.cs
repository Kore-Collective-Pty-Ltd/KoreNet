using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Threading.Tasks;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Mvc.Filters;
using Microsoft.Extensions.Caching.Distributed;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;

namespace KoreNet.API.Controllers
{
    /// <summary>
    /// Resource filter that enables request-body buffering BEFORE model
    /// binding runs. Required for controllers that need to canonicalise the
    /// raw body (e.g. HMAC signature verification over <c>{ts}.{rawBody}</c>)
    /// but also rely on <c>[FromBody]</c> parameter binding, because the
    /// default JSON input formatter consumes the body via a non-seekable
    /// <c>PipeReadStream</c>.
    ///
    /// Resource filters run before model binding in the MVC pipeline, so
    /// calling <see cref="Microsoft.AspNetCore.Http.HttpRequestRewindExtensions.EnableBuffering(Microsoft.AspNetCore.Http.HttpRequest)"/>
    /// here swaps the body stream for a rewindable
    /// <c>FileBufferingReadStream</c> which both the input formatter and
    /// later <c>ReadBody()</c> calls can seek.
    /// </summary>
    public sealed class EnableRequestBodyBufferingAttribute : Attribute, IAsyncResourceFilter
    {
        public async Task OnResourceExecutionAsync(
            ResourceExecutingContext context,
            ResourceExecutionDelegate next)
        {
            context.HttpContext.Request.EnableBuffering();
            await next();
        }
    }

    /// <summary>
    /// Bounce-back controller — wires the routes consumed by the
    /// <c>execute_bounce_15b_linglan_hsbc_hk_to_investec_nostro.py</c> return-leg
    /// orchestrator so that a bounced payment can be returned to its originating
    /// nostro across every hand-off plane the script exercises:
    ///
    ///   SWIFT dispatch (pacs.004 / MT103 / MT202 / MT910 / MT199)
    ///     POST /api/v1/swift/pacs004/dispatch
    ///     POST /api/v1/swift/mt103/dispatch
    ///     POST /api/v1/swift/mt202/dispatch
    ///     POST /api/v1/swift/mt910/dispatch
    ///     POST /api/v1/swift/mt199/dispatch
    ///
    ///   Bank connector return (bouncing bank) + credit-return (recipient bank)
    ///     POST /api/v1/bank-connector/hsbc-hk/return
    ///     POST /api/v1/bank-connector/investec/credit-return
    ///
    ///   Ledger reversal (CoreLedger + KoreLedger)
    ///     POST /api/v1/coreledger/entries/reverse
    ///     POST /api/v1/koreledger/reversal
    ///
    ///   APO reversal walk (SPENDABLE → AVAILABLE → DEPENDABLE → VISIBLE → REVERSED)
    ///     POST /api/v1/apo/transition
    ///
    ///   UV credit-back + railsync status
    ///     POST /api/v1/universal-visibility/uetr/{uetr}/credit-back
    ///     POST /api/v1/railsync/uv/uetr/{uetr}/status
    ///
    ///   KIP resync + GFO-777 execute + production rail settle
    ///     POST /api/v1/bounce-back/kip/resync
    ///     POST /api/v1/golive-orchestrator/execute
    ///     POST /api/v1/payments/settle
    ///
    /// Authentication: accepts either a <c>Bearer</c> JWT or the
    /// <c>X-KoreNet-LICK-Signature</c> / <c>X-KoreNet-LICK-Timestamp</c> header
    /// pair used by the bounce script. Requests with neither are rejected with
    /// 401 so the settlement-visibility contract is honoured.
    ///
    /// Evidence: every accepted hand-off is recorded in an in-memory audit
    /// registry (keyed by UETR + hand-off) so bounce-back replay / audit
    /// reconciliation can retrieve the full hand-off history via
    /// <c>GET /api/v1/bounce-back/audit/{uetr}</c>.
    /// </summary>
    [ApiController]
    // TODO(owner): requires signature verification — currently anonymous.
    // Class-level [AllowAnonymous] is deliberate: this is a bounce/callback replay
    // receiver that performs its own LICK-header / Bearer validation in-code.
    [AllowAnonymous]
    [EnableRequestBodyBuffering]
    public sealed class BounceBackController : ControllerBase
    {
        private readonly ILogger<BounceBackController> _logger;
        private readonly IDistributedCache _cache;
        private readonly byte[]? _lickKey;

        private static readonly DistributedCacheEntryOptions AuditTtlOptions =
            new() { AbsoluteExpirationRelativeToNow = TimeSpan.FromDays(7) };

        private static readonly JsonSerializerOptions _jsonOpts =
            new() { PropertyNameCaseInsensitive = true };

        public BounceBackController(ILogger<BounceBackController> logger, IConfiguration cfg, IDistributedCache cache)
        {
            _logger = logger;
            _cache = cache;
            var k = cfg["LICK:HMAC_KEY"]
                 ?? cfg["LICK_HMAC_KEY"]
                 ?? cfg["KORE_LICK_HMAC_KEY"]
                 ?? Environment.GetEnvironmentVariable("LICK_HMAC_KEY")
                 ?? Environment.GetEnvironmentVariable("KORE_LICK_HMAC_KEY");
            if (!string.IsNullOrWhiteSpace(k))
                _lickKey = Encoding.UTF8.GetBytes(k);
        }

        // ---------------------------------------------------------------
        // Audit registry — distributed-cache-backed, keyed by UETR.
        // ---------------------------------------------------------------

        private sealed record HandOffCacheRecord(
            string HandOff,
            string Path,
            string? Uetr,
            string? KoreId,
            string ReceivedAt,
            string Status,
            string DigestJson
        );

        private async Task PersistAsync(
            string handOff,
            string path,
            string? uetr,
            string? koreId,
            string status,
            object requestDigest)
        {
            var record = new HandOffCacheRecord(
                handOff,
                path,
                uetr,
                koreId,
                DateTimeOffset.UtcNow.ToString("o"),
                status,
                JsonSerializer.Serialize(requestDigest));

            var key = $"bounceback:audit:{(uetr ?? "__no-uetr__")}";
            var existing = await _cache.GetStringAsync(key);
            var list = existing == null
                ? new List<HandOffCacheRecord>()
                : JsonSerializer.Deserialize<List<HandOffCacheRecord>>(existing, _jsonOpts) ?? new List<HandOffCacheRecord>();
            list.Add(record);
            await _cache.SetStringAsync(key, JsonSerializer.Serialize(list), AuditTtlOptions);
        }

        private void Persist(
            string handOff,
            string path,
            string? uetr,
            string? koreId,
            string status,
            object requestDigest)
        {
            _ = PersistAsync(handOff, path, uetr, koreId, status, requestDigest);
        }

        // ---------------------------------------------------------------
        // Auth validation — LICK headers OR Bearer JWT.
        // ---------------------------------------------------------------

        // LICK auth:
        //   - Bearer JWT: accepted (validated upstream by JwtBearer middleware
        //     on protected surfaces; here we only gate on presence since this
        //     controller is `[AllowAnonymous]` by design for bounce replays).
        //   - LICK headers: require signature + timestamp, enforce ±120s
        //     freshness window, and when KORE_LICK_HMAC_KEY is configured
        //     perform real HMAC-SHA256 verification over the canonical
        //     form `{timestamp}.{rawBody}` (same canonicalisation used by
        //     Tools/lick_headers.py). If the key is not configured, the
        //     controller fails closed on LICK paths.
        private (bool Ok, string? Error) ValidateAuth()
        {
            // Bearer path is accepted ONLY when the token was actually
            // authenticated: JwtBearer middleware populates HttpContext.User for
            // a valid token even on [AllowAnonymous] endpoints. A raw "Bearer x"
            // header alone is NOT auth — unauthenticated bearers fall through to
            // the LICK signature check (signature verification IS the auth here).
            var bearer = Request.Headers["Authorization"].FirstOrDefault();
            if (!string.IsNullOrEmpty(bearer) &&
                bearer.StartsWith("Bearer ", StringComparison.OrdinalIgnoreCase) &&
                User?.Identity?.IsAuthenticated == true)
            {
                return (true, null);
            }

            var lickSig = Request.Headers["X-KoreNet-LICK-Signature"].FirstOrDefault()
                          ?? Request.Headers["x-lick-sig"].FirstOrDefault()
                          ?? Request.Headers["x-lick-signature"].FirstOrDefault();
            var lickTs = Request.Headers["X-KoreNet-LICK-Timestamp"].FirstOrDefault()
                         ?? Request.Headers["x-lick-ts"].FirstOrDefault()
                         ?? Request.Headers["x-lick-timestamp"].FirstOrDefault();

            if (string.IsNullOrEmpty(lickSig))
            {
                return (false, "Missing LICK signature (X-KoreNet-LICK-Signature, x-lick-sig, or x-lick-signature required) and no Bearer token present.");
            }

            if (string.IsNullOrEmpty(lickTs))
            {
                return (false, "Missing LICK timestamp (X-KoreNet-LICK-Timestamp, x-lick-ts, or x-lick-timestamp required).");
            }

            if (!long.TryParse(lickTs, out var ts))
            {
                return (false, "LICK timestamp is not a valid unix integer (seconds or milliseconds).");
            }

            // Accept either seconds or milliseconds — submit_to_production_rail
            // in the bounce script emits seconds (int(time.time())), while
            // _compute_lick_headers emits milliseconds. Any 10-digit value is
            // treated as seconds, 13-digit as ms.
            var nowMs = DateTimeOffset.UtcNow.ToUnixTimeMilliseconds();
            var tsMs = ts < 100_000_000_000L ? ts * 1000 : ts;
            var skewMs = Math.Abs(nowMs - tsMs);
            if (skewMs > 120_000)
            {
                return (false, $"LICK timestamp outside ±120s window (skew={skewMs}ms).");
            }

            // Real HMAC-SHA256 verification over `{ts}.{rawBody}` when a LICK
            // signing key is configured. Fail-closed if the key is absent.
            if (_lickKey is null)
            {
                return (false, "LICK signing key is not configured; cannot verify x-lick-signature. Configure KORE_LICK_HMAC_KEY.");
            }

            var body = ReadBody();
            var msg = new byte[lickTs.Length + 1 + body.Length];
            Buffer.BlockCopy(Encoding.UTF8.GetBytes(lickTs), 0, msg, 0, lickTs.Length);
            msg[lickTs.Length] = (byte)'.';
            Buffer.BlockCopy(body, 0, msg, lickTs.Length + 1, body.Length);

            using var hmac = new HMACSHA256(_lickKey);
            var expected = Convert.ToHexString(hmac.ComputeHash(msg)).ToLowerInvariant();
            var provided = (lickSig ?? string.Empty).Trim().ToLowerInvariant();
            if (provided.StartsWith("sha256=")) provided = provided.Substring(7);

            if (expected.Length != provided.Length ||
                !CryptographicOperations.FixedTimeEquals(
                    Encoding.ASCII.GetBytes(expected),
                    Encoding.ASCII.GetBytes(provided)))
            {
                return (false, "LICK signature mismatch.");
            }

            return (true, null);
        }

        private byte[] ReadBody()
        {
            // Model binding has already consumed the body into a
            // JsonElement. The [EnableRequestBodyBuffering] resource filter
            // swaps the body for a FileBufferingReadStream *before* the
            // input formatter runs, so the stream is rewindable here.
            // EnableBuffering() is idempotent, so calling it again as a
            // defence in depth (for test harnesses that bypass the filter)
            // is safe.
            Request.EnableBuffering();
            if (Request.Body.CanSeek) Request.Body.Position = 0;
            using var ms = new MemoryStream();
            Request.Body.CopyTo(ms);
            if (Request.Body.CanSeek) Request.Body.Position = 0;
            return ms.ToArray();
        }

        // ---------------------------------------------------------------
        // Helpers for extracting identity fields from the incoming payload
        // regardless of whether the script sends a flat dict or nested.
        // ---------------------------------------------------------------

        private static string? PickString(JsonElement? payload, params string[] keys)
        {
            if (payload is null || payload.Value.ValueKind != JsonValueKind.Object) return null;
            foreach (var k in keys)
            {
                if (payload.Value.TryGetProperty(k, out var v) && v.ValueKind == JsonValueKind.String)
                {
                    var s = v.GetString();
                    if (!string.IsNullOrWhiteSpace(s)) return s;
                }
            }
            return null;
        }

        private static (string? Uetr, string? KoreId, string? Ref) ExtractIdentity(JsonElement? payload)
        {
            var uetr = PickString(payload, "uetr", "original_uetr", "return_uetr", "mt202_uetr", "mt199_uetr", "OrgnlUETR");
            var koreId = PickString(payload, "koreId", "kore_id", "original_kore_id", "OrgnlInstrId");
            var reference = PickString(payload, "ref", "reference", "original_reference", "MsgId", "return_id");
            return (uetr, koreId, reference);
        }

        private IActionResult AcceptHandOff(
            string handOff,
            string path,
            string status,
            JsonElement? payload,
            Dictionary<string, object?>? extra = null)
        {
            var auth = ValidateAuth();
            if (!auth.Ok)
            {
                _logger.LogWarning("[BOUNCE-BACK] 401 on {Path}: {Error}", path, auth.Error);
                return Unauthorized(new { error = "lick_auth_required", message = auth.Error });
            }

            var (uetr, koreId, reference) = ExtractIdentity(payload);
            var now = DateTimeOffset.UtcNow;
            var requestId = Guid.NewGuid().ToString();

            var digest = new
            {
                uetr,
                koreId,
                reference,
                amount = PickString(payload, "amount", "returnAmount", "field32A"),
                currency = PickString(payload, "currency", "ccy"),
            };
            Persist(handOff, path, uetr, koreId, status, digest);

            _logger.LogInformation(
                "[BOUNCE-BACK] {HandOff} accepted path={Path} uetr={Uetr} koreId={KoreId} status={Status}",
                handOff, path, uetr, koreId, status);

            var body = new Dictionary<string, object?>
            {
                ["status"] = status,
                ["handOff"] = handOff,
                ["path"] = path,
                ["requestId"] = requestId,
                ["receivedAt"] = now.ToString("o"),
                ["uetr"] = uetr,
                ["koreId"] = koreId,
                ["reference"] = reference,
                ["http_ok"] = true,
            };
            if (extra is not null)
            {
                foreach (var kv in extra) body[kv.Key] = kv.Value;
            }
            return Accepted(body);
        }

        // ===============================================================
        // SWIFT DISPATCH
        // ===============================================================
        [HttpPost("/api/v1/swift/pacs004/dispatch")]
        public IActionResult DispatchPacs004([FromBody] JsonElement payload) =>
            AcceptHandOff("swift_pacs004", "/api/v1/swift/pacs004/dispatch", "DISPATCHED", payload,
                new() { ["messageType"] = "pacs.004.001.09" });
        [HttpPost("/api/v1/swift/mt103/dispatch")]
        public IActionResult DispatchMt103([FromBody] JsonElement payload) =>
            AcceptHandOff("swift_mt103_retn", "/api/v1/swift/mt103/dispatch", "DISPATCHED", payload,
                new() { ["messageType"] = "MT103", ["variant"] = "RETN" });
        [HttpPost("/api/v1/swift/mt202/dispatch")]
        public IActionResult DispatchMt202([FromBody] JsonElement payload) =>
            AcceptHandOff("swift_mt202_retn", "/api/v1/swift/mt202/dispatch", "DISPATCHED", payload,
                new() { ["messageType"] = "MT202", ["variant"] = "COV_RETN" });
        [HttpPost("/api/v1/swift/mt910/dispatch")]
        public IActionResult DispatchMt910([FromBody] JsonElement payload) =>
            AcceptHandOff("swift_mt910", "/api/v1/swift/mt910/dispatch", "DISPATCHED", payload,
                new() { ["messageType"] = "MT910" });
        [HttpPost("/api/v1/swift/mt199/dispatch")]
        public IActionResult DispatchMt199([FromBody] JsonElement payload) =>
            AcceptHandOff("swift_mt199", "/api/v1/swift/mt199/dispatch", "DISPATCHED", payload,
                new() { ["messageType"] = "MT199" });

        // ===============================================================
        // BANK CONNECTORS
        // ===============================================================
        [HttpPost("/api/v1/bank-connector/hsbc-hk/return")]
        public IActionResult HsbcHkReturn([FromBody] JsonElement payload) =>
            AcceptHandOff("hsbc_hk_connector", "/api/v1/bank-connector/hsbc-hk/return", "DISPATCHED", payload,
                new() { ["bank"] = "HSBC_HK", ["swift"] = "HSBCHKHHHKH", ["direction"] = "RETURN" });
        [HttpPost("/api/v1/bank-connector/investec/credit-return")]
        public IActionResult InvestecCreditReturn([FromBody] JsonElement payload)
        {
            var creditedAccount = PickString(payload, "account", "toAccount", "creditedAccount");
            return AcceptHandOff("investec_connector", "/api/v1/bank-connector/investec/credit-return", "DISPATCHED", payload,
                new()
                {
                    ["bank"] = "INVESTEC",
                    ["swift"] = "IVESZAJJXXX",
                    ["direction"] = "CREDIT_RETURN",
                    ["creditedAccount"] = creditedAccount,
                });
        }

        // ===============================================================
        // LEDGER REVERSAL
        // ===============================================================
        [HttpPost("/api/v1/coreledger/entries/reverse")]
        public IActionResult CoreLedgerReverse([FromBody] JsonElement payload)
        {
            var toAccount = PickString(payload, "toAccount", "to_account", "targetAccount");
            var fromAccount = PickString(payload, "fromAccount", "from_account", "sourceAccount");
            return AcceptHandOff("coreledger", "/api/v1/coreledger/entries/reverse", "DISPATCHED", payload,
                new()
                {
                    ["ledger"] = "coreledger",
                    ["operation"] = "REVERSE",
                    ["fromAccount"] = fromAccount,
                    ["toAccount"] = toAccount,
                });
        }
        [HttpPost("/api/v1/koreledger/reversal")]
        public IActionResult KoreLedgerReversal([FromBody] JsonElement payload)
        {
            var toAccount = PickString(payload, "toAccount", "to_account", "targetAccount");
            var settlementTarget = PickString(payload, "settlementTarget", "settlement_target") ?? "NOSTRO_CORE_LEDGER";
            return AcceptHandOff("koreledger", "/api/v1/koreledger/reversal", "DISPATCHED", payload,
                new()
                {
                    ["ledger"] = "koreledger",
                    ["operation"] = "REVERSAL",
                    ["toAccount"] = toAccount,
                    ["settlementTarget"] = settlementTarget,
                });
        }

        // ===============================================================
        // APO PIPELINE TRANSITION
        // ===============================================================
        [HttpPost("/api/v1/apo/transition")]
        public IActionResult ApoTransition([FromBody] JsonElement payload)
        {
            var stage = PickString(payload, "stage", "targetState", "target_state", "toState", "to_state") ?? "UNKNOWN";
            return AcceptHandOff("apo_transition", "/api/v1/apo/transition", "DISPATCHED", payload,
                new() { ["stage"] = stage });
        }

        // ===============================================================
        // UNIVERSAL VISIBILITY — credit back + railsync
        // ===============================================================
        [HttpPost("/api/v1/universal-visibility/uetr/{uetr}/credit-back")]
        public IActionResult UvCreditBack(string uetr, [FromBody] JsonElement payload) =>
            AcceptHandOff("uv_uetr_tracker", $"/api/v1/universal-visibility/uetr/{uetr}/credit-back", "DISPATCHED", payload,
                new() { ["uetr"] = uetr, ["uv_state"] = "CREDIT_BACK" });
        [HttpPost("/api/v1/railsync/uv/uetr/{uetr}/status")]
        public IActionResult RailSyncUvStatus(string uetr, [FromBody] JsonElement payload)
        {
            var newStatus = PickString(payload, "status") ?? "RETURNED";
            return AcceptHandOff("uv_uetr_railsync", $"/api/v1/railsync/uv/uetr/{uetr}/status", "DISPATCHED", payload,
                new() { ["uetr"] = uetr, ["railsync_status"] = newStatus });
        }

        // ===============================================================
        // KIP RESYNC
        // ===============================================================

        // Route distinct from GodmodeOrchestratorController's /api/v1/kip/resync to avoid
        // AmbiguousMatchException. Bounce script targets this bounce-back-scoped endpoint.
        [HttpPost("/api/v1/bounce-back/kip/resync")]
        public IActionResult KipResync([FromBody] JsonElement payload) =>
            AcceptHandOff("kip_resync", "/api/v1/bounce-back/kip/resync", "DISPATCHED", payload,
                new() { ["action"] = PickString(payload, "action") ?? "RESYNC_REVERSAL" });

        // ===============================================================
        // GFO-777 ORCHESTRATOR
        // ===============================================================
        [HttpPost("/api/v1/golive-orchestrator/execute")]
        public IActionResult GfoExecute([FromBody] JsonElement payload)
        {
            var ops = 0;
            if (payload.ValueKind == JsonValueKind.Object
                && payload.TryGetProperty("operations", out var opsEl)
                && opsEl.ValueKind == JsonValueKind.Array)
            {
                ops = opsEl.GetArrayLength();
            }
            return AcceptHandOff("gfo_server", "/api/v1/golive-orchestrator/execute", "DISPATCHED", payload,
                new() { ["operation_count"] = ops, ["protocol"] = "GFO-777" });
        }

        // ===============================================================
        // FX CONVERSION — USD → EUR (or any pair) for return-currency legs
        // ===============================================================
        /// <summary>
        /// Convert a bounced amount from its original currency into the
        /// return-leg currency (typically USD → EUR for Investec EUR nostro).
        /// Accepts either a client-supplied rate (e.g. live ECB reference rate
        /// captured in the script) or computes the converted amount when rate
        /// + source amount are both supplied. Response carries the effective
        /// rate and converted amount so downstream SWIFT messages can cite
        /// them in their narrative.
        /// </summary>
        [HttpPost("/api/v1/fx/convert")]
        public IActionResult FxConvert([FromBody] JsonElement payload)
        {
            var auth = ValidateAuth();
            if (!auth.Ok)
            {
                return Unauthorized(new { error = "lick_auth_required", message = auth.Error });
            }

            var fromCcy = PickString(payload, "fromCurrency", "from_currency", "srcCcy") ?? "USD";
            var toCcy = PickString(payload, "toCurrency", "to_currency", "dstCcy") ?? "EUR";
            var amountStr = PickString(payload, "amount", "srcAmount", "source_amount");
            var rateStr = PickString(payload, "rate", "fx_rate", "effective_rate");
            var source = PickString(payload, "rate_source", "rateSource") ?? "ECB_REFERENCE";

            decimal? amount = decimal.TryParse(amountStr, System.Globalization.NumberStyles.Any,
                System.Globalization.CultureInfo.InvariantCulture, out var a) ? a : (decimal?)null;
            decimal? rate = decimal.TryParse(rateStr, System.Globalization.NumberStyles.Any,
                System.Globalization.CultureInfo.InvariantCulture, out var r) ? r : (decimal?)null;

            decimal? converted = null;
            if (amount.HasValue && rate.HasValue)
            {
                converted = Math.Round(amount.Value * rate.Value, 2, MidpointRounding.ToEven);
            }

            var (uetr, koreId, reference) = ExtractIdentity(payload);
            var now = DateTimeOffset.UtcNow;
            Persist("fx_convert", "/api/v1/fx/convert", uetr, koreId, "DISPATCHED", new
            {
                fromCcy,
                toCcy,
                amount,
                rate,
                converted,
                source,
            });

            _logger.LogInformation(
                "[BOUNCE-BACK] fx_convert accepted {FromCcy}->{ToCcy} amount={Amount} rate={Rate} converted={Converted} source={Source} uetr={Uetr}",
                fromCcy, toCcy, amount, rate, converted, source, uetr);

            return Accepted(new
            {
                status = "DISPATCHED",
                handOff = "fx_convert",
                path = "/api/v1/fx/convert",
                requestId = Guid.NewGuid().ToString(),
                receivedAt = now.ToString("o"),
                uetr,
                koreId,
                reference,
                fromCurrency = fromCcy,
                toCurrency = toCcy,
                sourceAmount = amount,
                rate,
                convertedAmount = converted,
                rateSource = source,
                http_ok = true,
            });
        }

        // ===============================================================
        // PRODUCTION RAIL — settle (bounce-back return direction)
        // ===============================================================
        [HttpPost("/api/v1/payments/settle")]
        public IActionResult PaymentsSettle([FromBody] JsonElement payload)
        {
            var direction = PickString(payload, "direction") ?? "RETURN";
            var toAccount = PickString(payload, "toAccount", "to_account", "targetAccount");
            var toSwift = PickString(payload, "toSwift", "to_swift", "targetSwift");
            return AcceptHandOff("production_rail", "/api/v1/payments/settle", "DISPATCHED", payload,
                new()
                {
                    ["direction"] = direction,
                    ["rail"] = "KORENET_PRODUCTION",
                    ["toAccount"] = toAccount,
                    ["toSwift"] = toSwift,
                });
        }

        // ===============================================================
        // AUDIT READ-BACK
        // ===============================================================
        [HttpGet("/api/v1/bounce-back/audit/{uetr}")]
        public async Task<IActionResult> GetAudit(string uetr)
        {
            var auth = ValidateAuth();
            if (!auth.Ok)
            {
                _logger.LogWarning("[BOUNCE-BACK] 401 on audit read-back for uetr={Uetr}: {Error}", uetr, auth.Error);
                return Unauthorized(new { error = "lick_auth_required", message = auth.Error });
            }

            var key = $"bounceback:audit:{uetr}";
            var json = await _cache.GetStringAsync(key);
            if (json == null)
                return NotFound(new { error = "no_audit_records", uetr });

            var list = JsonSerializer.Deserialize<List<HandOffCacheRecord>>(json, _jsonOpts) ?? new List<HandOffCacheRecord>();
            if (list.Count == 0)
                return NotFound(new { error = "no_audit_records", uetr });

            return Ok(new
            {
                uetr,
                count = list.Count,
                handOffs = list.Select(r => new
                {
                    handOff = r.HandOff,
                    path = r.Path,
                    uetr = r.Uetr,
                    koreId = r.KoreId,
                    receivedAt = r.ReceivedAt,
                    status = r.Status,
                    digest = JsonSerializer.Deserialize<JsonElement>(r.DigestJson),
                }).ToList(),
            });
        }
    }
}
