using System;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using Common.Fabric.Audit;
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
        private readonly Common.Fabric.Services.IEscrowSmartContractService _escrowService;
        private readonly IProductionBlockchainService _blockchainService;
        private readonly IAuditTrail _auditTrail;
        
        public BlockchainEscrowAdapter(
            ILogger<BlockchainEscrowAdapter> logger,
            Common.Fabric.Services.IEscrowSmartContractService escrowService,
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
                var escrowId = await _escrowService.CreateEscrowAsync(
                    request.Sender,
                    request.Receiver,
                    request.Amount,
                    request.Currency
                );
                
                await _auditTrail.LogAsync("OrchestrationEscrowCreated", new
                {
                    escrowId,
                    sender = LogSanitizer.Hash(request.Sender),
                    receiver = LogSanitizer.Hash(request.Receiver),
                    amount = request.Amount,
                    currency = request.Currency
                });
                
                return new OrchestrationResult 
                { 
                    Success = true, 
                    Message = "Escrow created successfully",
                    Data = new { EscrowId = escrowId }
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
                var txHash = await _escrowService.ReleaseEscrowAsync(
                    request.EscrowId,
                    request.Receiver
                );
                
                await _auditTrail.LogAsync("OrchestrationEscrowReleased", new
                {
                    escrowId = request.EscrowId,
                    receiver = LogSanitizer.Hash(request.Receiver),
                    transactionHash = txHash
                });
                
                return new OrchestrationResult 
                { 
                    Success = true, 
                    Message = "Escrow released successfully",
                    Data = new { TransactionHash = txHash }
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
                var txHash = await _blockchainService.CreateEthereumTransferAsync(
                    request.FromAddress,
                    request.ToAddress,
                    request.Amount,
                    request.ContractData
                );
                
                await _auditTrail.LogAsync("OrchestrationSmartContractExecuted", new
                {
                    from = LogSanitizer.Hash(request.FromAddress),
                    to = LogSanitizer.Hash(request.ToAddress),
                    amount = request.Amount,
                    transactionHash = txHash
                });
                
                return new OrchestrationResult 
                { 
                    Success = true, 
                    Message = "Smart contract executed successfully",
                    Data = new { TransactionHash = txHash }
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
                string txHash = request.Chain switch
                {
                    "ethereum" => await _blockchainService.CreateEthereumTransferAsync(
                        request.FromAddress,
                        request.ToAddress,
                        request.Amount,
                        request.Data
                    ),
                    "usdt" => await _blockchainService.CreateUSDTTransferAsync(
                        request.FromAddress,
                        request.ToAddress,
                        request.Amount
                    ),
                    "tron" => await _blockchainService.CreateTronTransferAsync(
                        request.FromAddress,
                        request.ToAddress,
                        request.Amount
                    ),
                    _ => throw new ArgumentException($"Unsupported blockchain: {request.Chain}")
                };
                
                await _auditTrail.LogAsync("OrchestrationUniversalBlockchainExecuted", new
                {
                    chain = request.Chain,
                    from = LogSanitizer.Hash(request.FromAddress),
                    to = LogSanitizer.Hash(request.ToAddress),
                    amount = request.Amount,
                    transactionHash = txHash
                });
                
                return new OrchestrationResult 
                { 
                    Success = true, 
                    Message = $"Universal blockchain operation on {request.Chain} completed",
                    Data = new { TransactionHash = txHash, Chain = request.Chain }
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
