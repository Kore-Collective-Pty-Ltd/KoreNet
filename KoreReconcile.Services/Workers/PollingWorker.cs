using System.Security.Cryptography;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Hosting;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Options;
using KoreReconcile.Core.Domain;
using KoreReconcile.Core.StateMachine;
using KoreReconcile.Core.Validation;
using KoreReconcile.Data.Entities;
using KoreReconcile.Data.Repositories;
using KoreReconcile.Services.Connectors;
using EvidenceTypesDb = KoreReconcile.Data.Entities.EvidenceTypes;
using SourceTypesDb = KoreReconcile.Data.Entities.SourceTypes;

namespace KoreReconcile.Services.Workers
{
    /// <summary>
    /// Background worker that polls bank connectors for transaction status updates.
    /// Picks active transactions, runs connectors, updates evidence, and transitions state machine.
    /// </summary>
    public class PollingWorker : BackgroundService
    {
        private readonly IServiceProvider _serviceProvider;
        private readonly ILogger<PollingWorker> _logger;
        private readonly PollingWorkerConfiguration _config;

        private static Guid GenerateSecureCorrelationId()
        {
            var bytes = new byte[16];
            RandomNumberGenerator.Fill(bytes);
            return new Guid(bytes);
        }

        public PollingWorker(
            IServiceProvider serviceProvider,
            IOptions<PollingWorkerConfiguration> config,
            ILogger<PollingWorker> logger)
        {
            _serviceProvider = serviceProvider;
            _config = config.Value;
            _logger = logger;
        }

        protected override async Task ExecuteAsync(CancellationToken stoppingToken)
        {
            _logger.LogInformation("Polling worker starting with interval {IntervalSeconds}s", _config.IntervalSeconds);

            while (!stoppingToken.IsCancellationRequested)
            {
                try
                {
                    await ProcessPendingTransactionsAsync(stoppingToken);
                }
                catch (Exception ex)
                {
                    _logger.LogError(ex, "Error in polling worker cycle");
                }

                await Task.Delay(TimeSpan.FromSeconds(_config.IntervalSeconds), stoppingToken);
            }

            _logger.LogInformation("Polling worker stopping");
        }

        private async Task ProcessPendingTransactionsAsync(CancellationToken cancellationToken)
        {
            using var scope = _serviceProvider.CreateScope();
            var transactionRepo = scope.ServiceProvider.GetRequiredService<IReconcileTransactionRepository>();
            var legRepo = scope.ServiceProvider.GetRequiredService<IReconcileLegRepository>();
            var evidenceRepo = scope.ServiceProvider.GetRequiredService<IReconcileEvidenceRepository>();
            var pollRunRepo = scope.ServiceProvider.GetRequiredService<IReconcilePollRunRepository>();
            var incidentRepo = scope.ServiceProvider.GetRequiredService<IReconcileIncidentRepository>();
            var corridorConfigRepo = scope.ServiceProvider.GetRequiredService<ICorridorConfigurationRepository>();
            var stateMachine = scope.ServiceProvider.GetRequiredService<IReconcileStateMachine>();
            var uetrValidator = scope.ServiceProvider.GetRequiredService<IUetrValidator>();

            var pendingTransactions = await transactionRepo.GetPendingPollAsync(
                DateTime.UtcNow, 
                _config.BatchSize, 
                cancellationToken);

            var transactionList = pendingTransactions.ToList();
            if (transactionList.Count == 0)
            {
                _logger.LogDebug("No pending transactions to poll");
                return;
            }

            _logger.LogInformation("Processing {Count} pending transactions", transactionList.Count);

            var tasks = transactionList.Select(t => ProcessTransactionAsync(
                t, transactionRepo, legRepo, evidenceRepo, pollRunRepo, incidentRepo, 
                corridorConfigRepo, stateMachine, uetrValidator, scope.ServiceProvider, cancellationToken));

            await Task.WhenAll(tasks);
        }

        private async Task ProcessTransactionAsync(
            ReconcileTransactionEntity transaction,
            IReconcileTransactionRepository transactionRepo,
            IReconcileLegRepository legRepo,
            IReconcileEvidenceRepository evidenceRepo,
            IReconcilePollRunRepository pollRunRepo,
            IReconcileIncidentRepository incidentRepo,
            ICorridorConfigurationRepository corridorConfigRepo,
            IReconcileStateMachine stateMachine,
            IUetrValidator uetrValidator,
            IServiceProvider serviceProvider,
            CancellationToken cancellationToken)
        {
            var correlationId = GenerateSecureCorrelationId();
            using var logScope = _logger.BeginScope(new Dictionary<string, object>
            {
                ["TransactionId"] = transaction.Id,
                ["Uetr"] = transaction.Uetr,
                ["CorrelationId"] = correlationId
            });

            _logger.LogDebug("Processing transaction {TransactionId} in state {State}", transaction.Id, transaction.State);

            try
            {
                var corridorConfig = await corridorConfigRepo.GetBestMatchAsync(
                    transaction.SenderBankCode, 
                    transaction.BeneficiaryBankCode, 
                    transaction.Currency, 
                    cancellationToken);

                corridorConfig ??= await corridorConfigRepo.GetDefaultAsync(cancellationToken);

                var pollRun = await pollRunRepo.CreateAsync(new ReconcilePollRunEntity
                {
                    TransactionId = transaction.Id,
                    PollType = PollTypes.FULL_RECONCILE,
                    ConnectorName = "PollingWorker",
                    CorrelationId = correlationId
                }, cancellationToken);

                var startTime = DateTime.UtcNow;
                var evidenceList = new List<ReconcileEvidenceEntity>();
                string? eventToTrigger = null;

                var messageAckProvider = serviceProvider.GetService<IMessageAckProvider>();
                var nostroProvider = serviceProvider.GetService<INostroProvider>();
                var gpiProvider = serviceProvider.GetService<IGpiProvider>();
                var inboundVisibilityProvider = serviceProvider.GetService<IInboundVisibilityProvider>();

                if (transaction.State == ReconcileStates.NEW || transaction.State == ReconcileStates.ACK_RECEIVED)
                {
                    if (messageAckProvider != null)
                    {
                        var ackResult = await messageAckProvider.GetAckStatusAsync(transaction.Uetr, cancellationToken);
                        if (ackResult.Success && ackResult.AckReceived)
                        {
                            evidenceList.Add(CreateEvidence(transaction.Id, EvidenceTypesDb.ACK, SourceTypesDb.SENDER, 
                                transaction.SenderBankCode, ackResult.RawPayload, ackResult.AckTimestamp ?? DateTime.UtcNow));

                            // W6: record TransportAck into the canonical settlement-evidence
                            // store — delivery mechanics only, never settlement truth.
                            try
                            {
                                await KoreReconcileTruthGuards.RecordTransportAckAsync(
                                    transaction, "KORECON-ACK-PROVIDER", ackResult.RawPayload,
                                    correlationId.ToString("N"), cancellationToken);
                            }
                            catch (Exception truthEx)
                            {
                                _logger.LogWarning(truthEx, "Failed to record TransportAck truth fact for transaction {TransactionId}", transaction.Id);
                            }

                            if (transaction.State == ReconcileStates.NEW)
                            {
                                eventToTrigger = ReconcileEvents.ACK_OBSERVED;
                            }
                        }
                    }
                }

                if (transaction.State == ReconcileStates.ACK_RECEIVED || transaction.State == ReconcileStates.DEBIT_CONFIRMED)
                {
                    if (nostroProvider != null)
                    {
                        var nostroResult = await nostroProvider.GetNostroStatusAsync(
                            transaction.Uetr, transaction.Amount, transaction.Currency, cancellationToken);

                        if (nostroResult.Success && nostroResult.DebitConfirmed)
                        {
                            evidenceList.Add(CreateEvidence(transaction.Id, EvidenceTypesDb.NOSTRO_DEBIT, SourceTypesDb.NOSTRO_SYSTEM,
                                transaction.SenderBankCode, nostroResult.RawPayload, nostroResult.DebitTimestamp ?? DateTime.UtcNow));

                            var senderLeg = await legRepo.GetByTransactionIdAndLegTypeAsync(transaction.Id, "SENDER", cancellationToken);
                            if (senderLeg != null)
                            {
                                await legRepo.SetDebitConfirmedAsync(senderLeg.Id, nostroResult.DebitTimestamp ?? DateTime.UtcNow, 
                                    nostroResult.NostroReference, cancellationToken);

                                if (nostroResult.UetrTruncated || nostroResult.UetrMismatch)
                                {
                                    await legRepo.SetUetrMismatchAsync(senderLeg.Id, nostroResult.ObservedUetr ?? string.Empty, 
                                        nostroResult.UetrTruncated, cancellationToken);
                                }
                            }

                            if (nostroResult.UetrTruncated || nostroResult.UetrMismatch)
                            {
                                eventToTrigger = ReconcileEvents.MISMATCH_DETECTED;
                            }
                            else if (transaction.State == ReconcileStates.ACK_RECEIVED)
                            {
                                eventToTrigger = ReconcileEvents.DEBIT_OBSERVED;
                            }
                        }
                        else if (transaction.State == ReconcileStates.ACK_RECEIVED)
                        {
                            var ackTime = transaction.StateEnteredAt;
                            var slaMinutes = corridorConfig?.SlaAckToDebitMinutes ?? 120;
                            if (DateTime.UtcNow > ackTime.AddMinutes(slaMinutes))
                            {
                                eventToTrigger = ReconcileEvents.TIMEOUT_BREACHED;
                            }
                        }
                    }
                }

                if (transaction.State == ReconcileStates.DEBIT_CONFIRMED || 
                    transaction.State == ReconcileStates.CORRESPONDENT_IN_FLIGHT)
                {
                    if (gpiProvider != null)
                    {
                        var gpiResult = await gpiProvider.GetGpiStatusAsync(transaction.Uetr, cancellationToken);

                        if (gpiResult.Success)
                        {
                            evidenceList.Add(CreateEvidence(transaction.Id, EvidenceTypesDb.GPI_STATUS, SourceTypesDb.GPI_TRACKER,
                                gpiResult.CorrespondentBankCode ?? "SWIFT", gpiResult.RawPayload, gpiResult.LastUpdateTimestamp ?? DateTime.UtcNow));

                            var correspondentLeg = await legRepo.GetByTransactionIdAndLegTypeAsync(transaction.Id, "CORRESPONDENT", cancellationToken);
                            if (correspondentLeg != null)
                            {
                                await legRepo.SetGpiStatusAsync(correspondentLeg.Id, gpiResult.GpiStatus ?? string.Empty,
                                    gpiResult.ObservedUetr, gpiResult.LastUpdateTimestamp ?? DateTime.UtcNow, cancellationToken);

                                if (gpiResult.UetrTruncated || gpiResult.UetrMismatch)
                                {
                                    await legRepo.SetUetrMismatchAsync(correspondentLeg.Id, gpiResult.ObservedUetr ?? string.Empty,
                                        gpiResult.UetrTruncated, cancellationToken);
                                }
                            }

                            if (gpiResult.UetrTruncated || gpiResult.UetrMismatch)
                            {
                                eventToTrigger = ReconcileEvents.MISMATCH_DETECTED;
                            }
                            else if (gpiResult.CorrespondentHold)
                            {
                                eventToTrigger = ReconcileEvents.TIMEOUT_BREACHED;
                            }
                            else if (gpiResult.GpiStatus == "ACSP" && transaction.State == ReconcileStates.DEBIT_CONFIRMED)
                            {
                                eventToTrigger = ReconcileEvents.GPI_OBSERVED;
                            }
                        }
                    }
                }

                if (transaction.State == ReconcileStates.CORRESPONDENT_IN_FLIGHT ||
                    transaction.State == ReconcileStates.BENEFICIARY_INBOUND_VISIBLE)
                {
                    if (inboundVisibilityProvider != null)
                    {
                        var inboundResult = await inboundVisibilityProvider.GetInboundVisibilityAsync(
                            transaction.Uetr, transaction.Amount, transaction.Currency, cancellationToken);

                        if (inboundResult.Success)
                        {
                            var beneficiaryLeg = await legRepo.GetByTransactionIdAndLegTypeAsync(transaction.Id, "BENEFICIARY", cancellationToken);

                            if (inboundResult.InboundVisible)
                            {
                                evidenceList.Add(CreateEvidence(transaction.Id, EvidenceTypesDb.INBOUND_REF, SourceTypesDb.BENEFICIARY,
                                    transaction.BeneficiaryBankCode, inboundResult.RawPayload, inboundResult.InboundTimestamp ?? DateTime.UtcNow));

                                if (beneficiaryLeg != null)
                                {
                                    await legRepo.SetInboundVisibleAsync(beneficiaryLeg.Id, inboundResult.InboundTimestamp ?? DateTime.UtcNow, cancellationToken);
                                }

                                if (transaction.State == ReconcileStates.CORRESPONDENT_IN_FLIGHT)
                                {
                                    eventToTrigger = ReconcileEvents.INBOUND_OBSERVED;
                                }
                            }

                            if (inboundResult.CreditPosted)
                            {
                                evidenceList.Add(CreateEvidence(transaction.Id, EvidenceTypesDb.CREDIT_REF, SourceTypesDb.BENEFICIARY,
                                    transaction.BeneficiaryBankCode, inboundResult.RawPayload, inboundResult.CreditTimestamp ?? DateTime.UtcNow));

                                if (beneficiaryLeg != null)
                                {
                                    await legRepo.SetCreditConfirmedAsync(beneficiaryLeg.Id, inboundResult.CreditTimestamp ?? DateTime.UtcNow,
                                        inboundResult.CreditReference, cancellationToken);
                                }

                                // W6: record DestinationPosting into the canonical
                                // settlement-evidence store — a posting observed on the
                                // destination ledger. NEVER BeneficiaryCredit: the
                                // inbound provider observation is not authenticated
                                // beneficiary-bank credit evidence.
                                try
                                {
                                    await KoreReconcileTruthGuards.RecordDestinationPostingAsync(
                                        transaction, "KORECON-INBOUND-VISIBILITY", inboundResult.RawPayload,
                                        correlationId.ToString("N"), cancellationToken);
                                }
                                catch (Exception truthEx)
                                {
                                    _logger.LogWarning(truthEx, "Failed to record DestinationPosting truth fact for transaction {TransactionId}", transaction.Id);
                                }

                                eventToTrigger = ReconcileEvents.CREDIT_OBSERVED;
                            }
                        }
                    }
                }

                if (evidenceList.Count > 0)
                {
                    foreach (var evidence in evidenceList)
                    {
                        evidence.PollRunId = pollRun.Id;
                    }
                    await evidenceRepo.CreateManyAsync(evidenceList, cancellationToken);
                }

                if (!string.IsNullOrEmpty(eventToTrigger))
                {
                    var transitionRequest = new StateTransitionRequest
                    {
                        TransactionId = transaction.Id,
                        CurrentState = transaction.State,
                        EventType = eventToTrigger,
                        CorrelationId = correlationId.ToString("N"),
                        OperatorId = "PollingWorker",
                        Timestamp = DateTime.UtcNow
                    };

                    var transitionResult = stateMachine.ProcessEvent(transitionRequest);

                    if (transitionResult.Success)
                    {
                        await transactionRepo.UpdateStateAsync(transaction.Id, transitionResult.NewState, transaction.State, cancellationToken);
                        await pollRunRepo.SetStateChangedAsync(pollRun.Id, transaction.State, transitionResult.NewState, eventToTrigger, cancellationToken);

                        _logger.LogInformation("Transaction {TransactionId} transitioned from {OldState} to {NewState} via {Event}",
                            transaction.Id, transaction.State, transitionResult.NewState, eventToTrigger);

                        if (transitionResult.EscalationRequired)
                        {
                            await CreateIncidentAsync(transaction, transitionResult, incidentRepo, cancellationToken);
                        }
                    }
                    else
                    {
                        _logger.LogWarning("State transition failed for transaction {TransactionId}: {Errors}",
                            transaction.Id, string.Join(", ", transitionResult.Errors));
                    }
                }

                var durationMs = (int)(DateTime.UtcNow - startTime).TotalMilliseconds;
                var outcome = evidenceList.Count > 0 || !string.IsNullOrEmpty(eventToTrigger) 
                    ? PollOutcomes.SUCCESS_EVIDENCE_ADDED 
                    : PollOutcomes.SUCCESS_NO_CHANGE;

                await pollRunRepo.CompleteAsync(pollRun.Id, outcome, $"Evidence: {evidenceList.Count}, Event: {eventToTrigger ?? "none"}", durationMs, cancellationToken);

                var nextPollTime = DateTime.UtcNow.AddSeconds(corridorConfig?.PollIntervalSeconds ?? _config.IntervalSeconds);
                await transactionRepo.UpdateNextPollTimeAsync(transaction.Id, nextPollTime, cancellationToken);
                await transactionRepo.IncrementPollCountAsync(transaction.Id, cancellationToken);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error processing transaction {TransactionId}", transaction.Id);
            }
        }

        private static ReconcileEvidenceEntity CreateEvidence(long transactionId, string evidenceType, string sourceType, 
            string sourceBank, string? rawPayload, DateTime observedAt)
        {
            return new ReconcileEvidenceEntity
            {
                TransactionId = transactionId,
                EvidenceType = evidenceType,
                SourceType = sourceType,
                SourceBank = sourceBank,
                PayloadRedactedJson = rawPayload,
                ObservedAt = observedAt,
                ProcessedAt = DateTime.UtcNow
            };
        }

        private async Task CreateIncidentAsync(
            ReconcileTransactionEntity transaction,
            StateTransitionResult transitionResult,
            IReconcileIncidentRepository incidentRepo,
            CancellationToken cancellationToken)
        {
            var category = transitionResult.NewState switch
            {
                ReconcileStates.HOLD_SENDER_NOSTRO_NOT_DEBITED => IncidentCategoriesDb.NOSTRO_NOT_RELEASED,
                ReconcileStates.HOLD_UETR_MISMATCH_OR_TRUNCATED => IncidentCategoriesDb.UETR_MISMATCH,
                ReconcileStates.HOLD_CORRESPONDENT_RECON => IncidentCategoriesDb.CORRESPONDENT_HOLD,
                ReconcileStates.HOLD_POSSIBLE_DUPLICATE => IncidentCategoriesDb.POSSIBLE_DUPLICATE,
                _ => IncidentCategoriesDb.MANUAL_INTERVENTION_REQUIRED
            };

            var escalationTarget = transitionResult.EscalationTarget?.ToString() ?? EscalationTargets.INTERNAL;

            var incident = new ReconcileIncidentEntity
            {
                TransactionId = transaction.Id,
                Severity = IncidentSeverities.HIGH,
                Category = category,
                EscalationTarget = escalationTarget,
                Title = $"{category} for UETR {transaction.Uetr}",
                Description = $"Transaction {transaction.Id} entered state {transitionResult.NewState} requiring escalation to {escalationTarget}.",
                TriggeredByState = transitionResult.NewState,
                TriggeredByEvent = transitionResult.EventType,
                AutomationPaused = category == IncidentCategoriesDb.POSSIBLE_DUPLICATE
            };

            await incidentRepo.CreateAsync(incident, cancellationToken);
            _logger.LogWarning("Created incident {Category} for transaction {TransactionId}", category, transaction.Id);
        }
    }

    /// <summary>
    /// Configuration for the polling worker.
    /// </summary>
    public class PollingWorkerConfiguration
    {
        public int IntervalSeconds { get; set; } = 60;
        public int BatchSize { get; set; } = 100;
        public bool Enabled { get; set; } = true;
    }
}
