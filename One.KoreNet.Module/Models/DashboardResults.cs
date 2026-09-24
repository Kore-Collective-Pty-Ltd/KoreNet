namespace One.KoreNet.Module.Services;

public record DashboardSummaryResult(
    string UserId = "",
    decimal TotalBalance = 0,
    int PendingTransactions = 0,
    int ActiveVaults = 0,
    string Status = "OK",
    DateTime? LastUpdated = null);

public record PortfolioResult(
    string UserId = "",
    decimal TotalValue = 0,
    Dictionary<string, decimal>? BalancesByCurrency = null,
    int TotalPositions = 0);

public record TransactionListResult(
    IEnumerable<TransactionItem>? Items = null,
    int TotalCount = 0,
    int Page = 1);

public record TransactionItem(
    string Id = "",
    string Type = "",
    decimal Amount = 0,
    string Currency = "",
    string Status = "",
    DateTime? Timestamp = null);

public record NotificationListResult(
    IEnumerable<NotificationItem>? Items = null,
    int UnreadCount = 0);

public record NotificationItem(
    string Id = "",
    string Title = "",
    string Message = "",
    bool IsRead = false,
    DateTime? Timestamp = null);

public record AnalyticsResult(
    string Period = "",
    decimal TotalVolume = 0,
    int TransactionCount = 0,
    Dictionary<string, decimal>? VolumeByDay = null);

public record BalanceResult(
    Dictionary<string, decimal>? Balances = null,
    decimal TotalInUsd = 0);

public record ComplianceStatusResult(
    string Status = "COMPLIANT",
    int PendingReviews = 0,
    int FlaggedItems = 0,
    DateTime? LastCheckDate = null);

public record ActivityFeedResult(
    IEnumerable<ActivityItem>? Items = null,
    int Page = 1,
    int TotalPages = 1);

public record ActivityItem(
    string Id = "",
    string Type = "",
    string Description = "",
    DateTime? Timestamp = null);

public record WidgetDataResult(
    string WidgetId = "",
    object? Data = null,
    DateTime? LastUpdated = null);

public record DashboardPreferencesResult(
    string UserId = "",
    Dictionary<string, object?>? Preferences = null);

public record UpdatePreferencesRequest(
    Dictionary<string, object?> Preferences);

public record AlertListResult(
    IEnumerable<AlertItem>? Items = null,
    int TotalCount = 0);

public record AlertItem(
    string Id = "",
    string Severity = "",
    string Title = "",
    string Message = "",
    bool IsRead = false,
    DateTime? Timestamp = null);

public record DashboardResult(
    bool Success = false,
    string? Message = null);

public record QuickActionResult(
    bool Success = false,
    string? ResultData = null,
    string? Message = null);

public record QuickActionRequest(
    Dictionary<string, object?>? Parameters = null);

public record SearchResult(
    IEnumerable<SearchResultItem>? Items = null,
    int TotalCount = 0);

public record SearchResultItem(
    string Id = "",
    string Type = "",
    string Title = "",
    string Description = "",
    double Score = 0);
