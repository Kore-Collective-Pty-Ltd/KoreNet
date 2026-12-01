using System;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using KoreNet.API.Services;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Logging;

namespace KoreNet.API.Controllers
{
    /// <summary>
    /// M1 settlement finalization legs backed by Azure SQL (KoreNetProd).
    /// Each endpoint persists the authoritative record to
    /// fabric.settlement_transactions + ledger.ledger_entries and returns the
    /// deterministic IDs the caller uses for subsequent legs.
    /// </summary>
    [ApiController]
    public class M1SettlementLegsController : ControllerBase
    {
        private readonly IM1SettlementStore _store;
        private readonly ILogger<M1SettlementLegsController> _logger;

        public M1SettlementLegsController(
            IM1SettlementStore store,
            ILogger<M1SettlementLegsController> logger)
        {
            _store = store;
            _logger = logger;
        }

        private static M1SettlementLeg ToLeg(JsonElement body)
        {
            string? Str(params string[] names)
            {
                foreach (var n in names)
                {
                    if (body.TryGetProperty(n, out var el) && el.ValueKind == JsonValueKind.String)
                        return el.GetString();
                }
                return null;
            }

            decimal? Amount()
            {
                foreach (var n in new[] { "amount", "Amount" })
                {
                    if (body.TryGetProperty(n, out var el))
                    {
                        if (el.ValueKind == JsonValueKind.Number && el.TryGetDecimal(out var d)) return d;
                        if (el.ValueKind == JsonValueKind.String && decimal.TryParse(el.GetString(), out var s)) return s;
                    }
                }
                return null;
            }

            bool ApiOk()
            {
                if (body.TryGetProperty("apiOk", out var el) && el.ValueKind is JsonValueKind.True or JsonValueKind.False)
                    return el.GetBoolean();
                return true;
            }

            return new M1SettlementLeg
            {
                SettlementId = Str("settlementId", "SettlementId"),
                TransactionId = Str("transactionId", "TransactionId"),
                LedgerId = Str("ledgerId", "LedgerId"),
                VaultId = Str("vaultId", "VaultId"),
                Amount = Amount(),
                Currency = Str("currency", "Currency"),
                LockId = Str("lockId", "LockId", "lockReference"),
                ClassificationId = Str("classificationId", "ClassificationId"),
                BroadcastId = Str("broadcastId", "BroadcastId", "ullBroadcastId"),
                KoreId = Str("koreId", "KoreId"),
                Uetr = Str("uetr", "Uetr"),
                TxHash = Str("txHash", "blockchainAnchor", "TxHash"),
                StageStatus = Str("stageStatus", "StageStatus"),
                ApiOk = ApiOk(),
                ApiResultJson = body.GetRawText(),
                DetailJson = Str("detailJson", "DetailJson"),
            };
        }

        /// <summary>POST /api/settlement/lock — persist the settlement lock to Azure SQL.</summary>
        [HttpPost("/api/settlement/lock")]
        [Authorize]
        public async Task<IActionResult> SettlementLock([FromBody] JsonElement body, CancellationToken ct)
        {
            var leg = ToLeg(body);
            leg.StageStatus = "SETTLEMENT_LOCK";
            var result = await _store.RecordSettlementLockAsync(leg, ct);

            if (!result.Persisted)
            {
                _logger.LogError("Settlement lock persistence failed: {Error}", result.Error);
                return StatusCode(500, new { success = false, error = result.Error, settlementId = result.SettlementId });
            }

            return Ok(new
            {
                success = true,
                lockId = leg.LockId ?? result.SettlementId,
                settlementId = result.SettlementId,
                status = leg.ApiOk ? "LOCKED" : "RECORDED",
                persisted = true,
            });
        }

        /// <summary>POST /api/vault/{vaultId}/classify — persist M1 classification to Azure SQL.</summary>
        [HttpPost("/api/vault/{vaultId}/classify")]
        [Authorize]
        public async Task<IActionResult> VaultClassify(string vaultId, [FromBody] JsonElement body, CancellationToken ct)
        {
            var leg = ToLeg(body);
            leg.VaultId = vaultId;
            leg.StageStatus = "M1_CLASSIFICATION";
            var result = await _store.RecordClassificationAsync(leg, ct);

            if (!result.Persisted)
            {
                _logger.LogError("M1 classification persistence failed: {Error}", result.Error);
                return StatusCode(500, new { success = false, error = result.Error, settlementId = result.SettlementId });
            }

            return Ok(new
            {
                success = true,
                classificationId = leg.ClassificationId ?? result.SettlementId,
                settlementId = result.SettlementId,
                status = leg.ApiOk ? "FINALIZED" : "RECORDED",
                persisted = true,
            });
        }

        /// <summary>POST /api/broadcast/{system} — record a KoreNet system broadcast leg to Azure SQL.</summary>
        [HttpPost("/api/broadcast/{system}")]
        [Authorize]
        public async Task<IActionResult> SystemBroadcast(string system, [FromBody] JsonElement body, CancellationToken ct)
        {
            var leg = ToLeg(body);
            leg.StageStatus = "KORENET_SYSTEM_BROADCAST";
            var success = leg.ApiOk;
            var error = body.TryGetProperty("error", out var errEl) ? errEl.GetString() : null;
            var result = await _store.RecordSystemBroadcastAsync(leg, system, success, error, ct);

            if (!result.Persisted)
            {
                _logger.LogError("System broadcast persistence failed for {System}: {Error}", system, result.Error);
                return StatusCode(500, new { success = false, system, error = result.Error });
            }

            return Ok(new { success = true, system, persisted = true, settlementId = result.SettlementId });
        }
    }
}
