using System;
using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;
using Common.Fabric.RetroOps.Models;

namespace Common.Fabric.RetroOps.Orchestrator
{
    public interface IRetroOpsOrchestrator
    {
        Task<RetroOpsRunSummary> ExecuteRunAllAsync(
            RetroOpsRunConfig config,
            CancellationToken cancellationToken = default);

        Task<string> ArmRunAsync(
            RetroOpsRunConfig config,
            CancellationToken cancellationToken = default);

        Task<RetroOpsRunSummary> ExecuteArmedRunAsync(
            string runId,
            string approverId,
            CancellationToken cancellationToken = default);

        Task<RetroOpsRunSummary?> GetRunSummaryAsync(
            string runId,
            CancellationToken cancellationToken = default);

        Task<IEnumerable<RetroOpsReceipt>> GetRunReceiptsAsync(
            string runId,
            CancellationToken cancellationToken = default);
    }
}
