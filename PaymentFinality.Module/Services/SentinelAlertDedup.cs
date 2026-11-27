using Microsoft.EntityFrameworkCore;
using PaymentFinality.Module.Data;
using PaymentFinality.Module.Entities;

namespace PaymentFinality.Module.Services
{
    /// <summary>
    /// A breached payment is escalated once per escalation tier. While an unresolved alert
    /// of the same type was delivered for the current tier, later sentinel cycles reuse it
    /// instead of writing another alert, payment update and escalation.
    /// </summary>
    public static class SentinelAlertDedup
    {
        private static readonly string[] ActiveStatuses =
        {
            SentinelAlertStatus.OPEN,
            SentinelAlertStatus.ACKNOWLEDGED,
            SentinelAlertStatus.IN_PROGRESS,
            SentinelAlertStatus.ESCALATED
        };

        public static Task<SentinelAlertEntity?> FindActiveAlertAsync(
            PaymentFinalityDbContext dbContext,
            string koreId,
            string sentinelType,
            string alertType,
            int escalationLevel,
            CancellationToken cancellationToken = default)
        {
            return dbContext.SentinelAlerts
                .AsNoTracking()
                .Where(a => a.KoreId == koreId
                    && a.SentinelType == sentinelType
                    && a.AlertType == alertType
                    && ActiveStatuses.Contains(a.Status)
                    && a.EscalationLevel >= escalationLevel
                    && a.EscalatedAt != null)
                .OrderByDescending(a => a.EscalationLevel)
                .FirstOrDefaultAsync(cancellationToken);
        }
    }
}
