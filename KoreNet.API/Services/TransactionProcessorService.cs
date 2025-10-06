using KoreNet.API.Models;
using Common.Fabric.Messaging;
using Common.Fabric.Audit;
using Common.Fabric.Services;
using System.Diagnostics;
using System.Text.Json;

namespace KoreNet.API.Services
{
    public interface ITransactionProcessorService
    {
        Task<ProcessingResult> ProcessTransactionBatchAsync(ProcessTransactionBatchRequest request);
        Task<ProcessingResult> ProcessFromDocumentsAsync(ProcessFromDocumentsRequest request);
        Task<ProcessingStatus?> GetProcessingStatusAsync(string processingId);
        Task<Dictionary<string, decimal>?> GetSettlementReportAsync(string processingId);
        Task HandleTransactionEventAsync(TransactionEventWebhookRequest request);
    }

    public class TransactionProcessorService : ITransactionProcessorService
    {
        private readonly IMessageBus _messageBus;
        private readonly IAuditTrail _auditTrail;
        private readonly IReconciliationService _reconciliationService;
        private readonly ILogger<TransactionProcessorService> _logger;
        private readonly IConfiguration _configuration;
        
        // In-memory store for demo - in production, use Redis/database
        private static readonly Dictionary<string, ProcessingStatus> _processingStatuses = new();
        private static readonly Dictionary<string, Dictionary<string, decimal>> _settlementReports = new();

        public TransactionProcessorService(
            IMessageBus messageBus,
            IAuditTrail auditTrail,
            IReconciliationService reconciliationService,
            ILogger<TransactionProcessorService> logger,
            IConfiguration configuration)
        {
            _messageBus = messageBus;
            _auditTrail = auditTrail;
            _reconciliationService = reconciliationService;
            _logger = logger;
            _configuration = configuration;
        }

        public async Task<ProcessingResult> ProcessTransactionBatchAsync(ProcessTransactionBatchRequest request)
        {
            var processingId = request.ProcessingId ?? Guid.NewGuid().ToString();
            var stopwatch = Stopwatch.StartNew();

            var processingStatus = new ProcessingStatus
            {
                ProcessingId = processingId,
                Status = "processing",
                StartedAt = DateTime.UtcNow,
                TotalTransactions = request.Transactions.Count
            };
            _processingStatuses[processingId] = processingStatus;

            try
            {
                _logger.LogInformation("Starting transaction batch processing: {ProcessingId}, Count: {Count}", 
                    processingId, request.Transactions.Count);

                var result = new ProcessingResult
                {
                    ProcessingId = processingId,
                    Success = true
                };

                var settlementTotals = new Dictionary<string, decimal>();
                var errors = new List<string>();

                foreach (var transaction in request.Transactions)
                {
                    try
                    {
                        await ProcessSingleTransactionAsync(transaction, request, processingId);
                        result.ProcessedCount++;
                        
                        // Update settlement totals
                        if (transaction.Status == "completed")
                        {
                            if (settlementTotals.ContainsKey(transaction.Currency))
                                settlementTotals[transaction.Currency] += transaction.Amount;
                            else
                                settlementTotals[transaction.Currency] = transaction.Amount;
                        }

                        processingStatus.ProcessedTransactions = result.ProcessedCount;
                    }
                    catch (Exception ex)
                    {
                        result.FailedCount++;
                        processingStatus.FailedTransactions = result.FailedCount;
                        
                        var error = $"Transaction {transaction.Id} failed: {ex.Message}";
                        errors.Add(error);
                        processingStatus.Errors.Add(error);
                        
                        _logger.LogError(ex, "Failed to process transaction {TransactionId}", transaction.Id);
                    }
                }

                result.SettlementReport = settlementTotals;
                result.Errors = errors;
                result.Success = errors.Count == 0;

                // Store settlement report
                _settlementReports[processingId] = settlementTotals;

                // Mark processing as completed
                processingStatus.Status = result.Success ? "completed" : "completed_with_errors";
                processingStatus.CompletedAt = DateTime.UtcNow;

                // Publish completion event
                await _messageBus.PublishAsync("transaction.batch.completed", new
                {
                    ProcessingId = processingId,
                    Result = result,
                    Duration = stopwatch.Elapsed,
                    Timestamp = DateTime.UtcNow
                });

                _logger.LogInformation("Completed batch processing: {ProcessingId}, Processed: {Processed}, Failed: {Failed}, Duration: {Duration}ms",
                    processingId, result.ProcessedCount, result.FailedCount, stopwatch.ElapsedMilliseconds);

                return result;
            }
            catch (Exception ex)
            {
                processingStatus.Status = "failed";
                processingStatus.CompletedAt = DateTime.UtcNow;
                processingStatus.Errors.Add($"Batch processing failed: {ex.Message}");

                _logger.LogError(ex, "Batch processing failed: {ProcessingId}", processingId);
                throw;
            }
        }

        public async Task<ProcessingResult> ProcessFromDocumentsAsync(ProcessFromDocumentsRequest request)
        {
            var processingId = request.ProcessingId ?? Guid.NewGuid().ToString();
            
            try
            {
                _logger.LogInformation("Starting document-based processing: {ProcessingId}", processingId);

                // Extract transactions from documents
                var extractedTransactions = await ExtractTransactionsFromDocumentsAsync(request.DocumentPaths);

                // Convert to batch request
                var batchRequest = new ProcessTransactionBatchRequest
                {
                    Transactions = extractedTransactions,
                    BankAccounts = request.BankAccounts,
                    MaxAttempts = request.MaxAttempts,
                    DryRun = request.DryRun,
                    DelaySeconds = request.DelaySeconds,
                    ProcessingId = processingId
                };

                var result = await ProcessTransactionBatchAsync(batchRequest);
                result.ExtractedCount = extractedTransactions.Count;

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Document processing failed: {ProcessingId}", processingId);
                throw;
            }
        }

        public async Task<ProcessingStatus?> GetProcessingStatusAsync(string processingId)
        {
            await Task.CompletedTask; // For async signature consistency
            return _processingStatuses.TryGetValue(processingId, out var status) ? status : null;
        }

        public async Task<Dictionary<string, decimal>?> GetSettlementReportAsync(string processingId)
        {
            await Task.CompletedTask; // For async signature consistency
            return _settlementReports.TryGetValue(processingId, out var report) ? report : null;
        }

        public async Task HandleTransactionEventAsync(TransactionEventWebhookRequest request)
        {
            try
            {
                _logger.LogInformation("Handling transaction event: {EventType} for {TransactionId}", 
                    request.EventType, request.TransactionId);

                await _auditTrail.LogAsync("TransactionProcessor.WebhookEvent", new
                {
                    request.EventType,
                    request.TransactionId,
                    request.Status,
                    Timestamp = DateTime.UtcNow
                });

                // Publish event to message bus for other services to consume
                await _messageBus.PublishAsync($"transaction.event.{request.EventType.ToLowerInvariant()}", new
                {
                    TransactionId = request.TransactionId,
                    Status = request.Status,
                    EventData = request.EventData,
                    Timestamp = DateTime.UtcNow
                });

                _logger.LogInformation("Transaction event handled successfully: {EventType}", request.EventType);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to handle transaction event: {EventType}", request.EventType);
                throw;
            }
        }

        private async Task ProcessSingleTransactionAsync(TransactionItem transaction, ProcessTransactionBatchRequest request, string processingId)
        {
            // Detect duplicates
            if (await IsDuplicateTransactionAsync(transaction.Id))
            {
                transaction.Status = "duplicate";
                _logger.LogWarning("Duplicate transaction detected: {TransactionId}", transaction.Id);
                return;
            }

            // Validate and authorize
            if (!await ValidateAndAuthorizeAsync(transaction))
            {
                transaction.Status = "validation_failed";
                throw new InvalidOperationException($"Transaction validation failed: {transaction.Id}");
            }

            // Map bank account
            if (!await MapBankAccountAsync(transaction, request.BankAccounts))
            {
                transaction.Status = "mapping_failed";
                throw new InvalidOperationException($"Bank account mapping failed: {transaction.Id}");
            }

            // Submit to bank (or simulate in dry-run)
            if (request.DryRun)
            {
                _logger.LogInformation("[DRY-RUN] Simulating bank submission for {TransactionId}", transaction.Id);
                transaction.BankAck = true;
            }
            else
            {
                await SubmitToBankAsync(transaction, request.DelaySeconds);
            }

            // Confirm with bank
            if (!await ConfirmWithBankAsync(transaction))
            {
                transaction.Status = "confirmation_failed";
                throw new InvalidOperationException($"Bank confirmation failed: {transaction.Id}");
            }

            // Document and reconcile
            await DocumentAndReconcileAsync(transaction, processingId);
            transaction.Status = "completed";

            _logger.LogInformation("Transaction processed successfully: {TransactionId}", transaction.Id);
        }

        private async Task<List<TransactionItem>> ExtractTransactionsFromDocumentsAsync(List<string> documentPaths)
        {
            var transactions = new List<TransactionItem>();

            foreach (var docPath in documentPaths)
            {
                try
                {
                    // For demo, we'll simulate reading JSON documents
                    // In production, this would read from blob storage or file system
                    var extracted = await ExtractFromSingleDocumentAsync(docPath);
                    transactions.AddRange(extracted);
                }
                catch (Exception ex)
                {
                    _logger.LogWarning(ex, "Failed to extract transactions from document: {DocumentPath}", docPath);
                }
            }

            return transactions;
        }

        private async Task<List<TransactionItem>> ExtractFromSingleDocumentAsync(string documentPath)
        {
            await Task.CompletedTask; // Simulate async operation
            
            // Simulate extraction logic - in production, this would parse various document formats
            return new List<TransactionItem>
            {
                new TransactionItem
                {
                    Id = $"DOC_{Guid.NewGuid().ToString("N")[..8]}",
                    Currency = "USD",
                    Amount = 10000,
                    Status = "pending"
                }
            };
        }

        private async Task<bool> IsDuplicateTransactionAsync(string transactionId)
        {
            await Task.CompletedTask; // Simulate async check
            // In production, check against database or cache
            return false;
        }

        private async Task<bool> ValidateAndAuthorizeAsync(TransactionItem transaction)
        {
            await Task.CompletedTask; // Simulate validation
            return transaction.Amount > 0 && !string.IsNullOrEmpty(transaction.Currency);
        }

        private async Task<bool> MapBankAccountAsync(TransactionItem transaction, Dictionary<string, string>? bankAccounts)
        {
            await Task.CompletedTask; // Simulate mapping
            
            if (bankAccounts != null && bankAccounts.TryGetValue(transaction.Currency, out var account))
            {
                transaction.BankAccount = account;
                return true;
            }

            // Default mapping
            transaction.BankAccount = transaction.Currency switch
            {
                "USD" => "Citibank_Account_001",
                "EUR" => "DeutscheBank_Account_001",
                "GBP" => "Barclays_Account_001",
                _ => $"Default_{transaction.Currency}_Account"
            };

            return true;
        }

        private async Task SubmitToBankAsync(TransactionItem transaction, double? delaySeconds)
        {
            // Simulate bank submission delay
            if (delaySeconds.HasValue && delaySeconds.Value > 0)
            {
                await Task.Delay(TimeSpan.FromSeconds(delaySeconds.Value));
            }

            // Simulate bank submission - in production, this would call actual bank APIs
            await Task.CompletedTask;
            transaction.BankAck = true;

            _logger.LogInformation("Submitted transaction to bank: {TransactionId} -> {BankAccount}", 
                transaction.Id, transaction.BankAccount);
        }

        private async Task<bool> ConfirmWithBankAsync(TransactionItem transaction)
        {
            await Task.CompletedTask; // Simulate confirmation
            return transaction.BankAck == true;
        }

        private async Task DocumentAndReconcileAsync(TransactionItem transaction, string processingId)
        {
            // Log to audit trail
            await _auditTrail.LogAsync("TransactionProcessor.Reconcile", new
            {
                TransactionId = transaction.Id,
                ProcessingId = processingId,
                Currency = transaction.Currency,
                Amount = transaction.Amount,
                BankAccount = transaction.BankAccount,
                Status = transaction.Status,
                Timestamp = DateTime.UtcNow
            });

            // Publish reconciliation event
            await _messageBus.PublishAsync("transaction.reconciled", new
            {
                TransactionId = transaction.Id,
                ProcessingId = processingId,
                Currency = transaction.Currency,
                Amount = transaction.Amount,
                BankAccount = transaction.BankAccount,
                Timestamp = DateTime.UtcNow
            });

            _logger.LogInformation("Transaction documented and reconciled: {TransactionId}", transaction.Id);
        }
    }
}