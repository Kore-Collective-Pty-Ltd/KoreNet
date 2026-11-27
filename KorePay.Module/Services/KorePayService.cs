using System.Net.Http.Json;
using System.Text;
using System.Text.Json;
using Common.Fabric.Audit;
using Common.Fabric.Logging;
using Common.Fabric.SettlementTruth;
using Microsoft.Extensions.Logging;

namespace KorePay.Module.Services;

public class KorePayService : IKorePayService
{
    private readonly ILogger<KorePayService> _logger;
    private readonly IAuditTrail _auditTrail;
    private readonly IStructuredLogger _structuredLogger;
    private readonly IHttpClientFactory _httpClientFactory;

    public KorePayService(
        ILogger<KorePayService> logger,
        IAuditTrail auditTrail,
        IStructuredLogger structuredLogger,
        IHttpClientFactory httpClientFactory)
    {
        _logger = logger;
        _auditTrail = auditTrail;
        _structuredLogger = structuredLogger;
        _httpClientFactory = httpClientFactory;
    }

    private static string GetPaymentEndpoint()
    {
        return Environment.GetEnvironmentVariable("KOREPAY_API_ENDPOINT")
            ?? "https://api.korenet.cloud/api/v1/payments";
    }

    public async Task<ServiceResult> ProcessAsync(ServiceRequest request, CancellationToken cancellationToken = default)
    {
        await _structuredLogger.LogAsync("KorePay.ProcessAsync", new { request.Operation }, LogLevel.Information);

        var client = _httpClientFactory.CreateClient();
        var response = await client.PostAsJsonAsync($"{GetPaymentEndpoint()}/process", request, cancellationToken);
        response.EnsureSuccessStatusCode();

        var body = await response.Content.ReadFromJsonAsync<JsonElement>(cancellationToken: cancellationToken);
        var result = new Dictionary<string, object>
        {
            ["orchestrationLevel"] = "Military",
            ["category"] = "financial",
            ["timestamp"] = DateTime.UtcNow,
            ["apiResponse"] = body.ToString()
        };

        await _auditTrail.LogAsync("KorePay.Operation", new { request.Operation, Success = true });
        return new ServiceResult(true, "Operation completed successfully", result);
    }

    public Task<HealthCheckResult> GetHealthAsync()
    {
        return Task.FromResult(new HealthCheckResult(true, "7.7.7", DateTime.UtcNow));
    }

    public async Task<InitiatePaymentResult> InitiatePaymentAsync(InitiatePaymentRequest request, CancellationToken ct = default)
    {
        _logger.LogInformation("Initiating payment for {Amount} {Currency}", request.Amount, request.Currency);

        // TRUTH CONTROL: payment-identity dedupe — the same payment
        // instruction (payer/payee + amount + currency + type + method +
        // reference) can never be initiated twice across retries,
        // concurrent callers, delayed callbacks or failover. The remote
        // API assigns the paymentId/UETR; the instruction hash binds the
        // authenticated instruction fields so a mutated instruction is a
        // different execution, never a retry.
        var initiatePaymentId = !string.IsNullOrWhiteSpace(request.Reference)
            ? request.Reference.Trim()
            : $"KOREPAY-INIT|{request.PayerId}|{request.PayeeId}";
        var initiateHash = KorePayTruthGuards.InstructionHash(
            $"kp-init|{request.PayerId}|{request.PayeeId}|{request.Amount}|{request.Currency}|" +
            $"{request.PaymentType}|{request.PaymentMethod}|{request.Reference}");
        var initiateExecutionId = $"KP-INIT-{Guid.NewGuid():N}";
        var initiateGate = await KorePayTruthGuards.DuplicateExecutions.TryBeginAsync(
            new PaymentExecutionIdentity(initiatePaymentId, initiateHash),
            initiateExecutionId, "KOREPAY-MODULE", ct);
        if (!initiateGate.Granted)
        {
            _logger.LogWarning(
                "Payment initiation blocked for {PaymentId} by duplicate-execution guard: {Code} — {Detail}",
                initiatePaymentId, initiateGate.Code, initiateGate.Detail);
            await _auditTrail.LogAsync("KorePay.InitiatePayment.Blocked", new
            {
                initiatePaymentId,
                guardCode = initiateGate.Code,
                guardDetail = initiateGate.Detail
            });
            return new InitiatePaymentResult(false, string.Empty, "DUPLICATE", string.Empty,
                DateTime.UtcNow, $"Duplicate execution blocked: {initiateGate.Code}");
        }

        try
        {
            var client = _httpClientFactory.CreateClient();
            var response = await client.PostAsJsonAsync($"{GetPaymentEndpoint()}/initiate", request, ct);
            response.EnsureSuccessStatusCode();

            var body = await response.Content.ReadFromJsonAsync<JsonElement>(cancellationToken: ct);
            var paymentId = body.GetProperty("paymentId").GetString() ?? $"PAY-{DateTime.UtcNow:yyyyMMddHHmmss}";
            var status = body.GetProperty("status").GetString() ?? "PENDING";
            var uetr = body.TryGetProperty("uetr", out var uetrEl) ? uetrEl.GetString() ?? Guid.NewGuid().ToString() : Guid.NewGuid().ToString();

            // TRUTH CONTROL: API acceptance is TransportAck evidence only —
            // never beneficiary credit.
            await KorePayTruthGuards.RecordEvidenceAsync(
                SettlementEvidenceClass.TransportAck, paymentId, request.Amount,
                request.Currency, "KOREPAY-API", paymentId, initiateExecutionId, uetr, ct);

            await _auditTrail.LogAsync("KorePay.InitiatePayment", new { paymentId, request.Amount, request.Currency });
            await KorePayTruthGuards.DuplicateExecutions.MarkCompletedAsync(
                initiateExecutionId, paymentId, ct);
            return new InitiatePaymentResult(true, paymentId, status, uetr, DateTime.UtcNow, null);
        }
        catch (Exception)
        {
            // Ambiguous transport outcome (timeout, 5xx after possible
            // commit) → indeterminate: blocks resubmission until resolved
            // with evidence. Definitive API refusals surface via
            // EnsureSuccessStatusCode as HttpRequestException — also
            // indeterminate-safe because the remote may have committed.
            await KorePayTruthGuards.DuplicateExecutions.MarkIndeterminateAsync(
                initiateExecutionId, CancellationToken.None);
            throw;
        }
    }

    public async Task<GetPaymentResult> GetPaymentAsync(string paymentId, CancellationToken ct = default)
    {
        _logger.LogInformation("Getting payment {PaymentId}", paymentId);

        var client = _httpClientFactory.CreateClient();
        var response = await client.GetAsync($"{GetPaymentEndpoint()}/{paymentId}", ct);
        response.EnsureSuccessStatusCode();

        var body = await response.Content.ReadFromJsonAsync<JsonElement>(cancellationToken: ct);
        return new GetPaymentResult(
            true,
            body.GetProperty("paymentId").GetString() ?? paymentId,
            body.TryGetProperty("payerId", out var p) ? p.GetString() ?? "" : "",
            body.TryGetProperty("payeeId", out var pe) ? pe.GetString() ?? "" : "",
            body.TryGetProperty("amount", out var a) ? a.GetDecimal() : 0,
            body.TryGetProperty("currency", out var c) ? c.GetString() ?? "USD" : "USD",
            body.TryGetProperty("paymentType", out var pt) ? pt.GetString() ?? "" : "",
            body.TryGetProperty("paymentMethod", out var pm) ? pm.GetString() ?? "" : "",
            body.TryGetProperty("status", out var s) ? s.GetString() ?? "PENDING" : "PENDING",
            body.TryGetProperty("uetr", out var u) ? u.GetString() ?? "" : "",
            body.TryGetProperty("reference", out var r) ? r.GetString() ?? "" : "",
            body.TryGetProperty("description", out var d) ? d.GetString() ?? "" : "",
            body.TryGetProperty("createdAt", out var ca) ? ca.GetDateTime() : DateTime.UtcNow,
            body.TryGetProperty("processedAt", out var pa) ? (DateTime?)pa.GetDateTime() : null,
            body.TryGetProperty("completedAt", out var coa) ? (DateTime?)coa.GetDateTime() : null,
            null);
    }

    public async Task<CancelPaymentResult> CancelPaymentAsync(CancelPaymentRequest request, CancellationToken ct = default)
    {
        _logger.LogInformation("Cancelling payment {PaymentId}", request.PaymentId);

        var client = _httpClientFactory.CreateClient();
        var response = await client.PostAsJsonAsync($"{GetPaymentEndpoint()}/{request.PaymentId}/cancel", request, ct);
        response.EnsureSuccessStatusCode();

        await _auditTrail.LogAsync("KorePay.CancelPayment", new { request.PaymentId, request.Reason });
        return new CancelPaymentResult(true, request.PaymentId, DateTime.UtcNow, null);
    }

    public async Task<QueryPaymentsResult> QueryPaymentsAsync(QueryPaymentsRequest request, CancellationToken ct = default)
    {
        _logger.LogInformation("Querying payments");

        var client = _httpClientFactory.CreateClient();
        var queryString = $"?pageSize={request.PageSize}";
        if (!string.IsNullOrEmpty(request.PayerId)) queryString += $"&payerId={request.PayerId}";
        if (!string.IsNullOrEmpty(request.Status)) queryString += $"&status={request.Status}";
        if (request.StartDate.HasValue) queryString += $"&startDate={request.StartDate:O}";
        if (request.EndDate.HasValue) queryString += $"&endDate={request.EndDate:O}";

        var response = await client.GetAsync($"{GetPaymentEndpoint()}{queryString}", ct);
        response.EnsureSuccessStatusCode();

        var body = await response.Content.ReadFromJsonAsync<JsonElement>(cancellationToken: ct);
        var payments = new List<PaymentSummaryDto>();
        if (body.TryGetProperty("payments", out var paymentsArr))
        {
            foreach (var item in paymentsArr.EnumerateArray())
            {
                payments.Add(new PaymentSummaryDto(
                    item.GetProperty("paymentId").GetString() ?? "",
                    item.TryGetProperty("payerId", out var pi) ? pi.GetString() ?? "" : "",
                    item.TryGetProperty("payeeId", out var pei) ? pei.GetString() ?? "" : "",
                    item.TryGetProperty("amount", out var ai) ? ai.GetDecimal() : 0,
                    item.TryGetProperty("currency", out var ci) ? ci.GetString() ?? "USD" : "USD",
                    item.TryGetProperty("status", out var si) ? si.GetString() ?? "" : "",
                    item.TryGetProperty("createdAt", out var cai) ? cai.GetDateTime() : DateTime.UtcNow));
            }
        }
        var totalCount = body.TryGetProperty("totalCount", out var tc) ? tc.GetInt32() : payments.Count;
        var nextPageToken = body.TryGetProperty("nextPageToken", out var npt) ? npt.GetString() : null;

        return new QueryPaymentsResult(true, payments, nextPageToken, totalCount, null);
    }

    public async Task<ProcessPaymentResult> ProcessPaymentAsync(ProcessPaymentRequest request, CancellationToken ct = default)
    {
        _logger.LogInformation("Processing payment {PaymentId}", request.PaymentId);

        // TRUTH CONTROL: payment-identity dedupe on paymentId + UETR (when
        // supplied in processing options) + instruction hash binding the
        // processor and options — the same payment can never be processed
        // twice across retries, concurrent callers, delayed callbacks or
        // failover.
        var uetrOption = request.ProcessingOptions is not null &&
            request.ProcessingOptions.TryGetValue("uetr", out var uetrVal)
                ? uetrVal : null;
        var processHash = KorePayTruthGuards.InstructionHash(
            $"kp-proc|{request.PaymentId}|{request.Processor}|{uetrOption}|" +
            $"{string.Join(";", (request.ProcessingOptions ?? new Dictionary<string, string>())
                .OrderBy(kv => kv.Key).Select(kv => $"{kv.Key}={kv.Value}"))}");
        var processExecutionId = $"KP-PROC-{Guid.NewGuid():N}";
        var processGate = await KorePayTruthGuards.DuplicateExecutions.TryBeginAsync(
            new PaymentExecutionIdentity(request.PaymentId, processHash),
            processExecutionId, "KOREPAY-MODULE", ct);
        if (!processGate.Granted)
        {
            _logger.LogWarning(
                "Payment processing blocked for {PaymentId} by duplicate-execution guard: {Code} — {Detail}",
                request.PaymentId, processGate.Code, processGate.Detail);
            await _auditTrail.LogAsync("KorePay.ProcessPayment.Blocked", new
            {
                request.PaymentId,
                guardCode = processGate.Code,
                guardDetail = processGate.Detail
            });
            return new ProcessPaymentResult(false, request.PaymentId, string.Empty, string.Empty,
                "DUPLICATE", DateTime.UtcNow, $"Duplicate execution blocked: {processGate.Code}");
        }

        try
        {
            var client = _httpClientFactory.CreateClient();
            var response = await client.PostAsJsonAsync($"{GetPaymentEndpoint()}/{request.PaymentId}/process", request, ct);
            response.EnsureSuccessStatusCode();

            var body = await response.Content.ReadFromJsonAsync<JsonElement>(cancellationToken: ct);
            var transactionId = body.TryGetProperty("transactionId", out var t) ? t.GetString() ?? "" : "";
            var processorRef = body.TryGetProperty("processorReference", out var pr) ? pr.GetString() ?? "" : "";
            var status = body.TryGetProperty("status", out var s) ? s.GetString() ?? "PROCESSED" : "PROCESSED";

            // TRUTH CONTROL: API acceptance is TransportAck evidence only.
            await KorePayTruthGuards.RecordEvidenceAsync(
                SettlementEvidenceClass.TransportAck, request.PaymentId, 0m,
                string.Empty, "KOREPAY-API", transactionId.Length > 0 ? transactionId : request.PaymentId,
                processExecutionId, uetrOption, ct);

            // TRUTH CONTROL: a terminal success status is an internal
            // outcome claim — it requires a durable internal-outcome
            // decision. Absent/conflicting/ambiguous authority fails
            // closed: the response reports a non-terminal status.
            var terminalStatuses = new[] { "SETTLED", "COMPLETED", "CONFIRMED", "PROCESSED" };
            if (terminalStatuses.Contains(status, StringComparer.OrdinalIgnoreCase))
            {
                var truthVerdict = await KorePayTruthGuards.AuthorizeTerminalStatusAsync(
                    request.PaymentId, status.ToUpperInvariant(),
                    transactionId.Length > 0 ? transactionId : processorRef, ct);
                if (!truthVerdict.Allowed)
                {
                    _logger.LogWarning(
                        "Terminal status claim denied for {PaymentId} by settlement-truth guard: {Code} — {Detail}",
                        request.PaymentId, truthVerdict.Code, truthVerdict.Detail);
                    status = "PENDING_CONFIRMATION";
                }
            }

            await _auditTrail.LogAsync("KorePay.ProcessPayment", new { request.PaymentId, transactionId, status });
            await KorePayTruthGuards.DuplicateExecutions.MarkCompletedAsync(
                processExecutionId, transactionId.Length > 0 ? transactionId : request.PaymentId, ct);
            return new ProcessPaymentResult(true, request.PaymentId, transactionId, processorRef, status, DateTime.UtcNow, null);
        }
        catch (Exception)
        {
            await KorePayTruthGuards.DuplicateExecutions.MarkIndeterminateAsync(
                processExecutionId, CancellationToken.None);
            throw;
        }
    }

    public async Task<ConfirmPaymentResult> ConfirmPaymentAsync(ConfirmPaymentRequest request, CancellationToken ct = default)
    {
        _logger.LogInformation("Confirming payment {PaymentId}", request.PaymentId);

        var client = _httpClientFactory.CreateClient();
        var response = await client.PostAsJsonAsync($"{GetPaymentEndpoint()}/{request.PaymentId}/confirm", request, ct);
        response.EnsureSuccessStatusCode();

        var body = await response.Content.ReadFromJsonAsync<JsonElement>(cancellationToken: ct);
        var status = body.TryGetProperty("status", out var s) ? s.GetString() ?? "CONFIRMED" : "CONFIRMED";

        await _auditTrail.LogAsync("KorePay.ConfirmPayment", new { request.PaymentId, status });
        return new ConfirmPaymentResult(true, request.PaymentId, status, DateTime.UtcNow, null);
    }

    public async Task<RefundPaymentResult> RefundPaymentAsync(RefundPaymentRequest request, CancellationToken ct = default)
    {
        _logger.LogInformation("Refunding payment {PaymentId} for {Amount}", request.PaymentId, request.Amount);

        var client = _httpClientFactory.CreateClient();
        var response = await client.PostAsJsonAsync($"{GetPaymentEndpoint()}/{request.PaymentId}/refund", request, ct);
        response.EnsureSuccessStatusCode();

        var body = await response.Content.ReadFromJsonAsync<JsonElement>(cancellationToken: ct);
        var refundId = body.TryGetProperty("refundId", out var r) ? r.GetString() ?? "" : "";
        var refundedAmount = body.TryGetProperty("refundedAmount", out var ra) ? ra.GetDecimal() : request.Amount;

        await _auditTrail.LogAsync("KorePay.RefundPayment", new { request.PaymentId, refundId, refundedAmount });
        return new RefundPaymentResult(true, refundId, request.PaymentId, refundedAmount, "REFUNDED", DateTime.UtcNow, null);
    }

    public async Task<CreatePaymentBatchResult> CreatePaymentBatchAsync(CreatePaymentBatchRequest request, CancellationToken ct = default)
    {
        _logger.LogInformation("Creating payment batch with {Count} payments", request.Payments.Count);

        var client = _httpClientFactory.CreateClient();
        var response = await client.PostAsJsonAsync($"{GetPaymentEndpoint()}/batch", request, ct);
        response.EnsureSuccessStatusCode();

        var body = await response.Content.ReadFromJsonAsync<JsonElement>(cancellationToken: ct);
        var batchId = body.GetProperty("batchId").GetString() ?? "";
        var paymentCount = body.TryGetProperty("paymentCount", out var pc) ? pc.GetInt32() : request.Payments.Count;
        var totalAmount = body.TryGetProperty("totalAmount", out var ta) ? ta.GetDecimal() : 0;

        await _auditTrail.LogAsync("KorePay.CreateBatch", new { batchId, paymentCount, totalAmount });
        return new CreatePaymentBatchResult(true, batchId, paymentCount, totalAmount, DateTime.UtcNow, null);
    }

    public async Task<ProcessPaymentBatchResult> ProcessPaymentBatchAsync(ProcessPaymentBatchRequest request, CancellationToken ct = default)
    {
        _logger.LogInformation("Processing payment batch {BatchId}", request.BatchId);

        var client = _httpClientFactory.CreateClient();
        var response = await client.PostAsJsonAsync($"{GetPaymentEndpoint()}/batch/{request.BatchId}/process", request, ct);
        response.EnsureSuccessStatusCode();

        var body = await response.Content.ReadFromJsonAsync<JsonElement>(cancellationToken: ct);
        var processedCount = body.TryGetProperty("processedCount", out var pc) ? pc.GetInt32() : 0;
        var failedCount = body.TryGetProperty("failedCount", out var fc) ? fc.GetInt32() : 0;
        var status = body.TryGetProperty("status", out var s) ? s.GetString() ?? "PROCESSING" : "PROCESSING";

        await _auditTrail.LogAsync("KorePay.ProcessBatch", new { request.BatchId, processedCount, failedCount, status });
        return new ProcessPaymentBatchResult(true, request.BatchId, processedCount, failedCount, status, DateTime.UtcNow, null);
    }

    public async Task<GetBatchStatusResult> GetBatchStatusAsync(string batchId, CancellationToken ct = default)
    {
        _logger.LogInformation("Getting batch status {BatchId}", batchId);

        var client = _httpClientFactory.CreateClient();
        var response = await client.GetAsync($"{GetPaymentEndpoint()}/batch/{batchId}", ct);
        response.EnsureSuccessStatusCode();

        var body = await response.Content.ReadFromJsonAsync<JsonElement>(cancellationToken: ct);
        return new GetBatchStatusResult(
            true,
            body.TryGetProperty("batchId", out var bi) ? bi.GetString() ?? batchId : batchId,
            body.TryGetProperty("batchName", out var bn) ? bn.GetString() ?? "" : "",
            body.TryGetProperty("status", out var s) ? s.GetString() ?? "PENDING" : "PENDING",
            body.TryGetProperty("totalPayments", out var tp) ? tp.GetInt32() : 0,
            body.TryGetProperty("processedPayments", out var pp) ? pp.GetInt32() : 0,
            body.TryGetProperty("failedPayments", out var fp) ? fp.GetInt32() : 0,
            body.TryGetProperty("totalAmount", out var ta) ? ta.GetDecimal() : 0,
            body.TryGetProperty("processedAmount", out var pa) ? pa.GetDecimal() : 0,
            body.TryGetProperty("createdAt", out var ca) ? ca.GetDateTime() : DateTime.UtcNow,
            body.TryGetProperty("completedAt", out var coa) ? (DateTime?)coa.GetDateTime() : null,
            null);
    }

    public async Task<AddPaymentMethodResult> AddPaymentMethodAsync(AddPaymentMethodRequest request, CancellationToken ct = default)
    {
        _logger.LogInformation("Adding payment method for account {AccountId}", request.AccountId);

        var client = _httpClientFactory.CreateClient();
        var response = await client.PostAsJsonAsync($"{GetPaymentEndpoint()}/methods", request, ct);
        response.EnsureSuccessStatusCode();

        var body = await response.Content.ReadFromJsonAsync<JsonElement>(cancellationToken: ct);
        var methodId = body.GetProperty("methodId").GetString() ?? "";

        await _auditTrail.LogAsync("KorePay.AddPaymentMethod", new { methodId, request.AccountId, request.MethodType });
        return new AddPaymentMethodResult(true, methodId, DateTime.UtcNow, null);
    }

    public async Task<GetPaymentMethodsResult> GetPaymentMethodsAsync(string accountId, CancellationToken ct = default)
    {
        _logger.LogInformation("Getting payment methods for account {AccountId}", accountId);

        var client = _httpClientFactory.CreateClient();
        var response = await client.GetAsync($"{GetPaymentEndpoint()}/methods?accountId={accountId}", ct);
        response.EnsureSuccessStatusCode();

        var body = await response.Content.ReadFromJsonAsync<JsonElement>(cancellationToken: ct);
        var methods = new List<PaymentMethodDto>();
        if (body.TryGetProperty("methods", out var methodsArr))
        {
            foreach (var item in methodsArr.EnumerateArray())
            {
                methods.Add(new PaymentMethodDto(
                    item.GetProperty("methodId").GetString() ?? "",
                    item.TryGetProperty("methodType", out var mt) ? mt.GetString() ?? "" : "",
                    item.TryGetProperty("provider", out var pr) ? pr.GetString() ?? "" : "",
                    item.TryGetProperty("displayName", out var dn) ? dn.GetString() ?? "" : "",
                    item.TryGetProperty("isDefault", out var id) && id.GetBoolean(),
                    item.TryGetProperty("addedAt", out var aa) ? aa.GetDateTime() : DateTime.UtcNow));
            }
        }

        return new GetPaymentMethodsResult(true, methods, null);
    }

    public async Task<RemovePaymentMethodResult> RemovePaymentMethodAsync(string methodId, CancellationToken ct = default)
    {
        _logger.LogInformation("Removing payment method {MethodId}", methodId);

        var client = _httpClientFactory.CreateClient();
        var response = await client.DeleteAsync($"{GetPaymentEndpoint()}/methods/{methodId}", ct);
        response.EnsureSuccessStatusCode();

        await _auditTrail.LogAsync("KorePay.RemovePaymentMethod", new { methodId });
        return new RemovePaymentMethodResult(true, DateTime.UtcNow, null);
    }

    public async Task<ReconcilePaymentsResult> ReconcilePaymentsAsync(ReconcilePaymentsRequest request, CancellationToken ct = default)
    {
        _logger.LogInformation("Reconciling payments from {Start} to {End}", request.StartDate, request.EndDate);

        var client = _httpClientFactory.CreateClient();
        var response = await client.PostAsJsonAsync($"{GetPaymentEndpoint()}/reconcile", request, ct);
        response.EnsureSuccessStatusCode();

        var body = await response.Content.ReadFromJsonAsync<JsonElement>(cancellationToken: ct);
        var reconciliationId = body.GetProperty("reconciliationId").GetString() ?? "";
        var matchedCount = body.TryGetProperty("matchedCount", out var mc) ? mc.GetInt32() : 0;
        var unmatchedCount = body.TryGetProperty("unmatchedCount", out var uc) ? uc.GetInt32() : 0;
        var matchedAmount = body.TryGetProperty("matchedAmount", out var ma) ? ma.GetDecimal() : 0;
        var unmatchedAmount = body.TryGetProperty("unmatchedAmount", out var ua) ? ua.GetDecimal() : 0;
        var discrepancies = new List<string>();
        if (body.TryGetProperty("discrepancies", out var disc))
        {
            foreach (var item in disc.EnumerateArray())
                discrepancies.Add(item.GetString() ?? "");
        }

        await _auditTrail.LogAsync("KorePay.Reconcile", new { reconciliationId, matchedCount, unmatchedCount });
        return new ReconcilePaymentsResult(true, reconciliationId, matchedCount, unmatchedCount, matchedAmount, unmatchedAmount, discrepancies, DateTime.UtcNow, null);
    }

    public async Task<GetReconciliationReportResult> GetReconciliationReportAsync(GetReconciliationReportRequest request, CancellationToken ct = default)
    {
        _logger.LogInformation("Getting reconciliation report {ReconciliationId}", request.ReconciliationId);

        var client = _httpClientFactory.CreateClient();
        var response = await client.GetAsync($"{GetPaymentEndpoint()}/reconcile/{request.ReconciliationId}?format={request.Format}", ct);
        response.EnsureSuccessStatusCode();

        var body = await response.Content.ReadFromJsonAsync<JsonElement>(cancellationToken: ct);
        var reportId = body.TryGetProperty("reportId", out var ri) ? ri.GetString() ?? "" : "";
        var reportUrl = body.TryGetProperty("reportUrl", out var ru) ? ru.GetString() ?? "" : "";

        return new GetReconciliationReportResult(true, reportId, reportUrl, DateTime.UtcNow, null);
    }

    public async Task<GeneratePaymentConfirmationResult> GeneratePaymentConfirmationAsync(GeneratePaymentConfirmationRequest request, CancellationToken ct = default)
    {
        _logger.LogInformation("Generating payment confirmation for {PaymentId}", request.PaymentId);

        var client = _httpClientFactory.CreateClient();
        var response = await client.PostAsJsonAsync($"{GetPaymentEndpoint()}/{request.PaymentId}/confirmation", request, ct);
        response.EnsureSuccessStatusCode();

        var body = await response.Content.ReadFromJsonAsync<JsonElement>(cancellationToken: ct);
        var documentId = body.TryGetProperty("documentId", out var di) ? di.GetString() ?? "" : "";
        var documentUrl = body.TryGetProperty("documentUrl", out var du) ? du.GetString() ?? "" : "";

        await _auditTrail.LogAsync("KorePay.GenerateConfirmation", new { request.PaymentId, documentId });
        return new GeneratePaymentConfirmationResult(true, documentId, documentUrl, DateTime.UtcNow, null);
    }

    public async Task<GenerateMT103Result> GenerateMT103Async(GenerateMT103Request request, CancellationToken ct = default)
    {
        _logger.LogInformation("Generating MT103 for payment {PaymentId}", request.PaymentId);

        var client = _httpClientFactory.CreateClient();
        var response = await client.PostAsJsonAsync($"{GetPaymentEndpoint()}/{request.PaymentId}/mt103", request, ct);
        response.EnsureSuccessStatusCode();

        var body = await response.Content.ReadFromJsonAsync<JsonElement>(cancellationToken: ct);
        var mt103Content = body.TryGetProperty("mt103Content", out var mc) ? mc.GetString() ?? "" : "";
        var uetr = body.TryGetProperty("uetr", out var u) ? u.GetString() ?? "" : "";

        await _auditTrail.LogAsync("KorePay.GenerateMT103", new { request.PaymentId, uetr });
        return new GenerateMT103Result(true, mt103Content, uetr, DateTime.UtcNow, null);
    }
}
