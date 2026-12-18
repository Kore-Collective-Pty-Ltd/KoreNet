namespace UCC.Module.Models;

public class UCCDeedOfAssignment
{
    public string DeedId { get; set; } = string.Empty;
    public string UccFilingNumber { get; set; } = string.Empty;
    public string DebtorName { get; set; } = string.Empty;
    public string SecuredParty { get; set; } = string.Empty;
    public string CollateralDescription { get; set; } = string.Empty;
    public decimal AssignmentAmount { get; set; }
    public string Currency { get; set; } = "USD";
    public DateTime AssignmentDate { get; set; }
    public DateTime? ExpirationDate { get; set; }
    public string Jurisdiction { get; set; } = "US";
    public string FilingState { get; set; } = string.Empty;
    public string ValidationStatus { get; set; } = "PENDING";
    public bool FundsValidated { get; set; }
    public bool UllBroadcasted { get; set; }
    public bool LedgerRecorded { get; set; }
    public bool TreasuryVerified { get; set; }
    public DateTime Timestamp { get; set; } = DateTime.UtcNow;
    public Dictionary<string, object> Metadata { get; set; } = new();
    
    public string AssigneeName { get; set; } = string.Empty;
    public string AssigneeContact { get; set; } = string.Empty;
    public string AssigneeEmail { get; set; } = string.Empty;
    public string AssigneePhone { get; set; } = string.Empty;
    public string Purpose { get; set; } = string.Empty;
    public string Beneficiary { get; set; } = string.Empty;
    public string WalletValueHex { get; set; } = string.Empty;
    public string WalletIncludes { get; set; } = string.Empty;
    public decimal M1Value { get; set; }
    public decimal M0Value { get; set; }
    public decimal M00AssignedAmount { get; set; }
    public string AssignorName { get; set; } = string.Empty;
    public string AssignorAddress { get; set; } = string.Empty;
    public string AssignorRegistrationNumber { get; set; } = string.Empty;
    public string AssignorLei { get; set; } = string.Empty;
    public DateTime? EntityCreatedDate { get; set; }
    public string AttachmentFileName { get; set; } = string.Empty;
    public DateTime? AttachmentUploadDate { get; set; }
    public DateTime FilingDate { get; set; }
    public string MasterIdNumber { get; set; } = string.Empty;
    public string ValidationNumber { get; set; } = string.Empty;
    public decimal FilingAmount { get; set; }
}
