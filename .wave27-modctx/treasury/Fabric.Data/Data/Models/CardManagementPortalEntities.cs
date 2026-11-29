namespace Fabric.Data.Data.Models;

/// <summary>
/// Persistent card settings (migrated from CardManagementPortal.Module's private schema into the
/// shared Fabric data layer). The nested CardLimits / CardFeatures records are flattened into
/// columns. Primary key is the card id.
/// </summary>
public class CardSettingsEntity
{
    public string CardId { get; set; } = default!;

    // CardLimits
    public decimal DailySpendLimit { get; set; }
    public decimal DailyAtmLimit { get; set; }
    public decimal SingleTransactionLimit { get; set; }
    public decimal OnlineTransactionLimit { get; set; }

    // CardFeatures
    public bool ContactlessEnabled { get; set; }
    public bool OnlineTransactionsEnabled { get; set; }
    public bool InternationalEnabled { get; set; }
    public bool AtmWithdrawalsEnabled { get; set; }
    public bool RecurringPaymentsEnabled { get; set; }

    public string PreferredCurrency { get; set; } = default!;
    public bool AutoPayEnabled { get; set; }
    public decimal? AutoPayAmount { get; set; }
    public string StatementDelivery { get; set; } = default!;
}

/// <summary>
/// Persistent notification preferences (migrated from CardManagementPortal.Module's private schema
/// into the shared Fabric data layer). Primary key is the user id.
/// </summary>
public class NotificationPreferencesEntity
{
    public string UserId { get; set; } = default!;
    public bool EmailEnabled { get; set; }
    public bool SmsEnabled { get; set; }
    public bool PushEnabled { get; set; }
    public bool TransactionAlerts { get; set; }
    public bool FraudAlerts { get; set; }
    public bool StatementReady { get; set; }
    public bool PaymentReminders { get; set; }
    public bool PromotionalOffers { get; set; }
    public decimal? TransactionAlertThreshold { get; set; }
}

/// <summary>
/// Persistent card dispute record (migrated from CardManagementPortal.Module's private schema into
/// the shared Fabric data layer; prefixed because the escrow domain already owns DisputeEntity).
/// Primary key is the dispute id. CardId is retained for indexing/foreign-key-like queries.
/// </summary>
public class CardManagementPortalDisputeEntity
{
    public string DisputeId { get; set; } = default!;
    public string CardId { get; set; } = default!;
    public string TransactionId { get; set; } = default!;
    public string Reason { get; set; } = default!;
    public decimal Amount { get; set; }
    public string Status { get; set; } = default!;
    public DateTime CreatedAt { get; set; }
    public DateTime? ResolvedAt { get; set; }
    public string Resolution { get; set; } = default!;
}
