using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Text;
using System.Threading;
using System.Threading.Tasks;
using Common.Fabric.RetroOps.Models;
using Microsoft.Extensions.Logging;

namespace Common.Fabric.RetroOps.Comms
{
    public class CommsAutomation : ICommsAutomation
    {
        private readonly ILogger<CommsAutomation> _logger;

        public CommsAutomation(ILogger<CommsAutomation> logger)
        {
            _logger = logger ?? throw new ArgumentNullException(nameof(logger)); // Production: null guard
        }

        public Task<string> GenerateBankNoticeAsync(
            RetroOpsRunSummary summary,
            IEnumerable<RetroOpsReceipt> receipts,
            CancellationToken cancellationToken = default)
        {
            var receiptList = receipts.ToList();
            var sb = new StringBuilder();

            sb.AppendLine("MIME-Version: 1.0");
            sb.AppendLine("Content-Type: text/plain; charset=UTF-8");
            sb.AppendLine($"Subject: KoreNet Retro-Ops Execution Receipt - Run {summary.RunId}");
            sb.AppendLine($"Date: {DateTime.UtcNow:R}");
            sb.AppendLine();
            sb.AppendLine("================================================================================");
            sb.AppendLine("                    KORENET RETRO-OPS EXECUTION RECEIPT");
            sb.AppendLine("================================================================================");
            sb.AppendLine();
            sb.AppendLine("Dear Treasury Operations Team,");
            sb.AppendLine();
            sb.AppendLine("This notice confirms the completion of a KoreNet Retro-Ops execution run.");
            sb.AppendLine("Please find the execution details below for your records and reconciliation.");
            sb.AppendLine();
            sb.AppendLine("--------------------------------------------------------------------------------");
            sb.AppendLine("EXECUTION SUMMARY");
            sb.AppendLine("--------------------------------------------------------------------------------");
            sb.AppendLine();
            sb.AppendLine($"Run ID:                    {summary.RunId}");
            sb.AppendLine($"Execution Started:         {summary.StartedAt:yyyy-MM-dd HH:mm:ss} UTC");
            sb.AppendLine($"Execution Completed:       {summary.CompletedAt:yyyy-MM-dd HH:mm:ss} UTC");
            sb.AppendLine($"Operator ID:               {summary.OperatorId}");
            if (!string.IsNullOrEmpty(summary.ApproverId))
            {
                sb.AppendLine($"Approver ID:               {summary.ApproverId}");
            }
            sb.AppendLine();
            sb.AppendLine("--------------------------------------------------------------------------------");
            sb.AppendLine("TRANSACTION STATISTICS");
            sb.AppendLine("--------------------------------------------------------------------------------");
            sb.AppendLine();
            sb.AppendLine($"Transactions Scanned:      {summary.ScannedCount:N0}");
            sb.AppendLine($"Transactions Qualified:    {summary.QualifiedCount:N0}");
            sb.AppendLine($"Transactions Reconciled:   {summary.ReconciledCount:N0}");
            sb.AppendLine($"Skipped (Already Settled): {summary.SkippedSettledCount:N0}");
            sb.AppendLine($"Skipped (Already Executed):{summary.SkippedAlreadyExecutedCount:N0}");
            sb.AppendLine($"Exceptions:                {summary.ExceptionCount:N0}");
            sb.AppendLine($"Total Amount Processed:    {summary.TotalAmountProcessed:N2}");
            sb.AppendLine();
            sb.AppendLine("--------------------------------------------------------------------------------");
            sb.AppendLine("INTEGRITY VERIFICATION");
            sb.AppendLine("--------------------------------------------------------------------------------");
            sb.AppendLine();
            sb.AppendLine($"Master Hash:               {summary.MasterHash}");
            sb.AppendLine($"Signing Key ID:            {summary.SigningKeyId}");
            sb.AppendLine($"Master Signature:          {TruncateSignature(summary.MasterSignature)}");
            sb.AppendLine($"Config Hash:               {summary.ConfigHash}");
            sb.AppendLine();
            sb.AppendLine("--------------------------------------------------------------------------------");
            sb.AppendLine("VERIFICATION INSTRUCTIONS");
            sb.AppendLine("--------------------------------------------------------------------------------");
            sb.AppendLine();
            sb.AppendLine("To verify this execution:");
            sb.AppendLine("1. Download the complete execution pack from the secure portal");
            sb.AppendLine("2. Verify the master hash matches the per-transaction hashes");
            sb.AppendLine("3. Verify the signature using the public key referenced above");
            sb.AppendLine("4. Cross-reference transaction IDs with your internal records");
            sb.AppendLine();
            sb.AppendLine("For any discrepancies or questions, please contact:");
            sb.AppendLine("  Email: acbops@korenet.cloud");
            sb.AppendLine("  Reference: Run ID " + summary.RunId);
            sb.AppendLine();
            sb.AppendLine("================================================================================");
            sb.AppendLine("This is an automated notice from KoreNet Omega Ultra v7.7.7");
            sb.AppendLine("================================================================================");

            _logger.LogInformation("Generated bank notice for run {RunId}", summary.RunId);
            return Task.FromResult(sb.ToString());
        }

        public Task<string> GenerateInternalSummaryAsync(
            RetroOpsRunSummary summary,
            RetroOpsMetrics metrics,
            CancellationToken cancellationToken = default)
        {
            var sb = new StringBuilder();

            sb.AppendLine("================================================================================");
            sb.AppendLine("           KORENET RETRO-OPS INTERNAL OPERATIONS SUMMARY");
            sb.AppendLine("================================================================================");
            sb.AppendLine();
            sb.AppendLine($"Run ID: {summary.RunId}");
            sb.AppendLine($"Status: {summary.Status.ToUpperInvariant()}");
            sb.AppendLine($"Generated: {DateTime.UtcNow:yyyy-MM-dd HH:mm:ss} UTC");
            sb.AppendLine();
            sb.AppendLine("--------------------------------------------------------------------------------");
            sb.AppendLine("EXECUTION METRICS");
            sb.AppendLine("--------------------------------------------------------------------------------");
            sb.AppendLine();
            sb.AppendLine($"Duration: {(summary.CompletedAt - summary.StartedAt)?.TotalMinutes:F2} minutes");
            sb.AppendLine($"Throughput: {(summary.ReconciledCount / Math.Max(1, (summary.CompletedAt - summary.StartedAt)?.TotalMinutes ?? 1)):F2} tx/min");
            sb.AppendLine();
            sb.AppendLine("Transaction Breakdown:");
            sb.AppendLine($"  - Scanned:               {summary.ScannedCount:N0}");
            sb.AppendLine($"  - Qualified:             {summary.QualifiedCount:N0}");
            sb.AppendLine($"  - Reconciled:            {summary.ReconciledCount:N0}");
            sb.AppendLine($"  - Skipped (Settled):     {summary.SkippedSettledCount:N0}");
            sb.AppendLine($"  - Skipped (Executed):    {summary.SkippedAlreadyExecutedCount:N0}");
            sb.AppendLine($"  - Exceptions:            {summary.ExceptionCount:N0}");
            sb.AppendLine();
            sb.AppendLine($"Exception Rate: {(summary.ExceptionCount * 100.0 / Math.Max(1, summary.QualifiedCount)):F2}%");
            sb.AppendLine();

            if (metrics.AvgLatencyMsPerStage.Any())
            {
                sb.AppendLine("--------------------------------------------------------------------------------");
                sb.AppendLine("STAGE LATENCY (Average ms)");
                sb.AppendLine("--------------------------------------------------------------------------------");
                sb.AppendLine();
                foreach (var stage in metrics.AvgLatencyMsPerStage.OrderBy(s => s.Key))
                {
                    sb.AppendLine($"  {stage.Key,-30} {stage.Value:F2} ms");
                }
                sb.AppendLine();
            }

            sb.AppendLine("--------------------------------------------------------------------------------");
            sb.AppendLine("NEXT STEPS");
            sb.AppendLine("--------------------------------------------------------------------------------");
            sb.AppendLine();
            if (summary.ExceptionCount > 0)
            {
                sb.AppendLine("1. Review exceptions in exceptions_escalation.txt");
                sb.AppendLine("2. Investigate failed connectors and retry if appropriate");
                sb.AppendLine("3. Escalate unresolved exceptions to engineering team");
            }
            else
            {
                sb.AppendLine("1. Verify bank notice has been sent to treasury operations");
                sb.AppendLine("2. Archive execution pack for compliance records");
                sb.AppendLine("3. No further action required - all transactions processed successfully");
            }
            sb.AppendLine();
            sb.AppendLine("--------------------------------------------------------------------------------");
            sb.AppendLine("ARTIFACTS");
            sb.AppendLine("--------------------------------------------------------------------------------");
            sb.AppendLine();
            foreach (var artifact in summary.ArtifactPaths)
            {
                sb.AppendLine($"  - {artifact}");
            }
            sb.AppendLine();
            sb.AppendLine("================================================================================");

            _logger.LogInformation("Generated internal summary for run {RunId}", summary.RunId);
            return Task.FromResult(sb.ToString());
        }

        public Task<string> GenerateExceptionEscalationAsync(
            RetroOpsRunSummary summary,
            IEnumerable<DlqMessage> exceptions,
            CancellationToken cancellationToken = default)
        {
            var exceptionList = exceptions.ToList();
            var sb = new StringBuilder();

            sb.AppendLine("================================================================================");
            sb.AppendLine("           KORENET RETRO-OPS EXCEPTION ESCALATION REPORT");
            sb.AppendLine("================================================================================");
            sb.AppendLine();
            sb.AppendLine($"Run ID: {summary.RunId}");
            sb.AppendLine($"Total Exceptions: {exceptionList.Count}");
            sb.AppendLine($"Generated: {DateTime.UtcNow:yyyy-MM-dd HH:mm:ss} UTC");
            sb.AppendLine();

            var groupedByStage = exceptionList.GroupBy(e => e.Stage).OrderBy(g => g.Key);

            foreach (var stageGroup in groupedByStage)
            {
                sb.AppendLine("--------------------------------------------------------------------------------");
                sb.AppendLine($"STAGE: {stageGroup.Key} ({stageGroup.Count()} exceptions)");
                sb.AppendLine("--------------------------------------------------------------------------------");
                sb.AppendLine();

                var groupedByReason = stageGroup.GroupBy(e => e.ReasonCode).OrderByDescending(g => g.Count());

                foreach (var reasonGroup in groupedByReason)
                {
                    sb.AppendLine($"  Reason Code: {reasonGroup.Key} ({reasonGroup.Count()} occurrences)");
                    sb.AppendLine();

                    foreach (var exception in reasonGroup.Take(5))
                    {
                        sb.AppendLine($"    Transaction ID: {exception.TxId}");
                        sb.AppendLine($"    UETR:           {exception.Uetr}");
                        sb.AppendLine($"    Message:        {exception.ReasonMessage}");
                        sb.AppendLine($"    Retry Count:    {exception.RetryCount}");
                        sb.AppendLine($"    Timestamp:      {exception.Timestamp:yyyy-MM-dd HH:mm:ss} UTC");
                        if (!string.IsNullOrEmpty(exception.ExceptionType))
                        {
                            sb.AppendLine($"    Exception Type: {exception.ExceptionType}");
                        }
                        sb.AppendLine();
                    }

                    if (reasonGroup.Count() > 5)
                    {
                        sb.AppendLine($"    ... and {reasonGroup.Count() - 5} more with same reason code");
                        sb.AppendLine();
                    }

                    sb.AppendLine("    RECOMMENDED ACTION:");
                    sb.AppendLine($"    {GetRecommendedAction(reasonGroup.Key)}");
                    sb.AppendLine();
                }
            }

            sb.AppendLine("--------------------------------------------------------------------------------");
            sb.AppendLine("ESCALATION CONTACTS");
            sb.AppendLine("--------------------------------------------------------------------------------");
            sb.AppendLine();
            sb.AppendLine("  Level 1 (Ops Team):     acbops@korenet.cloud");
            sb.AppendLine("  Level 2 (Engineering):  engineering@korenet.cloud");
            sb.AppendLine("  Level 3 (On-Call):      oncall@korenet.cloud");
            sb.AppendLine();
            sb.AppendLine("================================================================================");

            _logger.LogInformation(
                "Generated exception escalation report for run {RunId} with {Count} exceptions",
                summary.RunId, exceptionList.Count);

            return Task.FromResult(sb.ToString());
        }

        public async Task SaveCommsArtifactsAsync(
            string outputPath,
            RetroOpsRunSummary summary,
            IEnumerable<RetroOpsReceipt> receipts,
            IEnumerable<DlqMessage> exceptions,
            RetroOpsMetrics metrics,
            CancellationToken cancellationToken = default)
        {
            var emailPath = Path.Combine(outputPath, "email");
            Directory.CreateDirectory(emailPath);

            var bankNotice = await GenerateBankNoticeAsync(summary, receipts, cancellationToken);
            await File.WriteAllTextAsync(
                Path.Combine(emailPath, "bank_notice.eml"),
                bankNotice,
                cancellationToken);

            var internalSummary = await GenerateInternalSummaryAsync(summary, metrics, cancellationToken);
            await File.WriteAllTextAsync(
                Path.Combine(emailPath, "internal_ops_summary.txt"),
                internalSummary,
                cancellationToken);

            var escalation = await GenerateExceptionEscalationAsync(summary, exceptions, cancellationToken);
            await File.WriteAllTextAsync(
                Path.Combine(emailPath, "exceptions_escalation.txt"),
                escalation,
                cancellationToken);

            _logger.LogInformation(
                "Saved comms artifacts to {Path} for run {RunId}",
                emailPath, summary.RunId);
        }

        private static string GetRecommendedAction(string reasonCode)
        {
            return reasonCode.ToUpperInvariant() switch
            {
                "CONNECTOR_DEGRADED" => "Check connector health status. If circuit breaker is open, wait for recovery or manually reset. Contact engineering if persistent.",
                "TIMEOUT" => "Increase timeout configuration or investigate connector performance. May indicate downstream system issues.",
                "UNAUTHORIZED" => "Verify credentials and permissions. Check if API keys have expired or been rotated.",
                "NOT_FOUND" => "Verify transaction exists in source system. May indicate data sync issues.",
                "VALIDATION_ERROR" => "Review transaction data for invalid fields. May require manual correction.",
                "DUPLICATE_REQUEST" => "Transaction may have been processed in a previous run. Verify idempotency records.",
                "RATE_LIMITED" => "Reduce throughput or increase rate limit quotas. Consider spreading load over time.",
                _ => "Review exception details and contact engineering team for guidance."
            };
        }

        private static string TruncateSignature(string signature)
        {
            if (string.IsNullOrEmpty(signature)) return "N/A";
            if (signature.Length <= 40) return signature;
            return signature[..20] + "..." + signature[^20..];
        }
    }
}
