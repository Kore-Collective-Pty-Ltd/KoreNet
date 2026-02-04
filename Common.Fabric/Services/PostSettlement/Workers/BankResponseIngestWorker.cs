using System;
using System.Collections.Generic;
using System.Security.Cryptography;
using System.Text;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Hosting;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Configuration;
using KoreNet.Common.Enums;
using Common.Fabric.Audit;

namespace Common.Fabric.Services.PostSettlement.Workers
{
    public class BankResponseIngestWorker : BackgroundService
    {
        private readonly ILogger<BankResponseIngestWorker> _logger;
        private readonly IServiceProvider _serviceProvider;
        private readonly IConfiguration _configuration;
        private readonly TimeSpan _pollInterval;

        public BankResponseIngestWorker(
            ILogger<BankResponseIngestWorker> logger,
            IServiceProvider serviceProvider,
            IConfiguration configuration)
        {
            _logger = logger;
            _serviceProvider = serviceProvider;
            _configuration = configuration;

            _pollInterval = TimeSpan.FromSeconds(
                configuration.GetValue<int>("PostSettlement:BankResponseIngest:PollIntervalSeconds", 30));
        }

        protected override async Task ExecuteAsync(CancellationToken stoppingToken)
        {
            _logger.LogInformation(
                "BankResponseIngestWorker starting - processing bank ACKs and settlement confirmations");

            while (!stoppingToken.IsCancellationRequested)
            {
                try
                {
                    await ProcessPendingIngestionsAsync(stoppingToken);
                }
                catch (Exception ex)
                {
                    _logger.LogError(ex, "Error in BankResponseIngestWorker processing cycle");
                }

                await Task.Delay(_pollInterval, stoppingToken);
            }

            _logger.LogInformation("BankResponseIngestWorker stopping");
        }

        private async Task ProcessPendingIngestionsAsync(CancellationToken ct)
        {
            using var scope = _serviceProvider.CreateScope();
            var auditTrail = scope.ServiceProvider.GetRequiredService<IAuditTrail>();
            var classificationService = scope.ServiceProvider.GetService<IPaymentClassificationService>();

            _logger.LogDebug("BankResponseIngestWorker: Checking for pending bank responses");

            var pendingResponses = new List<BankResponsePayload>();

            foreach (var response in pendingResponses)
            {
                await ProcessBankResponseAsync(response, classificationService, auditTrail, ct);
            }

            if (pendingResponses.Count > 0)
            {
                _logger.LogInformation(
                    "BankResponseIngestWorker: Processed {Count} bank responses",
                    pendingResponses.Count);
            }
        }

        private async Task ProcessBankResponseAsync(
            BankResponsePayload response,
            IPaymentClassificationService? classificationService,
            IAuditTrail auditTrail,
            CancellationToken ct)
        {
            try
            {
                _logger.LogInformation(
                    "Processing bank response {ResponseId} for payment {PaymentId}, type: {ResponseType}",
                    response.ResponseId, response.PaymentId, response.ResponseType);

                var payloadHash = ComputePayloadHash(response.RawPayload);

                var isDuplicate = await CheckDuplicateAsync(payloadHash, ct);
                if (isDuplicate)
                {
                    _logger.LogWarning(
                        "Duplicate bank response detected for payment {PaymentId}, hash: {Hash}",
                        response.PaymentId, payloadHash);

                    await auditTrail.LogAsync("BankResponseDuplicateSkipped", new
                    {
                        response.ResponseId,
                        response.PaymentId,
                        PayloadHash = payloadHash,
                        SkippedAt = DateTime.UtcNow
                    });

                    return;
                }

                switch (response.ResponseType)
                {
                    case BankResponseType.ACK:
                        await ProcessBankAckAsync(response, payloadHash, auditTrail, ct);
                        break;
                    case BankResponseType.SETTLEMENT_CONFIRMATION:
                        await ProcessSettlementConfirmationAsync(response, payloadHash, auditTrail, ct);
                        break;
                    case BankResponseType.POSTING_VISIBILITY:
                        await ProcessPostingVisibilityAsync(response, payloadHash, auditTrail, ct);
                        break;
                    default:
                        _logger.LogWarning(
                            "Unknown bank response type {ResponseType} for payment {PaymentId}",
                            response.ResponseType, response.PaymentId);
                        break;
                }

                if (classificationService != null)
                {
                    await TriggerReclassificationAsync(response.PaymentId, classificationService, auditTrail, ct);
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex,
                    "Failed to process bank response {ResponseId} for payment {PaymentId}",
                    response.ResponseId, response.PaymentId);
            }
        }

        private async Task ProcessBankAckAsync(
            BankResponsePayload response,
            string payloadHash,
            IAuditTrail auditTrail,
            CancellationToken ct)
        {
            _logger.LogInformation(
                "Processing bank ACK for payment {PaymentId}, role: {BankRole}, status: {AckStatus}",
                response.PaymentId, response.BankRole, response.AckStatus);

            var bankAck = new BankAckRecord
            {
                Id = new Guid(RandomNumberGenerator.GetBytes(16)),
                PaymentId = response.PaymentId,
                BankRole = response.BankRole ?? BankRole.CLEARING_SYSTEM,
                BankName = response.BankName ?? "Unknown",
                Swift = response.Swift,
                AckStatus = response.AckStatus ?? AckStatus.ACCEPTED,
                AckRef = response.AckRef ?? $"ACK-{DateTime.UtcNow:yyyyMMddHHmmss}",
                AckAt = response.ResponseAt ?? DateTime.UtcNow,
                RawPayloadHash = payloadHash
            };

            await auditTrail.LogAsync("BankAckIngested", bankAck);

            _logger.LogInformation(
                "Bank ACK {AckId} ingested for payment {PaymentId}",
                bankAck.Id, response.PaymentId);
        }

        private async Task ProcessSettlementConfirmationAsync(
            BankResponsePayload response,
            string payloadHash,
            IAuditTrail auditTrail,
            CancellationToken ct)
        {
            _logger.LogInformation(
                "Processing settlement confirmation for payment {PaymentId}, clearing system: {ClearingSystem}",
                response.PaymentId, response.ClearingSystem);

            var confirmation = new SettlementConfirmationRecord
            {
                Id = new Guid(RandomNumberGenerator.GetBytes(16)),
                PaymentId = response.PaymentId,
                ClearingSystem = response.ClearingSystem ?? ClearingSystem.OTHER,
                ClearingRef = response.ClearingRef ?? $"CLR-{DateTime.UtcNow:yyyyMMddHHmmss}",
                ConfirmedAt = response.ResponseAt ?? DateTime.UtcNow,
                Status = response.SettlementStatus ?? KoreNet.Common.Enums.SettlementStatus.PROCESSED,
                RawPayloadHash = payloadHash,
                Source = response.Source ?? ConfirmationSource.WEBHOOK
            };

            await auditTrail.LogAsync("SettlementConfirmationIngested", confirmation);

            _logger.LogInformation(
                "Settlement confirmation {ConfirmationId} ingested for payment {PaymentId}",
                confirmation.Id, response.PaymentId);
        }

        private async Task ProcessPostingVisibilityAsync(
            BankResponsePayload response,
            string payloadHash,
            IAuditTrail auditTrail,
            CancellationToken ct)
        {
            _logger.LogInformation(
                "Processing posting visibility update for payment {PaymentId}",
                response.PaymentId);

            var visibility = new PostingVisibilityRecord
            {
                Id = new Guid(RandomNumberGenerator.GetBytes(16)),
                PaymentId = response.PaymentId,
                IsCustomerVisible = response.IsCustomerVisible ?? false,
                AvailableBalanceIndicated = response.AvailableBalanceIndicated ?? false,
                LastCheckedAt = DateTime.UtcNow,
                HoldCode = response.HoldCode,
                HoldReason = response.HoldReason,
                OpsTicket = response.OpsTicket,
                Notes = response.Notes
            };

            await auditTrail.LogAsync("PostingVisibilityIngested", visibility);

            _logger.LogInformation(
                "Posting visibility {VisibilityId} ingested for payment {PaymentId}, visible: {IsVisible}",
                visibility.Id, response.PaymentId, visibility.IsCustomerVisible);
        }

        private async Task TriggerReclassificationAsync(
            Guid paymentId,
            IPaymentClassificationService classificationService,
            IAuditTrail auditTrail,
            CancellationToken ct)
        {
            _logger.LogDebug("Triggering reclassification for payment {PaymentId}", paymentId);

            var result = await classificationService.ClassifyPaymentAsync(paymentId, ct);

            if (result.StateChanged)
            {
                await auditTrail.LogAsync("PaymentReclassified", new
                {
                    result.PaymentId,
                    result.PreviousState,
                    result.NewState,
                    result.PreviousVisibilityState,
                    result.NewVisibilityState,
                    result.ShouldFreeze,
                    result.FreezeReason,
                    result.ShouldArmTrigger,
                    result.TriggerTypeToArm,
                    result.ClassificationReason,
                    result.ClassifiedAt
                });

                _logger.LogInformation(
                    "Payment {PaymentId} reclassified: {PreviousState} -> {NewState}",
                    paymentId, result.PreviousState, result.NewState);
            }
        }

        private string ComputePayloadHash(string? rawPayload)
        {
            if (string.IsNullOrEmpty(rawPayload))
            {
                return $"EMPTY-{new Guid(RandomNumberGenerator.GetBytes(16)):N}";
            }

            using var sha256 = SHA256.Create();
            var bytes = Encoding.UTF8.GetBytes(rawPayload);
            var hash = sha256.ComputeHash(bytes);
            return Convert.ToBase64String(hash);
        }

        private Task<bool> CheckDuplicateAsync(string payloadHash, CancellationToken ct)
        {
            return Task.FromResult(false); // Production: sync result wrapped
        }
    }

    public enum BankResponseType
    {
        ACK,
        SETTLEMENT_CONFIRMATION,
        POSTING_VISIBILITY
    }

    public class BankResponsePayload
    {
        public Guid ResponseId { get; set; }
        public Guid PaymentId { get; set; }
        public BankResponseType ResponseType { get; set; }
        public string? RawPayload { get; set; }
        public DateTime? ResponseAt { get; set; }

        public BankRole? BankRole { get; set; }
        public string? BankName { get; set; }
        public string? Swift { get; set; }
        public AckStatus? AckStatus { get; set; }
        public string? AckRef { get; set; }

        public ClearingSystem? ClearingSystem { get; set; }
        public string? ClearingRef { get; set; }
        public KoreNet.Common.Enums.SettlementStatus? SettlementStatus { get; set; }
        public ConfirmationSource? Source { get; set; }

        public bool? IsCustomerVisible { get; set; }
        public bool? AvailableBalanceIndicated { get; set; }
        public string? HoldCode { get; set; }
        public string? HoldReason { get; set; }
        public string? OpsTicket { get; set; }
        public string? Notes { get; set; }
    }

    public class BankAckRecord
    {
        public Guid Id { get; set; }
        public Guid PaymentId { get; set; }
        public BankRole BankRole { get; set; }
        public string BankName { get; set; } = string.Empty;
        public string? Swift { get; set; }
        public AckStatus AckStatus { get; set; }
        public string AckRef { get; set; } = string.Empty;
        public DateTime AckAt { get; set; }
        public string RawPayloadHash { get; set; } = string.Empty;
    }

    public class SettlementConfirmationRecord
    {
        public Guid Id { get; set; }
        public Guid PaymentId { get; set; }
        public ClearingSystem ClearingSystem { get; set; }
        public string ClearingRef { get; set; } = string.Empty;
        public DateTime ConfirmedAt { get; set; }
        public KoreNet.Common.Enums.SettlementStatus Status { get; set; }
        public string RawPayloadHash { get; set; } = string.Empty;
        public ConfirmationSource Source { get; set; }
    }

    public class PostingVisibilityRecord
    {
        public Guid Id { get; set; }
        public Guid PaymentId { get; set; }
        public bool IsCustomerVisible { get; set; }
        public bool AvailableBalanceIndicated { get; set; }
        public DateTime LastCheckedAt { get; set; }
        public string? HoldCode { get; set; }
        public string? HoldReason { get; set; }
        public string? OpsTicket { get; set; }
        public string? Notes { get; set; }
    }
}
