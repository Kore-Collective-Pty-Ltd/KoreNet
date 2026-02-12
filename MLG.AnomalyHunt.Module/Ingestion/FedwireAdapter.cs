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
    /// Fedwire message ingestion adapter
    /// Parses Fedwire IMAD/OMAD identifiers and status events
    /// </summary>
    public class FedwireAdapter : IIngestionAdapter
    {
        private readonly ILogger<FedwireAdapter> _logger;
        private readonly MLGAnomalyHuntConfig _config;

        public string AdapterId => "FEDWIRE";
        public string SourceType => "FEDWIRE";
        public IReadOnlyList<string> SupportedBankCodes => new List<string> { "BOA", "CIRCLE_ONE" };

        private static readonly Regex ImadPattern = new(@"IMAD[:\s]*([A-Z0-9]{22})", RegexOptions.IgnoreCase | RegexOptions.Compiled);
        private static readonly Regex OmadPattern = new(@"OMAD[:\s]*([A-Z0-9]{22})", RegexOptions.IgnoreCase | RegexOptions.Compiled);
        private static readonly Regex AmountPattern = new(@"\{4200\}([\d,\.]+)", RegexOptions.Compiled);
        private static readonly Regex SenderPattern = new(@"\{3100\}(\d{9})", RegexOptions.Compiled);
        private static readonly Regex ReceiverPattern = new(@"\{3400\}(\d{9})", RegexOptions.Compiled);
        private static readonly Regex BeneficiaryPattern = new(@"\{4200\}[^\{]*\n([^\{]+)", RegexOptions.Compiled);

        public FedwireAdapter(ILogger<FedwireAdapter> logger, MLGAnomalyHuntConfig config)
        {
            _logger = logger;
            _config = config;
        }

        public bool CanHandle(string bankCode, string sourceType, string sourcePath)
        {
            if (!sourceType.Equals("FEDWIRE", StringComparison.OrdinalIgnoreCase))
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
                        .Where(f => f.EndsWith(".json", StringComparison.OrdinalIgnoreCase) ||
                                   f.EndsWith(".txt", StringComparison.OrdinalIgnoreCase) ||
                                   f.EndsWith(".fed", StringComparison.OrdinalIgnoreCase))
                        .ToArray();

                    result.IsValid = files.Length > 0;
                    result.EstimatedRecordCount = files.Length;
                    result.Metadata["fileCount"] = files.Length;
                }
                else if (File.Exists(sourcePath))
                {
                    var content = await File.ReadAllTextAsync(sourcePath, ct);
                    result.IsValid = !string.IsNullOrWhiteSpace(content);
                    result.EstimatedRecordCount = 1;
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

        public async Task<IngestionResult> IngestAsync(IngestionRequest request, CancellationToken ct = default)
        {
            var jobId = $"FED-{request.BankCode}-{DateTime.UtcNow:yyyyMMddHHmmss}-{new Guid(RandomNumberGenerator.GetBytes(16)):N}".Substring(0, 64);
            var result = new IngestionResult
            {
                JobId = jobId,
                Status = "RUNNING",
                StartedAt = DateTime.UtcNow
            };

            _logger.LogInformation("Starting Fedwire ingestion job {JobId} from {Path}", jobId, request.SourcePath);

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
                                   f.EndsWith(".txt", StringComparison.OrdinalIgnoreCase) ||
                                   f.EndsWith(".fed", StringComparison.OrdinalIgnoreCase));

                    foreach (var file in files)
                    {
                        ct.ThrowIfCancellationRequested();
                        var fileBatch = await ParseFedwireFileAsync(file, request.BankCode, request.WindowStart, request.WindowEnd, ct);
                        MergeBatchResults(batchResult, fileBatch);
                    }
                }
                else
                {
                    batchResult = await ParseFedwireFileAsync(request.SourcePath, request.BankCode, request.WindowStart, request.WindowEnd, ct);
                }

                result.RecordsProcessed = batchResult.Transactions.Count +
                                          batchResult.StatusEvents.Count +
                                          batchResult.CreditEvents.Count +
                                          batchResult.RejectionEvents.Count;
                result.RecordsFailed = batchResult.Errors.Count;
                result.Errors = batchResult.Errors;
                result.Status = batchResult.Errors.Count > 0 ? "COMPLETED_WITH_ERRORS" : "COMPLETED";
                result.CompletedAt = DateTime.UtcNow;

                _logger.LogInformation("Fedwire ingestion job {JobId} completed: {Processed} records", jobId, result.RecordsProcessed);

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Fedwire ingestion job {JobId} failed", jobId);
                result.Status = "FAILED";
                result.Errors.Add($"Ingestion error: {ex.Message}");
                result.CompletedAt = DateTime.UtcNow;
                return result;
            }
        }

        private async Task<BatchIngestionResult> ParseFedwireFileAsync(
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
                    await ParseJsonFedwireAsync(content, filePath, bankCode, result, windowStart, windowEnd, ct);
                }
                else
                {
                    ParseRawFedwireMessage(content, filePath, bankCode, result, windowStart, windowEnd);
                }
            }
            catch (Exception ex)
            {
                result.Errors.Add($"File {filePath}: {ex.Message}");
            }

            return result;
        }

        private async Task ParseJsonFedwireAsync(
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
                        ParseFedwireJsonElement(element, filePath, bankCode, result, windowStart, windowEnd);
                    }
                }
                else if (root.ValueKind == JsonValueKind.Object)
                {
                    if (root.TryGetProperty("messages", out var messages) && messages.ValueKind == JsonValueKind.Array)
                    {
                        foreach (var element in messages.EnumerateArray())
                        {
                            ct.ThrowIfCancellationRequested();
                            ParseFedwireJsonElement(element, filePath, bankCode, result, windowStart, windowEnd);
                        }
                    }
                    else
                    {
                        ParseFedwireJsonElement(root, filePath, bankCode, result, windowStart, windowEnd);
                    }
                }
            }
            catch (JsonException ex)
            {
                result.Errors.Add($"JSON parse error in {filePath}: {ex.Message}");
            }
        }

        private void ParseFedwireJsonElement(
            JsonElement element,
            string filePath,
            string bankCode,
            BatchIngestionResult result,
            DateTime? windowStart,
            DateTime? windowEnd)
        {
            string? imad = null;
            string? omad = null;
            DateTime? eventTime = null;
            string? status = null;
            decimal? amount = null;

            if (element.TryGetProperty("imad", out var imadProp))
                imad = imadProp.GetString();
            else if (element.TryGetProperty("IMAD", out var imadProp2))
                imad = imadProp2.GetString();

            if (element.TryGetProperty("omad", out var omadProp))
                omad = omadProp.GetString();
            else if (element.TryGetProperty("OMAD", out var omadProp2))
                omad = omadProp2.GetString();

            if (element.TryGetProperty("timestamp", out var tsProp) && tsProp.TryGetDateTime(out var ts))
                eventTime = ts;
            else if (element.TryGetProperty("created_at", out var caProp) && caProp.TryGetDateTime(out var ca))
                eventTime = ca;
            else if (element.TryGetProperty("value_date", out var vdProp) && vdProp.TryGetDateTime(out var vd))
                eventTime = vd;

            if (element.TryGetProperty("status", out var statusProp))
                status = statusProp.GetString();

            if (element.TryGetProperty("amount", out var amtProp))
            {
                if (amtProp.ValueKind == JsonValueKind.Number)
                    amount = amtProp.GetDecimal();
                else if (amtProp.ValueKind == JsonValueKind.String && decimal.TryParse(amtProp.GetString(), out var parsedAmt))
                    amount = parsedAmt;
            }

            if (windowStart.HasValue && eventTime.HasValue && eventTime < windowStart)
                return;
            if (windowEnd.HasValue && eventTime.HasValue && eventTime > windowEnd)
                return;

            var rawJson = element.GetRawText();
            var hash = ComputeHash(rawJson);
            var reference = imad ?? omad;

            var transaction = new ParsedTransactionRecord
            {
                BankCode = bankCode,
                IMAD = imad,
                OMAD = omad,
                ExternalId = reference,
                ValueDate = eventTime,
                Amount = amount ?? 0,
                Currency = "USD",
                Direction = DetermineDirection(element),
                TransactionStatus = status,
                RawPayloadHash = hash,
                SourceFile = filePath,
                RawData = new Dictionary<string, object> { ["rawJson"] = rawJson }
            };

            if (element.TryGetProperty("beneficiary_name", out var benNameProp))
                transaction.CounterpartyName = benNameProp.GetString();
            if (element.TryGetProperty("beneficiary_account", out var benAcctProp))
                transaction.CounterpartyAccount = benAcctProp.GetString();

            result.Transactions.Add(transaction);

            var statusEvent = new ParsedStatusEvent
            {
                TransactionReference = reference,
                Source = "FEDWIRE",
                EventType = "FEDWIRE_MESSAGE",
                EventTimeUtc = eventTime ?? DateTime.UtcNow,
                BankInternalStatus = status,
                RawPayloadHash = hash,
                RawPayloadLocation = filePath,
                EventData = new Dictionary<string, object>
                {
                    ["imad"] = imad ?? "",
                    ["omad"] = omad ?? ""
                }
            };

            result.StatusEvents.Add(statusEvent);

            var normalizedStatus = status?.ToUpperInvariant();
            if (normalizedStatus == "CREDITED" || normalizedStatus == "COMPLETED" || normalizedStatus == "SETTLED")
            {
                var creditEvent = new ParsedCreditEvent
                {
                    TransactionReference = reference,
                    CreditTimeUtc = eventTime ?? DateTime.UtcNow,
                    CreditType = "POSTED",
                    Source = "FEDWIRE",
                    Amount = amount,
                    Currency = "USD",
                    IsPosted = true,
                    RawPayloadHash = hash,
                    RawPayloadLocation = filePath
                };

                result.CreditEvents.Add(creditEvent);
            }
            else if (normalizedStatus == "REJECTED" || normalizedStatus == "RETURNED" || normalizedStatus == "FAILED")
            {
                string? rejectCode = null;
                string? rejectReason = null;

                if (element.TryGetProperty("reject_code", out var rcProp))
                    rejectCode = rcProp.GetString();
                if (element.TryGetProperty("reject_reason", out var rrProp))
                    rejectReason = rrProp.GetString();

                var rejectionEvent = new ParsedRejectionEvent
                {
                    TransactionReference = reference,
                    RejectTimeUtc = eventTime ?? DateTime.UtcNow,
                    RejectCode = rejectCode,
                    RejectReason = rejectReason,
                    Source = "FEDWIRE",
                    RejectionType = normalizedStatus == "RETURNED" ? "RETURN" : "REJECT",
                    RawPayloadHash = hash,
                    RawPayloadLocation = filePath
                };

                result.RejectionEvents.Add(rejectionEvent);
            }
        }

        private void ParseRawFedwireMessage(
            string content,
            string filePath,
            string bankCode,
            BatchIngestionResult result,
            DateTime? windowStart,
            DateTime? windowEnd)
        {
            var imadMatch = ImadPattern.Match(content);
            var omadMatch = OmadPattern.Match(content);
            var amountMatch = AmountPattern.Match(content);

            var imad = imadMatch.Success ? imadMatch.Groups[1].Value : null;
            var omad = omadMatch.Success ? omadMatch.Groups[1].Value : null;
            var reference = imad ?? omad;

            decimal? amount = null;
            if (amountMatch.Success && decimal.TryParse(amountMatch.Groups[1].Value.Replace(",", ""), out var parsedAmount))
                amount = parsedAmount;

            var hash = ComputeHash(content);

            var transaction = new ParsedTransactionRecord
            {
                BankCode = bankCode,
                IMAD = imad,
                OMAD = omad,
                ExternalId = reference,
                ValueDate = DateTime.UtcNow,
                Amount = amount ?? 0,
                Currency = "USD",
                Direction = "CREDIT",
                RawPayloadHash = hash,
                SourceFile = filePath,
                RawData = new Dictionary<string, object> { ["rawContent"] = content }
            };

            result.Transactions.Add(transaction);

            var statusEvent = new ParsedStatusEvent
            {
                TransactionReference = reference,
                Source = "FEDWIRE_RAW",
                EventType = "FEDWIRE_MESSAGE",
                EventTimeUtc = DateTime.UtcNow,
                RawPayloadHash = hash,
                RawPayloadLocation = filePath,
                EventData = new Dictionary<string, object>
                {
                    ["imad"] = imad ?? "",
                    ["omad"] = omad ?? ""
                }
            };

            result.StatusEvents.Add(statusEvent);
        }

        private string DetermineDirection(JsonElement element)
        {
            if (element.TryGetProperty("direction", out var dirProp))
            {
                var dir = dirProp.GetString()?.ToUpperInvariant();
                if (dir == "INBOUND" || dir == "CREDIT" || dir == "IN")
                    return "CREDIT";
                if (dir == "OUTBOUND" || dir == "DEBIT" || dir == "OUT")
                    return "DEBIT";
            }

            if (element.TryGetProperty("type", out var typeProp))
            {
                var type = typeProp.GetString()?.ToUpperInvariant();
                if (type?.Contains("CREDIT") == true)
                    return "CREDIT";
                if (type?.Contains("DEBIT") == true)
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
