using CoreWCF;
using System.Runtime.Serialization;

namespace KoreNet.WCF.Services;

[ServiceContract(Namespace = "http://korenet.cloud/services/2024")]
public interface IKoreOpsService
{
    [OperationContract]
    Task<VaultOperationResponse> ExecuteVaultOperationAsync(VaultOperationRequest request);
    
    [OperationContract]
    Task<PaymentResponse> ProcessPaymentAsync(PaymentRequest request);
    
    [OperationContract]
    Task<BlockchainResponse> ExecuteBlockchainTransactionAsync(BlockchainRequest request);
    
    [OperationContract]
    Task<HealthStatusResponse> GetHealthStatusAsync();
    
    [OperationContract]
    Task<CrossModuleResponse> ExecuteCrossModuleOperationAsync(CrossModuleRequest request);
}

[DataContract]
public class VaultOperationRequest
{
    [DataMember]
    public string? VaultId { get; set; }
    
    [DataMember]
    public string? OperationType { get; set; } // CREATE, TRANSFER, SYNC, QUERY
    
    [DataMember]
    public decimal Amount { get; set; }
    
    [DataMember]
    public string? Currency { get; set; }
    
    [DataMember]
    public string? TargetVaultId { get; set; }
    
    [DataMember]
    public Dictionary<string, string>? Metadata { get; set; }
    
    [DataMember]
    public string? LickSignature { get; set; }
    
    [DataMember]
    public string? LickTimestamp { get; set; }
}

[DataContract]
public class VaultOperationResponse
{
    [DataMember]
    public bool Success { get; set; }
    
    [DataMember]
    public string? TransactionId { get; set; }
    
    [DataMember]
    public string? Message { get; set; }
    
    [DataMember]
    public decimal NewBalance { get; set; }
    
    [DataMember]
    public DateTime Timestamp { get; set; }
    
    [DataMember]
    public Dictionary<string, string>? AdditionalData { get; set; }
}

[DataContract]
public class PaymentRequest
{
    [DataMember]
    public string? FromVaultId { get; set; }
    
    [DataMember]
    public string? ToAccountNumber { get; set; }
    
    [DataMember]
    public decimal Amount { get; set; }
    
    [DataMember]
    public string? Currency { get; set; }
    
    [DataMember]
    public string? Reference { get; set; }
    
    [DataMember]
    public string? PaymentType { get; set; } // SWIFT, FPS, SEPA, INTERNAL
    
    [DataMember]
    public bool GeneratePDF { get; set; }
    
    [DataMember]
    public Dictionary<string, string>? SwiftFields { get; set; }
}

[DataContract]
public class PaymentResponse
{
    [DataMember]
    public bool Success { get; set; }
    
    [DataMember]
    public string? PaymentId { get; set; }
    
    [DataMember]
    public string? TransactionReference { get; set; }
    
    [DataMember]
    public string? Status { get; set; }
    
    [DataMember]
    public string? SwiftMT103 { get; set; }
    
    [DataMember]
    public byte[]? PaymentPDF { get; set; }
    
    [DataMember]
    public DateTime ProcessedAt { get; set; }
}

[DataContract]
public class BlockchainRequest
{
    [DataMember]
    public string? Chain { get; set; } // BTC, ETH, TRC20, etc.
    
    [DataMember]
    public string? Operation { get; set; } // TRANSFER, BRIDGE, QUERY
    
    [DataMember]
    public string? FromAddress { get; set; }
    
    [DataMember]
    public string? ToAddress { get; set; }
    
    [DataMember]
    public decimal Amount { get; set; }
    
    [DataMember]
    public Dictionary<string, string>? Parameters { get; set; }
}

[DataContract]
public class BlockchainResponse
{
    [DataMember]
    public bool Success { get; set; }
    
    [DataMember]
    public string? TransactionHash { get; set; }
    
    [DataMember]
    public string? BlockNumber { get; set; }
    
    [DataMember]
    public string? Status { get; set; }
    
    [DataMember]
    public Dictionary<string, string>? Details { get; set; }
}

[DataContract]
public class CrossModuleRequest
{
    [DataMember]
    public string[]? TargetModules { get; set; }
    
    [DataMember]
    public string? OperationType { get; set; }
    
    [DataMember]
    public Dictionary<string, object>? Parameters { get; set; }
    
    [DataMember]
    public bool UseGrpc { get; set; }
    
    [DataMember]
    public bool UseRabbitMQ { get; set; }
}

[DataContract]
public class CrossModuleResponse
{
    [DataMember]
    public bool Success { get; set; }
    
    [DataMember]
    public Dictionary<string, object>? Results { get; set; }
    
    [DataMember]
    public string[]? FailedModules { get; set; }
}

[DataContract]
public class HealthStatusResponse
{
    [DataMember]
    public bool IsHealthy { get; set; }
    
    [DataMember]
    public string? Version { get; set; }
    
    [DataMember]
    public Dictionary<string, string>? ComponentStatus { get; set; }
    
    [DataMember]
    public DateTime Timestamp { get; set; }
}
