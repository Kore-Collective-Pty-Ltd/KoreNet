using System.Collections.ObjectModel;
using CommunityToolkit.Mvvm.ComponentModel;
using CommunityToolkit.Mvvm.Input;
using KoreNetMobileApp.Services;

namespace KoreNetMobileApp.ViewModels
{
    /// <summary>
    /// Orchestration overview fed by real module health probes and real
    /// observability events. Module counts count what probes actually reached —
    /// nothing here invents "online" modules or workflow state.
    /// </summary>
    public partial class OrchestrationDashboardViewModel : ObservableObject
    {
        private readonly EcosystemGatewayService _gateway;
        private readonly OmniViewService _omniView;

        public OrchestrationDashboardViewModel(EcosystemGatewayService gateway, OmniViewService omniView)
        {
            _gateway = gateway;
            _omniView = omniView;
            ActiveWorkflows = new ObservableCollection<WorkflowItem>();
            RecentEvents = new ObservableCollection<EventItem>();
        }

        public ObservableCollection<WorkflowItem> ActiveWorkflows { get; }
        public ObservableCollection<EventItem> RecentEvents { get; }

        [ObservableProperty] private DateTime _lastUpdated;
        [ObservableProperty] private int _coreModulesOnline;
        [ObservableProperty] private int _financialModulesOnline;
        [ObservableProperty] private int _ledgerModulesOnline;
        [ObservableProperty] private int _blockchainModulesOnline;
        [ObservableProperty] private int _quantumModulesOnline;
        [ObservableProperty] private int _aiModulesOnline;
        [ObservableProperty] private int _sentinelModulesOnline;
        [ObservableProperty] private int _identityModulesOnline;
        [ObservableProperty] private bool _isBusy;

        [RelayCommand]
        private async Task RefreshAll()
        {
            if (IsBusy) return;
            IsBusy = true;
            try
            {
                var report = await _gateway.GetEcosystemHealthAsync();
                int CountOnline(ModuleCategory c) =>
                    report.ModuleStatuses.Count(m =>
                        m.Category == c.ToString() && m.State == HealthState.Healthy);

                CoreModulesOnline = CountOnline(ModuleCategory.Core);
                FinancialModulesOnline = CountOnline(ModuleCategory.Financial);
                LedgerModulesOnline = CountOnline(ModuleCategory.Ledger);
                BlockchainModulesOnline = CountOnline(ModuleCategory.Blockchain);
                QuantumModulesOnline = CountOnline(ModuleCategory.Quantum);
                AiModulesOnline = CountOnline(ModuleCategory.AI);
                SentinelModulesOnline = CountOnline(ModuleCategory.Sentinel);
                IdentityModulesOnline = CountOnline(ModuleCategory.Identity);

                await RefreshEvents();
                LastUpdated = DateTime.Now;
            }
            finally
            {
                IsBusy = false;
            }
        }

        [RelayCommand]
        private async Task RefreshEvents()
        {
            var events = await _omniView.GetRecentEventsAsync();
            RecentEvents.Clear();
            if (events is null) return; // unavailable — empty state shown
            foreach (var e in events)
            {
                RecentEvents.Add(new EventItem
                {
                    Message = e.Message ?? string.Empty,
                    Module = e.Module ?? string.Empty,
                    Severity = e.Severity ?? "INFO",
                    SeverityColor = e.Severity switch
                    {
                        "CRITICAL" or "ERROR" => "#F44336",
                        "WARNING" => "#FFC107",
                        _ => "#4CAF50"
                    },
                    Timestamp = e.Timestamp
                });
            }
        }

        /// <summary>
        /// Workflow execution is routed to the orchestrator backend. Nothing is
        /// fabricated client-side — an unreachable orchestrator yields a
        /// visible FAILED workflow entry.
        /// </summary>
        [RelayCommand]
        private async Task ExecuteWorkflow(string workflowType)
        {
            var item = new WorkflowItem
            {
                WorkflowId = string.Empty,
                WorkflowType = workflowType ?? "unknown",
                Status = "SUBMITTING",
                StatusColor = "#FFC107",
                Progress = 0
            };
            ActiveWorkflows.Insert(0, item);

            var result = await _gateway.ExecuteCrossModuleWorkflowAsync(
                new CrossModuleWorkflowRequest { WorkflowType = item.WorkflowType });

            item.WorkflowId = result.WorkflowId;
            item.Status = result.Status;
            item.StatusColor = result.Status switch
            {
                "COMPLETED" => "#4CAF50",
                "FAILED" => "#F44336",
                _ => "#FFC107"
            };
        }
    }

    public class WorkflowItem
    {
        public string WorkflowId { get; set; } = string.Empty;
        public string WorkflowType { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public string StatusColor { get; set; } = "#9E9E9E";
        public double Progress { get; set; }
    }

    public class EventItem
    {
        public string Message { get; set; } = string.Empty;
        public string Module { get; set; } = string.Empty;
        public string Severity { get; set; } = string.Empty;
        public string SeverityColor { get; set; } = "#9E9E9E";
        public DateTime Timestamp { get; set; }
    }
}
