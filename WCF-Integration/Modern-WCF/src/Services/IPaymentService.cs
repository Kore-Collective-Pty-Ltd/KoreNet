using CoreWCF;
using System.Runtime.Serialization;

namespace KoreNet.WCF.Services;

[ServiceContract(Namespace = "http://korenet.cloud/services/2024")]
public interface IPaymentService
{
    [OperationContract]
    Task<PaymentExecutionResponse> ExecutePaymentAsync(PaymentExecutionRequest request);
    
    [OperationContract]
    Task<PaymentStatusResponse> GetPaymentStatusAsync(GetPaymentStatusRequest request);
    
    [OperationContract]
    Task<PaymentDocumentResponse> GetPaymentDocumentAsync(GetPaymentDocumentRequest request);
}

[DataContract]
public class PaymentExecutionRequest
{
    [DataMember]
    public string? PaymentType { get; set; }
    
    [DataMember]
    public string? FromVaultId { get; set; }
    
    [DataMember]
    public string? ToAccountNumber { get; set; }
    
    [DataMember]
    public string? ToAccountName { get; set; }
    
    [DataMember]
    public decimal Amount { get; set; }
    
    [DataMember]
    public string? Currency { get; set; }
    
    [DataMember]
    public string? Reference { get; set; }
    
    [DataMember]
    public bool GenerateDocuments { get; set; }
    
    [DataMember]
    public Dictionary<string, string>? SwiftFields { get; set; }
}

[DataContract]
public class GetPaymentStatusRequest
{
    [DataMember]
    public string? PaymentId { get; set; }
}

[DataContract]
public class GetPaymentDocumentRequest
{
    [DataMember]
    public string? PaymentId { get; set; }
    
    [DataMember]
    public string? DocumentType { get; set; }
}

[DataContract]
public class PaymentExecutionResponse
{
    [DataMember]
    public bool Success { get; set; }
    
    [DataMember]
    public string? PaymentId { get; set; }
    
    [DataMember]
    public string? Status { get; set; }
    
    [DataMember]
    public string? TransactionReference { get; set; }
    
    [DataMember]
    public string? SwiftMT103 { get; set; }
    
    [DataMember]
    public byte[]? PaymentPDF { get; set; }
    
    [DataMember]
    public DateTime ProcessedAt { get; set; }
    
    [DataMember]
    public string? Message { get; set; }
}

[DataContract]
public class PaymentStatusResponse
{
    [DataMember]
    public bool Success { get; set; }
    
    [DataMember]
    public string? PaymentId { get; set; }
    
    [DataMember]
    public string? Status { get; set; }
    
    [DataMember]
    public string? Message { get; set; }
    
    [DataMember]
    public DateTime? CompletedAt { get; set; }
}

[DataContract]
public class PaymentDocumentResponse
{
    [DataMember]
    public bool Success { get; set; }
    
    [DataMember]
    public string? DocumentType { get; set; }
    
    [DataMember]
    public byte[]? DocumentData { get; set; }
    
    [DataMember]
    public string? Message { get; set; }
}
