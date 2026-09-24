using System.Threading;
using System.Threading.Tasks;

namespace Common.Fabric.Audit
{
    public interface ITripleAuditService
    {
        Task LogToAllChannelsAsync(
            string action,
            string transactionId,
            object data,
            string lickSignature,
            long lickTimestamp,
            CancellationToken ct = default);

        Task LogKorePulseAsync(
            string action,
            string transactionId,
            object data,
            string lickSignature,
            long lickTimestamp,
            CancellationToken ct = default);

        Task LogKrptAsync(
            string action,
            string transactionId,
            object data,
            string lickSignature,
            long lickTimestamp,
            CancellationToken ct = default);

        Task LogUniversalSettlementAsync(
            string action,
            string transactionId,
            object data,
            string lickSignature,
            long lickTimestamp,
            CancellationToken ct = default);
    }
}
