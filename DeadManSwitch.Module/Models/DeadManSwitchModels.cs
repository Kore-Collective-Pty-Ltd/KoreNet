using System;
using System.Collections.Generic;

namespace KoreNet.DeadManSwitch.Models
{
    /// <summary>
    /// Dead Man Switch Configuration
    /// Monitors daily check-ins and triggers automatic fund withdrawals if check-in is missed
    /// </summary>
    public class DeadManSwitchConfig
    {
        public string UserId { get; set; } = "bryan-maiden";
        public bool Enabled { get; set; } = true;
        public string Codeword { get; set; } = string.Empty;
        public List<CheckInWindow> CheckInWindows { get; set; } = new();
        public int MissedCheckInThresholdHours { get; set; } = 24;
        public int WarningThresholdHours { get; set; } = 12;
        public List<WithdrawalDestination> Destinations { get; set; } = new();
        public List<string> NotificationContacts { get; set; } = new();
        public DateTime CreatedAt { get; set; } = DateTime.UtcNow;
        public DateTime UpdatedAt { get; set; } = DateTime.UtcNow;
        public string CreatedBy { get; set; } = "system";
    }

    /// <summary>
    /// Check-in time window (e.g., 12pm SA Time, 9pm SA Time)
    /// </summary>
    public class CheckInWindow
    {
        public int WindowId { get; set; }
        public TimeSpan ScheduledTime { get; set; } // Time of day in SA timezone
        public string TimeZone { get; set; } = "South Africa Standard Time";
        public int GracePeriodMinutes { get; set; } = 60; // 1 hour grace period
        public bool Enabled { get; set; } = true;
    }

    /// <summary>
    /// Withdrawal destination configuration
    /// </summary>
    public class WithdrawalDestination
    {
        public int Priority { get; set; }
        public string DestinationType { get; set; } = "WISE_VIA_VALE"; // WISE_VIA_VALE, BANK_TRANSFER, VAULT_TRANSFER
        public string Currency { get; set; } = string.Empty;
        public string BeneficiaryName { get; set; } = string.Empty;
        public string WiseTag { get; set; } = string.Empty;
        public string AccountNumber { get; set; } = string.Empty;
        public string Iban { get; set; } = string.Empty;
        public string SortCode { get; set; } = string.Empty;
        public string SwiftBic { get; set; } = string.Empty;
        public string SourceFilter { get; set; } = "ZA"; // "ZA" = all South African vaults/accounts
        public decimal? FixedAmount { get; set; } = null; // null = ALL funds
        public bool Enabled { get; set; } = true;
    }

    /// <summary>
    /// Check-in record
    /// </summary>
    public class CheckInRecord
    {
        public string CheckInId { get; set; } = Guid.NewGuid().ToString();
        public string UserId { get; set; } = string.Empty;
        public DateTime CheckInTime { get; set; } = DateTime.UtcNow;
        public int WindowId { get; set; }
        public string SourceIp { get; set; } = string.Empty;
        public string UserAgent { get; set; } = string.Empty;
        public bool CodewordVerified { get; set; }
        public string Status { get; set; } = "SUCCESS"; // SUCCESS, FAILED, INVALID_CODEWORD
        public Dictionary<string, object> Metadata { get; set; } = new();
    }

    /// <summary>
    /// Dead man switch trigger event (when check-in is missed)
    /// </summary>
    public class DeadManSwitchTriggerEvent
    {
        public string EventId { get; set; } = Guid.NewGuid().ToString();
        public string UserId { get; set; } = string.Empty;
        public DateTime TriggeredAt { get; set; } = DateTime.UtcNow;
        public int MissedWindowId { get; set; }
        public DateTime LastCheckInTime { get; set; }
        public int HoursSinceLastCheckIn { get; set; }
        public string TriggerReason { get; set; } = string.Empty;
        public List<WithdrawalExecution> Withdrawals { get; set; } = new();
        public string Status { get; set; } = "PENDING"; // PENDING, EXECUTING, COMPLETED, FAILED, CANCELLED
        public DateTime? CompletedAt { get; set; }
    }

    /// <summary>
    /// Individual withdrawal execution within a dead man switch trigger
    /// </summary>
    public class WithdrawalExecution
    {
        public string WithdrawalId { get; set; } = Guid.NewGuid().ToString();
        public string EventId { get; set; } = string.Empty;
        public int DestinationPriority { get; set; }
        public string SourceVaultId { get; set; } = string.Empty;
        public string SourceAccountId { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string BeneficiaryName { get; set; } = string.Empty;
        public string BeneficiaryAccount { get; set; } = string.Empty;
        public string Iban { get; set; } = string.Empty;
        public string SwiftBic { get; set; } = string.Empty;
        public string WiseTag { get; set; } = string.Empty;
        public string KoreId { get; set; } = string.Empty;
        public string Uetr { get; set; } = string.Empty;
        public string Status { get; set; } = "PENDING";
        public string ErrorMessage { get; set; } = string.Empty;
        public DateTime? ExecutedAt { get; set; }
        public DateTime? CompletedAt { get; set; }
    }

    /// <summary>
    /// Dead man switch status summary
    /// </summary>
    public class DeadManSwitchStatus
    {
        public bool Enabled { get; set; }
        public string UserId { get; set; } = string.Empty;
        public DateTime? LastCheckInTime { get; set; }
        public int? LastCheckInWindowId { get; set; }
        public DateTime? NextCheckInDue { get; set; }
        public int? NextWindowId { get; set; }
        public int HoursSinceLastCheckIn { get; set; }
        public bool IsWarningThresholdExceeded { get; set; }
        public bool IsTriggerThresholdExceeded { get; set; }
        public int ConfiguredDestinationsCount { get; set; }
        public List<CheckInWindow> UpcomingWindows { get; set; } = new();
        public List<DeadManSwitchTriggerEvent> RecentTriggers { get; set; } = new();
    }
}
