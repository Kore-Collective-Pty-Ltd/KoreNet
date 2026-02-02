using System;
using System.Collections.Generic;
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
    /// SWIFT gpi event log ingestion adapter
    /// Parses SWIFT gpi tracker events, MT103/MT202 messages, and gpi milestones
    /// </summary>
    public class SwiftGpiAdapter : IIngestionAdapter
    {
        private readonly ILogger<SwiftGpiAdapter> _logger;
        private readonly MLGAnomalyHuntConfig _config;

        public string AdapterId => "SWIFT_GPI";
        public string SourceType => "SWIFT_GPI";
        public IReadOnlyList<string> SupportedBankCodes => new List<string>();

        private static readonly Regex UetrPattern = new(@"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}", RegexOptions.IgnoreCase | RegexOptions.Compiled);
        private static readonly Regex Mt103RefPattern = new(@"\{20:([A-Z0-9]{16})\}", RegexOptions.Compiled);
        private static readonly Regex AmountPattern = new(@"\{32A:\d{6}([A-Z]{3})([\d,\.]+)\}", RegexOptions.Compiled);
        private static readonly Regex BeneficiaryPattern = new(@"\{59[A]?:([^\}]+)\}", RegexOptions.Compiled);
        private static readonly Regex OrderingPattern = new(@"\{50[AK]?:([^\}]+)\}", RegexOptions.Compiled);

        public SwiftGpiAdapter(ILogger<SwiftGpiAdapter> logger, MLGAnomalyHuntConfig config)
        {
            _logger = logger;
            _config = config;
        }

        public bool CanHandle(string bankCode, string sourceType, string sourcePath)
        {
            if (!sourceType.Equals("SWIFT_GPI", StringComparison.OrdinalIgnoreCase) &&
                !sourceType.Equals("SWIFT", StringComparison.OrdinalIgnoreCase) &&
                !sourceType.Equals("GPI", StringComparison.OrdinalIgnoreCase))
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
                    var files = Directory.GetFiles(sourcePath, "*.json", SearchOption.AllDirectories)
                        .Concat(Directory.GetFiles(sourcePath, "*.xml", SearchOption.AllDirectories))
                        .Concat(Directory.GetFiles(sourcePath, "*.txt", SearchOption.AllDirectories))
                        .ToArray();

                    result.IsValid = files.Length > 0;
                    result.EstimatedRecordCount = files.Length;
                    result.Metadata["fileCount"] = files.Length;
                    result.Metadata["isDirectory"] = true;
                }
                else if (File.Exists(sourcePath))
                {
                    var content = await File.ReadAllTextAsync(sourcePath, ct);
                    result.IsValid = !string.IsNullOrWhiteSpace(content);
                    result.EstimatedRecordCount = 1;
                    result.Metadata["fileSize"] = new FileInfo(sourcePath).Length;
                    result.Metadata["isDirectory"] = false;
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

        public async Task<IngestionResult> IngestAsync(IngestionRequest request, CancellationToken ct = default)
        {
            var jobId = $"GPI-{DateTime.UtcNow:yyyyMMddHHmmss}-{new Guid(RandomNumberGenerator.GetBytes(16)):N}".Substring(0, 64);
            var result = new IngestionResult
            {
                JobId = jobId,
                Status = "RUNNING",
                StartedAt = DateTime.UtcNow
            };

            _logger.LogInformation("Starting SWIFT gpi ingestion job {JobId} from {Path}", jobId, request.SourcePath);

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
                        .Where(f => f.EndsWith(".json", StringComparison.OrdinalIgnoreCase) ||
                                   f.EndsWith(".xml", StringComparison.OrdinalIgnoreCase) ||
                                   f.EndsWith(".txt", StringComparison.OrdinalIgnoreCase));

                    foreach (var file in files)
                    {
                        ct.ThrowIfCancellationRequested();
                        var fileBatch = await ParseGpiFileAsync(file, request.WindowStart, request.WindowEnd, ct);
                        MergeBatchResults(batchResult, fileBatch);
                    }
                }
                else
                {
                    batchResult = await ParseGpiFileAsync(request.SourcePath, request.WindowStart, request.WindowEnd, ct);
                }

                result.RecordsProcessed = batchResult.Transactions.Count +
                                          batchResult.StatusEvents.Count +
                                          batchResult.CreditEvents.Count +
                                          batchResult.RejectionEvents.Count;
                result.RecordsFailed = batchResult.Errors.Count;
                result.Errors = batchResult.Errors;
                result.Status = batchResult.Errors.Count > 0 ? "COMPLETED_WITH_ERRORS" : "COMPLETED";
                result.CompletedAt = DateTime.UtcNow;

                _logger.LogInformation("SWIFT gpi ingestion job {JobId} completed: {Processed} records", jobId, result.RecordsProcessed);

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "SWIFT gpi ingestion job {JobId} failed", jobId);
                result.Status = "FAILED";
                result.Errors.Add($"Ingestion error: {ex.Message}");
                result.CompletedAt = DateTime.UtcNow;
                return result;
            }
        }

        private async Task<BatchIngestionResult> ParseGpiFileAsync(
            string filePath,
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
                    await ParseJsonGpiEventsAsync(content, filePath, result, windowStart, windowEnd, ct);
                }
                else if (extension == ".xml")
                {
                    ParseXmlSwiftMessage(content, filePath, result, windowStart, windowEnd);
                }
                else
                {
                    ParseRawSwiftMessage(content, filePath, result, windowStart, windowEnd);
                }
            }
            catch (Exception ex)
            {
                result.Errors.Add($"File {filePath}: {ex.Message}");
            }

            return result;
        }

        private async Task ParseJsonGpiEventsAsync(
            string content,
            string filePath,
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
                        ParseGpiEventElement(element, filePath, result, windowStart, windowEnd);
                    }
                }
                else if (root.ValueKind == JsonValueKind.Object)
                {
                    if (root.TryGetProperty("events", out var events) && events.ValueKind == JsonValueKind.Array)
                    {
                        foreach (var element in events.EnumerateArray())
                        {
                            ct.ThrowIfCancellationRequested();
                            ParseGpiEventElement(element, filePath, result, windowStart, windowEnd);
                        }
                    }
                    else
                    {
                        ParseGpiEventElement(root, filePath, result, windowStart, windowEnd);
                    }
                }
            }
            catch (JsonException ex)
            {
                result.Errors.Add($"JSON parse error in {filePath}: {ex.Message}");
            }
        }

        private void ParseGpiEventElement(
            JsonElement element,
            string filePath,
            BatchIngestionResult result,
            DateTime? windowStart,
            DateTime? windowEnd)
        {
            string? uetr = null;
            DateTime? eventTime = null;
            string? eventType = null;
            string? status = null;

            if (element.TryGetProperty("uetr", out var uetrProp))
                uetr = uetrProp.GetString();
            else if (element.TryGetProperty("UETR", out var uetrProp2))
                uetr = uetrProp2.GetString();

            if (element.TryGetProperty("event_time", out var timeProp) && timeProp.TryGetDateTime(out var time))
                eventTime = time;
            else if (element.TryGetProperty("timestamp", out var tsProp) && tsProp.TryGetDateTime(out var ts))
                eventTime = ts;
            else if (element.TryGetProperty("created_at", out var caProp) && caProp.TryGetDateTime(out var ca))
                eventTime = ca;

            if (element.TryGetProperty("event_type", out var etProp))
                eventType = etProp.GetString();
            else if (element.TryGetProperty("type", out var typeProp))
                eventType = typeProp.GetString();

            if (element.TryGetProperty("status", out var statusProp))
                status = statusProp.GetString();
            else if (element.TryGetProperty("transaction_status", out var txStatusProp))
                status = txStatusProp.GetString();

            if (windowStart.HasValue && eventTime.HasValue && eventTime < windowStart)
                return;
            if (windowEnd.HasValue && eventTime.HasValue && eventTime > windowEnd)
                return;

            var rawJson = element.GetRawText();
            var hash = ComputeHash(rawJson);

            var statusEvent = new ParsedStatusEvent
            {
                TransactionReference = uetr,
                Source = "SWIFT_GPI",
                EventType = eventType ?? "GPI_EVENT",
                EventTimeUtc = eventTime ?? DateTime.UtcNow,
                GpiStatus = status,
                RawPayloadHash = hash,
                RawPayloadLocation = filePath,
                EventData = new Dictionary<string, object>
                {
                    ["rawJson"] = rawJson
                }
            };

            result.StatusEvents.Add(statusEvent);

            var gpiMilestone = status?.ToUpperInvariant();
            if (gpiMilestone == "ACCC" || gpiMilestone == "ACSP" || gpiMilestone == "ACSC" ||
                gpiMilestone == "CREDITED" || gpiMilestone == "RECEIVED" || gpiMilestone == "PROCESSED")
            {
                decimal? amount = null;
                string? currency = null;

                if (element.TryGetProperty("amount", out var amtProp))
                {
                    if (amtProp.ValueKind == JsonValueKind.Number)
                        amount = amtProp.GetDecimal();
                    else if (amtProp.ValueKind == JsonValueKind.String && decimal.TryParse(amtProp.GetString(), out var parsedAmt))
                        amount = parsedAmt;
                }

                if (element.TryGetProperty("currency", out var currProp))
                    currency = currProp.GetString();

                var creditEvent = new ParsedCreditEvent
                {
                    TransactionReference = uetr,
                    CreditTimeUtc = eventTime ?? DateTime.UtcNow,
                    CreditType = "GPI_RECEIVED",
                    Source = "SWIFT_GPI",
                    Amount = amount,
                    Currency = currency,
                    IsGpiReceived = true,
                    RawPayloadHash = hash,
                    RawPayloadLocation = filePath,
                    CreditData = new Dictionary<string, object>
                    {
                        ["gpiMilestone"] = gpiMilestone
                    }
                };

                result.CreditEvents.Add(creditEvent);
            }

            if (gpiMilestone == "RJCT" || gpiMilestone == "REJECTED" || gpiMilestone == "RETURNED" ||
                gpiMilestone == "RECALLED" || gpiMilestone == "CANC")
            {
                string? rejectCode = null;
                string? rejectReason = null;

                if (element.TryGetProperty("reason_code", out var rcProp))
                    rejectCode = rcProp.GetString();
                if (element.TryGetProperty("reason", out var reasonProp))
                    rejectReason = reasonProp.GetString();

                var rejectionEvent = new ParsedRejectionEvent
                {
                    TransactionReference = uetr,
                    RejectTimeUtc = eventTime ?? DateTime.UtcNow,
                    RejectCode = rejectCode,
                    RejectReason = rejectReason,
                    Source = "SWIFT_GPI",
                    RejectionType = DetermineRejectionTypeFromGpi(gpiMilestone),
                    RawPayloadHash = hash,
                    RawPayloadLocation = filePath,
                    RejectionData = new Dictionary<string, object>
                    {
                        ["gpiMilestone"] = gpiMilestone
                    }
                };

                result.RejectionEvents.Add(rejectionEvent);
            }
        }

        private void ParseXmlSwiftMessage(
            string content,
            string filePath,
            BatchIngestionResult result,
            DateTime? windowStart,
            DateTime? windowEnd)
        {
            var uetrMatch = UetrPattern.Match(content);
            var uetr = uetrMatch.Success ? uetrMatch.Value : null;

            var mt103RefMatch = Mt103RefPattern.Match(content);
            var mt103Ref = mt103RefMatch.Success ? mt103RefMatch.Groups[1].Value : null;

            var hash = ComputeHash(content);

            var statusEvent = new ParsedStatusEvent
            {
                TransactionReference = uetr ?? mt103Ref,
                Source = "SWIFT_XML",
                EventType = "SWIFT_MESSAGE",
                EventTimeUtc = DateTime.UtcNow,
                RawPayloadHash = hash,
                RawPayloadLocation = filePath,
                EventData = new Dictionary<string, object>
                {
                    ["messageType"] = DetectSwiftMessageType(content)
                }
            };

            result.StatusEvents.Add(statusEvent);
        }

        private void ParseRawSwiftMessage(
            string content,
            string filePath,
            BatchIngestionResult result,
            DateTime? windowStart,
            DateTime? windowEnd)
        {
            var uetrMatch = UetrPattern.Match(content);
            var uetr = uetrMatch.Success ? uetrMatch.Value : null;

            var mt103RefMatch = Mt103RefPattern.Match(content);
            var mt103Ref = mt103RefMatch.Success ? mt103RefMatch.Groups[1].Value : null;

            var amountMatch = AmountPattern.Match(content);
            decimal? amount = null;
            string? currency = null;
            if (amountMatch.Success)
            {
                currency = amountMatch.Groups[1].Value;
                if (decimal.TryParse(amountMatch.Groups[2].Value.Replace(",", ""), out var parsedAmount))
                    amount = parsedAmount;
            }

            var hash = ComputeHash(content);
            var messageType = DetectSwiftMessageType(content);

            var statusEvent = new ParsedStatusEvent
            {
                TransactionReference = uetr ?? mt103Ref,
                Source = "SWIFT_RAW",
                EventType = messageType,
                EventTimeUtc = DateTime.UtcNow,
                RawPayloadHash = hash,
                RawPayloadLocation = filePath,
                EventData = new Dictionary<string, object>
                {
                    ["messageType"] = messageType,
                    ["amount"] = amount ?? 0,
                    ["currency"] = currency ?? ""
                }
            };

            result.StatusEvents.Add(statusEvent);

            if (messageType == "MT910" || content.Contains("CREDIT ADVICE", StringComparison.OrdinalIgnoreCase))
            {
                var creditEvent = new ParsedCreditEvent
                {
                    TransactionReference = uetr ?? mt103Ref,
                    CreditTimeUtc = DateTime.UtcNow,
                    CreditType = "POSTED",
                    Source = "SWIFT_MT910",
                    Amount = amount,
                    Currency = currency,
                    IsPosted = true,
                    RawPayloadHash = hash,
                    RawPayloadLocation = filePath
                };

                result.CreditEvents.Add(creditEvent);
            }
        }

        private string DetectSwiftMessageType(string content)
        {
            if (content.Contains("{1:") || content.Contains("MT103"))
                return "MT103";
            if (content.Contains("MT202"))
                return "MT202";
            if (content.Contains("MT910"))
                return "MT910";
            if (content.Contains("MT900"))
                return "MT900";
            if (content.Contains("MT199"))
                return "MT199";
            if (content.Contains("pacs.008") || content.Contains("FIToFICstmrCdtTrf"))
                return "PACS008";
            if (content.Contains("pacs.002") || content.Contains("FIToFIPmtStsRpt"))
                return "PACS002";
            return "UNKNOWN";
        }

        private string DetermineRejectionTypeFromGpi(string gpiMilestone)
        {
            return gpiMilestone switch
            {
                "RJCT" or "REJECTED" => "REJECT",
                "RETURNED" => "RETURN",
                "RECALLED" => "RECALL",
                "CANC" => "REVERSAL",
                _ => "REJECT"
            };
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
