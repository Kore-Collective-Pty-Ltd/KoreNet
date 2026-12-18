using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;
using Common.Fabric.RetroOps.Models;

namespace Common.Fabric.RetroOps.Comms
{
    public interface ICommsAutomation
    {
        Task<string> GenerateBankNoticeAsync(
            RetroOpsRunSummary summary,
            IEnumerable<RetroOpsReceipt> receipts,
            CancellationToken cancellationToken = default);

        Task<string> GenerateInternalSummaryAsync(
            RetroOpsRunSummary summary,
            RetroOpsMetrics metrics,
            CancellationToken cancellationToken = default);

        Task<string> GenerateExceptionEscalationAsync(
            RetroOpsRunSummary summary,
            IEnumerable<DlqMessage> exceptions,
            CancellationToken cancellationToken = default);

        Task SaveCommsArtifactsAsync(
            string outputPath,
            RetroOpsRunSummary summary,
            IEnumerable<RetroOpsReceipt> receipts,
            IEnumerable<DlqMessage> exceptions,
            RetroOpsMetrics metrics,
            CancellationToken cancellationToken = default);
    }

    public class RetroOpsMetrics
    {
        public string RunId { get; set; } = string.Empty;
        public int ScannedCount { get; set; }
        public int QualifiedCount { get; set; }
        public int ReconciledCount { get; set; }
        public int SkippedSettledCount { get; set; }
        public int SkippedAlreadyExecutedCount { get; set; }
        public int ExceptionCount { get; set; }
        public Dictionary<string, double> AvgLatencyMsPerStage { get; set; } = new();
        public Dictionary<string, double> ConnectorFailureRates { get; set; } = new();
        public System.DateTime LastUpdated { get; set; } = System.DateTime.UtcNow;
    }
}
