using System;
using System.Collections.ObjectModel;
using System.ComponentModel;
using System.Runtime.CompilerServices;
using System.Windows.Input;
using KoreNetMobileApp.Services;

namespace KoreNetMobileApp.ViewModels
{
    public class OrchestrationDashboardViewModel : INotifyPropertyChanged
    {
        private DateTime _lastUpdated;
        private int _coreModulesOnline;
        private int _financialModulesOnline;
        private int _ledgerModulesOnline;
        private int _blockchainModulesOnline;
        private int _quantumModulesOnline;
        private int _aiModulesOnline;
        private int _sentinelModulesOnline;
        private int _identityModulesOnline;

        public OrchestrationDashboardViewModel()
        {
            ActiveWorkflows = new ObservableCollection<WorkflowItem>();
            RecentEvents = new ObservableCollection<EventItem>();
            
            ExecuteWorkflowCommand = new Command<string>(ExecuteWorkflow);
            RefreshEventsCommand = new Command(RefreshEvents);
            RefreshAllCommand = new Command(RefreshAll);
            
            LoadInitialData();
        }

        public ObservableCollection<WorkflowItem> ActiveWorkflows { get; }
        public ObservableCollection<EventItem> RecentEvents { get; }

        public DateTime LastUpdated
        {
            get => _lastUpdated;
            set { _lastUpdated = value; OnPropertyChanged(); }
        }

        public int CoreModulesOnline
        {
            get => _coreModulesOnline;
            set { _coreModulesOnline = value; OnPropertyChanged(); }
        }

        public int FinancialModulesOnline
        {
            get => _financialModulesOnline;
            set { _financialModulesOnline = value; OnPropertyChanged(); }
        }

        public int LedgerModulesOnline
        {
            get => _ledgerModulesOnline;
            set { _ledgerModulesOnline = value; OnPropertyChanged(); }
        }

        public int BlockchainModulesOnline
        {
            get => _blockchainModulesOnline;
            set { _blockchainModulesOnline = value; OnPropertyChanged(); }
        }

        public int QuantumModulesOnline
        {
            get => _quantumModulesOnline;
            set { _quantumModulesOnline = value; OnPropertyChanged(); }
        }

        public int AIModulesOnline
        {
            get => _aiModulesOnline;
            set { _aiModulesOnline = value; OnPropertyChanged(); }
        }

        public int SentinelModulesOnline
        {
            get => _sentinelModulesOnline;
            set { _sentinelModulesOnline = value; OnPropertyChanged(); }
        }

        public int IdentityModulesOnline
        {
            get => _identityModulesOnline;
            set { _identityModulesOnline = value; OnPropertyChanged(); }
        }

        public ICommand ExecuteWorkflowCommand { get; }
        public ICommand RefreshEventsCommand { get; }
        public ICommand RefreshAllCommand { get; }

        private void LoadInitialData()
        {
            LastUpdated = DateTime.Now;
            
            // Set module counts
            CoreModulesOnline = 3;
            FinancialModulesOnline = 5;
            LedgerModulesOnline = 5;
            BlockchainModulesOnline = 3;
            QuantumModulesOnline = 8;
            AIModulesOnline = 3;
            SentinelModulesOnline = 3;
            IdentityModulesOnline = 4;

            // Add sample active workflows
            ActiveWorkflows.Add(new WorkflowItem
            {
                WorkflowId = Guid.NewGuid().ToString().Substring(0, 8),
                WorkflowType = "Vault Transfer",
                Status = "IN_PROGRESS",
                StatusColor = "#FFC107",
                Progress = 0.65
            });

            ActiveWorkflows.Add(new WorkflowItem
            {
                WorkflowId = Guid.NewGuid().ToString().Substring(0, 8),
                WorkflowType = "Settlement Process",
                Status = "PENDING",
                StatusColor = "#2196F3",
                Progress = 0.25
            });

            // Add sample events
            RefreshEvents();
        }

        private void ExecuteWorkflow(string workflowType)
        {
            var workflow = new WorkflowItem
            {
                WorkflowId = Guid.NewGuid().ToString().Substring(0, 8),
                WorkflowType = workflowType,
                Status = "INITIATED",
                StatusColor = "#4CAF50",
                Progress = 0.1
            };
            
            ActiveWorkflows.Insert(0, workflow);
            
            RecentEvents.Insert(0, new EventItem
            {
                Message = $"Workflow {workflowType} initiated",
                Module = "KoreOrchestrator",
                Severity = "INFO",
                SeverityColor = "#4CAF50",
                Timestamp = DateTime.Now
            });
        }

        private void RefreshEvents()
        {
            RecentEvents.Clear();
            
            var events = new[]
            {
                ("Vault transfer completed successfully", "KoreVault", "SUCCESS", "#4CAF50"),
                ("Settlement broadcast to ULL", "Settlement", "INFO", "#2196F3"),
                ("Compliance check passed", "Compliance", "SUCCESS", "#4CAF50"),
                ("Oracle data synchronized", "KoreOracle", "INFO", "#2196F3"),
                ("Quantum state verified", "Quantum", "INFO", "#9C27B0"),
                ("Blockchain transaction confirmed", "Blockchain", "SUCCESS", "#4CAF50"),
                ("Hummingbird analysis complete", "Hummingbird", "INFO", "#00BCD4"),
                ("KoreID authentication successful", "KoreID", "SUCCESS", "#4CAF50"),
                ("Treasury operation executed", "Treasury", "INFO", "#FF9800"),
                ("Escrow contract deployed", "Escrow", "SUCCESS", "#4CAF50")
            };

            var random = new Random();
            foreach (var (message, module, severity, color) in events)
            {
                RecentEvents.Add(new EventItem
                {
                    Message = message,
                    Module = module,
                    Severity = severity,
                    SeverityColor = color,
                    Timestamp = DateTime.Now.AddMinutes(-random.Next(60))
                });
            }
        }

        private void RefreshAll()
        {
            LastUpdated = DateTime.Now;
            RefreshEvents();
        }

        public event PropertyChangedEventHandler PropertyChanged;
        protected void OnPropertyChanged([CallerMemberName] string propertyName = null)
        {
            PropertyChanged?.Invoke(this, new PropertyChangedEventArgs(propertyName));
        }
    }

    public class WorkflowItem
    {
        public string WorkflowId { get; set; }
        public string WorkflowType { get; set; }
        public string Status { get; set; }
        public string StatusColor { get; set; }
        public double Progress { get; set; }
    }

    public class EventItem
    {
        public string Message { get; set; }
        public string Module { get; set; }
        public string Severity { get; set; }
        public string SeverityColor { get; set; }
        public DateTime Timestamp { get; set; }
    }
}
