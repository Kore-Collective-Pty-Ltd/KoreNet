using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Text.RegularExpressions;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using MLG.AnomalyHunt.Module.Configuration;
using MLG.AnomalyHunt.Module.Models;

namespace MLG.AnomalyHunt.Module.Ingestion
{
    /// <summary>
    /// ACH/NACHA file ingestion adapter
    /// Parses ACH trace numbers, return codes, and transaction records
    /// </summary>
    public class ACHAdapter : IIngestionAdapter
    {
        private readonly ILogger<ACHAdapter> _logger;
        private readonly MLGAnomalyHuntConfig _config;

        public string AdapterId => "ACH_NACHA";
        public string SourceType => "ACH";
        public IReadOnlyList<string> SupportedBankCodes => new List<string> { "BOA", "CIRCLE_ONE" };

        private static readonly Regex TraceNumberPattern = new(@"(\d{15})", RegexOptions.Compiled);

        private static readonly Dictionary<string, string> ACHReturnCodes = new()
        {
            { "R01", "Insufficient Funds" },
            { "R02", "Account Closed" },
            { "R03", "No Account/Unable to Locate Account" },
            { "R04", "Invalid Account Number" },
            { "R05", "Unauthorized Debit to Consumer Account" },
            { "R06", "Returned per ODFI's Request" },
            { "R07", "Authorization Revoked by Customer" },
            { "R08", "Payment Stopped" },
            { "R09", "Uncollected Funds" },
            { "R10", "Customer Advises Not Authorized" },
            { "R11", "Check Truncation Entry Return" },
            { "R12", "Account Sold to Another DFI" },
            { "R13", "Invalid ACH Routing Number" },
            { "R14", "Representative Payee Deceased" },
            { "R15", "Beneficiary or Account Holder Deceased" },
            { "R16", "Account Frozen" },
            { "R17", "File Record Edit Criteria" },
            { "R20", "Non-Transaction Account" },
            { "R21", "Invalid Company Identification" },
            { "R22", "Invalid Individual ID Number" },
            { "R23", "Credit Entry Refused by Receiver" },
            { "R24", "Duplicate Entry" },
            { "R29", "Corporate Customer Advises Not Authorized" },
            { "R31", "Permissible Return Entry" },
            { "R33", "Return of XCK Entry" }
        };

        public ACHAdapter(ILogger<ACHAdapter> logger, MLGAnomalyHuntConfig config)
        {
            _logger = logger;
            _config = config;
        }

        public bool CanHandle(string bankCode, string sourceType, string sourcePath)
        {
            if (!sourceType.Equals("ACH", StringComparison.OrdinalIgnoreCase) &&
                !sourceType.Equals("NACHA", StringComparison.OrdinalIgnoreCase))
                return false;

            if (!File.Exists(sourcePath) && !Directory.Exists(sourcePath))
                return false;

            return true;
        }

        public async Task<SourceValidationResult> ValidateSourceAsync(string sourcePath, CancellationToken ct = default)
        {
            var result = new SourceValidationResult { Metadata = new Dictionary<string, object>() };

            try
            {
                if (Directory.Exists(sourcePath))
                {
                    var files = Directory.GetFiles(sourcePath, "*.*", SearchOption.AllDirectories)
                        .Where(f => f.EndsWith(".ach", StringComparison.OrdinalIgnoreCase) ||
                                   f.EndsWith(".nacha", StringComparison.OrdinalIgnoreCase) ||
                                   f.EndsWith(".txt", StringComparison.OrdinalIgnoreCase) ||
                                   f.EndsWith(".json", StringComparison.OrdinalIgnoreCase))
                        .ToArray();

                    result.IsValid = files.Length > 0;
                    result.EstimatedRecordCount = files.Length;
                    result.Metadata["fileCount"] = files.Length;
                }
                else if (File.Exists(sourcePath))
                {
                    var content = await File.ReadAllTextAsync(sourcePath, ct);
                    result.IsValid = !string.IsNullOrWhiteSpace(content);
                    result.EstimatedRecordCount = CountACHRecords(content);
                    result.Metadata["fileSize"] = new FileInfo(sourcePath).Length;
                }
                else
                {
                    result.IsValid = false;
                    result.ErrorMessage = $"Path not found: {sourcePath}";
                }

                return result;
            }
            catch (Exception ex)
            {
                result.IsValid = false;
                result.ErrorMessage = $"Validation error: {ex.Message}";
                return result;
            }
        }

        private int CountACHRecords(string content)
        {
            var lines = content.Split('\n', StringSplitOptions.RemoveEmptyEntries);
            return lines.Count(l => l.Length >= 94 && (l.StartsWith("6") || l.StartsWith("7")));
        }

        public async Task<IngestionResult> IngestAsync(IngestionRequest request, CancellationToken ct = default)
        {
            var jobId = $"ACH-{request.BankCode}-{DateTime.UtcNow:yyyyMMddHHmmss}-{new Guid(RandomNumberGenerator.GetBytes(16)):N}".Substring(0, 64);
            var result = new IngestionResult
            {
                JobId = jobId,
                Status = "RUNNING",
                StartedAt = DateTime.UtcNow
            };

            _logger.LogInformation("Starting ACH ingestion job {JobId} from {Path}", jobId, request.SourcePath);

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

                var batchResult = new BatchIngestionResult();

                if (Directory.Exists(request.SourcePath))
                {
                    var files = Directory.GetFiles(request.SourcePath, "*.*", SearchOption.AllDirectories)
                        .Where(f => f.EndsWith(".ach", StringComparison.OrdinalIgnoreCase) ||
                                   f.EndsWith(".nacha", StringComparison.OrdinalIgnoreCase) ||
                                   f.EndsWith(".txt", StringComparison.OrdinalIgnoreCase) ||
                                   f.EndsWith(".json", StringComparison.OrdinalIgnoreCase));

                    foreach (var file in files)
                    {
                        ct.ThrowIfCancellationRequested();
                        var fileBatch = await ParseACHFileAsync(file, request.BankCode, request.WindowStart, request.WindowEnd, ct);
                        MergeBatchResults(batchResult, fileBatch);
                    }
                }
                else
                {
                    batchResult = await ParseACHFileAsync(request.SourcePath, request.BankCode, request.WindowStart, request.WindowEnd, ct);
                }

                result.RecordsProcessed = batchResult.Transactions.Count +
                                          batchResult.StatusEvents.Count +
                                          batchResult.CreditEvents.Count +
                                          batchResult.RejectionEvents.Count;
                result.RecordsFailed = batchResult.Errors.Count;
                result.Errors = batchResult.Errors;
                result.Status = batchResult.Errors.Count > 0 ? "COMPLETED_WITH_ERRORS" : "COMPLETED";
                result.CompletedAt = DateTime.UtcNow;

                _logger.LogInformation("ACH ingestion job {JobId} completed: {Processed} records", jobId, result.RecordsProcessed);

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "ACH ingestion job {JobId} failed", jobId);
                result.Status = "FAILED";
                result.Errors.Add($"Ingestion error: {ex.Message}");
                result.CompletedAt = DateTime.UtcNow;
                return result;
            }
        }

        private async Task<BatchIngestionResult> ParseACHFileAsync(
            string filePath,
            string bankCode,
            DateTime? windowStart,
            DateTime? windowEnd,
            CancellationToken ct)
        {
            var result = new BatchIngestionResult();
            var content = await File.ReadAllTextAsync(filePath, ct);
            var extension = Path.GetExtension(filePath).ToLowerInvariant();

            try
            {
                if (extension == ".json")
                {
                    await ParseJsonACHAsync(content, filePath, bankCode, result, windowStart, windowEnd, ct);
                }
                else
                {
                    ParseNACHAFile(content, filePath, bankCode, result, windowStart, windowEnd);
                }
            }
            catch (Exception ex)
            {
                result.Errors.Add($"File {filePath}: {ex.Message}");
            }

            return result;
        }

        private async Task ParseJsonACHAsync(
            string content,
            string filePath,
            string bankCode,
            BatchIngestionResult result,
            DateTime? windowStart,
            DateTime? windowEnd,
            CancellationToken ct)
        {
            try
            {
                using var doc = JsonDocument.Parse(content);
                var root = doc.RootElement;

                if (root.ValueKind == JsonValueKind.Array)
                {
                    foreach (var element in root.EnumerateArray())
                    {
                        ct.ThrowIfCancellationRequested();
                        ParseACHJsonElement(element, filePath, bankCode, result, windowStart, windowEnd);
                    }
                }
                else if (root.ValueKind == JsonValueKind.Object)
                {
                    if (root.TryGetProperty("entries", out var entries) && entries.ValueKind == JsonValueKind.Array)
                    {
                        foreach (var element in entries.EnumerateArray())
                        {
                            ct.ThrowIfCancellationRequested();
                            ParseACHJsonElement(element, filePath, bankCode, result, windowStart, windowEnd);
                        }
                    }
                    else if (root.TryGetProperty("returns", out var returns) && returns.ValueKind == JsonValueKind.Array)
                    {
                        foreach (var element in returns.EnumerateArray())
                        {
                            ct.ThrowIfCancellationRequested();
                            ParseACHReturnJsonElement(element, filePath, bankCode, result, windowStart, windowEnd);
                        }
                    }
                    else
                    {
                        ParseACHJsonElement(root, filePath, bankCode, result, windowStart, windowEnd);
                    }
                }
            }
            catch (JsonException ex)
            {
                result.Errors.Add($"JSON parse error in {filePath}: {ex.Message}");
            }
        }

        private void ParseACHJsonElement(
            JsonElement element,
            string filePath,
            string bankCode,
            BatchIngestionResult result,
            DateTime? windowStart,
            DateTime? windowEnd)
        {
            string? traceNumber = null;
            DateTime? effectiveDate = null;
            decimal? amount = null;
            string? status = null;

            if (element.TryGetProperty("trace_number", out var traceProp))
                traceNumber = traceProp.GetString();
            else if (element.TryGetProperty("traceNumber", out var traceProp2))
                traceNumber = traceProp2.GetString();

            if (element.TryGetProperty("effective_date", out var edProp) && edProp.TryGetDateTime(out var ed))
                effectiveDate = ed;
            else if (element.TryGetProperty("effectiveDate", out var edProp2) && edProp2.TryGetDateTime(out var ed2))
                effectiveDate = ed2;
            else if (element.TryGetProperty("timestamp", out var tsProp) && tsProp.TryGetDateTime(out var ts))
                effectiveDate = ts;

            if (element.TryGetProperty("amount", out var amtProp))
            {
                if (amtProp.ValueKind == JsonValueKind.Number)
                    amount = amtProp.GetDecimal() / 100m;
                else if (amtProp.ValueKind == JsonValueKind.String && decimal.TryParse(amtProp.GetString(), out var parsedAmt))
                    amount = parsedAmt;
            }

            if (element.TryGetProperty("status", out var statusProp))
                status = statusProp.GetString();

            if (windowStart.HasValue && effectiveDate.HasValue && effectiveDate < windowStart)
                return;
            if (windowEnd.HasValue && effectiveDate.HasValue && effectiveDate > windowEnd)
                return;

            var rawJson = element.GetRawText();
            var hash = ComputeHash(rawJson);

            var transaction = new ParsedTransactionRecord
            {
                BankCode = bankCode,
                ACHTraceNumber = traceNumber,
                ExternalId = traceNumber,
                ValueDate = effectiveDate,
                Amount = amount ?? 0,
                Currency = "USD",
                Direction = DetermineDirection(element),
                TransactionStatus = status,
                RawPayloadHash = hash,
                SourceFile = filePath,
                RawData = new Dictionary<string, object> { ["rawJson"] = rawJson }
            };

            if (element.TryGetProperty("receiver_name", out var recNameProp))
                transaction.CounterpartyName = recNameProp.GetString();
            if (element.TryGetProperty("receiver_account", out var recAcctProp))
                transaction.CounterpartyAccount = recAcctProp.GetString();

            result.Transactions.Add(transaction);

            var statusEvent = new ParsedStatusEvent
            {
                TransactionReference = traceNumber,
                Source = "ACH",
                EventType = "ACH_ENTRY",
                EventTimeUtc = effectiveDate ?? DateTime.UtcNow,
                BankInternalStatus = status,
                RawPayloadHash = hash,
                RawPayloadLocation = filePath
            };

            result.StatusEvents.Add(statusEvent);

            var normalizedStatus = status?.ToUpperInvariant();
            if (normalizedStatus == "SETTLED" || normalizedStatus == "COMPLETED" || normalizedStatus == "POSTED")
            {
                var creditEvent = new ParsedCreditEvent
                {
                    TransactionReference = traceNumber,
                    CreditTimeUtc = effectiveDate ?? DateTime.UtcNow,
                    CreditType = "POSTED",
                    Source = "ACH",
                    Amount = amount,
                    Currency = "USD",
                    IsPosted = true,
                    RawPayloadHash = hash,
                    RawPayloadLocation = filePath
                };

                result.CreditEvents.Add(creditEvent);
            }
        }

        private void ParseACHReturnJsonElement(
            JsonElement element,
            string filePath,
            string bankCode,
            BatchIngestionResult result,
            DateTime? windowStart,
            DateTime? windowEnd)
        {
            string? traceNumber = null;
            string? returnCode = null;
            string? returnReason = null;
            DateTime? returnDate = null;

            if (element.TryGetProperty("original_trace_number", out var traceProp))
                traceNumber = traceProp.GetString();
            else if (element.TryGetProperty("trace_number", out var traceProp2))
                traceNumber = traceProp2.GetString();

            if (element.TryGetProperty("return_code", out var rcProp))
                returnCode = rcProp.GetString();
            else if (element.TryGetProperty("returnCode", out var rcProp2))
                returnCode = rcProp2.GetString();

            if (element.TryGetProperty("return_reason", out var rrProp))
                returnReason = rrProp.GetString();
            else if (returnCode != null && ACHReturnCodes.TryGetValue(returnCode, out var reason))
                returnReason = reason;

            if (element.TryGetProperty("return_date", out var rdProp) && rdProp.TryGetDateTime(out var rd))
                returnDate = rd;
            else if (element.TryGetProperty("timestamp", out var tsProp) && tsProp.TryGetDateTime(out var ts))
                returnDate = ts;

            if (windowStart.HasValue && returnDate.HasValue && returnDate < windowStart)
                return;
            if (windowEnd.HasValue && returnDate.HasValue && returnDate > windowEnd)
                return;

            var rawJson = element.GetRawText();
            var hash = ComputeHash(rawJson);

            var rejectionEvent = new ParsedRejectionEvent
            {
                TransactionReference = traceNumber,
                RejectTimeUtc = returnDate ?? DateTime.UtcNow,
                RejectCode = returnCode,
                RejectReason = returnReason,
                Source = "ACH_RETURN",
                RejectionType = "RTN",
                RawPayloadHash = hash,
                RawPayloadLocation = filePath,
                RejectionData = new Dictionary<string, object>
                {
                    ["rawJson"] = rawJson
                }
            };

            result.RejectionEvents.Add(rejectionEvent);

            var statusEvent = new ParsedStatusEvent
            {
                TransactionReference = traceNumber,
                Source = "ACH_RETURN",
                EventType = "ACH_RETURN",
                EventTimeUtc = returnDate ?? DateTime.UtcNow,
                BankInternalStatus = $"RETURNED_{returnCode}",
                RawPayloadHash = hash,
                RawPayloadLocation = filePath,
                EventData = new Dictionary<string, object>
                {
                    ["returnCode"] = returnCode ?? "",
                    ["returnReason"] = returnReason ?? ""
                }
            };

            result.StatusEvents.Add(statusEvent);
        }

        private void ParseNACHAFile(
            string content,
            string filePath,
            string bankCode,
            BatchIngestionResult result,
            DateTime? windowStart,
            DateTime? windowEnd)
        {
            var lines = content.Split('\n', StringSplitOptions.RemoveEmptyEntries);
            DateTime? fileDate = null;
            string? currentBatchNumber = null;

            foreach (var line in lines)
            {
                if (line.Length < 94)
                    continue;

                var recordType = line[0];

                switch (recordType)
                {
                    case '1':
                        if (line.Length >= 23)
                        {
                            var dateStr = line.Substring(17, 6);
                            if (DateTime.TryParseExact(dateStr, "yyMMdd", CultureInfo.InvariantCulture, DateTimeStyles.None, out var fd))
                                fileDate = fd;
                        }
                        break;

                    case '5':
                        if (line.Length >= 87)
                        {
                            currentBatchNumber = line.Substring(84, 7).Trim();
                        }
                        break;

                    case '6':
                        ParseNACHAEntryRecord(line, filePath, bankCode, fileDate, result, windowStart, windowEnd);
                        break;

                    case '7':
                        ParseNACHAAddendaRecord(line, filePath, bankCode, fileDate, result, windowStart, windowEnd);
                        break;
                }
            }
        }

        private void ParseNACHAEntryRecord(
            string line,
            string filePath,
            string bankCode,
            DateTime? fileDate,
            BatchIngestionResult result,
            DateTime? windowStart,
            DateTime? windowEnd)
        {
            if (line.Length < 94)
                return;

            var transactionCode = line.Substring(1, 2);
            var routingNumber = line.Substring(3, 9);
            var accountNumber = line.Substring(12, 17).Trim();
            var amountStr = line.Substring(29, 10);
            var individualId = line.Substring(39, 15).Trim();
            var individualName = line.Substring(54, 22).Trim();
            var traceNumber = line.Substring(79, 15);

            if (!decimal.TryParse(amountStr, out var amount))
                amount = 0;
            amount /= 100m;

            var effectiveDate = fileDate ?? DateTime.UtcNow;

            if (windowStart.HasValue && effectiveDate < windowStart)
                return;
            if (windowEnd.HasValue && effectiveDate > windowEnd)
                return;

            var hash = ComputeHash(line);
            var direction = transactionCode.StartsWith("2") ? "CREDIT" : "DEBIT";

            var transaction = new ParsedTransactionRecord
            {
                BankCode = bankCode,
                ACHTraceNumber = traceNumber,
                ExternalId = traceNumber,
                ValueDate = effectiveDate,
                Amount = amount,
                Currency = "USD",
                Direction = direction,
                CounterpartyName = individualName,
                CounterpartyAccount = accountNumber,
                RawPayloadHash = hash,
                SourceFile = filePath,
                RawData = new Dictionary<string, object>
                {
                    ["transactionCode"] = transactionCode,
                    ["routingNumber"] = routingNumber,
                    ["individualId"] = individualId
                }
            };

            result.Transactions.Add(transaction);

            var statusEvent = new ParsedStatusEvent
            {
                TransactionReference = traceNumber,
                Source = "NACHA",
                EventType = "ACH_ENTRY",
                EventTimeUtc = effectiveDate,
                RawPayloadHash = hash,
                RawPayloadLocation = filePath
            };

            result.StatusEvents.Add(statusEvent);

            if (direction == "CREDIT")
            {
                var creditEvent = new ParsedCreditEvent
                {
                    TransactionReference = traceNumber,
                    CreditTimeUtc = effectiveDate,
                    CreditType = "POSTED",
                    Source = "NACHA",
                    Amount = amount,
                    Currency = "USD",
                    IsPosted = true,
                    RawPayloadHash = hash,
                    RawPayloadLocation = filePath
                };

                result.CreditEvents.Add(creditEvent);
            }
        }

        private void ParseNACHAAddendaRecord(
            string line,
            string filePath,
            string bankCode,
            DateTime? fileDate,
            BatchIngestionResult result,
            DateTime? windowStart,
            DateTime? windowEnd)
        {
            if (line.Length < 94)
                return;

            var addendaType = line.Substring(1, 2);

            if (addendaType == "99")
            {
                var returnCode = line.Substring(3, 3);
                var originalTraceNumber = line.Substring(6, 15);
                var originalEntryDate = line.Substring(21, 6);

                DateTime? returnDate = fileDate ?? DateTime.UtcNow;

                if (windowStart.HasValue && returnDate < windowStart)
                    return;
                if (windowEnd.HasValue && returnDate > windowEnd)
                    return;

                var hash = ComputeHash(line);
                var returnReason = ACHReturnCodes.TryGetValue(returnCode, out var reason) ? reason : "Unknown";

                var rejectionEvent = new ParsedRejectionEvent
                {
                    TransactionReference = originalTraceNumber,
                    RejectTimeUtc = returnDate.Value,
                    RejectCode = returnCode,
                    RejectReason = returnReason,
                    Source = "NACHA_RETURN",
                    RejectionType = "RTN",
                    RawPayloadHash = hash,
                    RawPayloadLocation = filePath
                };

                result.RejectionEvents.Add(rejectionEvent);

                var statusEvent = new ParsedStatusEvent
                {
                    TransactionReference = originalTraceNumber,
                    Source = "NACHA_RETURN",
                    EventType = "ACH_RETURN",
                    EventTimeUtc = returnDate.Value,
                    BankInternalStatus = $"RETURNED_{returnCode}",
                    RawPayloadHash = hash,
                    RawPayloadLocation = filePath,
                    EventData = new Dictionary<string, object>
                    {
                        ["returnCode"] = returnCode,
                        ["returnReason"] = returnReason
                    }
                };

                result.StatusEvents.Add(statusEvent);
            }
        }

        private string DetermineDirection(JsonElement element)
        {
            if (element.TryGetProperty("transaction_code", out var tcProp))
            {
                var tc = tcProp.GetString();
                if (tc?.StartsWith("2") == true)
                    return "CREDIT";
                if (tc?.StartsWith("3") == true)
                    return "DEBIT";
            }

            if (element.TryGetProperty("type", out var typeProp))
            {
                var type = typeProp.GetString()?.ToUpperInvariant();
                if (type == "CREDIT" || type == "DEPOSIT")
                    return "CREDIT";
                if (type == "DEBIT" || type == "WITHDRAWAL")
                    return "DEBIT";
            }

            return "CREDIT";
        }

        private void MergeBatchResults(BatchIngestionResult target, BatchIngestionResult source)
        {
            target.Transactions.AddRange(source.Transactions);
            target.StatusEvents.AddRange(source.StatusEvents);
            target.CreditEvents.AddRange(source.CreditEvents);
            target.RejectionEvents.AddRange(source.RejectionEvents);
            target.Notifications.AddRange(source.Notifications);
            target.Errors.AddRange(source.Errors);
            target.Warnings.AddRange(source.Warnings);
        }

        private string ComputeHash(string input)
        {
            using var sha256 = SHA256.Create();
            var bytes = sha256.ComputeHash(Encoding.UTF8.GetBytes(input));
            return BitConverter.ToString(bytes).Replace("-", "").ToLowerInvariant();
        }
    }
}
