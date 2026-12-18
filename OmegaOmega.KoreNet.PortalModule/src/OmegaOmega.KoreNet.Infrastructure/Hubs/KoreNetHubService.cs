using System;
using System.Threading.Tasks;
using Microsoft.AspNetCore.SignalR;
using Microsoft.Extensions.Logging;

namespace OmegaOmega.KoreNet.Infrastructure.Hubs
{
    public interface IKoreNetHubService
    {
        Task BroadcastSystemHealthUpdateAsync(SystemHealthUpdate update);
        Task BroadcastEscrowUpdateAsync(string escrowId, EscrowUpdate update);
        Task BroadcastSettlementUpdateAsync(string settlementId, SettlementUpdate update);
        Task BroadcastTransactionUpdateAsync(string transactionId, TransactionUpdate update);
        Task BroadcastWorkflowUpdateAsync(string workflowId, WorkflowUpdate update);
        Task BroadcastAlertAsync(AlertNotification alert);
        Task BroadcastModuleStatusChangeAsync(string moduleName, ModuleStatusChange change);
        Task BroadcastULLEventAsync(ULLBroadcastNotification broadcast);
        Task BroadcastBlockchainEventAsync(BlockchainEventNotification blockchainEvent);
        Task BroadcastCronjobExecutionAsync(CronjobExecutionNotification execution);
        Task BroadcastToAllAsync<T>(string method, T data);
        Task BroadcastToModuleAsync<T>(string moduleName, string method, T data);
    }

    public class KoreNetHubService : IKoreNetHubService
    {
        private readonly IHubContext<KoreNetHub, IKoreNetHubClient> _hubContext;
        private readonly ILogger<KoreNetHubService> _logger;

        public KoreNetHubService(
            IHubContext<KoreNetHub, IKoreNetHubClient> hubContext,
            ILogger<KoreNetHubService> logger)
        {
            _hubContext = hubContext;
            _logger = logger;
        }

        public async Task BroadcastSystemHealthUpdateAsync(SystemHealthUpdate update)
        {
            _logger.LogInformation("Broadcasting system health update for {ModuleName}", update.ModuleName);
            await _hubContext.Clients.All.OnSystemHealthUpdate(update);
        }

        public async Task BroadcastEscrowUpdateAsync(string escrowId, EscrowUpdate update)
        {
            _logger.LogInformation("Broadcasting escrow update for {EscrowId}", escrowId);
            await _hubContext.Clients.Group($"Escrow_{escrowId}").OnEscrowUpdate(update);
            await _hubContext.Clients.All.OnEscrowUpdate(update);
        }

        public async Task BroadcastSettlementUpdateAsync(string settlementId, SettlementUpdate update)
        {
            _logger.LogInformation("Broadcasting settlement update for {SettlementId}", settlementId);
            await _hubContext.Clients.Group($"Settlement_{settlementId}").OnSettlementUpdate(update);
            await _hubContext.Clients.All.OnSettlementUpdate(update);
        }

        public async Task BroadcastTransactionUpdateAsync(string transactionId, TransactionUpdate update)
        {
            _logger.LogInformation("Broadcasting transaction update for {TransactionId}", transactionId);
            await _hubContext.Clients.Group($"Transaction_{transactionId}").OnTransactionUpdate(update);
            await _hubContext.Clients.All.OnTransactionUpdate(update);
        }

        public async Task BroadcastWorkflowUpdateAsync(string workflowId, WorkflowUpdate update)
        {
            _logger.LogInformation("Broadcasting workflow update for {WorkflowId}", workflowId);
            await _hubContext.Clients.Group($"Workflow_{workflowId}").OnWorkflowUpdate(update);
            await _hubContext.Clients.All.OnWorkflowUpdate(update);
        }

        public async Task BroadcastAlertAsync(AlertNotification alert)
        {
            _logger.LogInformation("Broadcasting alert {AlertId}: {Title}", alert.AlertId, alert.Title);
            await _hubContext.Clients.All.OnAlertReceived(alert);
        }

        public async Task BroadcastModuleStatusChangeAsync(string moduleName, ModuleStatusChange change)
        {
            _logger.LogInformation("Broadcasting module status change for {ModuleName}: {PreviousStatus} -> {NewStatus}", 
                moduleName, change.PreviousStatus, change.NewStatus);
            await _hubContext.Clients.Group($"Module_{moduleName}").OnModuleStatusChange(change);
            await _hubContext.Clients.All.OnModuleStatusChange(change);
        }

        public async Task BroadcastULLEventAsync(ULLBroadcastNotification broadcast)
        {
            _logger.LogInformation("Broadcasting ULL event {BroadcastId}", broadcast.BroadcastId);
            await _hubContext.Clients.All.OnULLBroadcast(broadcast);
        }

        public async Task BroadcastBlockchainEventAsync(BlockchainEventNotification blockchainEvent)
        {
            _logger.LogInformation("Broadcasting blockchain event on {Network}: {TransactionHash}", 
                blockchainEvent.Network, blockchainEvent.TransactionHash);
            await _hubContext.Clients.Group($"Module_CryptoHost").OnBlockchainEvent(blockchainEvent);
            await _hubContext.Clients.All.OnBlockchainEvent(blockchainEvent);
        }

        public async Task BroadcastCronjobExecutionAsync(CronjobExecutionNotification execution)
        {
            _logger.LogInformation("Broadcasting cronjob execution {ExecutionId} for job {JobName}", 
                execution.ExecutionId, execution.JobName);
            await _hubContext.Clients.All.OnCronjobExecution(execution);
        }

        public async Task BroadcastToAllAsync<T>(string method, T data)
        {
            _logger.LogInformation("Broadcasting to all clients: {Method}", method);
            await _hubContext.Clients.All.OnGenericBroadcast(new GenericBroadcast 
            { 
                Method = method, 
                Data = data, 
                Timestamp = DateTime.UtcNow 
            });
        }

        public async Task BroadcastToModuleAsync<T>(string moduleName, string method, T data)
        {
            _logger.LogInformation("Broadcasting to module {ModuleName}: {Method}", moduleName, method);
            await _hubContext.Clients.Group($"Module_{moduleName}").OnGenericBroadcast(new GenericBroadcast 
            { 
                Method = method, 
                Data = data, 
                Timestamp = DateTime.UtcNow 
            });
        }
    }
}
