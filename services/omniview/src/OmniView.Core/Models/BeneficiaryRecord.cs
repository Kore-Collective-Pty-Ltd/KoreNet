namespace OmniView.Core.Models;

public sealed class BeneficiaryRecord
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public string Name { get; set; } = string.Empty;
    public string? AccountNumber { get; set; }
    public string? BankName { get; set; }
    public string? SwiftOrIban { get; set; }
    public string? KoreId { get; set; }
    public string? Country { get; set; }
    public decimal TotalReceived { get; set; }
    public int TransactionCount { get; set; }
}
