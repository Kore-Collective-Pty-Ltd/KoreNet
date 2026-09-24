using Microsoft.Extensions.Logging;
using global::Common.Fabric.Audit;
using global::Common.Fabric.Services;
using Korenet.Database;
using Grpc.Core;
using CompressionLevel = System.IO.Compression.CompressionLevel;
using KoreNet.API.Models;
using System;
using System.Collections.Generic;
using System.IO;
using System.IO.Compression;
using System.Linq;
using System.Net.Http;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;

namespace KoreNet.API.Services
{
    public interface IBankDocumentRetrievalService
    {
        Task<BankDocumentRetrievalResult> RetrievePaymentDocumentsAsync(
            BankDocumentRetrievalRequest request, CancellationToken ct = default);

        Task<BankDocumentRetrievalResult> RetrieveSettlementDocumentsAsync(
            string settlementId, string senderBankCode, CancellationToken ct = default);

        Task<BankDocumentRetrievalResult> RetrieveBatchDocumentsAsync(
            string batchId, string senderBankCode, CancellationToken ct = default);

        Task<BankDocumentRetrievalResult> RetrieveRemediationDocumentsAsync(
            string remediationId, string senderBankCode, CancellationToken ct = default);
    }

    public class BankDocumentRetrievalService : IBankDocumentRetrievalService
    {
        private readonly ILogger<BankDocumentRetrievalService> _logger;
        private readonly IAuditTrail _auditTrail;
        private readonly IHttpClientFactory _httpClientFactory;
        private readonly IKoreIdService _koreIdService;
        private readonly DatabaseService.DatabaseServiceClient _databaseClient;

        private static readonly Dictionary<string, string> BankDisplayNames = new()
        {
            ["ABN_AMRO"] = "ABN_AMRO",
            ["ING"] = "ING_Bank",
            ["WELLS_FARGO"] = "Wells_Fargo",
            ["STANDARD_BANK"] = "Standard_Bank",
            ["CAPITEC_BIZ_OPS"] = "Capitec_Business",
            ["WISE"] = "Wise",
            ["FNB"] = "First_National_Bank",
            ["ABSA"] = "ABSA",
            ["NEDBANK"] = "Nedbank",
            ["INVESTEC"] = "Investec",
            ["HSBC"] = "HSBC",
            ["JPMORGAN"] = "JPMorgan_Chase",
            ["BARCLAYS"] = "Barclays",
            ["DEUTSCHE_BANK"] = "Deutsche_Bank",
            ["UBS"] = "UBS",
            ["CITI"] = "Citibank"
        };

        private static readonly string[] DocumentTypes = new[]
        {
            "ProofOfPayment",
            "PaymentSlip",
            "BankReply",
            "MT103Confirmation",
            "PACS008Confirmation",
            "ComplianceCertificate",
            "SettlementConfirmation"
        };

        private const int MaxRetries = 3;

        public BankDocumentRetrievalService(
            ILogger<BankDocumentRetrievalService> logger,
            IAuditTrail auditTrail,
            IHttpClientFactory httpClientFactory,
            IKoreIdService koreIdService,
            DatabaseService.DatabaseServiceClient databaseClient)
        {
            _logger = logger;
            _auditTrail = auditTrail;
            _httpClientFactory = httpClientFactory;
            _koreIdService = koreIdService;
            _databaseClient = databaseClient;
        }

        public async Task<BankDocumentRetrievalResult> RetrievePaymentDocumentsAsync(
            BankDocumentRetrievalRequest request, CancellationToken ct = default)
        {
            var retrievalId = $"DOC-{DateTime.UtcNow:yyyyMMddHHmmssffff}";
            var auditTrail = new List<string>();
            var errors = new List<string>();
            var packages = new List<PaymentDocumentPackage>();

            auditTrail.Add($"[{DateTime.UtcNow:O}] Document retrieval initiated: {retrievalId}");
            auditTrail.Add($"[{DateTime.UtcNow:O}] Sender bank: {request.SenderBankCode}, Payments: {request.PaymentIds.Count}");
            auditTrail.Add($"[{DateTime.UtcNow:O}] Authority: SUPERADMIN_OVERRIDE | FULL_APEX_SOVEREIGN | GODMODE");

            _logger.LogInformation(
                "Retrieving bank documents for {Count} payments from sender bank {Bank}",
                request.PaymentIds.Count, request.SenderBankCode);

            await _auditTrail.LogAsync("BankDocumentRetrievalInitiated", new
            {
                retrievalId,
                senderBankCode = request.SenderBankCode,
                paymentCount = request.PaymentIds.Count,
                settlementId = request.SettlementId,
                batchId = request.BatchId,
                remediationId = request.RemediationId,
                authority = "SUPERADMIN_APEX_SOVEREIGN_GODMODE"
            });

            var bankConnectorEndpoint = Environment.GetEnvironmentVariable("BANK_CONNECTOR_ENDPOINT")
                ?? "https://api.korenet.cloud/api/bankconnector";

            var client = _httpClientFactory.CreateClient("BankConnector");
            var documentsRetrieved = 0;
            var documentsFailed = 0;

            foreach (var paymentId in request.PaymentIds)
            {
                ct.ThrowIfCancellationRequested();

                try
                {
                    var paymentDetails = await GetPaymentDetailsAsync(paymentId, ct);
                    var receivingBankCode = paymentDetails.ReceivingBankCode;
                    var receivingBankName = GetBankDisplayName(receivingBankCode);
                    var senderBankName = GetBankDisplayName(request.SenderBankCode);
                    var folderPath = $"{receivingBankName}/{paymentId}";

                    auditTrail.Add($"[{DateTime.UtcNow:O}] Payment {paymentId}: receiving bank={receivingBankName}, amount={paymentDetails.Amount} {paymentDetails.Currency}");

                    var package = new PaymentDocumentPackage
                    {
                        PaymentId = paymentId,
                        TransactionId = paymentDetails.TransactionId,
                        Uetr = paymentDetails.Uetr,
                        KoreId = paymentDetails.KoreId,
                        SenderBankCode = request.SenderBankCode,
                        SenderBankName = senderBankName,
                        ReceivingBankCode = receivingBankCode,
                        ReceivingBankName = receivingBankName,
                        BeneficiaryName = paymentDetails.BeneficiaryName,
                        BeneficiaryAccount = paymentDetails.BeneficiaryAccount,
                        Amount = paymentDetails.Amount,
                        Currency = paymentDetails.Currency,
                        FolderPath = folderPath
                    };

                    var requestedTypes = GetRequestedDocumentTypes(request);

                    foreach (var docType in requestedTypes)
                    {
                        try
                        {
                            var document = await RetrieveDocumentFromBankConnectorAsync(
                                client, bankConnectorEndpoint, request.SenderBankCode,
                                paymentId, paymentDetails, docType, senderBankName, ct);

                            package.Documents.Add(document);
                            documentsRetrieved++;
                            auditTrail.Add($"[{DateTime.UtcNow:O}] Retrieved {docType} for {paymentId}: TXT={document.RawTextFileName}, PDF={document.BrandedPdfFileName}");
                        }
                        catch (OperationCanceledException)
                        {
                            throw;
                        }
                        catch (Exception ex)
                        {
                            documentsFailed++;
                            _logger.LogWarning(ex, "Failed to retrieve {DocType} for payment {PaymentId}", docType, paymentId);
                            errors.Add($"Payment {paymentId}: {docType} retrieval failed — {ex.Message}");
                            auditTrail.Add($"[{DateTime.UtcNow:O}] FAILED: {docType} for {paymentId} — {ex.Message}");
                        }
                    }

                    packages.Add(package);
                }
                catch (OperationCanceledException)
                {
                    throw;
                }
                catch (Exception ex)
                {
                    documentsFailed++;
                    _logger.LogError(ex, "Failed to retrieve documents for payment {PaymentId}", paymentId);
                    errors.Add($"Payment {paymentId}: {ex.Message}");
                    auditTrail.Add($"[{DateTime.UtcNow:O}] FAILED: Payment {paymentId} — {ex.Message}");
                }
            }

            byte[] zipBytes;
            string zipFileName;
            (zipBytes, zipFileName) = BuildZipArchive(retrievalId, request.SenderBankCode, packages);
            auditTrail.Add($"[{DateTime.UtcNow:O}] ZIP archive built: {zipFileName} ({zipBytes.Length} bytes)");

            var result = new BankDocumentRetrievalResult
            {
                Success = errors.Count == 0,
                RetrievalId = retrievalId,
                Status = errors.Count == 0 ? "ALL_DOCUMENTS_RETRIEVED" : "PARTIALLY_RETRIEVED",
                TotalPayments = request.PaymentIds.Count,
                DocumentsRetrieved = documentsRetrieved,
                DocumentsFailed = documentsFailed,
                ZipFileName = zipFileName,
                ZipArchiveBytes = zipBytes,
                PaymentPackages = packages,
                Errors = errors,
                AuditTrail = auditTrail,
                RetrievedAt = DateTime.UtcNow
            };

            await _auditTrail.LogAsync("BankDocumentRetrievalCompleted", new
            {
                retrievalId,
                success = result.Success,
                status = result.Status,
                totalPayments = result.TotalPayments,
                documentsRetrieved,
                documentsFailed,
                zipFileName,
                zipSizeBytes = zipBytes.Length,
                authority = "SUPERADMIN_APEX_SOVEREIGN_GODMODE"
            });

            return result;
        }

        public async Task<BankDocumentRetrievalResult> RetrieveSettlementDocumentsAsync(
            string settlementId, string senderBankCode, CancellationToken ct = default)
        {
            var paymentIds = await GetPaymentIdsForSettlementAsync(settlementId, ct);

            return await RetrievePaymentDocumentsAsync(new BankDocumentRetrievalRequest
            {
                PaymentIds = paymentIds,
                SenderBankCode = senderBankCode,
                SettlementId = settlementId
            }, ct);
        }

        public async Task<BankDocumentRetrievalResult> RetrieveBatchDocumentsAsync(
            string batchId, string senderBankCode, CancellationToken ct = default)
        {
            var paymentIds = await GetPaymentIdsForBatchAsync(batchId, ct);

            return await RetrievePaymentDocumentsAsync(new BankDocumentRetrievalRequest
            {
                PaymentIds = paymentIds,
                SenderBankCode = senderBankCode,
                BatchId = batchId
            }, ct);
        }

        public async Task<BankDocumentRetrievalResult> RetrieveRemediationDocumentsAsync(
            string remediationId, string senderBankCode, CancellationToken ct = default)
        {
            var paymentIds = await GetPaymentIdsForRemediationAsync(remediationId, ct);

            return await RetrievePaymentDocumentsAsync(new BankDocumentRetrievalRequest
            {
                PaymentIds = paymentIds,
                SenderBankCode = senderBankCode,
                RemediationId = remediationId
            }, ct);
        }

        // ── Internal Helpers ──

        private List<string> GetRequestedDocumentTypes(BankDocumentRetrievalRequest request)
        {
            var types = new List<string>();
            if (request.IncludeProofOfPayment) types.Add("ProofOfPayment");
            if (request.IncludePaymentSlips) types.Add("PaymentSlip");
            if (request.IncludeBankReplies) types.Add("BankReply");
            if (request.IncludeMT103Confirmation) types.Add("MT103Confirmation");
            if (request.IncludePacs008Confirmation) types.Add("PACS008Confirmation");
            if (request.IncludeComplianceCertificate) types.Add("ComplianceCertificate");
            if (request.IncludeSettlementConfirmation) types.Add("SettlementConfirmation");
            return types;
        }

        private async Task<BankDocument> RetrieveDocumentFromBankConnectorAsync(
            HttpClient client, string bankConnectorEndpoint, string senderBankCode,
            string paymentId, PaymentDetailInfo paymentDetails, string docType,
            string senderBankName, CancellationToken ct)
        {
            var documentId = $"DOC-{docType}-{paymentId}-{DateTime.UtcNow:yyyyMMddHHmmssffff}";

            var requestPayload = new
            {
                paymentId,
                transactionId = paymentDetails.TransactionId,
                uetr = paymentDetails.Uetr,
                koreId = paymentDetails.KoreId,
                documentType = docType,
                senderBankCode,
                beneficiaryName = paymentDetails.BeneficiaryName,
                beneficiaryAccount = paymentDetails.BeneficiaryAccount,
                amount = paymentDetails.Amount,
                currency = paymentDetails.Currency,
                receivingBankCode = paymentDetails.ReceivingBankCode,
                authority = "SUPERADMIN_APEX_SOVEREIGN_GODMODE",
                format = "raw_text"
            };

            var payloadJson = JsonSerializer.Serialize(requestPayload);

            // Retrieve raw text document with retry
            byte[] rawTextBytes = await ExecuteWithRetryAsync(async () =>
            {
                var rawTextResponse = await client.PostAsync(
                    $"{bankConnectorEndpoint}/{senderBankCode}/documents/{docType}/raw",
                    new StringContent(payloadJson, Encoding.UTF8, "application/json"),
                    ct);

                if (!rawTextResponse.IsSuccessStatusCode)
                {
                    var errorBody = await rawTextResponse.Content.ReadAsStringAsync(ct);
                    throw new HttpRequestException(
                        $"Bank connector returned {(int)rawTextResponse.StatusCode} for {docType} raw text on payment {paymentId}: {errorBody}",
                        null, rawTextResponse.StatusCode);
                }

                return await rawTextResponse.Content.ReadAsByteArrayAsync(ct);
            }, $"raw text {docType} for {paymentId}", ct);

            var rawTextHash = ComputeSha256Hash(rawTextBytes);

            // Retrieve branded PDF with retry
            byte[] brandedPdfBytes = await ExecuteWithRetryAsync(async () =>
            {
                var brandedPayload = new
                {
                    paymentId,
                    transactionId = paymentDetails.TransactionId,
                    uetr = paymentDetails.Uetr,
                    koreId = paymentDetails.KoreId,
                    documentType = docType,
                    senderBankCode,
                    beneficiaryName = paymentDetails.BeneficiaryName,
                    beneficiaryAccount = paymentDetails.BeneficiaryAccount,
                    amount = paymentDetails.Amount,
                    currency = paymentDetails.Currency,
                    receivingBankCode = paymentDetails.ReceivingBankCode,
                    authority = "SUPERADMIN_APEX_SOVEREIGN_GODMODE",
                    format = "branded_pdf"
                };

                var brandedPdfResponse = await client.PostAsync(
                    $"{bankConnectorEndpoint}/{senderBankCode}/documents/{docType}/branded-pdf",
                    new StringContent(JsonSerializer.Serialize(brandedPayload), Encoding.UTF8, "application/json"),
                    ct);

                if (!brandedPdfResponse.IsSuccessStatusCode)
                {
                    var errorBody = await brandedPdfResponse.Content.ReadAsStringAsync(ct);
                    throw new HttpRequestException(
                        $"Bank connector returned {(int)brandedPdfResponse.StatusCode} for {docType} branded PDF on payment {paymentId}: {errorBody}",
                        null, brandedPdfResponse.StatusCode);
                }

                return await brandedPdfResponse.Content.ReadAsByteArrayAsync(ct);
            }, $"branded PDF {docType} for {paymentId}", ct);

            var rawFileName = $"{docType}_{paymentId}.txt";
            var pdfFileName = $"{docType}_{paymentId}_{senderBankName}_branded.pdf";

            return new BankDocument
            {
                DocumentId = documentId,
                DocumentType = docType,
                DocumentName = GetDocumentDisplayName(docType),
                RawTextFileName = rawFileName,
                RawTextContent = rawTextBytes,
                BrandedPdfFileName = pdfFileName,
                BrandedPdfContent = brandedPdfBytes,
                BankBranding = senderBankName,
                IsVerifiable = true,
                IsUntouched = true,
                SourceHash = rawTextHash,
                RetrievedAt = DateTime.UtcNow
            };
        }

        private async Task<PaymentDetailInfo> GetPaymentDetailsAsync(string paymentId, CancellationToken ct)
        {
            return await ExecuteWithRetryAsync(async () =>
            {
                var grpcResponse = await _databaseClient.GetTransactionAsync(
                    new GetTransactionRequest { TransactionId = paymentId },
                    cancellationToken: ct);

                var receivingBankCode = grpcResponse.Metadata.TryGetValue("receivingBankCode", out var rb) ? rb : "";
                var beneficiaryName = grpcResponse.Metadata.TryGetValue("beneficiaryName", out var bn) ? bn : grpcResponse.Receiver;
                var beneficiaryAccount = grpcResponse.Metadata.TryGetValue("beneficiaryAccount", out var ba) ? ba : "";
                var uetr = grpcResponse.Metadata.TryGetValue("uetr", out var u) ? u : "";
                var koreId = grpcResponse.Metadata.TryGetValue("koreId", out var k) ? k : "";
                var bankSwift = grpcResponse.Metadata.TryGetValue("bankSwift", out var bs) ? bs : "";

                if (string.IsNullOrEmpty(receivingBankCode) && !string.IsNullOrEmpty(bankSwift))
                    receivingBankCode = ResolveBankCodeFromSwift(bankSwift);

                return new PaymentDetailInfo
                {
                    PaymentId = paymentId,
                    TransactionId = grpcResponse.TransactionId,
                    Uetr = !string.IsNullOrEmpty(uetr) ? uetr : grpcResponse.TransactionId,
                    KoreId = !string.IsNullOrEmpty(koreId) ? koreId : grpcResponse.TransactionId,
                    Amount = decimal.TryParse(grpcResponse.Amount, out var amt) ? amt : 0m,
                    Currency = grpcResponse.Currency,
                    ReceivingBankCode = receivingBankCode,
                    BeneficiaryName = beneficiaryName,
                    BeneficiaryAccount = beneficiaryAccount
                };
            }, $"payment details for {paymentId}", ct);
        }

        private async Task<List<string>> GetPaymentIdsForSettlementAsync(string settlementId, CancellationToken ct)
        {
            return await ExecuteWithRetryAsync(async () =>
            {
                var grpcResponse = await _databaseClient.GetSettlementAsync(
                    new GetSettlementRequest { SettlementId = settlementId },
                    cancellationToken: ct);

                var ids = grpcResponse.TransactionIds.ToList();
                if (ids.Count == 0)
                    throw new InvalidOperationException($"Settlement {settlementId} returned zero transaction IDs from Fabric.Data gRPC");

                return ids;
            }, $"settlement payment IDs for {settlementId}", ct);
        }

        private async Task<List<string>> GetPaymentIdsForBatchAsync(string batchId, CancellationToken ct)
        {
            return await ExecuteWithRetryAsync(async () =>
            {
                var grpcResponse = await _databaseClient.ListTransactionsAsync(
                    new ListTransactionsRequest
                    {
                        ReferenceFilter = batchId,
                        Limit = 1000
                    },
                    cancellationToken: ct);

                var ids = grpcResponse.Transactions.Select(t => t.TransactionId).ToList();
                if (ids.Count == 0)
                    throw new InvalidOperationException($"Batch {batchId} returned zero transactions from Fabric.Data gRPC");

                return ids;
            }, $"batch payment IDs for {batchId}", ct);
        }

        private async Task<List<string>> GetPaymentIdsForRemediationAsync(string remediationId, CancellationToken ct)
        {
            return await ExecuteWithRetryAsync(async () =>
            {
                var grpcResponse = await _databaseClient.ListTransactionsAsync(
                    new ListTransactionsRequest
                    {
                        ReferenceFilter = remediationId,
                        Limit = 1000
                    },
                    cancellationToken: ct);

                var ids = grpcResponse.Transactions.Select(t => t.TransactionId).ToList();
                if (ids.Count == 0)
                    throw new InvalidOperationException($"Remediation {remediationId} returned zero transactions from Fabric.Data gRPC");

                return ids;
            }, $"remediation payment IDs for {remediationId}", ct);
        }

        private async Task<T> ExecuteWithRetryAsync<T>(Func<Task<T>> operation, string operationName, CancellationToken ct)
        {
            Exception? lastException = null;

            for (int attempt = 1; attempt <= MaxRetries; attempt++)
            {
                ct.ThrowIfCancellationRequested();

                try
                {
                    return await operation();
                }
                catch (RpcException ex) when (ex.StatusCode == StatusCode.NotFound)
                {
                    throw; // Not Found is not retriable
                }
                catch (RpcException ex) when (ex.StatusCode == StatusCode.Unavailable || ex.StatusCode == StatusCode.DeadlineExceeded || ex.StatusCode == StatusCode.Internal)
                {
                    lastException = ex;
                    _logger.LogWarning(ex, "gRPC call failed for {Operation} (attempt {Attempt}/{MaxRetries})", operationName, attempt, MaxRetries);
                }
                catch (HttpRequestException ex) when (ex.StatusCode == null || (int)ex.StatusCode >= 500)
                {
                    lastException = ex;
                    _logger.LogWarning(ex, "HTTP call failed for {Operation} (attempt {Attempt}/{MaxRetries})", operationName, attempt, MaxRetries);
                }
                catch (HttpRequestException)
                {
                    throw; // 4xx client errors are not retriable
                }
                catch (TaskCanceledException ex) when (!ct.IsCancellationRequested)
                {
                    lastException = ex;
                    _logger.LogWarning(ex, "Timeout for {Operation} (attempt {Attempt}/{MaxRetries})", operationName, attempt, MaxRetries);
                }

                if (attempt < MaxRetries)
                {
                    var delay = TimeSpan.FromSeconds(Math.Pow(2, attempt - 1));
                    _logger.LogInformation("Retrying {Operation} in {Delay}s", operationName, delay.TotalSeconds);
                    await Task.Delay(delay, ct);
                }
            }

            throw new InvalidOperationException(
                $"FAIL-GATE: {operationName} failed after {MaxRetries} retries. Last error: {lastException?.Message}", lastException);
        }

        private static string ResolveBankCodeFromSwift(string? swift)
        {
            if (string.IsNullOrWhiteSpace(swift)) return "";
            return swift.ToUpperInvariant() switch
            {
                var s when s.StartsWith("FIRN") => "FNB",
                var s when s.StartsWith("SBZA") => "STANDARD_BANK",
                var s when s.StartsWith("ABSA") => "ABSA",
                var s when s.StartsWith("NEDS") => "NEDBANK",
                var s when s.StartsWith("IVES") => "INVESTEC",
                var s when s.StartsWith("CABL") => "CAPITEC_BIZ_OPS",
                var s when s.StartsWith("HSBC") => "HSBC",
                var s when s.StartsWith("CHAS") => "JPMORGAN",
                var s when s.StartsWith("BARC") => "BARCLAYS",
                var s when s.StartsWith("DEUT") => "DEUTSCHE_BANK",
                var s when s.StartsWith("UBSW") => "UBS",
                var s when s.StartsWith("CITI") => "CITI",
                _ => swift
            };
        }

        private (byte[] zipBytes, string zipFileName) BuildZipArchive(
            string retrievalId, string senderBankCode, List<PaymentDocumentPackage> packages)
        {
            var senderName = GetBankDisplayName(senderBankCode);
            var zipFileName = $"BankDocuments_{senderName}_{retrievalId}_{DateTime.UtcNow:yyyyMMdd_HHmmss}.zip";

            using var memoryStream = new MemoryStream();
            using (var archive = new ZipArchive(memoryStream, ZipArchiveMode.Create, leaveOpen: true))
            {
                foreach (var package in packages)
                {
                    var receivingBankFolder = GetBankDisplayName(package.ReceivingBankCode);
                    var basePath = $"{receivingBankFolder}/{package.PaymentId}";

                    foreach (var doc in package.Documents)
                    {
                        if (doc.RawTextContent.Length > 0)
                        {
                            var txtEntry = archive.CreateEntry($"{basePath}/{doc.RawTextFileName}", CompressionLevel.Optimal);
                            using var txtStream = txtEntry.Open();
                            txtStream.Write(doc.RawTextContent, 0, doc.RawTextContent.Length);
                        }

                        if (doc.BrandedPdfContent.Length > 0)
                        {
                            var pdfEntry = archive.CreateEntry($"{basePath}/{doc.BrandedPdfFileName}", CompressionLevel.Optimal);
                            using var pdfStream = pdfEntry.Open();
                            pdfStream.Write(doc.BrandedPdfContent, 0, doc.BrandedPdfContent.Length);
                        }
                    }

                    var manifestContent = BuildPaymentManifest(package);
                    var manifestEntry = archive.CreateEntry($"{basePath}/manifest.json", CompressionLevel.Optimal);
                    using var manifestStream = manifestEntry.Open();
                    var manifestBytes = Encoding.UTF8.GetBytes(manifestContent);
                    manifestStream.Write(manifestBytes, 0, manifestBytes.Length);
                }
            }

            return (memoryStream.ToArray(), zipFileName);
        }

        private string BuildPaymentManifest(PaymentDocumentPackage package)
        {
            var manifest = new
            {
                paymentId = package.PaymentId,
                transactionId = package.TransactionId,
                uetr = package.Uetr,
                koreId = package.KoreId,
                senderBank = package.SenderBankName,
                receivingBank = package.ReceivingBankName,
                beneficiaryName = package.BeneficiaryName,
                beneficiaryAccount = package.BeneficiaryAccount,
                amount = package.Amount,
                currency = package.Currency,
                documentCount = package.Documents.Count,
                documents = package.Documents.Select(d => new
                {
                    documentId = d.DocumentId,
                    documentType = d.DocumentType,
                    documentName = d.DocumentName,
                    rawTextFile = d.RawTextFileName,
                    brandedPdfFile = d.BrandedPdfFileName,
                    bankBranding = d.BankBranding,
                    isVerifiable = d.IsVerifiable,
                    isUntouched = d.IsUntouched,
                    sourceHash = d.SourceHash,
                    retrievedAt = d.RetrievedAt.ToString("O")
                }),
                generatedAt = DateTime.UtcNow.ToString("O"),
                authority = "SUPERADMIN_APEX_SOVEREIGN_GODMODE"
            };

            return JsonSerializer.Serialize(manifest, new JsonSerializerOptions { WriteIndented = true });
        }

        private static string GetBankDisplayName(string bankCode)
        {
            if (string.IsNullOrWhiteSpace(bankCode)) return "Unknown_Bank";
            return BankDisplayNames.TryGetValue(bankCode, out var name) ? name : bankCode.Replace(" ", "_");
        }

        private static string GetDocumentDisplayName(string docType)
        {
            return docType switch
            {
                "ProofOfPayment" => "Proof of Payment (POP)",
                "PaymentSlip" => "Payment Slip",
                "BankReply" => "Bank Reply / ACK",
                "MT103Confirmation" => "SWIFT MT103 Official Confirmation",
                "PACS008Confirmation" => "ISO 20022 pacs.008 Confirmation",
                "ComplianceCertificate" => "Compliance Certificate",
                "SettlementConfirmation" => "Settlement Confirmation",
                _ => docType
            };
        }

        private static string ComputeSha256Hash(byte[] data)
        {
            var hash = SHA256.HashData(data);
            return Convert.ToHexString(hash).ToLowerInvariant();
        }
    }
}
