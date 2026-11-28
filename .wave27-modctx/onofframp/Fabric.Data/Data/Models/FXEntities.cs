namespace Fabric.Data.Data.Models;

/// <summary>Persistent FX conversion quote (migrated from FX.Module's private store into the shared Fabric data layer).</summary>
public class FXQuoteEntity
{
    public string QuoteId { get; set; } = default!;
    public string FromCurrency { get; set; } = default!;
    public string ToCurrency { get; set; } = default!;
    public decimal FromAmount { get; set; }
    public decimal ToAmount { get; set; }
    public decimal Rate { get; set; }
    public DateTime CreatedAt { get; set; }
    public DateTime ValidUntil { get; set; }
}

/// <summary>Persistent FX order.</summary>
public class FXOrderEntity
{
    public string OrderId { get; set; } = default!;
    public string OrderType { get; set; } = default!;
    public string BaseCurrency { get; set; } = default!;
    public string QuoteCurrency { get; set; } = default!;
    public decimal Amount { get; set; }
    public decimal Rate { get; set; }
    public decimal? TargetRate { get; set; }
    public string Status { get; set; } = default!;
    public DateTime CreatedAt { get; set; }
    public DateTime? ExecutedAt { get; set; }
}

/// <summary>Persistent FX hedge position.</summary>
public class FXHedgeEntity
{
    public string HedgeId { get; set; } = default!;
    public string HedgeType { get; set; } = default!;
    public string BaseCurrency { get; set; } = default!;
    public string QuoteCurrency { get; set; } = default!;
    public decimal Amount { get; set; }
    public decimal Rate { get; set; }
    public DateTime ExpiryDate { get; set; }
    public string Status { get; set; } = default!;
    public DateTime CreatedAt { get; set; }
    public DateTime? ClosedAt { get; set; }
    public decimal UnrealizedPnL { get; set; }
}
