using System.Collections.Concurrent;
using System.Text;
using Common.Fabric.Audit;
using Common.Fabric.Logging;
using Microsoft.Extensions.Logging;

namespace KorePay.Module.Services;

public class KorePayService : IKorePayService
{
    private readonly ILogger<KorePayService> _logger;
    private readonly IAuditTrail _auditTrail;
    private readonly IStructuredLogger _structuredLogger;
    
    private readonly ConcurrentDictionary<string, PaymentRecord> _payments = new();
    private readonly ConcurrentDictionary<string, PaymentBatchRecord> _batches = new();
    private readonly ConcurrentDictionary<string, List<PaymentMethodRecord>> _paymentMethods = new();
    private readonly ConcurrentDictionary<string, ReconciliationRecord> _reconciliations = new();

    public KorePayService(
        ILogger<KorePayService> logger,
        IAuditTrail auditTrail,
        IStructuredLogger structuredLogger)
    {
        _logger = logger;
        _auditTrail = auditTrail;
        _structuredLogger = structuredLogger;
    }

    public async Task<ServiceResult> ProcessAsync(ServiceRequest request, CancellationToken cancellationToken = default)
    {
        await _structuredLogger.LogAsync("KorePay.ProcessAsync", new { request.Operation }, LogLevel.Information);
        
        try
        {
            var result = new Dictionary<string, object>
            {
                ["orchestrationLevel"] = "Military",
                ["category"] = "financial",
                ["timestamp"] = DateTime.UtcNow
            };

            await _auditTrail.LogAsync("KorePay.Operation", new { request.Operation, Success = true });
            
            return new ServiceResult(true, "Operation completed successfully", result);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error processing operation {Operation}", request.Operation);
            await _auditTrail.LogAsync("KorePay.Error", new { request.Operation, Error = ex.Message });
            return new ServiceResult(false, ex.Message, new Dictionary<string, object>());
        }
    }

    public Task<HealthCheckResult> GetHealthAsync()
    {
        return Task.FromResult(new HealthCheckResult(true, "7.7.7", DateTime.UtcNow));
    }

    public async Task<InitiatePaymentResult> InitiatePaymentAsync(InitiatePaymentRequest request, CancellationToken ct = default)
    {
        try
        {
            var paymentId = $"PAY-{Guid.NewGuid():N}";
            var uetr = Guid.NewGuid().ToString();
            var createdAt = DateTime.UtcNow;

            var payment = new PaymentRecord(paymentId, request.PayerId, request.PayeeId, request.Amount, request.Currency,
                request.PaymentType, request.PaymentMethod, "initiated", uetr, request.Reference, request.Description,
                createdAt, null, null);
            _payments[paymentId] = payment;

            await _auditTrail.LogAsync("KorePay.InitiatePayment", new { paymentId, uetr, request.Amount, request.Currency, request.PaymentType });
            _logger.LogInformation("Initiated payment {PaymentId} for {Amount} {Currency}, UETR: {Uetr}", paymentId, request.Amount, request.Currency, uetr);

            return new InitiatePaymentResult(true, paymentId, "initiated", uetr, createdAt, null);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to initiate payment");
            return new InitiatePaymentResult(false, string.Empty, "failed", string.Empty, DateTime.UtcNow, ex.Message);
        }
    }

    public Task<GetPaymentResult> GetPaymentAsync(string paymentId, CancellationToken ct = default)
    {
        if (_payments.TryGetValue(paymentId, out var payment))
        {
            return Task.FromResult(new GetPaymentResult(true, payment.PaymentId, payment.PayerId, payment.PayeeId,
                payment.Amount, payment.Currency, payment.PaymentType, payment.PaymentMethod, payment.Status,
                payment.Uetr, payment.Reference, payment.Description, payment.CreatedAt, payment.ProcessedAt, payment.CompletedAt, null));
        }
        return Task.FromResult(new GetPaymentResult(false, paymentId, string.Empty, string.Empty, 0, string.Empty,
            string.Empty, string.Empty, "not_found", string.Empty, string.Empty, string.Empty, DateTime.MinValue, null, null, "Payment not found"));
    }

    public async Task<CancelPaymentResult> CancelPaymentAsync(CancelPaymentRequest request, CancellationToken ct = default)
    {
        try
        {
            if (!_payments.TryGetValue(request.PaymentId, out var payment))
                return new CancelPaymentResult(false, request.PaymentId, DateTime.UtcNow, "Payment not found");

            if (payment.Status == "completed")
                return new CancelPaymentResult(false, request.PaymentId, DateTime.UtcNow, "Cannot cancel completed payment");

            var updatedPayment = payment with { Status = "cancelled" };
            _payments[request.PaymentId] = updatedPayment;

            await _auditTrail.LogAsync("KorePay.CancelPayment", new { request.PaymentId, request.Reason });
            _logger.LogInformation("Cancelled payment {PaymentId}", request.PaymentId);

            return new CancelPaymentResult(true, request.PaymentId, DateTime.UtcNow, null);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to cancel payment {PaymentId}", request.PaymentId);
            return new CancelPaymentResult(false, request.PaymentId, DateTime.UtcNow, ex.Message);
        }
    }

    public Task<QueryPaymentsResult> QueryPaymentsAsync(QueryPaymentsRequest request, CancellationToken ct = default)
    {
        var query = _payments.Values.AsEnumerable();

        if (!string.IsNullOrEmpty(request.PayerId))
            query = query.Where(p => p.PayerId == request.PayerId);
        if (!string.IsNullOrEmpty(request.PayeeId))
            query = query.Where(p => p.PayeeId == request.PayeeId);
        if (!string.IsNullOrEmpty(request.Status))
            query = query.Where(p => p.Status == request.Status);
        if (!string.IsNullOrEmpty(request.PaymentType))
            query = query.Where(p => p.PaymentType == request.PaymentType);
        if (request.StartDate.HasValue)
            query = query.Where(p => p.CreatedAt >= request.StartDate.Value);
        if (request.EndDate.HasValue)
            query = query.Where(p => p.CreatedAt <= request.EndDate.Value);

        var totalCount = query.Count();
        var payments = query.OrderByDescending(p => p.CreatedAt).Take(request.PageSize)
            .Select(p => new PaymentSummaryDto(p.PaymentId, p.PayerId, p.PayeeId, p.Amount, p.Currency, p.Status, p.CreatedAt)).ToList();

        return Task.FromResult(new QueryPaymentsResult(true, payments, null, totalCount, null));
    }

    public async Task<ProcessPaymentResult> ProcessPaymentAsync(ProcessPaymentRequest request, CancellationToken ct = default)
    {
        try
        {
            if (!_payments.TryGetValue(request.PaymentId, out var payment))
                return new ProcessPaymentResult(false, request.PaymentId, string.Empty, string.Empty, "not_found", DateTime.UtcNow, "Payment not found");

            var transactionId = $"TXN-{Guid.NewGuid():N}";
            var processorReference = $"REF-{Guid.NewGuid():N}";
            var processedAt = DateTime.UtcNow;

            var updatedPayment = payment with { Status = "processing", ProcessedAt = processedAt };
            _payments[request.PaymentId] = updatedPayment;

            await _auditTrail.LogAsync("KorePay.ProcessPayment", new { request.PaymentId, transactionId, processorReference, request.Processor });
            _logger.LogInformation("Processing payment {PaymentId} via {Processor}, txn: {TransactionId}", request.PaymentId, request.Processor, transactionId);

            return new ProcessPaymentResult(true, request.PaymentId, transactionId, processorReference, "processing", processedAt, null);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to process payment {PaymentId}", request.PaymentId);
            return new ProcessPaymentResult(false, request.PaymentId, string.Empty, string.Empty, "error", DateTime.UtcNow, ex.Message);
        }
    }

    public async Task<ConfirmPaymentResult> ConfirmPaymentAsync(ConfirmPaymentRequest request, CancellationToken ct = default)
    {
        try
        {
            if (!_payments.TryGetValue(request.PaymentId, out var payment))
                return new ConfirmPaymentResult(false, request.PaymentId, "not_found", DateTime.UtcNow, "Payment not found");

            var confirmedAt = DateTime.UtcNow;
            var updatedPayment = payment with { Status = "completed", CompletedAt = confirmedAt };
            _payments[request.PaymentId] = updatedPayment;

            await _auditTrail.LogAsync("KorePay.ConfirmPayment", new { request.PaymentId, request.ConfirmationCode });
            _logger.LogInformation("Confirmed payment {PaymentId}", request.PaymentId);

            return new ConfirmPaymentResult(true, request.PaymentId, "completed", confirmedAt, null);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to confirm payment {PaymentId}", request.PaymentId);
            return new ConfirmPaymentResult(false, request.PaymentId, "error", DateTime.UtcNow, ex.Message);
        }
    }

    public async Task<RefundPaymentResult> RefundPaymentAsync(RefundPaymentRequest request, CancellationToken ct = default)
    {
        try
        {
            if (!_payments.TryGetValue(request.PaymentId, out var payment))
                return new RefundPaymentResult(false, string.Empty, request.PaymentId, 0, "not_found", DateTime.UtcNow, "Payment not found");

            var refundId = $"RFD-{Guid.NewGuid():N}";
            var refundedAt = DateTime.UtcNow;

            await _auditTrail.LogAsync("KorePay.RefundPayment", new { refundId, request.PaymentId, request.Amount, request.Reason });
            _logger.LogInformation("Refunded {Amount} from payment {PaymentId}, refund: {RefundId}", request.Amount, request.PaymentId, refundId);

            return new RefundPaymentResult(true, refundId, request.PaymentId, request.Amount, "refunded", refundedAt, null);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to refund payment {PaymentId}", request.PaymentId);
            return new RefundPaymentResult(false, string.Empty, request.PaymentId, 0, "error", DateTime.UtcNow, ex.Message);
        }
    }

    public async Task<CreatePaymentBatchResult> CreatePaymentBatchAsync(CreatePaymentBatchRequest request, CancellationToken ct = default)
    {
        try
        {
            var batchId = $"BTH-{Guid.NewGuid():N}";
            var totalAmount = request.Payments.Sum(p => p.Amount);
            var createdAt = DateTime.UtcNow;

            var batch = new PaymentBatchRecord(batchId, request.BatchName, request.BatchType, "pending",
                request.Payments.Count, 0, 0, totalAmount, 0, createdAt, null);
            _batches[batchId] = batch;

            await _auditTrail.LogAsync("KorePay.CreateBatch", new { batchId, request.BatchName, paymentCount = request.Payments.Count, totalAmount });
            _logger.LogInformation("Created payment batch {BatchId} with {Count} payments, total: {Total}", batchId, request.Payments.Count, totalAmount);

            return new CreatePaymentBatchResult(true, batchId, request.Payments.Count, totalAmount, createdAt, null);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to create payment batch");
            return new CreatePaymentBatchResult(false, string.Empty, 0, 0, DateTime.UtcNow, ex.Message);
        }
    }

    public async Task<ProcessPaymentBatchResult> ProcessPaymentBatchAsync(ProcessPaymentBatchRequest request, CancellationToken ct = default)
    {
        try
        {
            if (!_batches.TryGetValue(request.BatchId, out var batch))
                return new ProcessPaymentBatchResult(false, request.BatchId, 0, 0, "not_found", DateTime.UtcNow, "Batch not found");

            var processedAt = DateTime.UtcNow;
            var updatedBatch = batch with { Status = "completed", ProcessedPayments = batch.TotalPayments, ProcessedAmount = batch.TotalAmount, CompletedAt = processedAt };
            _batches[request.BatchId] = updatedBatch;

            await _auditTrail.LogAsync("KorePay.ProcessBatch", new { request.BatchId, processedCount = batch.TotalPayments });
            _logger.LogInformation("Processed payment batch {BatchId}: {Processed} payments", request.BatchId, batch.TotalPayments);

            return new ProcessPaymentBatchResult(true, request.BatchId, batch.TotalPayments, 0, "completed", processedAt, null);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to process payment batch {BatchId}", request.BatchId);
            return new ProcessPaymentBatchResult(false, request.BatchId, 0, 0, "error", DateTime.UtcNow, ex.Message);
        }
    }

    public Task<GetBatchStatusResult> GetBatchStatusAsync(string batchId, CancellationToken ct = default)
    {
        if (_batches.TryGetValue(batchId, out var batch))
        {
            return Task.FromResult(new GetBatchStatusResult(true, batch.BatchId, batch.BatchName, batch.Status,
                batch.TotalPayments, batch.ProcessedPayments, batch.FailedPayments, batch.TotalAmount, batch.ProcessedAmount,
                batch.CreatedAt, batch.CompletedAt, null));
        }
        return Task.FromResult(new GetBatchStatusResult(false, batchId, string.Empty, "not_found", 0, 0, 0, 0, 0, DateTime.MinValue, null, "Batch not found"));
    }

    public async Task<AddPaymentMethodResult> AddPaymentMethodAsync(AddPaymentMethodRequest request, CancellationToken ct = default)
    {
        try
        {
            var methodId = $"PM-{Guid.NewGuid():N}";
            var addedAt = DateTime.UtcNow;

            var method = new PaymentMethodRecord(methodId, request.MethodType, request.Provider,
                $"{request.MethodType} - {request.Provider}", request.SetAsDefault, addedAt);

            if (!_paymentMethods.ContainsKey(request.AccountId))
                _paymentMethods[request.AccountId] = new List<PaymentMethodRecord>();
            
            if (request.SetAsDefault)
            {
                var methods = _paymentMethods[request.AccountId];
                for (int i = 0; i < methods.Count; i++)
                    methods[i] = methods[i] with { IsDefault = false };
            }
            
            _paymentMethods[request.AccountId].Add(method);

            await _auditTrail.LogAsync("KorePay.AddPaymentMethod", new { methodId, request.AccountId, request.MethodType, request.Provider });
            _logger.LogInformation("Added payment method {MethodId} for account {AccountId}", methodId, request.AccountId);

            return new AddPaymentMethodResult(true, methodId, addedAt, null);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to add payment method");
            return new AddPaymentMethodResult(false, string.Empty, DateTime.UtcNow, ex.Message);
        }
    }

    public Task<GetPaymentMethodsResult> GetPaymentMethodsAsync(string accountId, CancellationToken ct = default)
    {
        if (_paymentMethods.TryGetValue(accountId, out var methods))
        {
            var methodDtos = methods.Select(m => new PaymentMethodDto(m.MethodId, m.MethodType, m.Provider, m.DisplayName, m.IsDefault, m.AddedAt)).ToList();
            return Task.FromResult(new GetPaymentMethodsResult(true, methodDtos, null));
        }
        return Task.FromResult(new GetPaymentMethodsResult(true, new List<PaymentMethodDto>(), null));
    }

    public async Task<RemovePaymentMethodResult> RemovePaymentMethodAsync(string methodId, CancellationToken ct = default)
    {
        try
        {
            foreach (var accountMethods in _paymentMethods.Values)
            {
                var method = accountMethods.FirstOrDefault(m => m.MethodId == methodId);
                if (method != null)
                {
                    accountMethods.Remove(method);
                    await _auditTrail.LogAsync("KorePay.RemovePaymentMethod", new { methodId });
                    return new RemovePaymentMethodResult(true, DateTime.UtcNow, null);
                }
            }
            return new RemovePaymentMethodResult(false, DateTime.UtcNow, "Payment method not found");
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to remove payment method {MethodId}", methodId);
            return new RemovePaymentMethodResult(false, DateTime.UtcNow, ex.Message);
        }
    }

    public async Task<ReconcilePaymentsResult> ReconcilePaymentsAsync(ReconcilePaymentsRequest request, CancellationToken ct = default)
    {
        try
        {
            var reconciliationId = $"REC-{Guid.NewGuid():N}";
            var payments = _payments.Values.Where(p => p.CreatedAt >= request.StartDate && p.CreatedAt <= request.EndDate);
            
            if (!string.IsNullOrEmpty(request.AccountId))
                payments = payments.Where(p => p.PayerId == request.AccountId || p.PayeeId == request.AccountId);

            var paymentList = payments.ToList();
            var matchedCount = paymentList.Count(p => p.Status == "completed");
            var unmatchedCount = paymentList.Count - matchedCount;
            var matchedAmount = paymentList.Where(p => p.Status == "completed").Sum(p => p.Amount);
            var unmatchedAmount = paymentList.Where(p => p.Status != "completed").Sum(p => p.Amount);

            var record = new ReconciliationRecord(reconciliationId, matchedCount, unmatchedCount, matchedAmount, unmatchedAmount, DateTime.UtcNow);
            _reconciliations[reconciliationId] = record;

            await _auditTrail.LogAsync("KorePay.Reconcile", new { reconciliationId, matchedCount, unmatchedCount, matchedAmount, unmatchedAmount });
            _logger.LogInformation("Reconciled payments: {Matched} matched, {Unmatched} unmatched", matchedCount, unmatchedCount);

            return new ReconcilePaymentsResult(true, reconciliationId, matchedCount, unmatchedCount, matchedAmount, unmatchedAmount, new List<string>(), DateTime.UtcNow, null);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to reconcile payments");
            return new ReconcilePaymentsResult(false, string.Empty, 0, 0, 0, 0, new List<string>(), DateTime.UtcNow, ex.Message);
        }
    }

    public Task<GetReconciliationReportResult> GetReconciliationReportAsync(GetReconciliationReportRequest request, CancellationToken ct = default)
    {
        if (_reconciliations.TryGetValue(request.ReconciliationId, out var record))
        {
            var reportId = $"RPT-{Guid.NewGuid():N}";
            var reportUrl = $"https://reports.korenet.cloud/reconciliation/{reportId}.{request.Format.ToLower()}";
            return Task.FromResult(new GetReconciliationReportResult(true, reportId, reportUrl, DateTime.UtcNow, null));
        }
        return Task.FromResult(new GetReconciliationReportResult(false, string.Empty, string.Empty, DateTime.UtcNow, "Reconciliation not found"));
    }

    public async Task<GeneratePaymentConfirmationResult> GeneratePaymentConfirmationAsync(GeneratePaymentConfirmationRequest request, CancellationToken ct = default)
    {
        try
        {
            if (!_payments.TryGetValue(request.PaymentId, out var payment))
                return new GeneratePaymentConfirmationResult(false, string.Empty, string.Empty, DateTime.UtcNow, "Payment not found");

            var documentId = $"DOC-{Guid.NewGuid():N}";
            var documentUrl = $"https://docs.korenet.cloud/confirmation/{documentId}.{request.Format.ToLower()}";

            await _auditTrail.LogAsync("KorePay.GenerateConfirmation", new { documentId, request.PaymentId, request.Format });
            _logger.LogInformation("Generated payment confirmation {DocumentId} for payment {PaymentId}", documentId, request.PaymentId);

            return new GeneratePaymentConfirmationResult(true, documentId, documentUrl, DateTime.UtcNow, null);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to generate payment confirmation");
            return new GeneratePaymentConfirmationResult(false, string.Empty, string.Empty, DateTime.UtcNow, ex.Message);
        }
    }

    public async Task<GenerateMT103Result> GenerateMT103Async(GenerateMT103Request request, CancellationToken ct = default)
    {
        try
        {
            if (!_payments.TryGetValue(request.PaymentId, out var payment))
                return new GenerateMT103Result(false, string.Empty, string.Empty, DateTime.UtcNow, "Payment not found");

            var mt103 = new StringBuilder();
            mt103.AppendLine("{1:F01" + request.SenderBic + "0000000000}");
            mt103.AppendLine("{2:O1030000000000" + request.ReceiverBic + "0000000000000000N}");
            mt103.AppendLine("{3:{108:" + payment.Uetr + "}}");
            mt103.AppendLine("{4:");
            mt103.AppendLine($":20:PAY-{DateTime.UtcNow:yyyyMMdd}-{payment.PaymentId.Substring(4, 8)}");
            mt103.AppendLine(":23B:CRED");
            mt103.AppendLine($":32A:{DateTime.UtcNow:yyMMdd}{payment.Currency}{payment.Amount:F2}");
            mt103.AppendLine($":50K:/{payment.PayerId}");
            mt103.AppendLine("KoreNet INF-01-SOV Vault Custody");
            mt103.AppendLine($":52A:{request.SenderBic}");
            mt103.AppendLine($":59:/{payment.PayeeId}");
            mt103.AppendLine(payment.Description ?? "Payment");
            mt103.AppendLine($":70:{payment.Reference}");
            mt103.AppendLine(":71A:OUR");
            mt103.AppendLine("-}");

            await _auditTrail.LogAsync("KorePay.GenerateMT103", new { request.PaymentId, payment.Uetr, request.SenderBic, request.ReceiverBic });
            _logger.LogInformation("Generated MT103 for payment {PaymentId}, UETR: {Uetr}", request.PaymentId, payment.Uetr);

            return new GenerateMT103Result(true, mt103.ToString(), payment.Uetr, DateTime.UtcNow, null);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to generate MT103");
            return new GenerateMT103Result(false, string.Empty, string.Empty, DateTime.UtcNow, ex.Message);
        }
    }

    private record PaymentRecord(string PaymentId, string PayerId, string PayeeId, decimal Amount, string Currency, string PaymentType, string PaymentMethod, string Status, string Uetr, string Reference, string Description, DateTime CreatedAt, DateTime? ProcessedAt, DateTime? CompletedAt);
    private record PaymentBatchRecord(string BatchId, string BatchName, string BatchType, string Status, int TotalPayments, int ProcessedPayments, int FailedPayments, decimal TotalAmount, decimal ProcessedAmount, DateTime CreatedAt, DateTime? CompletedAt);
    private record PaymentMethodRecord(string MethodId, string MethodType, string Provider, string DisplayName, bool IsDefault, DateTime AddedAt);
    private record ReconciliationRecord(string ReconciliationId, int MatchedCount, int UnmatchedCount, decimal MatchedAmount, decimal UnmatchedAmount, DateTime ReconciledAt);
}
