using System.Collections.ObjectModel;
using CommunityToolkit.Mvvm.ComponentModel;
using CommunityToolkit.Mvvm.Input;
using KoreNetMobileApp.Services;

namespace KoreNetMobileApp.ViewModels
{
    /// <summary>
    /// Module health from REAL probes via EcosystemGatewayService — the previous
    /// implementation hardcoded every module "Online" with random response
    /// times, which is a false-green operations view and has been removed.
    /// Unreachable modules show as Unknown, never as healthy.
    /// </summary>
    public partial class ModuleHealthDashboardViewModel : ObservableObject
    {
        private readonly EcosystemGatewayService _gateway;
        private string _selectedFilter = "All";

        public ModuleHealthDashboardViewModel(EcosystemGatewayService gateway)
        {
            _gateway = gateway;
            AllModules = new ObservableCollection<ModuleHealthItem>();
            FilteredModules = new ObservableCollection<ModuleHealthItem>();
        }

        public ObservableCollection<ModuleHealthItem> AllModules { get; }
        public ObservableCollection<ModuleHealthItem> FilteredModules { get; }

        [ObservableProperty] private double _overallHealthPercentage;
        [ObservableProperty] private string _overallHealthColor = "#9E9E9E";
        [ObservableProperty] private double _overallHealthProgress;
        [ObservableProperty] private int _totalModules;
        [ObservableProperty] private int _healthyModules;
        [ObservableProperty] private int _unhealthyModules;
        [ObservableProperty] private int _unknownModules;
        [ObservableProperty] private bool _isBusy;
        [ObservableProperty] private DateTime _lastUpdated;

        public string AllFilterColor => _selectedFilter == "All" ? "#4CAF50" : "#0f3460";
        public string CoreFilterColor => _selectedFilter == "Core" ? "#4CAF50" : "#0f3460";
        public string IdentityFilterColor => _selectedFilter == "Identity" ? "#2196F3" : "#0f3460";
        public string FinancialFilterColor => _selectedFilter == "Financial" ? "#2196F3" : "#0f3460";
        public string LedgerFilterColor => _selectedFilter == "Ledger" ? "#9C27B0" : "#0f3460";
        public string BlockchainFilterColor => _selectedFilter == "Blockchain" ? "#FF9800" : "#0f3460";
        public string QuantumFilterColor => _selectedFilter == "Quantum" ? "#E91E63" : "#0f3460";
        public string AIFilterColor => _selectedFilter == "AI" ? "#00BCD4" : "#0f3460";
        public string SentinelFilterColor => _selectedFilter == "Sentinel" ? "#8BC34A" : "#0f3460";
        public string OrchestrationFilterColor => _selectedFilter == "Orchestration" ? "#00BCD4" : "#0f3460";
        public string ComplianceFilterColor => _selectedFilter == "Compliance" ? "#8BC34A" : "#0f3460";

        [RelayCommand]
        private async Task Refresh()
        {
            if (IsBusy) return;
            IsBusy = true;
            try
            {
                var report = await _gateway.GetEcosystemHealthAsync();

                AllModules.Clear();
                foreach (var m in report.ModuleStatuses)
                {
                    AllModules.Add(new ModuleHealthItem
                    {
                        ModuleName = m.ModuleName,
                        Category = m.Category,
                        BaseUrl = m.BaseUrl,
                        State = m.State,
                        ResponseTime = m.ResponseTimeMs,
                        StatusText = m.State switch
                        {
                            HealthState.Healthy => "Healthy",
                            HealthState.Degraded => "Degraded",
                            HealthState.Unhealthy => "Unhealthy",
                            _ => "Unknown"
                        },
                        StatusColor = m.State switch
                        {
                            HealthState.Healthy => "#4CAF50",
                            HealthState.Degraded => "#FFC107",
                            HealthState.Unhealthy => "#F44336",
                            _ => "#9E9E9E"
                        }
                    });
                }

                TotalModules = report.TotalModules;
                HealthyModules = report.HealthyModules;
                UnhealthyModules = report.UnhealthyModules;
                UnknownModules = report.UnknownModules;
                OverallHealthPercentage = report.OverallHealth;
                OverallHealthProgress = OverallHealthPercentage / 100;
                OverallHealthColor = UnknownModules == TotalModules ? "#9E9E9E"
                    : OverallHealthPercentage >= 90 ? "#4CAF50"
                    : OverallHealthPercentage >= 70 ? "#FFC107" : "#F44336";
                LastUpdated = DateTime.Now;

                ApplyFilter(_selectedFilter);
            }
            finally
            {
                IsBusy = false;
            }
        }

        [RelayCommand]
        private void Filter(string filter) => ApplyFilter(filter);

        private void ApplyFilter(string filter)
        {
            _selectedFilter = filter;
            FilteredModules.Clear();
            var filtered = filter == "All" ? AllModules : AllModules.Where(m => m.Category == filter);
            foreach (var module in filtered) FilteredModules.Add(module);

            OnPropertyChanged(nameof(AllFilterColor));
            OnPropertyChanged(nameof(CoreFilterColor));
            OnPropertyChanged(nameof(IdentityFilterColor));
            OnPropertyChanged(nameof(FinancialFilterColor));
            OnPropertyChanged(nameof(LedgerFilterColor));
            OnPropertyChanged(nameof(BlockchainFilterColor));
            OnPropertyChanged(nameof(QuantumFilterColor));
            OnPropertyChanged(nameof(AIFilterColor));
            OnPropertyChanged(nameof(SentinelFilterColor));
            OnPropertyChanged(nameof(OrchestrationFilterColor));
            OnPropertyChanged(nameof(ComplianceFilterColor));
        }
    }

    public class ModuleHealthItem
    {
        public string ModuleName { get; set; } = string.Empty;
        public string Category { get; set; } = string.Empty;
        public string BaseUrl { get; set; } = string.Empty;
        public HealthState State { get; set; } = HealthState.Unknown;
        public long ResponseTime { get; set; }
        public string StatusText { get; set; } = "Unknown";
        public string StatusColor { get; set; } = "#9E9E9E";
    }
}
