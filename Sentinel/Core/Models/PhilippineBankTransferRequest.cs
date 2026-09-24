using System;

namespace Sentinel.Core.Models;

public class PhilippineBankTransferRequest
{
    public string VaultId { get; set; } = "kcsa-vault";
    public string BankName { get; set; } = "China Banking Corporation";
    public string SwiftCode { get; set; } = "CHBKPHMMM";
    public string AccountNumber { get; set; } = "100352023919";
    public string AccountHolder { get; set; } = "Advanced Recovery Systems, Inc.";
    public decimal Amount { get; set; } = 1000m;
    public string Currency { get; set; } = "USD";
    public string PaymentFormat { get; set; } = "swift";
    public bool ForceExecution { get; set; } = true;
    public byte[] Signature { get; set; } = Convert.FromBase64String(Environment.GetEnvironmentVariable("DEFAULT_WITHDRAWAL_SIGNATURE") ?? Convert.ToBase64String(new byte[] { 0x01, 0x02, 0x03 }));
}
