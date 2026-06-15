using CoreWCF;
using System.Runtime.Serialization;

namespace KoreNet.WCF.Services;

[ServiceContract(Namespace = "http://korenet.cloud/services/2024")]
public interface IBlockchainService
{
    [OperationContract]
    Task<BlockchainTransactionResponse> SendTransactionAsync(SendTransactionRequest request);
    
    [OperationContract]
    Task<BlockchainBalanceResponse> GetBalanceAsync(GetBalanceRequest request);
    
    [OperationContract]
    Task<BlockchainStatusResponse> GetTransactionStatusAsync(GetTransactionStatusRequest request);
}

[DataContract]
public class SendTransactionRequest
{
    [DataMember]
    public string? Chain { get; set; }
    
    [DataMember]
    public string? FromAddress { get; set; }
    
    [DataMember]
    public string? ToAddress { get; set; }
    
    [DataMember]
    public decimal Amount { get; set; }
    
    [DataMember]
    public string? Memo { get; set; }
}

[DataContract]
public class GetBalanceRequest
{
    [DataMember]
    public string? Chain { get; set; }
    
    [DataMember]
    public string? Address { get; set; }
}

[DataContract]
public class GetTransactionStatusRequest
{
    [DataMember]
    public string? Chain { get; set; }
    
    [DataMember]
    public string? TransactionHash { get; set; }
}

[DataContract]
public class BlockchainTransactionResponse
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
    public string? Message { get; set; }
}

[DataContract]
public class BlockchainBalanceResponse
{
    [DataMember]
    public bool Success { get; set; }
    
    [DataMember]
    public string? Chain { get; set; }
    
    [DataMember]
    public string? Address { get; set; }
    
    [DataMember]
    public decimal Balance { get; set; }
    
    [DataMember]
    public string? Message { get; set; }
}

[DataContract]
public class BlockchainStatusResponse
{
    [DataMember]
    public bool Success { get; set; }
    
    [DataMember]
    public string? Status { get; set; }
    
    [DataMember]
    public int Confirmations { get; set; }
    
    [DataMember]
    public string? BlockHash { get; set; }
    
    [DataMember]
    public string? Message { get; set; }
}
