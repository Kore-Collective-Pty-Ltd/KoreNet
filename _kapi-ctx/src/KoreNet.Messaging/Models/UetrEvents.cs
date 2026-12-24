namespace KoreNet.Messaging.Models;

/// <summary>
/// Event published when a UETR search is initiated
/// </summary>
public class UetrSearchEvent : KoreNetEvent
{
    public UetrSearchEvent()
    {
        EventType = "UetrSearch";
    }

    public string Uetr { get; set; } = string.Empty;
    public string SearchSource { get; set; } = string.Empty;
    public string SearchStatus { get; set; } = string.Empty;
    public bool TransactionStoreQueried { get; set; }
    public bool GraphApiQueried { get; set; }
}

/// <summary>
/// Event published when a UETR search completes with results
/// </summary>
public class UetrSearchResultEvent : KoreNetEvent
{
    public UetrSearchResultEvent()
    {
        EventType = "UetrSearchResult";
    }

    public string Uetr { get; set; } = string.Empty;
    public string ResultSource { get; set; } = string.Empty;
    public int MatchCount { get; set; }
    public string? CoreStatus { get; set; }
    public string? KoreStatus { get; set; }
    public decimal? Amount { get; set; }
    public string? Currency { get; set; }
    public string? BeneficiaryName { get; set; }
    public string? BeneficiaryAccount { get; set; }
}

/// <summary>
/// Event published for UETR sync status changes
/// </summary>
public class UetrSyncEvent : KoreNetEvent
{
    public UetrSyncEvent()
    {
        EventType = "UetrSync";
    }

    public string Uetr { get; set; } = string.Empty;
    public string SyncSource { get; set; } = string.Empty;
    public string SyncStatus { get; set; } = string.Empty;
}
