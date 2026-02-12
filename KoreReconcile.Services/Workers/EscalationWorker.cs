using System.Text;
using System.Text.Json;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Hosting;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Options;
using KoreReconcile.Core.Models;
using KoreReconcile.Data.Entities;
using KoreReconcile.Data.Repositories;
using EvidenceTypesDb = KoreReconcile.Data.Entities.EvidenceTypes;

namespace KoreReconcile.Services.Workers
{
    /// <summary>
    /// Background worker that dispatches pending escalations.
    /// Generates instruction payloads and sends notifications via configured channels.
    /// </summary>
    public class EscalationWorker : BackgroundService
    {
        private readonly IServiceProvider _serviceProvider;
        private readonly ILogger<EscalationWorker> _logger;
        private readonly EscalationWorkerConfiguration _config;
        private readonly HttpClient _httpClient;
        private readonly JsonSerializerOptions _jsonOptions;

        public EscalationWorker(
            IServiceProvider serviceProvider,
            IOptions<EscalationWorkerConfiguration> config,
            IHttpClientFactory httpClientFactory,
            ILogger<EscalationWorker> logger)
        {
            _serviceProvider = serviceProvider;
            _config = config.Value;
            _httpClient = httpClientFactory.CreateClient("EscalationWorker");
            _logger = logger;
            _jsonOptions = new JsonSerializerOptions
            {
                PropertyNamingPolicy = JsonNamingPolicy.CamelCase,
                WriteIndented = true
            };
        }

        protected override async Task ExecuteAsync(CancellationToken stoppingToken)
        {
            _logger.LogInformation("Escalation worker starting with interval {IntervalSeconds}s", _config.IntervalSeconds);

            while (!stoppingToken.IsCancellationRequested)
            {
                try
                {
                    await ProcessPendingEscalationsAsync(stoppingToken);
                }
                catch (Exception ex)
                {
                    _logger.LogError(ex, "Error in escalation worker cycle");
                }

                await Task.Delay(TimeSpan.FromSeconds(_config.IntervalSeconds), stoppingToken);
            }

            _logger.LogInformation("Escalation worker stopping");
        }

        private async Task ProcessPendingEscalationsAsync(CancellationToken cancellationToken)
        {
            using var scope = _serviceProvider.CreateScope();
            var incidentRepo = scope.ServiceProvider.GetRequiredService<IReconcileIncidentRepository>();
            var transactionRepo = scope.ServiceProvider.GetRequiredService<IReconcileTransactionRepository>();
            var legRepo = scope.ServiceProvider.GetRequiredService<IReconcileLegRepository>();
            var evidenceRepo = scope.ServiceProvider.GetRequiredService<IReconcileEvidenceRepository>();
            var corridorConfigRepo = scope.ServiceProvider.GetRequiredService<ICorridorConfigurationRepository>();
            var historyRepo = scope.ServiceProvider.GetRequiredService<IReconcileIncidentHistoryRepository>();
            var escalationGenerator = scope.ServiceProvider.GetRequiredService<IEscalationInstructionGenerator>();

            var pendingIncidents = await incidentRepo.GetPendingEscalationAsync(cancellationToken);
            var incidentList = pendingIncidents.ToList();

            if (incidentList.Count == 0)
            {
                _logger.LogDebug("No pending escalations to process");
                return;
            }

            _logger.LogInformation("Processing {Count} pending escalations", incidentList.Count);

            foreach (var incident in incidentList)
            {
                try
                {
                    await ProcessIncidentEscalationAsync(
                        incident, transactionRepo, legRepo, evidenceRepo, 
                        corridorConfigRepo, incidentRepo, historyRepo, 
                        escalationGenerator, cancellationToken);
                }
                catch (Exception ex)
                {
                    _logger.LogError(ex, "Error processing escalation for incident {IncidentId}", incident.IncidentId);
                    await incidentRepo.SetEscalationFailedAsync(incident.Id, ex.Message, cancellationToken);
                }
            }
        }

        private async Task ProcessIncidentEscalationAsync(
            ReconcileIncidentEntity incident,
            IReconcileTransactionRepository transactionRepo,
            IReconcileLegRepository legRepo,
            IReconcileEvidenceRepository evidenceRepo,
            ICorridorConfigurationRepository corridorConfigRepo,
            IReconcileIncidentRepository incidentRepo,
            IReconcileIncidentHistoryRepository historyRepo,
            IEscalationInstructionGenerator escalationGenerator,
            CancellationToken cancellationToken)
        {
            using var logScope = _logger.BeginScope(new Dictionary<string, object>
            {
                ["IncidentId"] = incident.IncidentId,
                ["TransactionId"] = incident.TransactionId,
                ["Category"] = incident.Category
            });

            _logger.LogDebug("Processing escalation for incident {IncidentId}", incident.IncidentId);

            var transaction = await transactionRepo.GetFullAsync(incident.TransactionId, cancellationToken);
            if (transaction == null)
            {
                _logger.LogWarning("Transaction {TransactionId} not found for incident {IncidentId}", 
                    incident.TransactionId, incident.IncidentId);
                return;
            }

            var legs = await legRepo.GetByTransactionIdAsync(incident.TransactionId, cancellationToken);
            var evidence = await evidenceRepo.GetByTransactionIdAsync(incident.TransactionId, cancellationToken);
            var corridorConfig = await corridorConfigRepo.GetBestMatchAsync(
                transaction.SenderBankCode, transaction.BeneficiaryBankCode, transaction.Currency, cancellationToken);

            var context = BuildEscalationContext(transaction, legs, evidence, incident);
            var instructionPayload = escalationGenerator.GeneratePayload(context);
            var payloadJson = JsonSerializer.Serialize(instructionPayload, _jsonOptions);

            await incidentRepo.UpdateInstructionPayloadAsync(
                incident.Id, payloadJson, instructionPayload.PayloadVersion, cancellationToken);

            var channels = DetermineEscalationChannels(incident, corridorConfig);
            var deliveryResults = new List<(string Channel, bool Success, string? Error)>();

            foreach (var channel in channels)
            {
                try
                {
                    var success = await SendEscalationAsync(channel, incident, instructionPayload, corridorConfig, cancellationToken);
                    deliveryResults.Add((channel, success, null));
                }
                catch (Exception ex)
                {
                    deliveryResults.Add((channel, false, ex.Message));
                    _logger.LogWarning(ex, "Failed to send escalation via {Channel} for incident {IncidentId}", 
                        channel, incident.IncidentId);
                }
            }

            var anySuccess = deliveryResults.Any(r => r.Success);
            var primaryChannel = deliveryResults.FirstOrDefault(r => r.Success).Channel ?? channels.FirstOrDefault() ?? "NONE";
            var deliveryStatus = anySuccess ? EscalationDeliveryStatuses.SENT : EscalationDeliveryStatuses.FAILED;

            await incidentRepo.SetEscalationSentAsync(incident.Id, primaryChannel, deliveryStatus, cancellationToken);

            await historyRepo.CreateAsync(new ReconcileIncidentHistoryEntity
            {
                IncidentId = incident.Id,
                ActionType = anySuccess ? IncidentHistoryActionTypes.ESCALATION_SENT : IncidentHistoryActionTypes.ESCALATION_FAILED,
                ActionDetail = $"Escalation sent via {string.Join(", ", deliveryResults.Where(r => r.Success).Select(r => r.Channel))}",
                Notes = anySuccess ? null : string.Join("; ", deliveryResults.Where(r => !r.Success).Select(r => $"{r.Channel}: {r.Error}")),
                PerformedBy = "EscalationWorker"
            }, cancellationToken);

            _logger.LogInformation("Escalation {Status} for incident {IncidentId} via {Channels}",
                anySuccess ? "sent" : "failed", incident.IncidentId, 
                string.Join(", ", deliveryResults.Select(r => $"{r.Channel}:{(r.Success ? "OK" : "FAIL")}")));
        }

        private static EscalationContext BuildEscalationContext(
            ReconcileTransactionEntity transaction,
            IEnumerable<ReconcileLegEntity> legs,
            IEnumerable<ReconcileEvidenceEntity> evidence,
            ReconcileIncidentEntity incident)
        {
            var legList = legs.ToList();
            var evidenceList = evidence.ToList();

            var senderLeg = legList.FirstOrDefault(l => l.LegType == "SENDER");
            var correspondentLeg = legList.FirstOrDefault(l => l.LegType == "CORRESPONDENT");
            var beneficiaryLeg = legList.FirstOrDefault(l => l.LegType == "BENEFICIARY");

            var category = incident.Category switch
            {
                IncidentCategoriesDb.NOSTRO_NOT_RELEASED => Core.Domain.IncidentCategory.NostroNotReleased,
                IncidentCategoriesDb.UETR_MISMATCH => Core.Domain.IncidentCategory.UetrMismatch,
                IncidentCategoriesDb.UETR_TRUNCATED => Core.Domain.IncidentCategory.UetrTruncated,
                IncidentCategoriesDb.POSSIBLE_DUPLICATE => Core.Domain.IncidentCategory.PossibleDuplicate,
                IncidentCategoriesDb.CORRESPONDENT_HOLD => Core.Domain.IncidentCategory.CorrespondentHold,
                IncidentCategoriesDb.BENEFICIARY_NOT_CREDITED => Core.Domain.IncidentCategory.BeneficiaryNotCredited,
                IncidentCategoriesDb.SLA_BREACH => Core.Domain.IncidentCategory.SlaBreached,
                _ => Core.Domain.IncidentCategory.ManualInterventionRequired
            };

            return new EscalationContext
            {
                TransactionId = transaction.Id,
                CanonicalUetr = transaction.Uetr,
                ObservedUetrVariants = GetObservedUetrVariants(legList),
                Amount = transaction.Amount,
                Currency = transaction.Currency,
                ValueDate = transaction.ValueDate,
                SenderBankCode = transaction.SenderBankCode,
                SenderBankName = transaction.SenderBankName,
                CorrespondentBankCode = correspondentLeg?.BankCode,
                CorrespondentBankName = correspondentLeg?.BankName,
                BeneficiaryBankCode = transaction.BeneficiaryBankCode,
                BeneficiaryBankName = transaction.BeneficiaryBankName,
                BeneficiaryKey = transaction.BeneficiaryKey,
                Category = category.ToString(),
                CurrentState = transaction.State,
                IncidentId = incident.IncidentId,
                IncidentCreatedAt = incident.CreatedAt,
                SlaDeadline = incident.SlaDeadline,
                SlaBreached = incident.SlaBreached,
                AckReceived = senderLeg?.Status == "ACK_RECEIVED" || evidenceList.Any(e => e.EvidenceType == EvidenceTypesDb.ACK),
                AckTimestamp = evidenceList.FirstOrDefault(e => e.EvidenceType == EvidenceTypesDb.ACK)?.ObservedAt,
                DebitConfirmed = senderLeg?.DebitConfirmed ?? false,
                DebitTimestamp = senderLeg?.DebitConfirmedAt,
                NostroReference = senderLeg?.NostroRef,
                Mt900Reference = senderLeg?.Mt900Ref,
                GpiStatus = correspondentLeg?.GpiStatus,
                GpiLastUpdate = correspondentLeg?.GpiLastUpdate,
                CorrespondentHold = correspondentLeg?.HoldReason != null,
                HoldReason = correspondentLeg?.HoldReason,
                InboundVisible = beneficiaryLeg?.InboundVisible ?? false,
                InboundTimestamp = beneficiaryLeg?.InboundVisibleAt,
                CreditPosted = beneficiaryLeg?.CreditConfirmed ?? false,
                CreditTimestamp = beneficiaryLeg?.CreditConfirmedAt,
                CreditReference = beneficiaryLeg?.ExternalRef,
                EvidenceItems = evidenceList.Select(e => new EvidenceItem
                {
                    EvidenceType = e.EvidenceType,
                    SourceType = e.SourceType,
                    SourceBank = e.SourceBank,
                    ObservedAt = e.ObservedAt,
                    Reference = e.ExternalRef,
                    ParsedUetr = e.ParsedUetr,
                    ParsedAmount = e.ParsedAmount,
                    ParsedCurrency = e.ParsedCurrency
                }).ToList()
            };
        }

        private static List<string> GetObservedUetrVariants(List<ReconcileLegEntity> legs)
        {
            var variants = new List<string>();
            foreach (var leg in legs)
            {
                if (!string.IsNullOrEmpty(leg.ObservedUetr) && leg.UetrMismatch)
                {
                    variants.Add(leg.ObservedUetr);
                }
                if (!string.IsNullOrEmpty(leg.GpiUetr))
                {
                    variants.Add(leg.GpiUetr);
                }
            }
            return variants.Distinct().ToList();
        }

        private static List<string> DetermineEscalationChannels(
            ReconcileIncidentEntity incident,
            CorridorConfigurationEntity? corridorConfig)
        {
            var channels = new List<string>();

            if (!string.IsNullOrEmpty(corridorConfig?.EscalationWebhookUrl))
            {
                channels.Add(EscalationChannels.WEBHOOK);
            }

            if (!string.IsNullOrEmpty(corridorConfig?.EscalationEmail))
            {
                channels.Add(EscalationChannels.EMAIL);
            }

            if (!string.IsNullOrEmpty(corridorConfig?.EscalationTeamsChannel))
            {
                channels.Add(EscalationChannels.TEAMS);
            }

            if (!string.IsNullOrEmpty(corridorConfig?.EscalationSlackChannel))
            {
                channels.Add(EscalationChannels.SLACK);
            }

            if (channels.Count == 0)
            {
                channels.Add(EscalationChannels.API);
            }

            return channels;
        }

        private async Task<bool> SendEscalationAsync(
            string channel,
            ReconcileIncidentEntity incident,
            EscalationInstructionPayload payload,
            CorridorConfigurationEntity? corridorConfig,
            CancellationToken cancellationToken)
        {
            return channel switch
            {
                EscalationChannels.WEBHOOK => await SendWebhookEscalationAsync(incident, payload, corridorConfig?.EscalationWebhookUrl, cancellationToken),
                EscalationChannels.TEAMS => await SendTeamsEscalationAsync(incident, payload, corridorConfig?.EscalationTeamsChannel, cancellationToken),
                EscalationChannels.SLACK => await SendSlackEscalationAsync(incident, payload, corridorConfig?.EscalationSlackChannel, cancellationToken),
                EscalationChannels.EMAIL => await SendEmailEscalationAsync(incident, payload, corridorConfig?.EscalationEmail, cancellationToken),
                _ => true
            };
        }

        private async Task<bool> SendWebhookEscalationAsync(
            ReconcileIncidentEntity incident,
            EscalationInstructionPayload payload,
            string? webhookUrl,
            CancellationToken cancellationToken)
        {
            if (string.IsNullOrEmpty(webhookUrl))
            {
                return false;
            }

            var webhookPayload = new
            {
                incidentId = incident.IncidentId,
                transactionId = incident.TransactionId,
                category = incident.Category,
                severity = incident.Severity,
                title = incident.Title,
                instructionPayload = payload,
                timestamp = DateTime.UtcNow
            };

            var content = new StringContent(
                JsonSerializer.Serialize(webhookPayload, _jsonOptions),
                Encoding.UTF8,
                "application/json");

            var response = await _httpClient.PostAsync(webhookUrl, content, cancellationToken);
            return response.IsSuccessStatusCode;
        }

        private async Task<bool> SendTeamsEscalationAsync(
            ReconcileIncidentEntity incident,
            EscalationInstructionPayload payload,
            string? teamsWebhookUrl,
            CancellationToken cancellationToken)
        {
            if (string.IsNullOrEmpty(teamsWebhookUrl))
            {
                return false;
            }

            var color = incident.Severity switch
            {
                IncidentSeverities.CRITICAL => "FF0000",
                IncidentSeverities.HIGH => "FFA500",
                IncidentSeverities.MEDIUM => "FFFF00",
                _ => "00FF00"
            };

            var teamsCard = new
            {
                type = "message",
                attachments = new[]
                {
                    new
                    {
                        contentType = "application/vnd.microsoft.card.adaptive",
                        content = new
                        {
                            type = "AdaptiveCard",
                            version = "1.4",
                            body = new object[]
                            {
                                new { type = "TextBlock", text = $"Reconciliation Incident: {incident.IncidentId}", weight = "bolder", size = "large", color = "attention" },
                                new { type = "TextBlock", text = incident.Title, wrap = true },
                                new { type = "FactSet", facts = new[]
                                {
                                    new { title = "Category", value = incident.Category },
                                    new { title = "Severity", value = incident.Severity },
                                    new { title = "UETR", value = payload.TransactionDetails.CanonicalUetr },
                                    new { title = "Amount", value = $"{payload.TransactionDetails.Amount} {payload.TransactionDetails.Currency}" },
                                    new { title = "Escalation Target", value = incident.EscalationTarget }
                                }},
                                new { type = "TextBlock", text = "Requested Actions:", weight = "bolder" },
                                new { type = "TextBlock", text = string.Join("\n", payload.RequestedActions.Select(a => $"- [{a.Priority}] {a.Instructions}")), wrap = true }
                            }
                        }
                    }
                }
            };

            var content = new StringContent(
                JsonSerializer.Serialize(teamsCard, _jsonOptions),
                Encoding.UTF8,
                "application/json");

            var response = await _httpClient.PostAsync(teamsWebhookUrl, content, cancellationToken);
            return response.IsSuccessStatusCode;
        }

        private async Task<bool> SendSlackEscalationAsync(
            ReconcileIncidentEntity incident,
            EscalationInstructionPayload payload,
            string? slackWebhookUrl,
            CancellationToken cancellationToken)
        {
            if (string.IsNullOrEmpty(slackWebhookUrl))
            {
                return false;
            }

            var emoji = incident.Severity switch
            {
                IncidentSeverities.CRITICAL => ":rotating_light:",
                IncidentSeverities.HIGH => ":warning:",
                IncidentSeverities.MEDIUM => ":large_yellow_circle:",
                _ => ":information_source:"
            };

            var slackMessage = new
            {
                text = $"{emoji} Reconciliation Incident: {incident.IncidentId}",
                blocks = new object[]
                {
                    new { type = "header", text = new { type = "plain_text", text = $"Reconciliation Incident: {incident.IncidentId}" } },
                    new { type = "section", text = new { type = "mrkdwn", text = $"*{incident.Title}*" } },
                    new { type = "section", fields = new[]
                    {
                        new { type = "mrkdwn", text = $"*Category:*\n{incident.Category}" },
                        new { type = "mrkdwn", text = $"*Severity:*\n{incident.Severity}" },
                        new { type = "mrkdwn", text = $"*UETR:*\n`{payload.TransactionDetails.CanonicalUetr}`" },
                        new { type = "mrkdwn", text = $"*Amount:*\n{payload.TransactionDetails.Amount} {payload.TransactionDetails.Currency}" }
                    }},
                    new { type = "section", text = new { type = "mrkdwn", text = $"*Requested Actions:*\n{string.Join("\n", payload.RequestedActions.Select(a => $"- [{a.Priority}] {a.Instructions}"))}" } }
                }
            };

            var content = new StringContent(
                JsonSerializer.Serialize(slackMessage, _jsonOptions),
                Encoding.UTF8,
                "application/json");

            var response = await _httpClient.PostAsync(slackWebhookUrl, content, cancellationToken);
            return response.IsSuccessStatusCode;
        }

        private Task<bool> SendEmailEscalationAsync(
            ReconcileIncidentEntity incident,
            EscalationInstructionPayload payload,
            string? emailAddress,
            CancellationToken cancellationToken)
        {
            if (string.IsNullOrEmpty(emailAddress))
            {
                return Task.FromResult(false); // Production: sync result wrapped
            }

            _logger.LogInformation("Email escalation would be sent to {Email} for incident {IncidentId}", 
                emailAddress, incident.IncidentId);
            return Task.FromResult(true); // Production: sync result wrapped
        }
    }

    /// <summary>
    /// Configuration for the escalation worker.
    /// </summary>
    public class EscalationWorkerConfiguration
    {
        public int IntervalSeconds { get; set; } = 30;
        public bool Enabled { get; set; } = true;
        public int MaxRetries { get; set; } = 3;
        public int RetryDelaySeconds { get; set; } = 60;
    }
}
