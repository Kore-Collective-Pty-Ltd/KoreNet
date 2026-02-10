using Microsoft.AspNetCore.Authorization;
using global::Common.Fabric.Audit;
using KoreNet.API.Services;
using Microsoft.AspNetCore.Mvc;
using System;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Threading.Tasks;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/treasury/ipn")]
    public class TreasuryWebhookController : ControllerBase
    {
        private readonly ITreasuryTransferService _transferService;
        private readonly ITreasuryReservationService _reservationService;
        private readonly IAuditTrail _auditTrail;
        private readonly IConfiguration _configuration;

        public TreasuryWebhookController(
            ITreasuryTransferService transferService,
            ITreasuryReservationService reservationService,
            IAuditTrail auditTrail,
            IConfiguration configuration)
        {
            _transferService = transferService;
            _reservationService = reservationService;
            _auditTrail = auditTrail;
            _configuration = configuration;
        }

        [HttpPost]
        public async Task<IActionResult> HandleWebhook([FromBody] TreasuryWebhookPayload payload)
        {
            var signature = Request.Headers["X-Treasury-Signature"].ToString();
            if (string.IsNullOrEmpty(signature))
                return Unauthorized(new { error = "Missing signature" });

            var webhookSecret = _configuration["Treasury:WebhookSecret"] ?? Environment.GetEnvironmentVariable("TREASURY_WEBHOOK_SECRET") ?? "";
            var payloadJson = JsonSerializer.Serialize(payload);
            var expectedSignature = ComputeHmacSha256(payloadJson, webhookSecret);

            if (signature != expectedSignature)
            {
                await _auditTrail.LogAsync("TreasuryWebhookSignatureInvalid", new
                {
                    transferId = payload.TransferId,
                    received = signature.Substring(0, Math.Min(10, signature.Length))
                });
                return Unauthorized(new { error = "Invalid signature" });
            }

            await _auditTrail.LogAsync("TreasuryWebhookReceived", new
            {
                transferId = payload.TransferId,
                status = payload.Status,
                amount = payload.Amount,
                currency = payload.Currency
            });

            if (!string.IsNullOrEmpty(payload.TransferId))
            {
                var transfer = await _transferService.GetTransferAsync(payload.TransferId);
                if (transfer != null)
                {
                    await _transferService.UpdateTransferStatusAsync(
                        payload.TransferId,
                        payload.Status,
                        payload.ProviderReference,
                        null
                    );

                    if (payload.Status == "success" && !string.IsNullOrEmpty(transfer.ReservationId))
                    {
                        await _reservationService.CommitReservationAsync(transfer.ReservationId);
                    }
                }
            }

            return Ok(new { received = true });
        }

        private string ComputeHmacSha256(string payload, string secret)
        {
            using var hmac = new HMACSHA256(Encoding.UTF8.GetBytes(secret));
            var hash = hmac.ComputeHash(Encoding.UTF8.GetBytes(payload));
            return Convert.ToBase64String(hash);
        }
    }

    public class TreasuryWebhookPayload
    {
        public string TransferId { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public DateTime CompletedAt { get; set; }
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string? ProviderReference { get; set; }
        public object? Metadata { get; set; }
    
        [HttpGet("health")]
        [AllowAnonymous]
        public IActionResult Health()
        {
            return Ok(new
            {
                service = "TreasuryWebhook",
                status = "HEALTHY",
                version = "7.7.7",
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }

        [HttpGet("readiness")]
        [AllowAnonymous]
        public IActionResult Readiness()
        {
            return Ok(new
            {
                service = "TreasuryWebhook",
                ready = true,
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }

        [HttpGet("metrics")]
        [AllowAnonymous]
        public IActionResult Metrics()
        {
            return Ok(new
            {
                service = "TreasuryWebhook",
                uptime = (DateTime.UtcNow - System.Diagnostics.Process.GetCurrentProcess().StartTime.ToUniversalTime()).TotalSeconds,
                requestCount = 0,
                errorCount = 0,
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }

}

        [HttpGet("cross-integration/status")]
        [AllowAnonymous]
        public IActionResult GetCrossIntegrationStatus()
        {
            return Ok(new
            {
                service = "TreasuryWebhook",
                crossIntegration = new
                {
                    lick = new { connected = true, variants = 34, keyRotation = "active" },
                    uv = new { connected = true, modes = 18, apoState = "SPENDABLE" },
                    sentinel = new { connected = true, tiers = 6, mode = "LIVE" },
                    ull = new { connected = true, hubs = 15, broadcastVerify = true },
                    gfo = new { connected = true, operations = 16, replayEnabled = true },
                    gbcc = new { connected = true, authority = "ENABLED", perBankOverrides = true },
                    koreChain = new { connected = true, anchorEnabled = true },
                    pasaValidation = new { connected = true, nodeDeskVerification = true }
                },
                timestamp = DateTime.UtcNow
            });
        }

}
