using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Security.Cryptography;
using System.Text;
using System.Threading;
using System.Threading.Tasks;
using CsvHelper;
using CsvHelper.Configuration;
using Microsoft.Extensions.Logging;
using MLG.AnomalyHunt.Module.Configuration;
using MLG.AnomalyHunt.Module.Models;

namespace MLG.AnomalyHunt.Module.Ingestion
{
    /// <summary>
    /// CSV bank statement ingestion adapter
    /// Supports multiple bank CSV formats with auto-detection
    /// </summary>
    public class CSVStatementAdapter : IIngestionAdapter
    {
        private readonly ILogger<CSVStatementAdapter> _logger;
        private readonly MLGAnomalyHuntConfig _config;

        public string AdapterId => "CSV_STATEMENT";
        public string SourceType => "CSV";
        public IReadOnlyList<string> SupportedBankCodes => new List<string> { "ABSA", "FNB", "CAPITEC", "BOA", "CIRCLE_ONE" };

        public CSVStatementAdapter(ILogger<CSVStatementAdapter> logger, MLGAnomalyHuntConfig config)
        {
            _logger = logger;
            _config = config;
        }

        public bool CanHandle(string bankCode, string sourceType, string sourcePath)
        {
            if (!sourceType.Equals("CSV", StringComparison.OrdinalIgnoreCase))
                return false;

            if (!File.Exists(sourcePath))
                return false;

            var extension = Path.GetExtension(sourcePath);
            return extension.Equals(".csv", StringComparison.OrdinalIgnoreCase);
        }

        public async Task<SourceValidationResult> ValidateSourceAsync(string sourcePath, CancellationToken ct = default)
        {
            var result = new SourceValidationResult { Metadata = new Dictionary<string, object>() };

            try
            {
                if (!File.Exists(sourcePath))
                {
                    result.IsValid = false;
                    result.ErrorMessage = $"File not found: {sourcePath}";
                    return result;
                }

                var lines = await File.ReadAllLinesAsync(sourcePath, ct);
                if (lines.Length < 2)
                {
                    result.IsValid = false;
                    result.ErrorMessage = "File has no data rows";
                    return result;
                }

                result.IsValid = true;
                result.EstimatedRecordCount = lines.Length - 1;
                result.Metadata["headerLine"] = lines[0];
                result.Metadata["fileSize"] = new FileInfo(sourcePath).Length;

                _logger.LogInformation("CSV validation successful: {Path}, estimated records: {Count}", 
                    sourcePath, result.EstimatedRecordCount);

                return result;
            }
            catch (Exception ex)
            {
                result.IsValid = false;
                result.ErrorMessage = $"Validation error: {ex.Message}";
                return result;
            }
        }

        public async Task<IngestionResult> IngestAsync(IngestionRequest request, CancellationToken ct = default)
        {
            var jobId = $"CSV-{request.BankCode}-{DateTime.UtcNow:yyyyMMddHHmmss}-{new Guid(RandomNumberGenerator.GetBytes(16)):N}".Substring(0, 64);
            var result = new IngestionResult
            {
                JobId = jobId,
                Status = "RUNNING",
                StartedAt = DateTime.UtcNow
            };

            _logger.LogInformation("Starting CSV ingestion job {JobId} for bank {BankCode} from {Path}",
                jobId, request.BankCode, request.SourcePath);

            try
            {
                var validation = await ValidateSourceAsync(request.SourcePath, ct);
                if (!validation.IsValid)
                {
                    result.Status = "FAILED";
                    result.Errors.Add(validation.ErrorMessage ?? "Validation failed");
                    result.CompletedAt = DateTime.UtcNow;
                    return result;
                }

                var batchResult = await ParseCSVFileAsync(request.BankCode, request.SourcePath, request.WindowStart, request.WindowEnd, ct);

                result.RecordsProcessed = batchResult.Transactions.Count + 
                                          batchResult.StatusEvents.Count + 
                                          batchResult.CreditEvents.Count + 
                                          batchResult.RejectionEvents.Count +
                                          batchResult.Notifications.Count;
                result.RecordsFailed = batchResult.Errors.Count;
                result.Errors = batchResult.Errors;
                result.Status = batchResult.Errors.Count > 0 ? "COMPLETED_WITH_ERRORS" : "COMPLETED";
                result.CompletedAt = DateTime.UtcNow;

                _logger.LogInformation("CSV ingestion job {JobId} completed: {Processed} records processed, {Failed} failed",
                    jobId, result.RecordsProcessed, result.RecordsFailed);

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "CSV ingestion job {JobId} failed", jobId);
                result.Status = "FAILED";
                result.Errors.Add($"Ingestion error: {ex.Message}");
                result.CompletedAt = DateTime.UtcNow;
                return result;
            }
        }

        private async Task<BatchIngestionResult> ParseCSVFileAsync(
            string bankCode, 
            string filePath, 
            DateTime? windowStart, 
            DateTime? windowEnd,
            CancellationToken ct)
        {
            var result = new BatchIngestionResult();

            using var reader = new StreamReader(filePath);
            using var csv = new CsvReader(reader, new CsvConfiguration(CultureInfo.InvariantCulture)
            {
                HasHeaderRecord = true,
                MissingFieldFound = null,
                BadDataFound = null,
                TrimOptions = TrimOptions.Trim
            });

            await csv.ReadAsync();
            csv.ReadHeader();
            var headers = csv.HeaderRecord ?? Array.Empty<string>();

            var columnMapping = DetectColumnMapping(bankCode, headers);

            int lineNumber = 1;
            while (await csv.ReadAsync())
            {
                ct.ThrowIfCancellationRequested();
                lineNumber++;

                try
                {
                    var record = ParseTransactionRecord(csv, bankCode, columnMapping, filePath, lineNumber);
                    
                    if (record != null)
                    {
                        if (windowStart.HasValue && record.ValueDate.HasValue && record.ValueDate < windowStart)
                            continue;
                        if (windowEnd.HasValue && record.ValueDate.HasValue && record.ValueDate > windowEnd)
                            continue;

                        result.Transactions.Add(record);

                        var creditEvent = ExtractCreditEvent(record, csv, columnMapping);
                        if (creditEvent != null)
                            result.CreditEvents.Add(creditEvent);

                        var rejectionEvent = ExtractRejectionEvent(record, csv, columnMapping);
                        if (rejectionEvent != null)
                            result.RejectionEvents.Add(rejectionEvent);
                    }
                }
                catch (Exception ex)
                {
                    result.Errors.Add($"Line {lineNumber}: {ex.Message}");
                }
            }

            return result;
        }

        private Dictionary<string, string> DetectColumnMapping(string bankCode, string[] headers)
        {
            var mapping = new Dictionary<string, string>(StringComparer.OrdinalIgnoreCase);

            var dateColumns = new[] { "Date", "Transaction Date", "Value Date", "Booking Date", "Posted Date", "TransactionDate", "ValueDate" };
            var amountColumns = new[] { "Amount", "Transaction Amount", "Debit", "Credit", "Value", "TransactionAmount" };
            var descriptionColumns = new[] { "Description", "Narrative", "Details", "Reference", "Particulars", "TransactionDescription" };
            var balanceColumns = new[] { "Balance", "Running Balance", "Available Balance", "ClosingBalance" };
            var referenceColumns = new[] { "Reference", "Ref", "Transaction Reference", "TxnRef", "TransactionReference" };
            var counterpartyColumns = new[] { "Counterparty", "Beneficiary", "Payee", "Payer", "Name", "CounterpartyName" };

            foreach (var header in headers)
            {
                var normalizedHeader = header.Trim();

                if (dateColumns.Any(c => normalizedHeader.Contains(c, StringComparison.OrdinalIgnoreCase)))
                {
                    if (!mapping.ContainsKey("Date"))
                        mapping["Date"] = normalizedHeader;
                    else if (normalizedHeader.Contains("Value", StringComparison.OrdinalIgnoreCase))
                        mapping["ValueDate"] = normalizedHeader;
                    else if (normalizedHeader.Contains("Booking", StringComparison.OrdinalIgnoreCase))
                        mapping["BookingDate"] = normalizedHeader;
                }

                if (amountColumns.Any(c => normalizedHeader.Equals(c, StringComparison.OrdinalIgnoreCase)))
                {
                    if (normalizedHeader.Contains("Debit", StringComparison.OrdinalIgnoreCase))
                        mapping["Debit"] = normalizedHeader;
                    else if (normalizedHeader.Contains("Credit", StringComparison.OrdinalIgnoreCase))
                        mapping["Credit"] = normalizedHeader;
                    else if (!mapping.ContainsKey("Amount"))
                        mapping["Amount"] = normalizedHeader;
                }

                if (descriptionColumns.Any(c => normalizedHeader.Contains(c, StringComparison.OrdinalIgnoreCase)))
                {
                    if (!mapping.ContainsKey("Description"))
                        mapping["Description"] = normalizedHeader;
                }

                if (balanceColumns.Any(c => normalizedHeader.Contains(c, StringComparison.OrdinalIgnoreCase)))
                {
                    if (!mapping.ContainsKey("Balance"))
                        mapping["Balance"] = normalizedHeader;
                }

                if (referenceColumns.Any(c => normalizedHeader.Equals(c, StringComparison.OrdinalIgnoreCase)))
                {
                    if (!mapping.ContainsKey("Reference"))
                        mapping["Reference"] = normalizedHeader;
                }

                if (counterpartyColumns.Any(c => normalizedHeader.Contains(c, StringComparison.OrdinalIgnoreCase)))
                {
                    if (!mapping.ContainsKey("Counterparty"))
                        mapping["Counterparty"] = normalizedHeader;
                }

                if (normalizedHeader.Contains("UETR", StringComparison.OrdinalIgnoreCase))
                    mapping["UETR"] = normalizedHeader;

                if (normalizedHeader.Contains("Status", StringComparison.OrdinalIgnoreCase))
                    mapping["Status"] = normalizedHeader;

                if (normalizedHeader.Contains("Currency", StringComparison.OrdinalIgnoreCase))
                    mapping["Currency"] = normalizedHeader;

                if (normalizedHeader.Contains("Account", StringComparison.OrdinalIgnoreCase) && 
                    !normalizedHeader.Contains("Balance", StringComparison.OrdinalIgnoreCase))
                    mapping["Account"] = normalizedHeader;
            }

            return mapping;
        }

        private ParsedTransactionRecord? ParseTransactionRecord(
            CsvReader csv, 
            string bankCode, 
            Dictionary<string, string> columnMapping,
            string sourceFile,
            int lineNumber)
        {
            var record = new ParsedTransactionRecord
            {
                BankCode = bankCode,
                SourceFile = sourceFile,
                SourceLineNumber = lineNumber,
                AdditionalReferences = new Dictionary<string, string>(),
                RawData = new Dictionary<string, object>()
            };

            foreach (var header in csv.HeaderRecord ?? Array.Empty<string>())
            {
                var value = csv.GetField(header);
                if (!string.IsNullOrEmpty(value))
                    record.RawData[header] = value;
            }

            if (columnMapping.TryGetValue("Date", out var dateCol))
            {
                var dateStr = csv.GetField(dateCol);
                if (DateTime.TryParse(dateStr, out var date))
                    record.ValueDate = date;
            }

            if (columnMapping.TryGetValue("ValueDate", out var valueDateCol))
            {
                var dateStr = csv.GetField(valueDateCol);
                if (DateTime.TryParse(dateStr, out var date))
                    record.ValueDate = date;
            }

            if (columnMapping.TryGetValue("BookingDate", out var bookingDateCol))
            {
                var dateStr = csv.GetField(bookingDateCol);
                if (DateTime.TryParse(dateStr, out var date))
                    record.BookingDate = date;
            }

            decimal amount = 0;
            string direction = "UNKNOWN";

            if (columnMapping.TryGetValue("Debit", out var debitCol) && columnMapping.TryGetValue("Credit", out var creditCol))
            {
                var debitStr = csv.GetField(debitCol);
                var creditStr = csv.GetField(creditCol);

                if (decimal.TryParse(debitStr?.Replace(",", "").Replace("(", "-").Replace(")", ""), NumberStyles.Any, CultureInfo.InvariantCulture, out var debit) && debit != 0)
                {
                    amount = Math.Abs(debit);
                    direction = "DEBIT";
                }
                else if (decimal.TryParse(creditStr?.Replace(",", ""), NumberStyles.Any, CultureInfo.InvariantCulture, out var credit) && credit != 0)
                {
                    amount = Math.Abs(credit);
                    direction = "CREDIT";
                }
            }
            else if (columnMapping.TryGetValue("Amount", out var amountCol))
            {
                var amountStr = csv.GetField(amountCol);
                if (decimal.TryParse(amountStr?.Replace(",", "").Replace("(", "-").Replace(")", ""), NumberStyles.Any, CultureInfo.InvariantCulture, out var parsedAmount))
                {
                    amount = Math.Abs(parsedAmount);
                    direction = parsedAmount >= 0 ? "CREDIT" : "DEBIT";
                }
            }

            record.Amount = amount;
            record.Direction = direction;

            if (columnMapping.TryGetValue("Currency", out var currencyCol))
                record.Currency = csv.GetField(currencyCol) ?? "USD";
            else
                record.Currency = DetectCurrencyFromBank(bankCode);

            if (columnMapping.TryGetValue("Description", out var descCol))
                record.Narrative = csv.GetField(descCol);

            if (columnMapping.TryGetValue("Reference", out var refCol))
            {
                var reference = csv.GetField(refCol);
                record.ExternalId = reference;
                ExtractIdentifiersFromReference(reference, record);
            }

            if (columnMapping.TryGetValue("Counterparty", out var counterpartyCol))
                record.CounterpartyName = csv.GetField(counterpartyCol);

            if (columnMapping.TryGetValue("UETR", out var uetrCol))
                record.UETR = csv.GetField(uetrCol);

            if (columnMapping.TryGetValue("Status", out var statusCol))
                record.TransactionStatus = csv.GetField(statusCol);

            if (columnMapping.TryGetValue("Account", out var accountCol))
                record.AccountNumber = csv.GetField(accountCol);

            record.RawPayloadHash = ComputeHash(string.Join("|", record.RawData.Values));

            if (record.Amount == 0 && string.IsNullOrEmpty(record.Narrative))
                return null;

            return record;
        }

        private void ExtractIdentifiersFromReference(string? reference, ParsedTransactionRecord record)
        {
            if (string.IsNullOrEmpty(reference))
                return;

            if (Guid.TryParse(reference, out _) && reference.Length == 36)
                record.UETR = reference;

            if (reference.Length == 22 && reference.All(c => char.IsLetterOrDigit(c)))
            {
                if (reference.StartsWith("I", StringComparison.OrdinalIgnoreCase))
                    record.IMAD = reference;
                else if (reference.StartsWith("O", StringComparison.OrdinalIgnoreCase))
                    record.OMAD = reference;
            }

            if (reference.Length == 15 && reference.All(char.IsDigit))
                record.ACHTraceNumber = reference;

            if (reference.Length == 16 && reference.All(char.IsLetterOrDigit))
                record.MT103Reference = reference;
        }

        private ParsedCreditEvent? ExtractCreditEvent(ParsedTransactionRecord record, CsvReader csv, Dictionary<string, string> columnMapping)
        {
            if (record.Direction != "CREDIT")
                return null;

            var creditEvent = new ParsedCreditEvent
            {
                TransactionReference = record.ExternalId ?? record.UETR ?? record.MT103Reference,
                CreditTimeUtc = record.ValueDate ?? record.BookingDate ?? DateTime.UtcNow,
                CreditType = "POSTED",
                Source = "CSV_STATEMENT",
                Amount = record.Amount,
                Currency = record.Currency,
                IsPosted = true,
                RawPayloadHash = record.RawPayloadHash,
                CreditData = new Dictionary<string, object>
                {
                    ["sourceFile"] = record.SourceFile ?? "",
                    ["lineNumber"] = record.SourceLineNumber ?? 0
                }
            };

            if (columnMapping.TryGetValue("Status", out var statusCol))
            {
                var status = csv.GetField(statusCol)?.ToUpperInvariant();
                if (status?.Contains("PENDING") == true || status?.Contains("PROVISIONAL") == true)
                {
                    creditEvent.CreditType = "PROVISIONAL";
                    creditEvent.IsProvisional = true;
                    creditEvent.IsPosted = false;
                }
                else if (status?.Contains("SUSPENSE") == true || status?.Contains("HOLD") == true)
                {
                    creditEvent.CreditType = "SUSPENSE";
                    creditEvent.IsSuspense = true;
                    creditEvent.IsPosted = false;
                }
            }

            return creditEvent;
        }

        private ParsedRejectionEvent? ExtractRejectionEvent(ParsedTransactionRecord record, CsvReader csv, Dictionary<string, string> columnMapping)
        {
            if (!columnMapping.TryGetValue("Status", out var statusCol))
                return null;

            var status = csv.GetField(statusCol)?.ToUpperInvariant();
            if (string.IsNullOrEmpty(status))
                return null;

            var rejectionKeywords = new[] { "REJECT", "RETURN", "REVERSAL", "RECALL", "CHARGEBACK", "RTN", "DECLINED", "FAILED" };
            if (!rejectionKeywords.Any(k => status.Contains(k)))
                return null;

            var rejectionEvent = new ParsedRejectionEvent
            {
                TransactionReference = record.ExternalId ?? record.UETR ?? record.MT103Reference,
                RejectTimeUtc = record.ValueDate ?? record.BookingDate ?? DateTime.UtcNow,
                Source = "CSV_STATEMENT",
                RejectionType = DetermineRejectionType(status),
                RawPayloadHash = record.RawPayloadHash,
                RejectionData = new Dictionary<string, object>
                {
                    ["sourceFile"] = record.SourceFile ?? "",
                    ["lineNumber"] = record.SourceLineNumber ?? 0,
                    ["originalStatus"] = status
                }
            };

            var codeMatch = System.Text.RegularExpressions.Regex.Match(status, @"[A-Z]{2}\d{2}|R\d{2}|\d{4}");
            if (codeMatch.Success)
                rejectionEvent.RejectCode = codeMatch.Value;

            rejectionEvent.RejectReason = record.Narrative;

            return rejectionEvent;
        }

        private string DetermineRejectionType(string status)
        {
            if (status.Contains("RETURN")) return "RETURN";
            if (status.Contains("REVERSAL")) return "REVERSAL";
            if (status.Contains("RECALL")) return "RECALL";
            if (status.Contains("CHARGEBACK")) return "CHARGEBACK";
            if (status.Contains("RTN")) return "RTN";
            return "REJECT";
        }

        private string DetectCurrencyFromBank(string bankCode)
        {
            return bankCode switch
            {
                "ABSA" or "FNB" or "CAPITEC" => "ZAR",
                "BOA" or "CIRCLE_ONE" => "USD",
                _ => "USD"
            };
        }

        private string ComputeHash(string input)
        {
            using var sha256 = SHA256.Create();
            var bytes = sha256.ComputeHash(Encoding.UTF8.GetBytes(input));
            return BitConverter.ToString(bytes).Replace("-", "").ToLowerInvariant();
        }
    }
}
