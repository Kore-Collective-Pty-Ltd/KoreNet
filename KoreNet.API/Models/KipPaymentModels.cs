using System.Collections.Generic;

namespace KoreNet.API.Models
{
    public class KipPaymentExecutionRequest
    {
        public decimal Amount { get; set; }
        public string Currency { get; set; }
        public BeneficiaryInfo Beneficiary { get; set; }
        public string Reference { get; set; }
        public bool SuperadminOverride { get; set; }
        public bool ForceExecution { get; set; }
        public bool ProductionMode { get; set; } = true;
    }

    public class BeneficiaryInfo
    {
        public string Name { get; set; }
        public string AccountNumber { get; set; }
        public string BankName { get; set; }
        public string SwiftCode { get; set; }
        public string Iban { get; set; }
        public string Address { get; set; }
    }

    public class KipPaymentExecutionResult
    {
        public bool Success { get; set; }
        public string PaymentId { get; set; }
        public string Status { get; set; }
        public string Message { get; set; }
        public string Error { get; set; }
        public string Mt103PdfPath { get; set; }
        public string KipPdfPath { get; set; }
    }

    public class GlobalKipResyncRequest
    {
        public bool GlobalExecution { get; set; }
        public bool SuperadminOverride { get; set; }
    }

    public class GlobalKipResyncResult
    {
        public bool Success { get; set; }
        public int PaymentsResynced { get; set; }
        public int PdfsGenerated { get; set; }
        public string Message { get; set; }
        public string Error { get; set; }
    }

    public class PaymentStatusResponse
    {
        public string PaymentId { get; set; }
        public string Status { get; set; }
        public decimal Amount { get; set; }
        public string Currency { get; set; }
        public string Beneficiary { get; set; }
        public System.DateTime CreatedAt { get; set; }
        public System.DateTime? CompletedAt { get; set; }
        public string Mt103PdfPath { get; set; }
        public string KipPdfPath { get; set; }
    }
}
