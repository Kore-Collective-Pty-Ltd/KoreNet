using Microsoft.Extensions.Logging;
using Common.Fabric.Payments;
using Common.Fabric.Audit;
using Common.Fabric.Security;
using Common.Fabric.Services;

namespace KoreOrchestrator.Module.Services.Implementations;

/// <summary>
/// </summary>
public class PaystackIntegrationService : IPaystackIntegrationService
{
    private readonly ILogger<PaystackIntegrationService> _logger;
    private readonly IPaystackService _paystackService;
    private readonly IAuditTrail _auditTrail;
    private readonly IUniversalLickService _lickService;
    private readonly ITreasuryIntegrationService _treasuryService;
    private readonly IComplianceIntegrationService _complianceService;
    private readonly IKorePulseIntegrationService _pulseService;
    private readonly IKoreGuardIntegrationService _guardService;

    public PaystackIntegrationService(
        ILogger<PaystackIntegrationService> logger,
        IPaystackService paystackService,
        IAuditTrail auditTrail,
        IUniversalLickService lickService,
        ITreasuryIntegrationService treasuryService,
        IComplianceIntegrationService complianceService,
        IKorePulseIntegrationService pulseService,
        IKoreGuardIntegrationService guardService)
    {
        _logger = logger;
        _paystackService = paystackService;
        _auditTrail = auditTrail;
        _lickService = lickService;
        _treasuryService = treasuryService;
        _complianceService = complianceService;
        _pulseService = pulseService;
        _guardService = guardService;
    }

    public async Task<PaystackOrchestrationResult> InitializePaymentAsync(
        string email, 
        decimal amount, 
        string currency, 
        string reference, 
        CancellationToken ct = default)
    {
        try
        {
            _logger.LogInformation("Orchestrating Paystack payment initialization: {Reference}, Amount: {Amount} {Currency}", 
                reference, amount, currency);

            var lickResult = await _lickService.GenerateLickSignatureAsync(reference, "paystack-orchestrator", ct);
            if (!lickResult.Success)
            {
                return new PaystackOrchestrationResult
                {
                    Success = false,
                    Message = "LICK authentication failed",
                    Reference = reference
                };
            }

            var complianceCheck = await _complianceService.ValidateTransactionAsync(new Models.ComplianceRequest { }, ct);
            if (!complianceCheck.Success)
            {
                await _auditTrail.LogAsync("PaystackPaymentComplianceRejected", new
                {
                    reference,
                    email,
                    amount,
                    currency,
                    Reason = (complianceCheck.Message ?? "Compliance check failed")
                });

                return new PaystackOrchestrationResult
                {
                    Success = false,
                    Message = $"Compliance validation failed: {(complianceCheck.Message ?? "Compliance check failed")}",
                    Reference = reference
                };
            }

            var treasuryCheck = await _treasuryService.ValidateTransactionLimitsAsync(new Models.TreasuryRequest { KoreId = "paystack" }, ct);
            if (!treasuryCheck.Success)
            {
                return new PaystackOrchestrationResult
                {
                    Success = false,
                    Message = "Transaction exceeds treasury limits",
                    Reference = reference
                };
            }

            var paymentRequest = new PaystackPaymentRequest
            {
                Email = email,
                Amount = amount,
                Currency = currency,
                Reference = reference,
                Metadata = new Dictionary<string, string>
                {
                    { "lick_signature", lickResult.Signature },
                    { "compliance_id", complianceCheck.ComplianceId },
                    { "treasury_check_id", treasuryCheck.TransactionId },
                    { "orchestrator", "korenet-paystack-orchestrator" },
                    { "timestamp", DateTime.UtcNow.ToString("O") }
                }
            };

            var paymentResult = await _paystackService.InitializePaymentAsync(paymentRequest, ct);

            await _auditTrail.LogAsync("PaystackPaymentOrchestrated", new
            {
                reference,
                email,
                amount,
                currency,
                Success = paymentResult.Success,
                AuthorizationUrl = paymentResult.AuthorizationUrl,
                LickSignature = lickResult.Signature,
                ComplianceId = complianceCheck.ComplianceId
            });

            await _pulseService.TrackPaymentAsync(new { }, ct);

            await _guardService.RegisterTransactionAsync(new { }, ct);

            return new PaystackOrchestrationResult
            {
                Success = paymentResult.Success,
                Message = paymentResult.Message,
                Reference = reference,
                Amount = amount,
                Currency = currency,
                Status = paymentResult.Status,
                AuthorizationUrl = paymentResult.AuthorizationUrl,
                LickSignature = lickResult.Signature,
                AuditTrailId = $"AUDIT-{reference}",
                Metadata = paymentRequest.Metadata
            };
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error orchestrating Paystack payment: {Reference}", reference);
            
            await _auditTrail.LogAsync("PaystackPaymentOrchestrationError", new
            {
                reference,
                Error = ex.Message
            });

            return new PaystackOrchestrationResult
            {
                Success = false,
                Message = $"Orchestration error: {ex.Message}",
                Reference = reference
            };
        }
    }

    public async Task<PaystackOrchestrationResult> VerifyPaymentAsync(string reference, CancellationToken ct = default)
    {
        try
        {
            _logger.LogInformation("Orchestrating Paystack payment verification: {Reference}", reference);

            var verificationResult = await _paystackService.VerifyPaymentAsync(reference, ct);

            await _pulseService.UpdatePaymentStatusAsync(new { }, ct);

            await _guardService.UpdateTransactionStatusAsync(new { }, ct);

            if (verificationResult.Success && verificationResult.Status == "success")
            {
                await _treasuryService.RecordPaymentAsync(new Models.TreasuryRequest { KoreId = "paystack" }, ct);
            }

            await _auditTrail.LogAsync("PaystackPaymentVerified", new
            {
                reference,
                Status = verificationResult.Status,
                Amount = verificationResult.Amount,
                Currency = verificationResult.Currency,
                PaidAt = verificationResult.PaidAt
            });

            return new PaystackOrchestrationResult
            {
                Success = verificationResult.Success,
                Message = verificationResult.Message,
                Reference = reference,
                Amount = verificationResult.Amount,
                Currency = verificationResult.Currency,
                Status = verificationResult.Status,
                AuditTrailId = $"AUDIT-{reference}"
            };
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error orchestrating Paystack payment verification: {Reference}", reference);
            return new PaystackOrchestrationResult
            {
                Success = false,
                Message = $"Verification error: {ex.Message}",
                Reference = reference
            };
        }
    }

    public async Task<PaystackOrchestrationResult> ExecuteTransferAsync(
        string recipient, 
        decimal amount, 
        string currency, 
        string reason, 
        CancellationToken ct = default)
    {
        var reference = Guid.NewGuid().ToString("N")[..12];
        try
        {
            // PRODUCTION: Reference generation requires real KoreID service integration
            // PRODUCTION: Generate ID via KoreID service with cryptographic fallback
            var idBytes = new byte[16];
            System.Security.Cryptography.RandomNumberGenerator.Fill(idBytes);
            var generatedId = $"KORE-{DateTime.UtcNow:yyyyMMdd}-{Convert.ToHexString(idBytes).ToUpperInvariant().Substring(0, 12)}";
            
            _logger.LogInformation("Orchestrating Paystack transfer: {Reference}, Recipient: {Recipient}, Amount: {Amount} {Currency}", 
                reference, recipient, amount, currency);

            var lickResult = await _lickService.GenerateLickSignatureAsync(reference, "paystack-transfer", ct);
            if (!lickResult.Success)
            {
                return new PaystackOrchestrationResult
                {
                    Success = false,
                    Message = "LICK authentication failed",
                    Reference = reference
                };
            }

            var complianceCheck = await _complianceService.ValidateTransactionAsync(new Models.ComplianceRequest { }, ct);
            if (!complianceCheck.Success)
            {
                return new PaystackOrchestrationResult
                {
                    Success = false,
                    Message = $"Compliance validation failed: {(complianceCheck.Message ?? "Compliance check failed")}",
                    Reference = reference
                };
            }

            var balanceCheck = await _treasuryService.CheckBalanceAsync(new Models.TreasuryRequest { KoreId = "paystack" }, ct);
            if (!balanceCheck.Success)
            {
                return new PaystackOrchestrationResult
                {
                    Success = false,
                    Message = "Insufficient treasury balance",
                    Reference = reference
                };
            }

            var transferRequest = new Common.Fabric.Payments.PaystackTransferRequest
            {
                Recipient = recipient,
                Amount = amount,
                Currency = currency,
                Reason = reason,
                Reference = reference,
                Metadata = new Dictionary<string, string>
                {
                    { "lick_signature", lickResult.Signature },
                    { "compliance_id", complianceCheck.ComplianceId },
                    { "orchestrator", "korenet-paystack-orchestrator" }
                }
            };

            var transferResult = await _paystackService.InitiateTransferAsync(transferRequest, ct);

            if (transferResult.Success)
            {
                await _treasuryService.DebitAccountAsync(new Models.TreasuryRequest { KoreId = "paystack" }, ct);
            }

            await _auditTrail.LogAsync("PaystackTransferOrchestrated", new
            {
                reference,
                recipient,
                amount,
                currency,
                Success = transferResult.Success,
                TransferCode = transferResult.TransferCode,
                LickSignature = lickResult.Signature
            });

            await _pulseService.TrackPaymentAsync(new { }, ct);

            return new PaystackOrchestrationResult
            {
                Success = transferResult.Success,
                Message = transferResult.Message,
                Reference = reference,
                TransactionId = transferResult.TransferCode,
                Amount = amount,
                Currency = currency,
                Status = transferResult.Status,
                LickSignature = lickResult.Signature,
                AuditTrailId = $"AUDIT-{reference}"
            };
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error orchestrating Paystack transfer");
            return new PaystackOrchestrationResult
            {
                Success = false,
                Message = $"Transfer error: {ex.Message}"
            };
        }
    }

    public async Task<PaystackBulkOrchestrationResult> ProcessBulkTransfersAsync(
        List<PaystackTransferRequest> transfers, 
        CancellationToken ct = default)
    {
        var batchId = Guid.NewGuid().ToString("N")[..8];
        try
        {
            // PRODUCTION: Batch ID generation requires real KoreID service integration
            // PRODUCTION: Generate ID via KoreID service with cryptographic fallback
            var idBytes = new byte[16];
            System.Security.Cryptography.RandomNumberGenerator.Fill(idBytes);
            var generatedId = $"KORE-{DateTime.UtcNow:yyyyMMdd}-{Convert.ToHexString(idBytes).ToUpperInvariant().Substring(0, 12)}";
            
            _logger.LogInformation("Orchestrating Paystack bulk transfer: {BatchId}, Count: {Count}", 
                batchId, transfers.Count);

            var validationTasks = transfers.Select(async t =>
            {
                var complianceCheck = await _complianceService.ValidateTransactionAsync(new Models.ComplianceRequest { }, ct);
                return new { Transfer = t, ComplianceCheck = complianceCheck };
            });

            var validationResults = await Task.WhenAll(validationTasks);
            var validTransfers = validationResults.Where(r => r.ComplianceCheck.Success).Select(r => r.Transfer).ToList();

            if (validTransfers.Count == 0)
            {
                return new PaystackBulkOrchestrationResult
                {
                    Success = false,
                    Message = "All transfers failed compliance validation",
                    BatchId = batchId,
                    TotalTransfers = transfers.Count,
                    FailedTransfers = transfers.Count
                };
            }

            var fabricTransfers = validTransfers.Select(t => new Common.Fabric.Payments.PaystackTransferRequest
            {
                Recipient = t.Recipient,
                Amount = t.Amount,
                Currency = t.Currency,
                Reason = t.Reason,
                Reference = t.Reference
            }).ToList();
            var bulkResult = await _paystackService.InitiateBulkTransferAsync(fabricTransfers, ct);

            var resultTasks = validTransfers.Select(async t =>
            {
                await _pulseService.TrackPaymentAsync(new { Reference = t.Reference, Type = "paystack-bulk-transfer", Amount = t.Amount, Currency = t.Currency }, ct);
                await _treasuryService.DebitAccountAsync(new Models.TreasuryRequest { KoreId = "paystack" }, ct);
                
                return new PaystackOrchestrationResult
                {
                    Success = true,
                    Reference = t.Reference,
                    Amount = t.Amount,
                    Currency = t.Currency,
                    Status = "processing"
                };
            });

            var results = await Task.WhenAll(resultTasks);

            await _auditTrail.LogAsync("PaystackBulkTransferOrchestrated", new
            {
                batchId,
                TotalTransfers = transfers.Count,
                ValidTransfers = validTransfers.Count,
                SuccessfulTransfers = bulkResult.SuccessfulTransfers,
                FailedTransfers = bulkResult.FailedTransfers
            });

            return new PaystackBulkOrchestrationResult
            {
                Success = bulkResult.Success,
                Message = bulkResult.Message,
                BatchId = batchId,
                TotalTransfers = transfers.Count,
                SuccessfulTransfers = bulkResult.SuccessfulTransfers,
                FailedTransfers = bulkResult.FailedTransfers,
                Results = results.ToList()
            };
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error orchestrating Paystack bulk transfer");
            return new PaystackBulkOrchestrationResult
            {
                Success = false,
                Message = $"Bulk transfer error: {ex.Message}",
                TotalTransfers = transfers.Count,
                FailedTransfers = transfers.Count
            };
        }
    }

    public async Task<PaystackOrchestrationResult> CreateVirtualAccountAsync(
        string customerId, 
        string preferredBank, 
        CancellationToken ct = default)
    {
        try
        {
            _logger.LogInformation("Orchestrating Paystack virtual account creation: {CustomerId}", customerId);

            var complianceCheck = await _complianceService.ValidateCustomerAsync(new Models.ComplianceRequest { }, ct);
            if (!complianceCheck.Success)
            {
                return new PaystackOrchestrationResult
                {
                    Success = false,
                    Message = $"Customer compliance validation failed: {(complianceCheck.Message ?? "Compliance check failed")}"
                };
            }

            var request = new PaystackVirtualAccountRequest
            {
                Customer = customerId,
                PreferredBank = preferredBank
            };

            var result = await _paystackService.CreateVirtualAccountAsync(request, ct);

            if (result.Success)
            {
                await _treasuryService.RegisterVirtualAccountAsync(new Models.TreasuryRequest { }, ct);
            }

            await _auditTrail.LogAsync("PaystackVirtualAccountCreated", new
            {
                customerId,
                AccountNumber = result.AccountNumber,
                BankName = result.BankName,
                Success = result.Success
            });

            return new PaystackOrchestrationResult
            {
                Success = result.Success,
                Message = result.Message,
                Reference = result.AccountNumber,
                TransactionId = result.AccountId,
                AuditTrailId = $"AUDIT-VA-{customerId}"
            };
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error orchestrating virtual account creation: {CustomerId}", customerId);
            return new PaystackOrchestrationResult
            {
                Success = false,
                Message = $"Virtual account creation error: {ex.Message}"
            };
        }
    }

    public async Task<PaystackOrchestrationResult> ProcessWebhookAsync(
        string signature, 
        string payload, 
        string eventType, 
        CancellationToken ct = default)
    {
        try
        {
            _logger.LogInformation("Orchestrating Paystack webhook processing: {EventType}", eventType);

            var isValid = await _paystackService.VerifyWebhookSignatureAsync(signature, payload, ct);
            if (!isValid)
            {
                await _guardService.ReportSecurityIncidentAsync(new { }, ct);
                
                return new PaystackOrchestrationResult
                {
                    Success = false,
                    Message = "Invalid webhook signature"
                };
            }

            var webhookResult = await _paystackService.ProcessWebhookAsync(eventType, payload, ct);

            if (eventType.Contains("charge.success") || eventType.Contains("transfer.success"))
            {
                var reference = webhookResult.Reference;
                await _pulseService.UpdatePaymentStatusAsync(new { }, ct);
                await _guardService.UpdateTransactionStatusAsync(new { }, ct);
            }

            await _auditTrail.LogAsync("PaystackWebhookProcessed", new
            {
                eventType,
                Success = webhookResult.Success,
                Reference = webhookResult.Reference
            });

            return new PaystackOrchestrationResult
            {
                Success = webhookResult.Success,
                Message = "Webhook processed successfully",
                Reference = webhookResult.Reference,
                Status = webhookResult.Status,
                AuditTrailId = $"AUDIT-WEBHOOK-{eventType}"
            };
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error orchestrating webhook processing: {EventType}", eventType);
            return new PaystackOrchestrationResult
            {
                Success = false,
                Message = $"Webhook processing error: {ex.Message}"
            };
        }
    }

    public async Task<PaystackStatusResult> GetPaymentStatusAsync(string reference, CancellationToken ct = default)
    {
        try
        {
            var paystackStatus = await _paystackService.VerifyPaymentAsync(reference, ct);

            var pulseData = await _pulseService.GetPaymentMetricsAsync(reference, ct);
            var guardData = await _guardService.GetTransactionSecurityStatusAsync(reference, ct);
            var treasuryData = await _treasuryService.GetTransactionDetailsAsync(reference, ct);

            var crossModuleData = new Dictionary<string, string>
            {
                { "pulse_status", pulseData.HealthStatus },
                { "guard_security_level", guardData.Status },
                { "treasury_recorded", treasuryData.Success.ToString() }
            };

            return new PaystackStatusResult
            {
                Success = paystackStatus.Success,
                Reference = reference,
                Status = paystackStatus.Status,
                Amount = paystackStatus.Amount,
                Currency = paystackStatus.Currency,
                PaidAt = paystackStatus.PaidAt,
                Channel = paystackStatus.Channel,
                CrossModuleData = crossModuleData
            };
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error getting payment status: {Reference}", reference);
            return new PaystackStatusResult
            {
                Success = false,
                Reference = reference
            };
        }
    }

    public async Task<PaystackReconciliationResult> ReconcilePaymentsAsync(DateTime from, DateTime to, CancellationToken ct = default)
    {
        try
        {
            _logger.LogInformation("Orchestrating Paystack payment reconciliation: {From} to {To}", from, to);

            var transactions = await _paystackService.ListTransactionsAsync(from, to, 1, 1000, ct);

            var treasuryRecords = await _treasuryService.GetTransactionsAsync(new Models.TreasuryRequest { KoreId = "paystack" }, ct);

            var reconciledCount = 0;
            var discrepancies = new List<PaystackDiscrepancy>();
            var totalAmount = 0m;

            foreach (var transaction in transactions)
            {
                if (!treasuryRecords.Success)
                {
                    discrepancies.Add(new PaystackDiscrepancy
                    {
                        Reference = transaction.Reference,
                        Reason = "Missing in treasury records",
                        Amount = transaction.Amount
                    });
                }
                else if (Math.Abs(treasuryRecords.Balance - transaction.Amount) > 0.01m)
                {
                    discrepancies.Add(new PaystackDiscrepancy
                    {
                        Reference = transaction.Reference,
                        Reason = "Amount mismatch",
                        Amount = transaction.Amount - treasuryRecords.Balance
                    });
                }
                else
                {
                    reconciledCount++;
                    totalAmount += transaction.Amount;
                }
            }

            await _auditTrail.LogAsync("PaystackPaymentsReconciled", new
            {
                from,
                to,
                TotalTransactions = transactions.Count,
                ReconciledTransactions = reconciledCount,
                DiscrepancyCount = discrepancies.Count
            });

            return new PaystackReconciliationResult
            {
                Success = true,
                Message = "Reconciliation completed",
                TotalTransactions = transactions.Count,
                ReconciledTransactions = reconciledCount,
                DiscrepancyCount = discrepancies.Count,
                TotalAmount = totalAmount,
                Discrepancies = discrepancies
            };
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error reconciling Paystack payments");
            return new PaystackReconciliationResult
            {
                Success = false,
                Message = $"Reconciliation error: {ex.Message}"
            };
        }
    }

    public async Task<PaystackReportResult> GeneratePaymentReportAsync(DateTime from, DateTime to, CancellationToken ct = default)
    {
        try
        {
            _logger.LogInformation("Generating Paystack payment report: {From} to {To}", from, to);

            var transactions = await _paystackService.ListTransactionsAsync(from, to, 1, 10000, ct);

            var totalTransactions = transactions.Count;
            var successfulTransactions = transactions.Where(t => t.Status == "success").ToList();
            var failedTransactions = transactions.Where(t => t.Status != "success").ToList();

            var totalVolume = transactions.Sum(t => t.Amount);
            var successfulVolume = successfulTransactions.Sum(t => t.Amount);
            var failedVolume = failedTransactions.Sum(t => t.Amount);

            var transactionsByChannel = transactions.GroupBy(t => t.Channel)
                .ToDictionary(g => g.Key, g => g.Count());

            var volumeByChannel = transactions.GroupBy(t => t.Channel)
                .ToDictionary(g => g.Key, g => g.Sum(t => t.Amount));

            var reportId = $"PAYSTACK-RPT-{DateTime.UtcNow:yyyyMMddHHmmss}";

            await _auditTrail.LogAsync("PaystackReportGenerated", new
            {
                reportId,
                from,
                to,
                totalTransactions,
                totalVolume
            });

            return new PaystackReportResult
            {
                Success = true,
                ReportId = reportId,
                From = from,
                To = to,
                TotalTransactions = totalTransactions,
                TotalVolume = totalVolume,
                SuccessfulVolume = successfulVolume,
                FailedVolume = failedVolume,
                TransactionsByChannel = transactionsByChannel,
                VolumeByChannel = volumeByChannel
            };
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error generating Paystack payment report");
            return new PaystackReportResult
            {
                Success = false
            };
        }
    }

    public async Task<PaystackComplianceResult> ValidateComplianceAsync(string transactionId, CancellationToken ct = default)
    {
        try
        {
            var paystackCompliance = await _paystackService.ValidateComplianceAsync(transactionId, ct);

            var koreCompliance = await _complianceService.ValidateTransactionComplianceAsync(new Models.ComplianceRequest { }, ct);

            var allChecks = new List<string> { "paystack", "kore" };
            var allResults = new Dictionary<string, bool>
            {
                { "paystack", paystackCompliance.Success },
                { "kore", koreCompliance.Success }
            };

            var isCompliant = allResults.All(r => r.Value);

            await _auditTrail.LogAsync("PaystackComplianceValidated", new
            {
                transactionId,
                isCompliant,
                TotalChecks = allChecks.Count
            });

            return new PaystackComplianceResult
            {
                Success = true,
                Message = isCompliant ? "All compliance checks passed" : "Some compliance checks failed",
                IsCompliant = isCompliant,
                ComplianceChecks = allChecks,
                CheckResults = allResults
            };
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error validating compliance: {TransactionId}", transactionId);
            return new PaystackComplianceResult
            {
                Success = false,
                Message = $"Compliance validation error: {ex.Message}",
                IsCompliant = false
            };
        }
    }
}
