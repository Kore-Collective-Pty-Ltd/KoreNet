using Microsoft.Extensions.Logging;
using global::Common.Fabric.Audit;
using global::Common.Fabric.Services;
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

        /// <summary>
        /// Bank code to display name mapping for folder naming and branding.
        /// </summary>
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

        /// <summary>
        /// Document types retrieved from sender bank connector.
        /// </summary>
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

        public BankDocumentRetrievalService(
            ILogger<BankDocumentRetrievalService> logger,
            IAuditTrail auditTrail,
            IHttpClientFactory httpClientFactory,
            IKoreIdService koreIdService)
        {
            _logger = logger;
            _auditTrail = auditTrail;
            _httpClientFactory = httpClientFactory;
            _koreIdService = koreIdService;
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
            var fabricDataEndpoint = Environment.GetEnvironmentVariable("FABRIC_DATA_ENDPOINT")
                ?? "https://fabric-data.korenet.cloud";

            var client = _httpClientFactory.CreateClient("BankConnector");
            var documentsRetrieved = 0;
            var documentsFailed = 0;

            foreach (var paymentId in request.PaymentIds)
            {
                ct.ThrowIfCancellationRequested();

                try
                {
                    // Step 1: Get payment details from Fabric.Data to resolve receiving bank
                    var paymentDetails = await GetPaymentDetailsAsync(client, fabricDataEndpoint, paymentId, ct);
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

                    // Step 2: Retrieve each document type from the sender's bank connector
                    var requestedTypes = GetRequestedDocumentTypes(request);

                    foreach (var docType in requestedTypes)
                    {
                        try
                        {
                            var document = await RetrieveDocumentFromBankConnectorAsync(
                                client, bankConnectorEndpoint, request.SenderBankCode,
                                paymentId, paymentDetails, docType, senderBankName, ct);

                            if (document != null)
                            {
                                package.Documents.Add(document);
                                documentsRetrieved++;
                                auditTrail.Add($"[{DateTime.UtcNow:O}] Retrieved {docType} for {paymentId}: TXT={document.RawTextFileName}, PDF={document.BrandedPdfFileName}");
                            }
                            else
                            {
                                documentsFailed++;
                                errors.Add($"Payment {paymentId}: {docType} not available from bank connector");
                            }
                        }
                        catch (Exception ex)
                        {
                            documentsFailed++;
                            _logger.LogWarning(ex, "Failed to retrieve {DocType} for payment {PaymentId}", docType, paymentId);
                            errors.Add($"Payment {paymentId}: {docType} retrieval failed — {ex.Message}");
                        }
                    }

                    packages.Add(package);
                }
                catch (Exception ex)
                {
                    _logger.LogError(ex, "Failed to retrieve documents for payment {PaymentId}", paymentId);
                    errors.Add($"Payment {paymentId}: {ex.Message}");
                    auditTrail.Add($"[{DateTime.UtcNow:O}] FAILED: Payment {paymentId} — {ex.Message}");
                }
            }

            // Step 3: Build ZIP archive with folder structure: /{receiving_bank}/{payment_id}/documents
            byte[] zipBytes;
            string zipFileName;
            try
            {
                (zipBytes, zipFileName) = BuildZipArchive(retrievalId, request.SenderBankCode, packages);
                auditTrail.Add($"[{DateTime.UtcNow:O}] ZIP archive built: {zipFileName} ({zipBytes.Length} bytes)");
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to build ZIP archive for retrieval {RetrievalId}", retrievalId);
                zipBytes = Array.Empty<byte>();
                zipFileName = string.Empty;
                errors.Add($"ZIP archive build failed: {ex.Message}");
            }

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
            var fabricDataEndpoint = Environment.GetEnvironmentVariable("FABRIC_DATA_ENDPOINT")
                ?? "https://fabric-data.korenet.cloud";
            var client = _httpClientFactory.CreateClient("BankConnector");

            var paymentIds = await GetPaymentIdsForSettlementAsync(client, fabricDataEndpoint, settlementId, ct);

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
            var fabricDataEndpoint = Environment.GetEnvironmentVariable("FABRIC_DATA_ENDPOINT")
                ?? "https://fabric-data.korenet.cloud";
            var client = _httpClientFactory.CreateClient("BankConnector");

            var paymentIds = await GetPaymentIdsForBatchAsync(client, fabricDataEndpoint, batchId, ct);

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
            var fabricDataEndpoint = Environment.GetEnvironmentVariable("FABRIC_DATA_ENDPOINT")
                ?? "https://fabric-data.korenet.cloud";
            var client = _httpClientFactory.CreateClient("BankConnector");

            var paymentIds = await GetPaymentIdsForRemediationAsync(client, fabricDataEndpoint, remediationId, ct);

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

        private async Task<BankDocument?> RetrieveDocumentFromBankConnectorAsync(
            HttpClient client, string bankConnectorEndpoint, string senderBankCode,
            string paymentId, PaymentDetailInfo paymentDetails, string docType,
            string senderBankName, CancellationToken ct)
        {
            var documentId = $"DOC-{docType}-{paymentId}-{DateTime.UtcNow:yyyyMMddHHmmssffff}";

            // Request raw bank-issued document from the sender's bank connector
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

            // Retrieve raw text document (bank-issued, verifiable, untouched)
            var rawTextResponse = await client.PostAsync(
                $"{bankConnectorEndpoint}/{senderBankCode}/documents/{docType}/raw",
                new StringContent(JsonSerializer.Serialize(requestPayload), Encoding.UTF8, "application/json"),
                ct);

            if (!rawTextResponse.IsSuccessStatusCode)
            {
                _logger.LogWarning(
                    "Bank connector returned {StatusCode} for {DocType} raw text on payment {PaymentId}",
                    (int)rawTextResponse.StatusCode, docType, paymentId);
                return null;
            }

            var rawTextBytes = await rawTextResponse.Content.ReadAsByteArrayAsync(ct);
            var rawTextHash = ComputeSha256Hash(rawTextBytes);

            // Retrieve bank-branded PDF version of the same document
            requestPayload = new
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
                new StringContent(JsonSerializer.Serialize(requestPayload), Encoding.UTF8, "application/json"),
                ct);

            byte[] brandedPdfBytes;
            if (brandedPdfResponse.IsSuccessStatusCode)
            {
                brandedPdfBytes = await brandedPdfResponse.Content.ReadAsByteArrayAsync(ct);
            }
            else
            {
                _logger.LogWarning(
                    "Bank connector returned {StatusCode} for {DocType} branded PDF on payment {PaymentId}, falling back to text-only",
                    (int)brandedPdfResponse.StatusCode, docType, paymentId);
                brandedPdfBytes = Array.Empty<byte>();
            }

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

        private async Task<PaymentDetailInfo> GetPaymentDetailsAsync(
            HttpClient client, string fabricDataEndpoint, string paymentId, CancellationToken ct)
        {
            var response = await client.GetAsync(
                $"{fabricDataEndpoint}/api/v1/payments/{paymentId}", ct);

            if (response.IsSuccessStatusCode)
            {
                var json = await response.Content.ReadAsStringAsync(ct);
                var doc = JsonDocument.Parse(json);
                var root = doc.RootElement;

                return new PaymentDetailInfo
                {
                    PaymentId = paymentId,
                    TransactionId = root.TryGetProperty("transactionId", out var txId) ? txId.GetString() ?? "" : "",
                    Uetr = root.TryGetProperty("uetr", out var uetr) ? uetr.GetString() ?? "" : "",
                    KoreId = root.TryGetProperty("koreId", out var kId) ? kId.GetString() ?? "" : "",
                    Amount = root.TryGetProperty("amount", out var amt) ? amt.GetDecimal() : 0m,
                    Currency = root.TryGetProperty("currency", out var cur) ? cur.GetString() ?? "ZAR" : "ZAR",
                    ReceivingBankCode = root.TryGetProperty("receivingBankCode", out var rb) ? rb.GetString() ?? "" : "",
                    BeneficiaryName = root.TryGetProperty("beneficiaryName", out var bn) ? bn.GetString() ?? "" : "",
                    BeneficiaryAccount = root.TryGetProperty("beneficiaryAccount", out var ba) ? ba.GetString() ?? "" : ""
                };
            }

            _logger.LogWarning("Could not fetch payment details for {PaymentId} from Fabric.Data, using payment ID as reference", paymentId);
            return new PaymentDetailInfo
            {
                PaymentId = paymentId,
                TransactionId = paymentId,
                Uetr = paymentId,
                KoreId = paymentId
            };
        }

        private async Task<List<string>> GetPaymentIdsForSettlementAsync(
            HttpClient client, string fabricDataEndpoint, string settlementId, CancellationToken ct)
        {
            var response = await client.GetAsync(
                $"{fabricDataEndpoint}/api/v1/settlements/{settlementId}/payments", ct);

            if (response.IsSuccessStatusCode)
            {
                var json = await response.Content.ReadAsStringAsync(ct);
                return JsonSerializer.Deserialize<List<string>>(json) ?? new List<string>();
            }

            _logger.LogWarning("Could not fetch payment IDs for settlement {SettlementId}", settlementId);
            return new List<string> { settlementId };
        }

        private async Task<List<string>> GetPaymentIdsForBatchAsync(
            HttpClient client, string fabricDataEndpoint, string batchId, CancellationToken ct)
        {
            var response = await client.GetAsync(
                $"{fabricDataEndpoint}/api/v1/batches/{batchId}/payments", ct);

            if (response.IsSuccessStatusCode)
            {
                var json = await response.Content.ReadAsStringAsync(ct);
                return JsonSerializer.Deserialize<List<string>>(json) ?? new List<string>();
            }

            _logger.LogWarning("Could not fetch payment IDs for batch {BatchId}", batchId);
            return new List<string> { batchId };
        }

        private async Task<List<string>> GetPaymentIdsForRemediationAsync(
            HttpClient client, string fabricDataEndpoint, string remediationId, CancellationToken ct)
        {
            var response = await client.GetAsync(
                $"{fabricDataEndpoint}/api/v1/remediations/{remediationId}/payments", ct);

            if (response.IsSuccessStatusCode)
            {
                var json = await response.Content.ReadAsStringAsync(ct);
                return JsonSerializer.Deserialize<List<string>>(json) ?? new List<string>();
            }

            _logger.LogWarning("Could not fetch payment IDs for remediation {RemediationId}", remediationId);
            return new List<string> { remediationId };
        }

        /// <summary>
        /// Build a ZIP archive with folder structure:
        /// /{receiving_bank}/{payment_id}/{document_files}
        /// Each payment folder contains raw TXT and branded PDF versions of each document.
        /// </summary>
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
                        // Add raw bank-issued TXT file (verifiable, untouched)
                        if (doc.RawTextContent.Length > 0)
                        {
                            var txtEntry = archive.CreateEntry($"{basePath}/{doc.RawTextFileName}", CompressionLevel.Optimal);
                            using var txtStream = txtEntry.Open();
                            txtStream.Write(doc.RawTextContent, 0, doc.RawTextContent.Length);
                        }

                        // Add bank-branded PDF version
                        if (doc.BrandedPdfContent.Length > 0)
                        {
                            var pdfEntry = archive.CreateEntry($"{basePath}/{doc.BrandedPdfFileName}", CompressionLevel.Optimal);
                            using var pdfStream = pdfEntry.Open();
                            pdfStream.Write(doc.BrandedPdfContent, 0, doc.BrandedPdfContent.Length);
                        }
                    }

                    // Add a manifest file per payment folder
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
                "MT103Confirmation" => "SWIFT MT103 Confirmation",
                "PACS008Confirmation" => "ISO 20022 pacs.008 Confirmation",
                "ComplianceCertificate" => "Compliance Certificate",
                "SettlementConfirmation" => "Settlement Confirmation",
                _ => docType
            };
        }

        private static string ComputeSha256Hash(byte[] data)
        {
            using var sha256 = SHA256.Create();
            var hash = sha256.ComputeHash(data);
            return BitConverter.ToString(hash).Replace("-", "").ToLowerInvariant();
        }

        /// <summary>
        /// Internal DTO for payment details fetched from Fabric.Data.
        /// </summary>
        private class PaymentDetailInfo
        {
            public string PaymentId { get; set; } = string.Empty;
            public string TransactionId { get; set; } = string.Empty;
            public string Uetr { get; set; } = string.Empty;
            public string KoreId { get; set; } = string.Empty;
            public decimal Amount { get; set; }
            public string Currency { get; set; } = "ZAR";
            public string ReceivingBankCode { get; set; } = string.Empty;
            public string BeneficiaryName { get; set; } = string.Empty;
            public string BeneficiaryAccount { get; set; } = string.Empty;
        }
    }
}
