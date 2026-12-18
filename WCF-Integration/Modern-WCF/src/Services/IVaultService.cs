using CoreWCF;
using System.Runtime.Serialization;

namespace KoreNet.WCF.Services;

[ServiceContract(Namespace = "http://korenet.cloud/services/2024")]
public interface IVaultService
{
    [OperationContract]
    Task<VaultResponse> CreateVaultAsync(CreateVaultRequest request);
    
    [OperationContract]
    Task<VaultResponse> GetVaultBalanceAsync(GetVaultRequest request);
    
    [OperationContract]
    Task<VaultTransferResponse> TransferAsync(VaultTransferRequest request);
    
    [OperationContract]
    Task<VaultListResponse> ListVaultsAsync(ListVaultsRequest request);
}

[DataContract]
public class CreateVaultRequest
{
    [DataMember]
    public string? Currency { get; set; }
    
    [DataMember]
    public decimal InitialBalance { get; set; }
    
    [DataMember]
    public string? VaultType { get; set; }
    
    [DataMember]
    public Dictionary<string, string>? Metadata { get; set; }
}

[DataContract]
public class GetVaultRequest
{
    [DataMember]
    public string? VaultId { get; set; }
}

[DataContract]
public class VaultTransferRequest
{
    [DataMember]
    public string? FromVaultId { get; set; }
    
    [DataMember]
    public string? ToVaultId { get; set; }
    
    [DataMember]
    public decimal Amount { get; set; }
    
    [DataMember]
    public string? Currency { get; set; }
    
    [DataMember]
    public string? Reference { get; set; }
}

[DataContract]
public class ListVaultsRequest
{
    [DataMember]
    public int PageSize { get; set; }
    
    [DataMember]
    public int PageNumber { get; set; }
}

[DataContract]
public class VaultResponse
{
    [DataMember]
    public bool Success { get; set; }
    
    [DataMember]
    public string? VaultId { get; set; }
    
    [DataMember]
    public string? Currency { get; set; }
    
    [DataMember]
    public decimal Balance { get; set; }
    
    [DataMember]
    public string? Message { get; set; }
}

[DataContract]
public class VaultTransferResponse
{
    [DataMember]
    public bool Success { get; set; }
    
    [DataMember]
    public string? TransferId { get; set; }
    
    [DataMember]
    public string? Message { get; set; }
    
    [DataMember]
    public DateTime ProcessedAt { get; set; }
}

[DataContract]
public class VaultListResponse
{
    [DataMember]
    public List<VaultInfo>? Vaults { get; set; }
    
    [DataMember]
    public int TotalCount { get; set; }
}

[DataContract]
public class VaultInfo
{
    [DataMember]
    public string? VaultId { get; set; }
    
    [DataMember]
    public string? Currency { get; set; }
    
    [DataMember]
    public decimal Balance { get; set; }
    
    [DataMember]
    public DateTime CreatedAt { get; set; }
}
