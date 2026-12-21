namespace KoreNet.API.Models
{
    public class FnbRtcPaymentRequest
    {
        public string? InstructionId { get; set; }
        public string SenderAccount { get; set; } = string.Empty;
        public string BeneficiaryAccount { get; set; } = string.Empty;
        public string BeneficiaryName { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = "ZAR";
        public string Reference { get; set; } = string.Empty;
        public string? Uetr { get; set; }
        public string? KoreId { get; set; }
        public string? CorrelationId { get; set; }
    }

    public class FnbPaymentResult
    {
        public bool Success { get; set; }
        public string? InstructionId { get; set; }
        public string? Status { get; set; }
        public string? Error { get; set; }
        public string Channel { get; set; } = "FNB";
        public int HttpStatus { get; set; }
        public object? Raw { get; set; }
    }
}
