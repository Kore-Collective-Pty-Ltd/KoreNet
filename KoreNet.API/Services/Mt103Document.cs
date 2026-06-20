using System;

namespace KoreNet.API.Services
{
    public sealed class Mt103Document
    {
        public string Reference20 { get; init; } = string.Empty;
        public string Field23B { get; init; } = "CRED";
        public string ValueDate32A { get; init; } = string.Empty;
        public string Currency { get; init; } = string.Empty;
        public decimal Amount { get; init; }
        public string Field50K_Line1 { get; init; } = "KoreNet INF-01-SOV Vault Custody";
        public string Field50K_Line2 { get; init; } = "KoreNet Primary Settlement Node";
        public string Field52A { get; init; } = "KORENETVXXX";
        public string Field57A { get; init; } = "BENEFBANKXXXX";
        public string BeneficiaryAccount { get; init; } = string.Empty;
        public string BeneficiaryName { get; init; } = string.Empty;
        public string ReferenceText { get; init; } = "Nostro Transfer";
        public string KoreId { get; init; } = string.Empty;
        public bool IsDomestic { get; init; }
        public string RegulatoryComplianceCertificates { get; init; } = string.Empty;
    }
}
