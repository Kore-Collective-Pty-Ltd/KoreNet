using KoreNet.Common.Enums;

namespace KoreNet.Common.Models;

/// <summary>
/// Base transaction record for KoreNet payment processing
/// </summary>
public class TransactionRecord : KoreEntity
{
    public string? SourceVaultId { get; set; }
    public string? DestinationVaultId { get; set; }
    public decimal Amount { get; set; }
    public string Currency { get; set; } = "USD";
    public TransactionStatus Status { get; set; } = TransactionStatus.Initiated;
    public RailType Rail { get; set; } = RailType.Internal;
    public string? Reference { get; set; }
    public string? Description { get; set; }
    public DateTime? InitiatedAt { get; set; }
    public DateTime? PostedAt { get; set; }
    public DateTime? VisibleToCustomerAt { get; set; }
    public string? ExceptionMessage { get; set; }
    public JurisdictionType Jurisdiction { get; set; } = JurisdictionType.International;
    public ComplianceStatus ComplianceStatus { get; set; } = ComplianceStatus.Pending;
}

/// <summary>
/// Visibility record for the Global Visibility Matrix
/// </summary>
public class VisibilityRecord : KoreEntity
{
    public string Bank { get; set; } = string.Empty;
    public string Rail { get; set; } = string.Empty;
    public string Channel { get; set; } = string.Empty;
    public decimal Amount { get; set; }
    public string Currency { get; set; } = "USD";
    public TransactionStatus Status { get; set; }
    public DateTime Initiated { get; set; }
    public DateTime? Posted { get; set; }
    public DateTime? VisibleToCustomer { get; set; }
    public string? ExceptionMessage { get; set; }
}
