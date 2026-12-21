using System;
using System.Collections.Generic;
using System.Globalization;
using System.Linq;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Text.Json.Serialization;
using Common.Fabric.RetroOps.Models;
using Microsoft.Extensions.Logging;

namespace Common.Fabric.RetroOps.Hashing
{
    public class DeterministicReceiptHasher : IReceiptHasher
    {
        private readonly ILogger<DeterministicReceiptHasher> _logger;
        private static readonly JsonSerializerOptions CanonicalJsonOptions = new()
        {
            PropertyNamingPolicy = JsonNamingPolicy.CamelCase,
            WriteIndented = false,
            DefaultIgnoreCondition = JsonIgnoreCondition.WhenWritingNull,
            Converters = { new CanonicalDateTimeConverter(), new CanonicalDecimalConverter() }
        };

        public DeterministicReceiptHasher(ILogger<DeterministicReceiptHasher> logger)
        {
            _logger = logger ?? throw new ArgumentNullException(nameof(logger)); // Production: null guard
        }

        public string ComputeReceiptHash(RetroOpsReceipt receipt)
        {
            var canonical = CanonicalizeReceipt(receipt);
            using var sha256 = SHA256.Create();
            var hashBytes = sha256.ComputeHash(Encoding.UTF8.GetBytes(canonical));
            var hash = Convert.ToHexString(hashBytes).ToLowerInvariant();
            
            _logger.LogDebug("Computed receipt hash {Hash} for tx {TxId}", hash, receipt.TxId);
            return hash;
        }

        public string ComputeMasterHash(IEnumerable<string> perTxHashes, RetroOpsRunSummary summary)
        {
            var sortedHashes = perTxHashes
                .OrderBy(h => h, StringComparer.OrdinalIgnoreCase)
                .ToList();

            var summaryMetadata = new
            {
                runId = summary.RunId,
                startedAt = summary.StartedAt.ToUniversalTime().ToString("O", CultureInfo.InvariantCulture),
                completedAt = summary.CompletedAt?.ToUniversalTime().ToString("O", CultureInfo.InvariantCulture),
                scannedCount = summary.ScannedCount,
                qualifiedCount = summary.QualifiedCount,
                reconciledCount = summary.ReconciledCount,
                exceptionCount = summary.ExceptionCount,
                totalAmountProcessed = summary.TotalAmountProcessed.ToString("F8", CultureInfo.InvariantCulture),
                operatorId = summary.OperatorId,
                approverId = summary.ApproverId
            };

            var metadataJson = JsonSerializer.Serialize(summaryMetadata, CanonicalJsonOptions);
            var concatenated = string.Join("|", sortedHashes) + "|" + metadataJson;

            using var sha256 = SHA256.Create();
            var hashBytes = sha256.ComputeHash(Encoding.UTF8.GetBytes(concatenated));
            var masterHash = Convert.ToHexString(hashBytes).ToLowerInvariant();

            _logger.LogInformation(
                "Computed master hash {MasterHash} from {Count} transaction hashes for run {RunId}",
                masterHash, sortedHashes.Count, summary.RunId);

            return masterHash;
        }

        public string CanonicalizeReceipt(RetroOpsReceipt receipt)
        {
            var canonicalReceipt = new SortedDictionary<string, object>(StringComparer.OrdinalIgnoreCase)
            {
                ["receiptId"] = receipt.ReceiptId,
                ["runId"] = receipt.RunId,
                ["txId"] = receipt.TxId,
                ["uetr"] = receipt.Uetr,
                ["originalReleaseTs"] = receipt.OriginalReleaseTs.ToUniversalTime().ToString("O", CultureInfo.InvariantCulture),
                ["amount"] = receipt.Amount.ToString("F8", CultureInfo.InvariantCulture),
                ["currency"] = receipt.Currency.ToUpperInvariant(),
                ["stage"] = receipt.Stage,
                ["status"] = receipt.Status,
                ["processedAt"] = receipt.ProcessedAt.ToUniversalTime().ToString("O", CultureInfo.InvariantCulture)
            };

            if (receipt.StageResults.Any())
            {
                var sortedStageResults = new SortedDictionary<string, object>(
                    receipt.StageResults.ToDictionary(
                        kvp => kvp.Key,
                        kvp => kvp.Value),
                    StringComparer.OrdinalIgnoreCase);
                canonicalReceipt["stageResults"] = sortedStageResults;
            }

            if (receipt.Errors.Any())
            {
                canonicalReceipt["errors"] = receipt.Errors.OrderBy(e => e).ToList();
            }

            return JsonSerializer.Serialize(canonicalReceipt, CanonicalJsonOptions);
        }

        private class CanonicalDateTimeConverter : JsonConverter<DateTime>
        {
            public override DateTime Read(ref Utf8JsonReader reader, Type typeToConvert, JsonSerializerOptions options)
            {
                return DateTime.Parse(reader.GetString()!, CultureInfo.InvariantCulture);
            }

            public override void Write(Utf8JsonWriter writer, DateTime value, JsonSerializerOptions options)
            {
                writer.WriteStringValue(value.ToUniversalTime().ToString("O", CultureInfo.InvariantCulture));
            }
        }

        private class CanonicalDecimalConverter : JsonConverter<decimal>
        {
            public override decimal Read(ref Utf8JsonReader reader, Type typeToConvert, JsonSerializerOptions options)
            {
                return decimal.Parse(reader.GetString()!, CultureInfo.InvariantCulture);
            }

            public override void Write(Utf8JsonWriter writer, decimal value, JsonSerializerOptions options)
            {
                writer.WriteStringValue(value.ToString("F8", CultureInfo.InvariantCulture));
            }
        }
    }
}
