using Microsoft.AspNetCore.Mvc;
using KoreNet.API.Services;
using Stripe;
using System.Text.Json;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/v1/webhooks")]
    public class StripeWebhookController : ControllerBase
    {
        private readonly IStripeWebhookService _stripeWebhookService;
        private readonly ILogger<StripeWebhookController> _logger;
        private readonly IConfiguration _configuration;

        public StripeWebhookController(
            IStripeWebhookService stripeWebhookService,
            ILogger<StripeWebhookController> logger,
            IConfiguration configuration)
        {
            _stripeWebhookService = stripeWebhookService;
            _logger = logger;
            _configuration = configuration;
        }

        [HttpPost("stripe-vault")]
        public async Task<IActionResult> HandleStripeWebhook()
        {
            var signature = Request.Headers["Stripe-Signature"].FirstOrDefault();
            if (string.IsNullOrEmpty(signature))
            {
                _logger.LogWarning("Stripe webhook received without signature");
                return BadRequest("Missing Stripe signature");
            }

            string payload;
            using (var reader = new StreamReader(Request.Body))
            {
                payload = await reader.ReadToEndAsync();
            }

            if (string.IsNullOrEmpty(payload))
            {
                _logger.LogWarning("Stripe webhook received with empty payload");
                return BadRequest("Empty payload");
            }

            if (!await _stripeWebhookService.ValidateWebhookSignatureAsync(payload, signature))
            {
                _logger.LogWarning("Invalid Stripe webhook signature");
                return BadRequest("Invalid signature");
            }

            try
            {
                var webhookSecret = _configuration["Stripe:WebhookSecret"] ?? 
                                  Environment.GetEnvironmentVariable("STRIPE_WEBHOOK_SECRET");
                
                var stripeEvent = EventUtility.ConstructEvent(payload, signature, webhookSecret);
                
                _logger.LogInformation("Processing Stripe webhook event: {EventId} ({EventType})", 
                    stripeEvent.Id, stripeEvent.Type);

                await _stripeWebhookService.ProcessWebhookEventAsync(stripeEvent, payload);

                _logger.LogInformation("Successfully processed Stripe webhook event: {EventId}", stripeEvent.Id);
                return Ok(new { received = true, eventId = stripeEvent.Id });
            }
            catch (StripeException ex)
            {
                _logger.LogError(ex, "Stripe exception processing webhook");
                return BadRequest($"Stripe error: {ex.Message}");
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error processing Stripe webhook");
                return StatusCode(500, $"Webhook processing failed: {ex.Message}");
            }
        }

        [HttpGet("stripe-vault/health")]
        public IActionResult Health()
        {
            return Ok(new
            {
                status = "healthy",
                service = "stripe-webhook",
                timestamp = DateTime.UtcNow,
                version = "1.0.0"
            });
        }

        [HttpGet("stripe-vault/ready")]
        public IActionResult Ready()
        {
            return Ok(new
            {
                status = "ready",
                service = "stripe-webhook",
                timestamp = DateTime.UtcNow
            });
        }

        [HttpPost("stripe-vault/test")]
        public async Task<IActionResult> TestWebhook([FromBody] JsonElement testPayload)
        {
            try
            {
                _logger.LogInformation("Test webhook endpoint called");
                
                return Ok(new
                {
                    message = "Test webhook received",
                    timestamp = DateTime.UtcNow,
                    payload = testPayload
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error in test webhook");
                return StatusCode(500, ex.Message);
            }
        }

        [HttpGet("stripe-vault/status/{paymentIntentId}")]
        public async Task<IActionResult> GetPaymentStatus(string paymentIntentId)
        {
            try
            {
                var status = await _stripeWebhookService.GetPaymentStatusAsync(paymentIntentId);
                return Ok(status);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error getting payment status for {PaymentIntentId}", paymentIntentId);
                return StatusCode(500, ex.Message);
            }
        }
    }
}
