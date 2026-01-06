using KoreNet.API.Utilities;
using System;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using global::Common.Fabric.Audit;
using KoreNet.API.Services;
using KoreNet.API.Orchestration.Interfaces;

namespace KoreNet.API.Orchestration.Adapters
{
    public interface IBlockchainEscrowAdapter
    {
        Task<OrchestrationResult> CreateEscrowAsync(CreateEscrowRequest request);
        Task<OrchestrationResult> ReleaseEscrowAsync(ReleaseEscrowRequest request);
        Task<OrchestrationResult> ExecuteSmartContractAsync(SmartContractRequest request);
        Task<OrchestrationResult> UniversalBlockchainAsync(UniversalBlockchainRequest request);
    }
    
    public class BlockchainEscrowAdapter : IBlockchainEscrowAdapter
    {
        private readonly ILogger<BlockchainEscrowAdapter> _logger;
        private readonly global::Common.Fabric.Services.IEscrowSmartContractService _escrowService;
        private readonly IProductionBlockchainService _blockchainService;
        private readonly IAuditTrail _auditTrail;
        
        public BlockchainEscrowAdapter(
            ILogger<BlockchainEscrowAdapter> logger,
            global::Common.Fabric.Services.IEscrowSmartContractService escrowService,
            IProductionBlockchainService blockchainService,
            IAuditTrail auditTrail)
        {
            _logger = logger;
            _escrowService = escrowService;
            _blockchainService = blockchainService;
            _auditTrail = auditTrail;
        }
        
        public async Task<OrchestrationResult> CreateEscrowAsync(CreateEscrowRequest request)
        {
            _logger.LogInformation("Creating escrow contract");
            
            try
            {
                var escrowRequest = new global::Common.Fabric.Services.CreateEscrowRequest
                {
                    EscrowId = $"ID-{DateTime.UtcNow:yyyyMMddHHmmss}",
                    Chain = request.Chain ?? "ethereum",
                    Beneficiary = request.Receiver,
                    Agent = request.Sender,
                    Amount = request.Amount,
                    TokenAddress = request.TokenAddress ?? "0x0000000000000000000000000000000000000000",
                    Conditions = new List<string>(),
                    Purpose = request.Purpose ?? "Orchestration escrow",
                    IsRegulatory = true,
                    AuthorizedSigners = new List<string> { request.Sender, request.Receiver }
                };
                
                var result = await _escrowService.CreateEscrowAsync(escrowRequest);
                
                if (!result.Success)
                {
                    return new OrchestrationResult 
                    { 
                        Success = false, 
                        Message = result.ErrorMessage 
                    };
                }
                
                await _auditTrail.LogAsync("OrchestrationEscrowCreated", new
                {
                    escrowId = result.EscrowId,
                    sender = LogSanitizer.Hash(request.Sender),
                    receiver = LogSanitizer.Hash(request.Receiver),
                    amount = request.Amount,
                    chain = result.Chain
                });
                
                return new OrchestrationResult 
                { 
                    Success = true, 
                    Message = "Escrow created successfully",
                    Result = new { 
                        EscrowId = result.EscrowId,
                        TransactionHash = result.TransactionHash,
                        ContractAddress = result.ContractAddress
                    }
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to create escrow");
                return new OrchestrationResult { Success = false, Message = ex.Message };
            }
        }
        
        public async Task<OrchestrationResult> ReleaseEscrowAsync(ReleaseEscrowRequest request)
        {
            _logger.LogInformation("Releasing escrow contract");
            
            try
            {
                var result = await _escrowService.ReleaseEscrowAsync(request.EscrowId);
                
                if (!result.Success)
                {
                    return new OrchestrationResult 
                    { 
                        Success = false, 
                        Message = result.ErrorMessage 
                    };
                }
                
                await _auditTrail.LogAsync("OrchestrationEscrowReleased", new
                {
                    escrowId = request.EscrowId,
                    transactionHash = result.TransactionHash,
                    settlementId = result.SettlementId
                });
                
                return new OrchestrationResult 
                { 
                    Success = true, 
                    Message = "Escrow released successfully",
                    Result = new { 
                        TransactionHash = result.TransactionHash,
                        SettlementId = result.SettlementId
                    }
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to release escrow");
                return new OrchestrationResult { Success = false, Message = ex.Message };
            }
        }
        
        public async Task<OrchestrationResult> ExecuteSmartContractAsync(SmartContractRequest request)
        {
            _logger.LogInformation("Executing smart contract");
            
            try
            {
                var result = await _blockchainService.CreateEthereumTransferAsync(
                    (double)request.Amount,
                    request.ToAddress
                );
                
                if (!result.Success)
                {
                    return new OrchestrationResult 
                    { 
                        Success = false, 
                        Message = result.Error 
                    };
                }
                
                await _auditTrail.LogAsync("OrchestrationSmartContractExecuted", new
                {
                    from = LogSanitizer.Hash(request.FromAddress),
                    to = LogSanitizer.Hash(request.ToAddress),
                    amount = request.Amount,
                    transactionId = result.TransactionId
                });
                
                return new OrchestrationResult 
                { 
                    Success = true, 
                    Message = "Smart contract executed successfully",
                    Result = new { TransactionId = result.TransactionId, Network = result.Network }
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to execute smart contract");
                return new OrchestrationResult { Success = false, Message = ex.Message };
            }
        }
        
        public async Task<OrchestrationResult> UniversalBlockchainAsync(UniversalBlockchainRequest request)
        {
            _logger.LogInformation("Executing universal blockchain operation");
            
            try
            {
                BlockchainTransactionResult result = request.Chain?.ToLower() switch
                {
                    "ethereum" => await _blockchainService.CreateEthereumTransferAsync(
                        (double)request.Amount,
                        request.ToAddress
                    ),
                    "usdt" or "usdt-erc20" => await _blockchainService.CreateDirectUsdtErc20TransferAsync(
                        (double)request.Amount,
                        request.ToAddress
                    ),
                    "tron" or "usdt-tron" => await _blockchainService.CreateTronUsdtTransactionAsync(
                        request.ToAddress,
                        (double)request.Amount,
                        request.FromAddress,
                        "" // Private key would come from secure storage
                    ),
                    _ => throw new ArgumentException($"Unsupported blockchain: {request.Chain}")
                };
                
                if (!result.Success)
                {
                    return new OrchestrationResult 
                    { 
                        Success = false, 
                        Message = result.Error 
                    };
                }
                
                await _auditTrail.LogAsync("OrchestrationUniversalBlockchainExecuted", new
                {
                    chain = request.Chain,
                    from = LogSanitizer.Hash(request.FromAddress),
                    to = LogSanitizer.Hash(request.ToAddress),
                    amount = request.Amount,
                    transactionId = result.TransactionId
                });
                
                return new OrchestrationResult 
                { 
                    Success = true, 
                    Message = $"Universal blockchain operation on {request.Chain} completed",
                    Result = new { TransactionId = result.TransactionId, Network = result.Network, Chain = request.Chain }
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to execute universal blockchain operation");
                return new OrchestrationResult { Success = false, Message = ex.Message };
            }
        }
    }
    
    public class CreateEscrowRequest
    {
        public string Sender { get; set; }
        public string Receiver { get; set; }
        public decimal Amount { get; set; }
        public string Currency { get; set; }
        public string Chain { get; set; }
        public string TokenAddress { get; set; }
        public string Purpose { get; set; }
    }
    
    public class ReleaseEscrowRequest
    {
        public string EscrowId { get; set; }
        public string Receiver { get; set; }
    }
    
    public class SmartContractRequest
    {
        public string FromAddress { get; set; }
        public string ToAddress { get; set; }
        public decimal Amount { get; set; }
        public string ContractData { get; set; }
    }
    
    public class UniversalBlockchainRequest
    {
        public string Chain { get; set; }
        public string FromAddress { get; set; }
        public string ToAddress { get; set; }
        public decimal Amount { get; set; }
        public string Data { get; set; }
    }
}
