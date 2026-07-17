using System;
using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;
using Common.Fabric.RetroOps.Models;

namespace Common.Fabric.RetroOps.DLQ
{
    public interface IDlqWriter
    {
        Task WriteAsync(DlqMessage message, CancellationToken cancellationToken = default);
        Task WriteBatchAsync(IEnumerable<DlqMessage> messages, CancellationToken cancellationToken = default);
        Task<IEnumerable<DlqMessage>> GetMessagesForRunAsync(string runId, CancellationToken cancellationToken = default);
        Task ExportToFileAsync(string runId, string outputPath, CancellationToken cancellationToken = default);
    }

    public interface IExceptionQuarantine
    {
        Task QuarantineAsync(string runId, string txId, string reason, Exception? exception = null, CancellationToken cancellationToken = default);
        Task<bool> IsQuarantinedAsync(string runId, string txId, CancellationToken cancellationToken = default);
        Task<IEnumerable<string>> GetQuarantinedTxIdsAsync(string runId, CancellationToken cancellationToken = default);
    }
}
