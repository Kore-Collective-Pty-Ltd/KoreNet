using KoreNet.API.Models;
using global::Common.Fabric.Messaging;
using global::Common.Fabric.Audit;
using global::Common.Fabric.Services;
using System.Diagnostics;
using System.Text.Json;
using Microsoft.Extensions.Caching.Distributed;

namespace KoreNet.API.Services
{
    public class BankSubmissionResult
    {
        public bool Success { get; set; }
        public string Reference { get; set; } = string.Empty;
        public string TransactionId { get; set; } = string.Empty;
        public string ErrorMessage { get; set; } = string.Empty;
        public DateTime SubmissionTime { get; set; } = DateTime.UtcNow;
    }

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
        private readonly IDistributedCache _cache;
        private readonly HttpClient _httpClient;

        // Cache key prefixes
        private const string StatusCachePrefix  = "txproc:status:";
        private const string ReportCachePrefix  = "txproc:report:";
        private static readonly DistributedCacheEntryOptions CacheOptions = new()
        {
            // Processing states are transient; expire after 24 h to prevent unbounded cache growth.
            AbsoluteExpirationRelativeToNow = TimeSpan.FromHours(24),
            SlidingExpiration               = TimeSpan.FromHours(1),
        };

        public TransactionProcessorService(
            IMessageBus messageBus,
            IAuditTrail auditTrail,
            IReconciliationService reconciliationService,
            ILogger<TransactionProcessorService> logger,
            IConfiguration configuration,
            IDistributedCache cache,
            IHttpClientFactory httpClientFactory)
        {
            _messageBus = messageBus;
            _auditTrail = auditTrail;
            _reconciliationService = reconciliationService;
            _logger = logger;
            _configuration = configuration;
            _cache = cache;
            _httpClient = httpClientFactory.CreateClient("BankStatusApi");
        }

        public async Task<ProcessingResult> ProcessTransactionBatchAsync(ProcessTransactionBatchRequest request)
        {
            var processingId = $"PROC-{DateTime.UtcNow:yyyyMMddHHmmssffff}";
            var stopwatch = Stopwatch.StartNew();

            var processingStatus = new ProcessingStatus
            {
                ProcessingId = processingId,
                Status = "processing",
                StartedAt = DateTime.UtcNow,
                TotalTransactions = request.Transactions.Count
            };
            await SetProcessingStatusAsync(processingId, processingStatus);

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
                    await SetProcessingStatusAsync(processingId, processingStatus);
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

                // Persist settlement report in distributed cache
                await SetSettlementReportAsync(processingId, settlementTotals);

                // Mark processing as completed
                processingStatus.Status = result.Success ? "completed" : "completed_with_errors";
                processingStatus.CompletedAt = DateTime.UtcNow;
                await SetProcessingStatusAsync(processingId, processingStatus);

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
                await SetProcessingStatusAsync(processingId, processingStatus);

                _logger.LogError(ex, "Batch processing failed: {ProcessingId}", processingId);
                throw;
            }
        }

        public async Task<ProcessingResult> ProcessFromDocumentsAsync(ProcessFromDocumentsRequest request)
        {
            var processingId = $"PROC-{DateTime.UtcNow:yyyyMMddHHmmssffff}";
            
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
            var bytes = await _cache.GetAsync(StatusCachePrefix + processingId);
            if (bytes == null) return null;
            return JsonSerializer.Deserialize<ProcessingStatus>(bytes);
        }

        public async Task<Dictionary<string, decimal>?> GetSettlementReportAsync(string processingId)
        {
            var bytes = await _cache.GetAsync(ReportCachePrefix + processingId);
            if (bytes == null) return null;
            return JsonSerializer.Deserialize<Dictionary<string, decimal>>(bytes);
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

            // Submit to bank - DryRun mode not allowed in production
            if (request.DryRun)
            {
                _logger.LogError("PRODUCTION: DryRun mode is not allowed in production for transaction {TransactionId}", transaction.Id);
                throw new InvalidOperationException(
                    $"DryRun mode is not allowed in production. TransactionId: {transaction.Id}. " +
                    "All bank submissions must be real operations with actual bank connectivity.");
            }
            
            await SubmitToBankAsync(transaction, request.DelaySeconds);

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
                    // Attempt extraction via configured document parsing service; fall back to
                    // direct JSON file read if the service is not available.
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
            _logger.LogInformation("Extracting transactions from document: {DocumentPath}", documentPath);
            
            var transactions = new List<TransactionItem>();
            
            // Call document parsing service for real extraction
            var documentServiceEndpoint = _configuration.GetValue<string>("DOCUMENT_PARSING_SERVICE_ENDPOINT");
            if (!string.IsNullOrEmpty(documentServiceEndpoint))
            {
                try
                {
                    using var client = new HttpClient();
                    client.DefaultRequestHeaders.Add("X-KoreNet-Service", "TransactionProcessorService");
                    var payload = new { documentPath, extractionType = "transactions" };
                    var response = await client.PostAsJsonAsync($"{documentServiceEndpoint}/v1/extract", payload);
                    if (response.IsSuccessStatusCode)
                    {
                        var result = await response.Content.ReadFromJsonAsync<DocumentExtractionResponse>();
                        if (result?.Transactions != null)
                        {
                            return result.Transactions;
                        }
                    }
                }
                catch (Exception ex)
                {
                    _logger.LogWarning(ex, "Failed to extract via document service, using fallback");
                }
            }
            
            // Fallback: Try to read JSON document directly if it exists
            if (documentPath.EndsWith(".json", StringComparison.OrdinalIgnoreCase) && System.IO.File.Exists(documentPath))
            {
                try
                {
                    var jsonContent = await System.IO.File.ReadAllTextAsync(documentPath);
                    var extracted = JsonSerializer.Deserialize<List<TransactionItem>>(jsonContent);
                    if (extracted != null)
                    {
                        return extracted;
                    }
                }
                catch (Exception ex)
                {
                    _logger.LogWarning(ex, "Failed to parse JSON document: {DocumentPath}", documentPath);
                }
            }
            
            // Return empty list if no extraction possible
            _logger.LogWarning("No transactions extracted from document: {DocumentPath}", documentPath);
            return transactions;
        }
        
        private class DocumentExtractionResponse
        {
            public List<TransactionItem>? Transactions { get; set; }
            public string? Error { get; set; }
        }

        private async Task<bool> IsDuplicateTransactionAsync(string transactionId)
        {
            _logger.LogInformation("Checking for duplicate transaction: {TransactionId}", transactionId);
            
            // Check via deduplication service
            var deduplicationEndpoint = _configuration.GetValue<string>("DEDUPLICATION_SERVICE_ENDPOINT");
            if (string.IsNullOrEmpty(deduplicationEndpoint))
            {
                // FAIL-CLOSED: without a reliable dedup backend we cannot prove this is NOT a
                // double-posting; refuse to process rather than assume not-duplicate.
                _logger.LogError(
                    "DEDUPLICATION_SERVICE_ENDPOINT not configured; cannot verify transaction {TransactionId} is not a duplicate (fail-closed)",
                    transactionId);
                throw new InvalidOperationException(
                    "DEDUPLICATION_SERVICE_ENDPOINT is not configured; duplicate detection is unavailable. Refusing to process to avoid double-posting.");
            }

            try
            {
                using var client = new HttpClient();
                client.DefaultRequestHeaders.Add("X-KoreNet-Service", "TransactionProcessorService");
                var response = await client.GetAsync($"{deduplicationEndpoint}/v1/check/{transactionId}");
                if (!response.IsSuccessStatusCode)
                {
                    _logger.LogError(
                        "Deduplication service returned HTTP {StatusCode} for transaction {TransactionId} (fail-closed)",
                        (int)response.StatusCode, transactionId);
                    throw new InvalidOperationException(
                        $"Deduplication service returned HTTP {(int)response.StatusCode}; cannot verify duplicate status. Refusing to process.");
                }

                var result = await response.Content.ReadFromJsonAsync<DuplicateCheckResponse>();
                if (result == null)
                {
                    _logger.LogError(
                        "Deduplication service returned an unparseable body for transaction {TransactionId} (fail-closed)",
                        transactionId);
                    throw new InvalidOperationException(
                        "Deduplication service returned an unparseable response; cannot verify duplicate status. Refusing to process.");
                }

                return result.IsDuplicate;
            }
            catch (Exception ex) when (ex is not InvalidOperationException)
            {
                _logger.LogError(ex, "Failed to check duplicate via service for transaction {TransactionId} (fail-closed)", transactionId);
                throw new InvalidOperationException(
                    $"Deduplication check failed: {ex.Message}. Refusing to process to avoid double-posting.", ex);
            }
        }
        
        private class DuplicateCheckResponse
        {
            public bool IsDuplicate { get; set; }
            public string? OriginalTransactionId { get; set; }
        }

        private async Task<bool> ValidateAndAuthorizeAsync(TransactionItem transaction)
        {
            _logger.LogInformation("Validating and authorizing transaction: {TransactionId}", transaction.Id);
            
            // Basic validation
            if (transaction.Amount <= 0 || string.IsNullOrEmpty(transaction.Currency))
            {
                _logger.LogWarning("Transaction {TransactionId} failed basic validation", transaction.Id);
                return false;
            }
            
            // Call validation service for comprehensive checks
            var validationEndpoint = _configuration.GetValue<string>("VALIDATION_SERVICE_ENDPOINT");
            if (string.IsNullOrEmpty(validationEndpoint))
            {
                // FAIL-CLOSED: comprehensive validation/authorization is required on the money path.
                _logger.LogError(
                    "VALIDATION_SERVICE_ENDPOINT not configured; cannot authorize transaction {TransactionId} (fail-closed)",
                    transaction.Id);
                return false;
            }

            try
            {
                using var client = new HttpClient();
                client.DefaultRequestHeaders.Add("X-KoreNet-Service", "TransactionProcessorService");
                var payload = new
                {
                    transactionId = transaction.Id,
                    amount = transaction.Amount,
                    currency = transaction.Currency,
                    bankAccount = transaction.BankAccount
                };
                var response = await client.PostAsJsonAsync($"{validationEndpoint}/v1/validate", payload);
                if (!response.IsSuccessStatusCode)
                {
                    _logger.LogError(
                        "Validation service returned HTTP {StatusCode} for transaction {TransactionId} (fail-closed)",
                        (int)response.StatusCode, transaction.Id);
                    return false;
                }

                var result = await response.Content.ReadFromJsonAsync<ValidationResponse>();
                // FAIL-CLOSED: an unparseable / null body is NOT a pass.
                return result?.IsValid ?? false;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to validate transaction {TransactionId} via service (fail-closed)", transaction.Id);
                return false;
            }
        }
        
        private class ValidationResponse
        {
            public bool IsValid { get; set; }
            public string? ValidationMessage { get; set; }
        }

        private async Task<bool> MapBankAccountAsync(TransactionItem transaction, Dictionary<string, string>? bankAccounts)
        {
            
            if (bankAccounts != null && bankAccounts.TryGetValue(transaction.Currency, out var account)
                && !string.IsNullOrWhiteSpace(account))
            {
                transaction.BankAccount = account;
                return true;
            }

            // FAIL-CLOSED: never fall back to a hardcoded dev/test destination account.
            _logger.LogError(
                "No bank account mapping provided for currency {Currency} on transaction {TransactionId}; refusing hardcoded default (fail-closed)",
                transaction.Currency, transaction.Id);
            return false;
        }

        private async Task SubmitToBankAsync(TransactionItem transaction, double? delaySeconds)
        {
            // PRODUCTION ENFORCEMENT: Real bank submission is always required
            // Simulation mode (DEMO_ACK) has been permanently disabled
            
            try
            {
                // Real bank submission - call actual bank APIs
                var bankResult = await CallRealBankAPIAsync(transaction);
                
                if (bankResult.Success)
                {
                    transaction.Status = "submitted_to_bank";
                    transaction.BankReference = bankResult.Reference;
                    transaction.BankAck = true;
                    
                    _logger.LogInformation("Real bank submission successful for {TransactionId} with reference {BankReference}", 
                        transaction.Id, transaction.BankReference);
                        
                    // Publish bank submission event
                    await _messageBus.PublishAsync("transaction.bank.submitted", new
                    {
                        TransactionId = transaction.Id,
                        BankReference = transaction.BankReference,
                        Amount = transaction.Amount,
                        Currency = transaction.Currency,
                        BankAccount = transaction.BankAccount,
                        Timestamp = DateTime.UtcNow
                    });
                }
                else
                {
                    transaction.Status = "bank_submission_failed";
                    transaction.BankAck = false;
                    
                    _logger.LogError("Real bank submission failed for {TransactionId}: {Error}", 
                        transaction.Id, bankResult.ErrorMessage);
                    
                    throw new InvalidOperationException($"Bank submission failed: {bankResult.ErrorMessage}");
                }
            }
            catch (Exception ex) when (ex is not InvalidOperationException)
            {
                transaction.Status = "bank_submission_error";
                transaction.BankAck = false;
                
                _logger.LogError(ex, "Bank submission error for {TransactionId}", transaction.Id);
                throw new InvalidOperationException($"Real bank submission required. Simulation mode is permanently disabled. Error: {ex.Message}", ex);
            }
        }

        private async Task<BankSubmissionResult> CallRealBankAPIAsync(TransactionItem transaction)
        {
            try
            {
                // Get bank API configuration
                var bankApiKeys = _configuration.GetValue<string>("BANK_API_KEYS");
                var bankConfig = System.Text.Json.JsonSerializer.Deserialize<Dictionary<string, string>>(bankApiKeys ?? "{}");
                
                // Determine bank based on SWIFT code or account
                var bankProvider = DetermineBankProvider(transaction);
                
                switch (bankProvider.ToUpper())
                {
                    case "CITIBANK":
                        return await SubmitToCitibankAsync(transaction, bankConfig);
                    case "DEUTSCHEBANK":
                        return await SubmitToDeutscheBankAsync(transaction, bankConfig);
                    case "STANDARDBANK":
                        return await SubmitToStandardBankAsync(transaction, bankConfig);
                    case "ABSA":
                        return await SubmitToAbsaAsync(transaction, bankConfig);
                    case "FNB":
                        return await SubmitToFnbAsync(transaction, bankConfig);
                    case "CAPITEC":
                        return await SubmitToCapitecAsync(transaction, bankConfig);
                    case "NEDBANK":
                        return await SubmitToNedbankAsync(transaction, bankConfig);
                    case "HSBC":
                        return await SubmitToHsbcAsync(transaction, bankConfig);
                    case "BARCLAYS":
                        return await SubmitToBarclaysAsync(transaction, bankConfig);
                    case "INVESTEC":
                        return await SubmitToInvestecAsync(transaction, bankConfig);
                    default:
                        return await SubmitToGenericBankAsync(transaction, bankConfig);
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Real bank API call failed for {TransactionId}", transaction.Id);
                throw;
            }
        }

        private string DetermineBankProvider(TransactionItem transaction)
        {
            // Determine bank based on SWIFT code, account number, or currency routing
            if (!string.IsNullOrEmpty(transaction.BankAccount))
            {
                if (transaction.BankAccount.Contains("CITI") || transaction.Currency == "USD") return "CITIBANK";
                if (transaction.BankAccount.Contains("DEUT") || transaction.Currency == "EUR") return "DEUTSCHEBANK";
                if (transaction.BankAccount.Contains("SBZA")) return "STANDARDBANK";
                if (transaction.BankAccount.Contains("ABSA")) return "ABSA";
                if (transaction.BankAccount.Contains("FIRN")) return "FNB";
                if (transaction.BankAccount.Contains("CABL")) return "CAPITEC";
                if (transaction.BankAccount.Contains("NEDS")) return "NEDBANK";
                if (transaction.BankAccount.Contains("HBZA") || transaction.BankAccount.Contains("HSBC")) return "HSBC";
                if (transaction.BankAccount.Contains("BARC")) return "BARCLAYS";
                if (transaction.BankAccount.Contains("INVE")) return "INVESTEC";
            }
            
            // Default to major bank based on currency
            return transaction.Currency switch
            {
                "USD" => "CITIBANK",
                "EUR" => "DEUTSCHEBANK", 
                "GBP" => "BARCLAYS",
                "ZAR" => "STANDARDBANK",
                _ => "CITIBANK"
            };
        }

        private async Task<bool> ConfirmWithBankAsync(TransactionItem transaction)
        {
            var enableRealSubmission = _configuration.GetValue<bool>("ENABLE_REAL_BANK_SUBMISSION", false);

            if (!enableRealSubmission)
            {
                // FAIL-CLOSED: do not trust a local BankAck flag as confirmation. A real confirmation
                // requires a successful bank status poll, which itself requires real submission enabled.
                _logger.LogError(
                    "ENABLE_REAL_BANK_SUBMISSION is not enabled; refusing to confirm transaction {TransactionId} on a local ack flag (fail-closed)",
                    transaction.Id);
                return false;
            }

            // Real bank confirmation via API polling or webhook
            var confirmationResult = await PollBankConfirmationAsync(transaction);
            return confirmationResult;
        }

        private async Task<BankSubmissionResult> SubmitToCitibankAsync(TransactionItem transaction, Dictionary<string, string> bankConfig)
        {
            var apiKey = bankConfig.GetValueOrDefault("citibank", "");
            var client = new HttpClient();
            client.DefaultRequestHeaders.Add("Authorization", $"Bearer {apiKey}");
            
            var payload = new
            {
                transaction_id = transaction.Id,
                amount = transaction.Amount,
                currency = transaction.Currency,
                destination_account = transaction.BankAccount,
                reference = $"KORENET-{transaction.Id}",
                swift_code = "CITIUS33",
                beneficiary_name = "KORENET_TRANSFER"
            };
            
            var response = await client.PostAsJsonAsync("https://api.citibank.com/v1/transfers", payload);
            var result = await response.Content.ReadAsStringAsync();
            
            if (response.IsSuccessStatusCode)
            {
                var responseData = System.Text.Json.JsonSerializer.Deserialize<Dictionary<string, object>>(result);
                var reference = responseData?.GetValueOrDefault("reference_id")?.ToString();
                if (string.IsNullOrWhiteSpace(reference))
                {
                    return new BankSubmissionResult
                    {
                        Success = false,
                        ErrorMessage = "Citibank returned success without a payment reference; refusing to fabricate a submission acknowledgment."
                    };
                }

                return new BankSubmissionResult
                {
                    Success = true,
                    Reference = reference,
                    TransactionId = responseData?.GetValueOrDefault("bank_transaction_id", "")?.ToString() ?? ""
                };
            }
            
            return new BankSubmissionResult { Success = false, ErrorMessage = $"Citibank API error: {result}" };
        }

        private async Task<BankSubmissionResult> SubmitToDeutscheBankAsync(TransactionItem transaction, Dictionary<string, string> bankConfig)
        {
            var apiKey = bankConfig.GetValueOrDefault("deutschebank", "");
            var client = new HttpClient();
            client.DefaultRequestHeaders.Add("X-API-Key", apiKey);
            
            var payload = new
            {
                transactionId = transaction.Id,
                amount = transaction.Amount,
                currency = transaction.Currency,
                recipientAccount = transaction.BankAccount,
                reference = $"KORENET-{transaction.Id}",
                swiftBic = "DEUTDEFF",
                purpose = "KORENET_INSTITUTIONAL_TRANSFER"
            };
            
            var response = await client.PostAsJsonAsync("https://api.deutsche-bank.com/v2/payments", payload);
            var result = await response.Content.ReadAsStringAsync();
            
            if (response.IsSuccessStatusCode)
            {
                var responseData = System.Text.Json.JsonSerializer.Deserialize<Dictionary<string, object>>(result);
                var reference = responseData?.GetValueOrDefault("paymentId")?.ToString();
                if (string.IsNullOrWhiteSpace(reference))
                {
                    return new BankSubmissionResult
                    {
                        Success = false,
                        ErrorMessage = "Deutsche Bank returned success without a payment reference; refusing to fabricate a submission acknowledgment."
                    };
                }

                return new BankSubmissionResult
                {
                    Success = true,
                    Reference = reference,
                    TransactionId = responseData?.GetValueOrDefault("bankTransactionId", "")?.ToString() ?? ""
                };
            }
            
            return new BankSubmissionResult { Success = false, ErrorMessage = $"Deutsche Bank API error: {result}" };
        }

        private async Task<BankSubmissionResult> SubmitToStandardBankAsync(TransactionItem transaction, Dictionary<string, string> bankConfig)
        {
            var apiKey = bankConfig.GetValueOrDefault("standardbank", "");
            var client = new HttpClient();
            client.DefaultRequestHeaders.Add("Authorization", $"Bearer {apiKey}");
            
            var payload = new
            {
                transaction_reference = transaction.Id,
                amount = transaction.Amount,
                currency = transaction.Currency,
                destination_account = transaction.BankAccount,
                payment_reference = $"KORENET-{transaction.Id}",
                swift_code = "SBZAZAJJ",
                payment_type = "INSTITUTIONAL_TRANSFER"
            };
            
            var response = await client.PostAsJsonAsync("https://api.standardbank.co.za/v1/payments", payload);
            var result = await response.Content.ReadAsStringAsync();
            
            if (response.IsSuccessStatusCode)
            {
                var responseData = System.Text.Json.JsonSerializer.Deserialize<Dictionary<string, object>>(result);
                var reference = responseData?.GetValueOrDefault("payment_id")?.ToString();
                if (string.IsNullOrWhiteSpace(reference))
                {
                    return new BankSubmissionResult
                    {
                        Success = false,
                        ErrorMessage = "Standard Bank returned success without a payment reference; refusing to fabricate a submission acknowledgment."
                    };
                }

                return new BankSubmissionResult
                {
                    Success = true,
                    Reference = reference,
                    TransactionId = responseData?.GetValueOrDefault("transaction_id", "")?.ToString() ?? ""
                };
            }
            
            return new BankSubmissionResult { Success = false, ErrorMessage = $"Standard Bank API error: {result}" };
        }

        private async Task<BankSubmissionResult> SubmitToAbsaAsync(TransactionItem transaction, Dictionary<string, string> bankConfig)
        {
            var apiKey = bankConfig.GetValueOrDefault("absa", "");
            var client = new HttpClient();
            client.DefaultRequestHeaders.Add("X-API-Key", apiKey);
            
            var payload = new
            {
                transactionId = transaction.Id,
                amount = transaction.Amount,
                currency = transaction.Currency,
                beneficiaryAccount = transaction.BankAccount,
                reference = $"KORENET-{transaction.Id}",
                swiftCode = "ABSAZAJJ",
                paymentPurpose = "INSTITUTIONAL_PAYMENT"
            };
            
            var response = await client.PostAsJsonAsync("https://api.absa.co.za/v1/payments", payload);
            var result = await response.Content.ReadAsStringAsync();
            
            if (response.IsSuccessStatusCode)
            {
                var responseData = System.Text.Json.JsonSerializer.Deserialize<Dictionary<string, object>>(result);
                var reference = responseData?.GetValueOrDefault("paymentReference")?.ToString();
                if (string.IsNullOrWhiteSpace(reference))
                {
                    return new BankSubmissionResult
                    {
                        Success = false,
                        ErrorMessage = "ABSA returned success without a payment reference; refusing to fabricate a submission acknowledgment."
                    };
                }

                return new BankSubmissionResult
                {
                    Success = true,
                    Reference = reference,
                    TransactionId = responseData?.GetValueOrDefault("absaTransactionId", "")?.ToString() ?? ""
                };
            }
            
            return new BankSubmissionResult { Success = false, ErrorMessage = $"ABSA API error: {result}" };
        }

        private async Task<BankSubmissionResult> SubmitToFnbAsync(TransactionItem transaction, Dictionary<string, string> bankConfig)
        {
            var apiKey = bankConfig.GetValueOrDefault("fnb", "");
            var client = new HttpClient();
            client.DefaultRequestHeaders.Add("Authorization", $"Bearer {apiKey}");
            
            var payload = new
            {
                transaction_id = transaction.Id,
                amount = transaction.Amount,
                currency = transaction.Currency,
                recipient_account = transaction.BankAccount,
                reference = $"KORENET-{transaction.Id}",
                swift_bic = "FIRNZAJJ",
                payment_type = "EFT"
            };
            
            var response = await client.PostAsJsonAsync("https://api.fnb.co.za/v1/transfers", payload);
            var result = await response.Content.ReadAsStringAsync();
            
            if (response.IsSuccessStatusCode)
            {
                var responseData = System.Text.Json.JsonSerializer.Deserialize<Dictionary<string, object>>(result);
                var reference = responseData?.GetValueOrDefault("fnb_reference")?.ToString();
                if (string.IsNullOrWhiteSpace(reference))
                {
                    return new BankSubmissionResult
                    {
                        Success = false,
                        ErrorMessage = "FNB returned success without a payment reference; refusing to fabricate a submission acknowledgment."
                    };
                }

                return new BankSubmissionResult
                {
                    Success = true,
                    Reference = reference,
                    TransactionId = responseData?.GetValueOrDefault("transaction_number", "")?.ToString() ?? ""
                };
            }
            
            return new BankSubmissionResult { Success = false, ErrorMessage = $"FNB API error: {result}" };
        }

        private async Task<BankSubmissionResult> SubmitToCapitecAsync(TransactionItem transaction, Dictionary<string, string> bankConfig)
        {
            var apiKey = bankConfig.GetValueOrDefault("capitec", "");
            var client = new HttpClient();
            client.DefaultRequestHeaders.Add("X-API-Key", apiKey);
            
            var payload = new
            {
                transactionReference = transaction.Id,
                amount = transaction.Amount,
                currency = transaction.Currency,
                destinationAccount = transaction.BankAccount,
                paymentReference = $"KORENET-{transaction.Id}",
                swiftCode = "CABLZAJJ",
                transferType = "IMMEDIATE"
            };
            
            var response = await client.PostAsJsonAsync("https://api.capitecbank.co.za/v1/payments", payload);
            var result = await response.Content.ReadAsStringAsync();
            
            if (response.IsSuccessStatusCode)
            {
                var responseData = System.Text.Json.JsonSerializer.Deserialize<Dictionary<string, object>>(result);
                var reference = responseData?.GetValueOrDefault("capitec_ref")?.ToString();
                if (string.IsNullOrWhiteSpace(reference))
                {
                    return new BankSubmissionResult
                    {
                        Success = false,
                        ErrorMessage = "Capitec returned success without a payment reference; refusing to fabricate a submission acknowledgment."
                    };
                }

                return new BankSubmissionResult
                {
                    Success = true,
                    Reference = reference,
                    TransactionId = responseData?.GetValueOrDefault("transaction_id", "")?.ToString() ?? ""
                };
            }
            
            return new BankSubmissionResult { Success = false, ErrorMessage = $"Capitec API error: {result}" };
        }

        private async Task<BankSubmissionResult> SubmitToNedbankAsync(TransactionItem transaction, Dictionary<string, string> bankConfig)
        {
            return await SubmitToGenericBankAsync(transaction, bankConfig);
        }

        private async Task<BankSubmissionResult> SubmitToHsbcAsync(TransactionItem transaction, Dictionary<string, string> bankConfig)
        {
            return await SubmitToGenericBankAsync(transaction, bankConfig);
        }

        private async Task<BankSubmissionResult> SubmitToBarclaysAsync(TransactionItem transaction, Dictionary<string, string> bankConfig)
        {
            return await SubmitToGenericBankAsync(transaction, bankConfig);
        }

        private async Task<BankSubmissionResult> SubmitToInvestecAsync(TransactionItem transaction, Dictionary<string, string> bankConfig)
        {
            return await SubmitToGenericBankAsync(transaction, bankConfig);
        }

        private async Task<BankSubmissionResult> SubmitToGenericBankAsync(TransactionItem transaction, Dictionary<string, string> bankConfig)
        {
            // For banks without direct API integration we would use SWIFT/ISO20022 messaging,
            // but no real SWIFT network connector is wired here.
            var swiftMessage = GenerateSwiftMT103(transaction);
            _logger.LogError(
                "No real bank connector configured for {TransactionId}; generic SWIFT MT103 submission is not wired to the SWIFT network. Failing closed. Message: {SwiftMessage}",
                transaction.Id, swiftMessage);

            // FAIL-CLOSED: never report success without a confirmed downstream send.
            return new BankSubmissionResult
            {
                Success = false,
                ErrorMessage = "No real bank connector configured; generic SWIFT MT103 submission is not wired to a confirmed SWIFT network connector. Refusing to fabricate a submission acknowledgment."
            };
        }

        private string GenerateSwiftMT103(TransactionItem transaction)
        {
            var mt103 = $":20:{transaction.Id}\n" +
                       $":23B:CRED\n" +
                       $":32A:{DateTime.UtcNow:yyMMdd}{transaction.Currency}{transaction.Amount:F2}\n" +
                       $":50K:/KORENET VAULT SYSTEM\nKORE COLLECTIVE PTY LTD\nCAPE TOWN, SOUTH AFRICA\n" +
                       $":59:/{transaction.BankAccount}\nKORENET BENEFICIARY\n" +
                       $":70:KORENET-{transaction.Id}";
            
            return mt103;
        }

        private async Task<bool> PollBankConfirmationAsync(TransactionItem transaction)
        {
            // Poll bank for confirmation status
            var maxAttempts = 10;
            var delaySeconds = 30;
            
            for (int attempt = 1; attempt <= maxAttempts; attempt++)
            {
                try
                {
                    var bankProvider = DetermineBankProvider(transaction);
                    var status = await CheckTransactionStatusAsync(transaction, bankProvider);
                    
                    if (status == "CONFIRMED" || status == "SETTLED")
                    {
                        _logger.LogInformation("Bank confirmation received for {TransactionId} on attempt {Attempt}", 
                            transaction.Id, attempt);
                        return true;
                    }
                    
                    if (status == "FAILED" || status == "REJECTED")
                    {
                        _logger.LogWarning("Bank rejected transaction {TransactionId} with status {Status}", 
                            transaction.Id, status);
                        return false;
                    }
                    
                    // Still pending, wait and retry
                    await Task.Delay(TimeSpan.FromSeconds(delaySeconds));
                }
                catch (Exception ex)
                {
                    _logger.LogError(ex, "Error checking bank status for {TransactionId} on attempt {Attempt}", 
                        transaction.Id, attempt);
                }
            }
            
            _logger.LogWarning("Bank confirmation timeout for {TransactionId} after {MaxAttempts} attempts", 
                transaction.Id, maxAttempts);
            return false;
        }

        private async Task<string> CheckTransactionStatusAsync(TransactionItem transaction, string bankProvider)
        {
            // Poll the bank's status API for the real transaction outcome.
            var bankApiBase = _configuration[$"BANK_STATUS_API_{bankProvider.ToUpperInvariant()}"];
            if (string.IsNullOrWhiteSpace(bankApiBase))
            {
                _logger.LogError(
                    "BANK_STATUS_API_{BankProvider} not configured — cannot confirm status for {TransactionId} (fail-closed)",
                    bankProvider.ToUpperInvariant(), transaction.Id);
                // FAIL-CLOSED: without a status API we cannot confirm settlement. Return a
                // non-confirming status so the transaction is never treated as CONFIRMED/SETTLED.
                return "CONFIG_MISSING";
            }

            try
            {
                var url = $"{bankApiBase.TrimEnd('/')}/transactions/{Uri.EscapeDataString(transaction.BankReference ?? transaction.Id)}/status";
                var response = await _httpClient.GetAsync(url);

                if (!response.IsSuccessStatusCode)
                {
                    _logger.LogWarning(
                        "BANK_STATUS_CHECK_HTTP_ERROR transactionId={TransactionId} bankProvider={BankProvider} statusCode={StatusCode}",
                        transaction.Id, bankProvider, (int)response.StatusCode);
                    return "UNKNOWN";
                }

                var body    = await response.Content.ReadAsStringAsync();
                var doc     = JsonSerializer.Deserialize<JsonElement>(body);
                var status  = doc.TryGetProperty("status", out var s) ? s.GetString() : null;
                return (status ?? "UNKNOWN").ToUpperInvariant();
            }
            catch (HttpRequestException ex)
            {
                _logger.LogError(ex,
                    "BANK_STATUS_CHECK_NETWORK_ERROR transactionId={TransactionId} bankProvider={BankProvider}",
                    transaction.Id, bankProvider);
                return "NETWORK_ERROR";
            }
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

        // ── Distributed cache helpers ─────────────────────────────────────────────

        private async Task SetProcessingStatusAsync(string processingId, ProcessingStatus status)
        {
            try
            {
                var bytes = JsonSerializer.SerializeToUtf8Bytes(status);
                await _cache.SetAsync(StatusCachePrefix + processingId, bytes, CacheOptions);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex,
                    "PROCESSING_STATUS_CACHE_WRITE_FAILED processingId={ProcessingId}", processingId);
                // Non-fatal: cache write failures don't abort processing.
            }
        }

        private async Task SetSettlementReportAsync(string processingId, Dictionary<string, decimal> report)
        {
            try
            {
                var bytes = JsonSerializer.SerializeToUtf8Bytes(report);
                await _cache.SetAsync(ReportCachePrefix + processingId, bytes, CacheOptions);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex,
                    "SETTLEMENT_REPORT_CACHE_WRITE_FAILED processingId={ProcessingId}", processingId);
            }
        }
    }
}
