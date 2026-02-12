using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using MLG.AnomalyHunt.Module.Configuration;
using MLG.AnomalyHunt.Module.Models;

namespace MLG.AnomalyHunt.Module.Ingestion
{
    /// <summary>
    /// KoreNet internal events adapter
    /// Ingests events from KorePulse, KoreTreasury, and KoreLedger
    /// </summary>
    public class KoreNetEventsAdapter : IIngestionAdapter
    {
        private readonly ILogger<KoreNetEventsAdapter> _logger;
        private readonly MLGAnomalyHuntConfig _config;

        public string AdapterId => "KORENET_EVENTS";
        public string SourceType => "KORENET";
        public IReadOnlyList<string> SupportedBankCodes => new List<string>();

        public KoreNetEventsAdapter(ILogger<KoreNetEventsAdapter> logger, MLGAnomalyHuntConfig config)
        {
            _logger = logger;
            _config = config;
        }

        public bool CanHandle(string bankCode, string sourceType, string sourcePath)
        {
            if (!sourceType.Equals("KORENET", StringComparison.OrdinalIgnoreCase) &&
                !sourceType.Equals("KOREPULSE", StringComparison.OrdinalIgnoreCase) &&
                !sourceType.Equals("KORETREASURY", StringComparison.OrdinalIgnoreCase) &&
                !sourceType.Equals("KORELEDGER", StringComparison.OrdinalIgnoreCase))
                return false;

            if (!File.Exists(sourcePath) && !Directory.Exists(sourcePath))
            {
                _logger.LogWarning("KoreNet events source unavailable: {Path}", sourcePath);
                return false;
            }

            return true;
        }

        public async Task<SourceValidationResult> ValidateSourceAsync(string sourcePath, CancellationToken ct = default)
        {
            var result = new SourceValidationResult { Metadata = new Dictionary<string, object>() };

            try
            {
                if (!File.Exists(sourcePath) && !Directory.Exists(sourcePath))
                {
                    _logger.LogWarning("KoreNet events source unavailable: {Path}", sourcePath);
                    result.IsValid = false;
                    result.ErrorMessage = $"Source unavailable: {sourcePath}";
                    return result;
                }

                if (Directory.Exists(sourcePath))
                {
                    var files = Directory.GetFiles(sourcePath, "*.json", SearchOption.AllDirectories).ToArray();
                    result.IsValid = files.Length > 0;
                    result.EstimatedRecordCount = files.Length;
                    result.Metadata["fileCount"] = files.Length;
                }
                else
                {
                    var content = await File.ReadAllTextAsync(sourcePath, ct);
                    result.IsValid = !string.IsNullOrWhiteSpace(content);
                    result.EstimatedRecordCount = 1;
                    result.Metadata["fileSize"] = new FileInfo(sourcePath).Length;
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
            var jobId = $"KORE-{DateTime.UtcNow:yyyyMMddHHmmss}-{new Guid(RandomNumberGenerator.GetBytes(16)):N}".Substring(0, 64);
            var result = new IngestionResult
            {
                JobId = jobId,
                Status = "RUNNING",
                StartedAt = DateTime.UtcNow
            };

            _logger.LogInformation("Starting KoreNet events ingestion job {JobId} from {Path}", jobId, request.SourcePath);

            try
            {
                var validation = await ValidateSourceAsync(request.SourcePath, ct);
                if (!validation.IsValid)
                {
                    _logger.LogWarning("KoreNet events source unavailable, continuing with empty result");
                    result.Status = "COMPLETED_SOURCE_UNAVAILABLE";
                    result.CompletedAt = DateTime.UtcNow;
                    return result;
                }

                var batchResult = new BatchIngestionResult();

                if (Directory.Exists(request.SourcePath))
                {
                    var files = Directory.GetFiles(request.SourcePath, "*.json", SearchOption.AllDirectories);

                    foreach (var file in files)
                    {
                        ct.ThrowIfCancellationRequested();
                        var fileBatch = await ParseKoreNetEventsFileAsync(file, request.WindowStart, request.WindowEnd, ct);
                        MergeBatchResults(batchResult, fileBatch);
                    }
                }
                else
                {
                    batchResult = await ParseKoreNetEventsFileAsync(request.SourcePath, request.WindowStart, request.WindowEnd, ct);
                }

                result.RecordsProcessed = batchResult.Transactions.Count +
                                          batchResult.StatusEvents.Count +
                                          batchResult.CreditEvents.Count +
                                          batchResult.RejectionEvents.Count +
                                          batchResult.Notifications.Count;
                result.RecordsFailed = batchResult.Errors.Count;
                result.Errors = batchResult.Errors;
                result.Status = batchResult.Errors.Count > 0 ? "COMPLETED_WITH_ERRORS" : "COMPLETED";
                result.CompletedAt = DateTime.UtcNow;

                _logger.LogInformation("KoreNet events ingestion job {JobId} completed: {Processed} records", jobId, result.RecordsProcessed);

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "KoreNet events ingestion job {JobId} failed", jobId);
                result.Status = "FAILED";
                result.Errors.Add($"Ingestion error: {ex.Message}");
                result.CompletedAt = DateTime.UtcNow;
                return result;
            }
        }

        private async Task<BatchIngestionResult> ParseKoreNetEventsFileAsync(
            string filePath,
            DateTime? windowStart,
            DateTime? windowEnd,
            CancellationToken ct)
        {
            var result = new BatchIngestionResult();

            try
            {
                var content = await File.ReadAllTextAsync(filePath, ct);
                using var doc = JsonDocument.Parse(content);
                var root = doc.RootElement;

                if (root.ValueKind == JsonValueKind.Array)
                {
                    foreach (var element in root.EnumerateArray())
                    {
                        ct.ThrowIfCancellationRequested();
                        ParseKoreNetEventElement(element, filePath, result, windowStart, windowEnd);
                    }
                }
                else if (root.ValueKind == JsonValueKind.Object)
                {
                    if (root.TryGetProperty("events", out var events) && events.ValueKind == JsonValueKind.Array)
                    {
                        foreach (var element in events.EnumerateArray())
                        {
                            ct.ThrowIfCancellationRequested();
                            ParseKoreNetEventElement(element, filePath, result, windowStart, windowEnd);
                        }
                    }
                    else
                    {
                        ParseKoreNetEventElement(root, filePath, result, windowStart, windowEnd);
                    }
                }
            }
            catch (JsonException ex)
            {
                result.Errors.Add($"JSON parse error in {filePath}: {ex.Message}");
            }
            catch (Exception ex)
            {
                result.Errors.Add($"Error processing {filePath}: {ex.Message}");
            }

            return result;
        }

        private void ParseKoreNetEventElement(
            JsonElement element,
            string filePath,
            BatchIngestionResult result,
            DateTime? windowStart,
            DateTime? windowEnd)
        {
            string? eventType = null;
            string? koreId = null;
            string? uetr = null;
            string? vaultId = null;
            DateTime? timestamp = null;

            if (element.TryGetProperty("event_type", out var etProp))
                eventType = etProp.GetString();
            else if (element.TryGetProperty("eventType", out var etProp2))
                eventType = etProp2.GetString();
            else if (element.TryGetProperty("type", out var typeProp))
                eventType = typeProp.GetString();

            if (element.TryGetProperty("kore_id", out var kiProp))
                koreId = kiProp.GetString();
            else if (element.TryGetProperty("koreId", out var kiProp2))
                koreId = kiProp2.GetString();

            if (element.TryGetProperty("uetr", out var uetrProp))
                uetr = uetrProp.GetString();
            else if (element.TryGetProperty("UETR", out var uetrProp2))
                uetr = uetrProp2.GetString();

            if (element.TryGetProperty("vault_id", out var viProp))
                vaultId = viProp.GetString();
            else if (element.TryGetProperty("vaultId", out var viProp2))
                vaultId = viProp2.GetString();

            if (element.TryGetProperty("timestamp", out var tsProp) && tsProp.TryGetDateTime(out var ts))
                timestamp = ts;
            else if (element.TryGetProperty("created_at", out var caProp) && caProp.TryGetDateTime(out var ca))
                timestamp = ca;
            else if (element.TryGetProperty("event_time", out var etmProp) && etmProp.TryGetDateTime(out var etm))
                timestamp = etm;

            if (windowStart.HasValue && timestamp.HasValue && timestamp < windowStart)
                return;
            if (windowEnd.HasValue && timestamp.HasValue && timestamp > windowEnd)
                return;

            var rawJson = element.GetRawText();
            var hash = ComputeHash(rawJson);
            var reference = uetr ?? koreId ?? vaultId;

            var source = DetermineKoreNetSource(eventType);

            var statusEvent = new ParsedStatusEvent
            {
                TransactionReference = reference,
                Source = source,
                EventType = eventType ?? "KORENET_EVENT",
                EventTimeUtc = timestamp ?? DateTime.UtcNow,
                RawPayloadHash = hash,
                RawPayloadLocation = filePath,
                EventData = new Dictionary<string, object>
                {
                    ["koreId"] = koreId ?? "",
                    ["vaultId"] = vaultId ?? "",
                    ["rawJson"] = rawJson
                }
            };

            result.StatusEvents.Add(statusEvent);

            var normalizedEventType = eventType?.ToUpperInvariant();

            if (normalizedEventType?.Contains("CREDIT") == true ||
                normalizedEventType?.Contains("RECEIVED") == true ||
                normalizedEventType?.Contains("POSTED") == true ||
                normalizedEventType?.Contains("SETTLED") == true)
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

                var creditType = DetermineCreditType(normalizedEventType);

                var creditEvent = new ParsedCreditEvent
                {
                    TransactionReference = reference,
                    CreditTimeUtc = timestamp ?? DateTime.UtcNow,
                    CreditType = creditType,
                    Source = source,
                    Amount = amount,
                    Currency = currency,
                    IsPosted = creditType == "POSTED",
                    IsProvisional = creditType == "PROVISIONAL",
                    IsSuspense = creditType == "SUSPENSE",
                    IsGpiReceived = creditType == "GPI_RECEIVED",
                    RawPayloadHash = hash,
                    RawPayloadLocation = filePath,
                    CreditData = new Dictionary<string, object>
                    {
                        ["eventType"] = eventType ?? ""
                    }
                };

                result.CreditEvents.Add(creditEvent);
            }

            if (normalizedEventType?.Contains("REJECT") == true ||
                normalizedEventType?.Contains("RETURN") == true ||
                normalizedEventType?.Contains("REVERSAL") == true ||
                normalizedEventType?.Contains("RECALL") == true ||
                normalizedEventType?.Contains("FAILED") == true)
            {
                string? rejectCode = null;
                string? rejectReason = null;

                if (element.TryGetProperty("reject_code", out var rcProp))
                    rejectCode = rcProp.GetString();
                else if (element.TryGetProperty("error_code", out var ecProp))
                    rejectCode = ecProp.GetString();

                if (element.TryGetProperty("reject_reason", out var rrProp))
                    rejectReason = rrProp.GetString();
                else if (element.TryGetProperty("error_message", out var emProp))
                    rejectReason = emProp.GetString();
                else if (element.TryGetProperty("reason", out var rProp))
                    rejectReason = rProp.GetString();

                var rejectionEvent = new ParsedRejectionEvent
                {
                    TransactionReference = reference,
                    RejectTimeUtc = timestamp ?? DateTime.UtcNow,
                    RejectCode = rejectCode,
                    RejectReason = rejectReason,
                    Source = source,
                    RejectionType = DetermineRejectionType(normalizedEventType),
                    RawPayloadHash = hash,
                    RawPayloadLocation = filePath,
                    RejectionData = new Dictionary<string, object>
                    {
                        ["eventType"] = eventType ?? ""
                    }
                };

                result.RejectionEvents.Add(rejectionEvent);
            }

            if (normalizedEventType?.Contains("NOTIFICATION") == true ||
                normalizedEventType?.Contains("NOTIFY") == true ||
                normalizedEventType?.Contains("ALERT") == true)
            {
                string? channel = "KORENET";
                string? notifyType = "CREDIT";

                if (element.TryGetProperty("channel", out var chProp))
                    channel = chProp.GetString();

                if (element.TryGetProperty("notify_type", out var ntProp))
                    notifyType = ntProp.GetString();
                else if (normalizedEventType?.Contains("REJECT") == true)
                    notifyType = "REJECT";

                var notification = new ParsedNotification
                {
                    TransactionReference = reference,
                    Channel = channel ?? "KORENET",
                    NotifyTimeUtc = timestamp ?? DateTime.UtcNow,
                    NotifyType = notifyType ?? "CREDIT",
                    EvidencePointer = filePath,
                    NotificationData = new Dictionary<string, object>
                    {
                        ["eventType"] = eventType ?? "",
                        ["rawHash"] = hash
                    }
                };

                result.Notifications.Add(notification);
            }
        }

        private string DetermineKoreNetSource(string? eventType)
        {
            if (string.IsNullOrEmpty(eventType))
                return "KORENET";

            var upper = eventType.ToUpperInvariant();

            if (upper.Contains("PULSE") || upper.Contains("MONITOR"))
                return "KOREPULSE";
            if (upper.Contains("TREASURY") || upper.Contains("VAULT"))
                return "KORETREASURY";
            if (upper.Contains("LEDGER") || upper.Contains("JOURNAL"))
                return "KORELEDGER";

            return "KORENET";
        }

        private string DetermineCreditType(string? eventType)
        {
            if (string.IsNullOrEmpty(eventType))
                return "POSTED";

            if (eventType.Contains("PROVISIONAL") || eventType.Contains("PENDING"))
                return "PROVISIONAL";
            if (eventType.Contains("SUSPENSE") || eventType.Contains("HOLD"))
                return "SUSPENSE";
            if (eventType.Contains("GPI") || eventType.Contains("RECEIVED"))
                return "GPI_RECEIVED";

            return "POSTED";
        }

        private string DetermineRejectionType(string? eventType)
        {
            if (string.IsNullOrEmpty(eventType))
                return "REJECT";

            if (eventType.Contains("RETURN"))
                return "RETURN";
            if (eventType.Contains("REVERSAL"))
                return "REVERSAL";
            if (eventType.Contains("RECALL"))
                return "RECALL";

            return "REJECT";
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
