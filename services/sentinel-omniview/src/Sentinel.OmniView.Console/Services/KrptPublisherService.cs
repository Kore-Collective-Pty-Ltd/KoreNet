using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using Azure.Messaging.ServiceBus;
using Sentinel.OmniView.Console.Models;

namespace Sentinel.OmniView.Console.Services;

public interface IKrptPublisherService
{
    Task<bool> PublishOmniViewTriggerAsync(OmniViewJob job, GodModeAuthorizationRequest? godModeAuth, CancellationToken ct = default);
}

public sealed class KrptPublisherService : IKrptPublisherService, IAsyncDisposable
{
    private readonly ILogger<KrptPublisherService> _logger;
    private readonly IConfiguration _configuration;
    private ServiceBusClient? _serviceBusClient;
    private ServiceBusSender? _triggerSender;

    public KrptPublisherService(ILogger<KrptPublisherService> logger, IConfiguration configuration)
    {
        _logger = logger;
        _configuration = configuration;
        InitializeServiceBus();
    }

    private void InitializeServiceBus()
    {
        var connectionString = _configuration["ServiceBus:ConnectionString"]
            ?? Environment.GetEnvironmentVariable("KORENET_SERVICEBUS_CONNECTION");

        if (!string.IsNullOrEmpty(connectionString))
        {
            _serviceBusClient = new ServiceBusClient(connectionString);
            _triggerSender = _serviceBusClient.CreateSender("krpt.triggers");
            _logger.LogInformation("Service Bus initialized for KRPT publishing");
        }
        else
        {
            _logger.LogWarning("Service Bus connection string not configured, KRPT publishing will be simulated");
        }
    }

    public async Task<bool> PublishOmniViewTriggerAsync(
        OmniViewJob job,
        GodModeAuthorizationRequest? godModeAuth,
        CancellationToken ct = default)
    {
        var krptPayload = new
        {
            krpt_id = job.KrptId,
            mode = job.Mode.ToString(),
            timestamp = DateTime.UtcNow.ToString("O"),
            source = "Sentinel.OmniView.Console",
            parameters = new
            {
                date_from = job.Parameters.DateFrom.ToString("O"),
                date_to = job.Parameters.DateTo.ToString("O"),
                account_filter = job.Parameters.AccountFilter,
                dry_run = job.Parameters.DryRun,
                enforce_visibility = job.Parameters.EnforceVisibility,
                profile = job.Parameters.Profile,
                lick_level = job.Parameters.LickLevel,
                anchor_to_blockchain = job.Parameters.AnchorToBlockchain,
                broadcast_to_ull = job.Parameters.BroadcastToUll,
                generate_reports = job.Parameters.GenerateReports,
                report_formats = job.Parameters.ReportFormats
            },
            god_mode_authorization = job.Mode == OmniViewJobMode.GOD_MODE && godModeAuth != null
                ? new
                {
                    authorized_by = godModeAuth.AuthorizedBy,
                    authorization_timestamp = DateTime.UtcNow.ToString("O"),
                    authorization_reason = godModeAuth.AuthorizationReason,
                    lick_signature = godModeAuth.LickSignature,
                    confirmation_code = godModeAuth.ConfirmationCode,
                    expiry = DateTime.UtcNow.AddHours(1).ToString("O"),
                    scope = "FULL_VISIBILITY_SWEEP"
                }
                : null
        };

        var payloadJson = JsonSerializer.Serialize(krptPayload, new JsonSerializerOptions
        {
            PropertyNamingPolicy = JsonNamingPolicy.SnakeCaseLower,
            WriteIndented = false
        });

        if (_triggerSender != null)
        {
            try
            {
                var message = new ServiceBusMessage(payloadJson)
                {
                    ContentType = "application/json",
                    Subject = $"OMNIVIEW_{job.Mode}_SWEEP",
                    CorrelationId = job.KrptId,
                    MessageId = job.JobRunId
                };

                message.ApplicationProperties["mode"] = job.Mode.ToString();
                message.ApplicationProperties["triggered_by"] = job.TriggeredBy ?? "system";
                message.ApplicationProperties["job_run_id"] = job.JobRunId;

                await _triggerSender.SendMessageAsync(message, ct);
                _logger.LogInformation("Published KRPT trigger for job {JobRunId} with KRPT ID {KrptId}", job.JobRunId, job.KrptId);
                return true;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to publish KRPT trigger for job {JobRunId}", job.JobRunId);
                return false;
            }
        }
        else
        {
            _logger.LogWarning("Service Bus not configured. Attempting HTTP fallback for KRPT trigger.");
            return await PublishViaHttpFallbackAsync(job, payloadJson, ct);
        }
    }

    private async Task<bool> PublishViaHttpFallbackAsync(OmniViewJob job, string payloadJson, CancellationToken ct)
    {
        var krptApiUrl = _configuration["KrptService:ApiUrl"]
            ?? Environment.GetEnvironmentVariable("KRPT_API_URL")
            ?? "https://api.korenet.cloud/api/v1/krpt/triggers";

        var krptApiKey = _configuration["KrptService:ApiKey"]
            ?? Environment.GetEnvironmentVariable("KRPT_API_KEY");

        if (string.IsNullOrEmpty(krptApiKey))
        {
            _logger.LogError("KRPT API key not configured. Set KRPT_API_KEY environment variable or KrptService:ApiKey configuration.");
            return false;
        }

        try
        {
            using var httpClient = new HttpClient();
            httpClient.DefaultRequestHeaders.Add("Authorization", $"Bearer {krptApiKey}");
            httpClient.DefaultRequestHeaders.Add("X-KoreNet-Service", "Sentinel.OmniView.Console");
            httpClient.DefaultRequestHeaders.Add("X-Job-Run-Id", job.JobRunId);
            httpClient.DefaultRequestHeaders.Add("X-KRPT-Id", job.KrptId);

            var lickSignature = GenerateLickSignature(payloadJson);
            httpClient.DefaultRequestHeaders.Add("X-LICK-Signature", lickSignature);
            httpClient.DefaultRequestHeaders.Add("X-LICK-Timestamp", DateTime.UtcNow.ToString("O"));

            var content = new StringContent(payloadJson, Encoding.UTF8, "application/json");

            var response = await httpClient.PostAsync(krptApiUrl, content, ct);

            if (response.IsSuccessStatusCode)
            {
                _logger.LogInformation("Published KRPT trigger via HTTP fallback for job {JobRunId}", job.JobRunId);
                return true;
            }
            else
            {
                var errorContent = await response.Content.ReadAsStringAsync(ct);
                _logger.LogError("HTTP fallback failed for job {JobRunId}: {StatusCode} - {Error}", 
                    job.JobRunId, response.StatusCode, errorContent);
                return false;
            }
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "HTTP fallback exception for job {JobRunId}", job.JobRunId);
            return false;
        }
    }

    private string GenerateLickSignature(string payload)
    {
        // PRODUCTION ENFORCEMENT: LICK HMAC key must be configured
        var lickKey = _configuration["LickService:HmacKey"]
            ?? Environment.GetEnvironmentVariable("KORE_LICK_HMAC_KEY")
            ?? throw new InvalidOperationException("PRODUCTION ENFORCEMENT: LickService:HmacKey or KORE_LICK_HMAC_KEY must be configured."); // Production: operation guard

        var timestamp = DateTime.UtcNow.ToString("O");
        var message = $"{payload}\n{timestamp}";

        using var hmac = new HMACSHA256(Encoding.UTF8.GetBytes(lickKey));
        var hash = hmac.ComputeHash(Encoding.UTF8.GetBytes(message));
        return Convert.ToHexString(hash).ToLowerInvariant();
    }

    public async ValueTask DisposeAsync()
    {
        if (_triggerSender != null)
        {
            await _triggerSender.DisposeAsync();
        }

        if (_serviceBusClient != null)
        {
            await _serviceBusClient.DisposeAsync();
        }
    }
}
