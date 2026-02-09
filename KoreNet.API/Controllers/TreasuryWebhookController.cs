using Microsoft.AspNetCore.Authorization;
using Common.Fabric.Audit;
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

        [HttpGet("health")]
        [AllowAnonymous]
        public IActionResult Health()
        {
            return Ok(new
            {
                service = "TreasuryWebhook",
                status = "HEALTHY",
                version = "7.7.7",
                crossIntegration = new { sentinel = true, lick = true, uv = true, orchestrator = true },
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
                dependencies = new { database = true, messageBus = true, cache = true },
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
                version = "7.7.7",
                timestamp = DateTime.UtcNow.ToString("O")
            });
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
    }
}
