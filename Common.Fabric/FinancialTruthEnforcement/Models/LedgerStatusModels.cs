using System;
using System.Collections.Generic;
using System.Linq;

namespace Common.Fabric.FinancialTruthEnforcement.Models
{
    public enum CoreStatus
    {
        PENDING,
        PROCESSING,
        POSTED,
        SETTLED,
        FAILED,
        REVERSED
    }

    public enum KoreStatus
    {
        PENDING,
        PROCESSING,
        SYNCED,
        ANCHORED,
        VERIFIED,
        FAILED,
        REVOKED
    }

    public static class LedgerStatusFilter
    {
        private static readonly HashSet<CoreStatus> ValidCoreStatuses = new()
        {
            CoreStatus.POSTED,
            CoreStatus.SETTLED
        };

        private static readonly HashSet<KoreStatus> ValidKoreStatuses = new()
        {
            KoreStatus.SYNCED,
            KoreStatus.ANCHORED,
            KoreStatus.VERIFIED
        };

        public static LedgerStatusValidationResult Validate(CoreStatus coreStatus, KoreStatus koreStatus)
        {
            var coreValid = ValidCoreStatuses.Contains(coreStatus);
            var koreValid = ValidKoreStatuses.Contains(koreStatus);

            if (coreValid && koreValid)
            {
                return new LedgerStatusValidationResult
                {
                    IsValid = true,
                    CoreStatus = coreStatus,
                    KoreStatus = koreStatus
                };
            }

            var reasons = new List<string>();
            if (!coreValid)
            {
                reasons.Add($"CoreStatus '{coreStatus}' not in required set (POSTED, SETTLED). Current: {coreStatus}");
            }
            if (!koreValid)
            {
                reasons.Add($"KoreStatus '{koreStatus}' not in required set (SYNCED, ANCHORED, VERIFIED). Current: {koreStatus}");
            }

            return new LedgerStatusValidationResult
            {
                IsValid = false,
                CoreStatus = coreStatus,
                KoreStatus = koreStatus,
                Reason = string.Join("; ", reasons)
            };
        }
    }

    public class LedgerStatusValidationResult
    {
        public bool IsValid { get; set; }
        public CoreStatus CoreStatus { get; set; }
        public KoreStatus KoreStatus { get; set; }
        public string Reason { get; set; } = string.Empty;
    }

    public class TransactionLedgerState
    {
        public string TransactionId { get; set; } = string.Empty;
        public string Uetr { get; set; } = string.Empty;
        public string UetrFormatted { get; set; } = string.Empty;
        public string Uip { get; set; } = string.Empty;
        public CoreStatus CoreStatus { get; set; }
        public KoreStatus KoreStatus { get; set; }
        public DateTime LastUpdated { get; set; }
        public string UpdatedBy { get; set; } = string.Empty;
    }

    public class DoubleCreditCheckResult
    {
        public bool IsAllowed { get; set; }
        public string TransitionId { get; set; } = string.Empty;
        public string Reason { get; set; } = string.Empty;
        public string ExistingTransitionId { get; set; } = string.Empty;
    }
}
