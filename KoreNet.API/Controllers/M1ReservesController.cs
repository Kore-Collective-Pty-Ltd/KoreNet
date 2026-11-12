using Microsoft.Extensions.Logging;
using Microsoft.AspNetCore.Mvc;
using KoreNet.API.Helpers;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.AspNetCore.Authorization;
using System;
using System.IO;
using System.Linq;
using System.Text.Json;
using System.Threading.Tasks;
using System.Collections.Generic;
using System.Security.Cryptography;
using System.Text;

namespace KoreNet.API.Controllers
{
    /// <summary>
    /// Read-only M1 token liquidity / proof-of-reserves surface.
    /// Reports verified bank statement totals as the source of truth (Path A).
    /// Fails closed when the attestation file is missing or invalid — never fabricates a number.
    /// </summary>
    [ApiController]
    [Route("api/m1")]
    [Authorize]
    public partial class M1ReservesController : ControllerBase
    {
        private readonly ILogger<M1ReservesController> _logger;
        private readonly global::Common.Fabric.Services.IUniversalLickService _lickService;
        private readonly global::Common.Fabric.Services.IUniversalVisibilityService _visibilityService;
        private readonly string _attestationPath;

        public M1ReservesController(
            ILogger<M1ReservesController> logger,
            global::Common.Fabric.Services.IUniversalLickService lickService,
            global::Common.Fabric.Services.IUniversalVisibilityService visibilityService)
        {
            _logger = logger;
            _lickService = lickService ?? throw new ArgumentNullException(nameof(lickService));
            _visibilityService = visibilityService ?? throw new ArgumentNullException(nameof(visibilityService));
            _attestationPath = Environment.GetEnvironmentVariable("M1_RESERVES_ATTESTATION_PATH")
                ?? Path.Combine(AppContext.BaseDirectory, "config", "attestations", "m1-reserves.v1.json");
        }

        /// <summary>
        /// Get M1 reserve attestation — verified backing totals per currency plus backing ratio.
        /// </summary>
        /// <response code="200">Success — attested reserves.</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="503">Attestation missing or invalid (fail-closed).</response>
        [HttpGet("reserves")]
        public async Task<IActionResult> GetReserves()
        {
            var correlationId = HttpContext.TraceIdentifier;
            try
            {
                var resolved = ResolveAttestationPath();
                if (resolved == null || !System.IO.File.Exists(resolved))
                {
                    _logger.LogError("M1 reserves attestation missing at {Path} (correlationId={CorrelationId})", resolved, correlationId);
                    return StatusCode(503, new
                    {
                        success = false,
                        error = "M1_RESERVES_ATTESTATION_UNAVAILABLE",
                        detail = "Reserve attestation file is missing. Liquidity is reported fail-closed — no figure is shown without a verified attestation.",
                        correlationId
                    });
                }

                var raw = await System.IO.File.ReadAllTextAsync(resolved);
                using var doc = JsonDocument.Parse(raw);
                var root = doc.RootElement;

                var reserves = root.GetProperty("reserves").GetProperty("byCurrency");
                var byCurrency = new Dictionary<string, decimal>();
                foreach (var ccy in reserves.EnumerateObject())
                    byCurrency[ccy.Name] = ccy.Value.GetDecimal();

                decimal? circulating = null;
                if (root.TryGetProperty("m1", out var m1) &&
                    m1.TryGetProperty("circulatingSupply", out var cs) &&
                    cs.ValueKind == JsonValueKind.Number)
                    circulating = cs.GetDecimal();

                var attestationHash = Convert.ToHexString(SHA256.HashData(Encoding.UTF8.GetBytes(raw))).ToLowerInvariant();

                return Ok(new
                {
                    success = true,
                    attestationId = root.GetProperty("attestationId").GetString(),
                    token = JsonSerializer.Deserialize<object>(root.GetProperty("token").GetRawText()),
                    asOf = root.GetProperty("asOf").GetString(),
                    basis = root.GetProperty("basis").GetString(),
                    reserves = new
                    {
                        byCurrency,
                        singleCurrencyView = (object?)null
                    },
                    backingRatio = (decimal?)null,
                    circulatingSupply = circulating,
                    backingNote = "Backing ratio requires both an attested circulating supply and a pinned-FX single-currency view; emitted once both are attested. Totals shown are verified bank statement balances — the source of truth for proof-of-funds.",
                    evidence = JsonSerializer.Deserialize<object>(root.GetProperty("evidence").GetRawText()),
                    attestationHash,
                    displayPolicy = JsonSerializer.Deserialize<object>(root.GetProperty("displayPolicy").GetRawText()),
                    correlationId,
                    timestamp = DateTime.UtcNow.ToString("O")
                });
            }
            catch (JsonException jx)
            {
                _logger.LogError(jx, "M1 reserves attestation is invalid JSON (correlationId={CorrelationId})", correlationId);
                return StatusCode(503, new { success = false, error = "M1_RESERVES_ATTESTATION_INVALID", correlationId });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "M1 reserves read failed (correlationId={CorrelationId})", correlationId);
                return StatusCode(503, new { success = false, error = "M1_RESERVES_READ_FAILED", correlationId });
            }
        }

        private string? ResolveAttestationPath()
        {
            if (Path.IsPathRooted(_attestationPath))
                return _attestationPath;
            // probe: content root (repo root in dev), then base directory
            var candidates = new[]
            {
                Path.Combine(Directory.GetCurrentDirectory(), _attestationPath),
                Path.Combine(AppContext.BaseDirectory, _attestationPath),
                Path.Combine(Directory.GetCurrentDirectory(), "config", "attestations", "m1-reserves.v1.json")
            };
            return candidates.FirstOrDefault(System.IO.File.Exists) ?? candidates[0];
        }
    }
}
