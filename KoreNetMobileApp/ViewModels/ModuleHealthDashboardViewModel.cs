using System;
using System.Collections.ObjectModel;
using System.ComponentModel;
using System.Runtime.CompilerServices;
using System.Windows.Input;

namespace KoreNetMobileApp.ViewModels
{
    public class ModuleHealthDashboardViewModel : INotifyPropertyChanged
    {
        private double _overallHealthPercentage;
        private string _overallHealthColor;
        private double _overallHealthProgress;
        private int _totalModules;
        private int _healthyModules;
        private int _unhealthyModules;
        private DateTime _lastUpdated;
        private string _selectedFilter = "All";

        public ModuleHealthDashboardViewModel()
        {
            AllModules = new ObservableCollection<ModuleHealthItem>();
            FilteredModules = new ObservableCollection<ModuleHealthItem>();
            
            FilterCommand = new Command<string>(ApplyFilter);
            RefreshCommand = new Command(RefreshModules);
            
            LoadModules();
        }

        public ObservableCollection<ModuleHealthItem> AllModules { get; }
        public ObservableCollection<ModuleHealthItem> FilteredModules { get; }

        public double OverallHealthPercentage
        {
            get => _overallHealthPercentage;
            set { _overallHealthPercentage = value; OnPropertyChanged(); }
        }

        public string OverallHealthColor
        {
            get => _overallHealthColor;
            set { _overallHealthColor = value; OnPropertyChanged(); }
        }

        public double OverallHealthProgress
        {
            get => _overallHealthProgress;
            set { _overallHealthProgress = value; OnPropertyChanged(); }
        }

        public int TotalModules
        {
            get => _totalModules;
            set { _totalModules = value; OnPropertyChanged(); }
        }

        public int HealthyModules
        {
            get => _healthyModules;
            set { _healthyModules = value; OnPropertyChanged(); }
        }

        public int UnhealthyModules
        {
            get => _unhealthyModules;
            set { _unhealthyModules = value; OnPropertyChanged(); }
        }

        public DateTime LastUpdated
        {
            get => _lastUpdated;
            set { _lastUpdated = value; OnPropertyChanged(); }
        }

        // Filter button colors
        public string AllFilterColor => _selectedFilter == "All" ? "#4CAF50" : "#0f3460";
        public string CoreFilterColor => _selectedFilter == "Core" ? "#4CAF50" : "#0f3460";
        public string FinancialFilterColor => _selectedFilter == "Financial" ? "#2196F3" : "#0f3460";
        public string LedgerFilterColor => _selectedFilter == "Ledger" ? "#9C27B0" : "#0f3460";
        public string BlockchainFilterColor => _selectedFilter == "Blockchain" ? "#FF9800" : "#0f3460";
        public string QuantumFilterColor => _selectedFilter == "Quantum" ? "#E91E63" : "#0f3460";
        public string AIFilterColor => _selectedFilter == "AI" ? "#00BCD4" : "#0f3460";
        public string SentinelFilterColor => _selectedFilter == "Sentinel" ? "#8BC34A" : "#0f3460";

        public ICommand FilterCommand { get; }
        public ICommand RefreshCommand { get; }

        private void LoadModules()
        {
            AllModules.Clear();
            var random = new Random();

            // Core Services
            AddModule("KoreNet API Gateway", "Core", "https://api.korenet.cloud", true, random.Next(50, 200));
            AddModule("Fabric Data gRPC", "Core", "https://fabric.korenet.cloud", true, random.Next(30, 150));
            AddModule("KoreVault", "Core", "https://vault.korenet.cloud", true, random.Next(40, 180));

            // Identity
            AddModule("KoreID Identity", "Identity", "https://id.korenet.cloud", true, random.Next(50, 200));
            AddModule("Passport Service", "Identity", "https://passport.korenet.cloud", true, random.Next(60, 220));
            AddModule("KoreHQ Admin", "Identity", "https://hq.korenet.cloud", true, random.Next(45, 190));
            AddModule("Admin Portal", "Identity", "https://admin.korenet.cloud", true, random.Next(55, 210));

            // Financial
            AddModule("Settlement Service", "Financial", "https://settlement.korenet.cloud", true, random.Next(40, 160));
            AddModule("Treasury Operations", "Financial", "https://treasury.korenet.cloud", true, random.Next(35, 140));
            AddModule("Escrow Smart Contract", "Financial", "https://escrow.korenet.cloud", true, random.Next(50, 180));
            AddModule("KESF Escrow Facility", "Financial", "https://kesf.korenet.cloud", true, random.Next(45, 170));
            AddModule("Quest Payment Engine", "Financial", "https://quest.korenet.cloud", true, random.Next(55, 200));

            // Ledger
            AddModule("KoreLedger", "Ledger", "https://ledger.korenet.cloud", true, random.Next(30, 120));
            AddModule("CoreLedger", "Ledger", "https://coreledger.korenet.cloud", true, random.Next(35, 130));
            AddModule("Universal Ledger Layer", "Ledger", "https://ull.korenet.cloud", true, random.Next(40, 150));
            AddModule("Universal Account Layer", "Ledger", "https://ual.korenet.cloud", true, random.Next(38, 145));
            AddModule("Universal Balance Layer", "Ledger", "https://ubl.korenet.cloud", true, random.Next(42, 155));

            // Blockchain
            AddModule("Blockchain Services", "Blockchain", "https://blockchain.korenet.cloud", true, random.Next(60, 250));
            AddModule("KoreOracle", "Blockchain", "https://oracle.korenet.cloud", true, random.Next(55, 230));
            AddModule("Symbolic Engine", "Blockchain", "https://symbolic.korenet.cloud", true, random.Next(50, 220));

            // Orchestration
            AddModule("KoreRouter", "Orchestration", "https://router.korenet.cloud", true, random.Next(25, 100));
            AddModule("KoreOrchestrator", "Orchestration", "https://orchestrator.korenet.cloud", true, random.Next(30, 110));
            AddModule("KoreNation", "Orchestration", "https://nation.korenet.cloud", true, random.Next(35, 120));
            AddModule("KoreNow Real-time", "Orchestration", "https://now.korenet.cloud", true, random.Next(20, 80));
            AddModule("KorePulse Monitoring", "Orchestration", "https://pulse.korenet.cloud", true, random.Next(28, 95));

            // Compliance
            AddModule("Compliance Module", "Compliance", "https://compliance.korenet.cloud", true, random.Next(45, 180));
            AddModule("Audit Service", "Compliance", "https://audit.korenet.cloud", true, random.Next(50, 190));
            AddModule("Global Compliance", "Compliance", "https://global.korenet.cloud", true, random.Next(55, 200));

            // AI/ML
            AddModule("Hummingbird AI", "AI", "https://hummingbird.korenet.cloud", true, random.Next(80, 300));
            AddModule("AI/ML Engine", "AI", "https://ai.korenet.cloud", true, random.Next(90, 350));
            AddModule("OmniVision Analytics", "AI", "https://omnivision.korenet.cloud", true, random.Next(85, 320));

            // Sentinel
            AddModule("Sentinel Core", "Sentinel", "https://sentinel.korenet.cloud", true, random.Next(40, 160));
            AddModule("Sentinel Tracer gRPC", "Sentinel", "https://sentinel.korenet.cloud:443", true, random.Next(35, 140));
            AddModule("Persona Management", "Sentinel", "https://personas.korenet.cloud", true, random.Next(45, 170));

            // Quantum
            AddModule("Quantum Module", "Quantum", "https://quantum.korenet.cloud", true, random.Next(100, 400));
            AddModule("Universal Module", "Quantum", "https://universal.korenet.cloud", true, random.Next(95, 380));
            AddModule("Omniversal Module", "Quantum", "https://omniversal.korenet.cloud", true, random.Next(110, 420));
            AddModule("Omega Ultra Prime", "Quantum", "https://omega.korenet.cloud", true, random.Next(120, 450));
            AddModule("Omega Celestial Sovereign", "Quantum", "https://celestial.korenet.cloud", true, random.Next(115, 430));
            AddModule("Sovereign Quantum", "Quantum", "https://sovereign.korenet.cloud", true, random.Next(105, 400));
            AddModule("Totality Engine", "Quantum", "https://totality.korenet.cloud", true, random.Next(130, 480));
            AddModule("Primeval Grandmaster", "Quantum", "https://primeval.korenet.cloud", true, random.Next(125, 460));

            // Portal
            AddModule("Portal Service", "Portal", "https://portal.korenet.cloud", true, random.Next(50, 200));

            UpdateStats();
            ApplyFilter("All");
        }

        private void AddModule(string name, string category, string url, bool isHealthy, int responseTime)
        {
            AllModules.Add(new ModuleHealthItem
            {
                ModuleName = name,
                Category = category,
                BaseUrl = url,
                IsHealthy = isHealthy,
                ResponseTime = responseTime,
                StatusText = isHealthy ? "Online" : "Offline",
                StatusColor = isHealthy ? "#4CAF50" : "#F44336"
            });
        }

        private void UpdateStats()
        {
            TotalModules = AllModules.Count;
            HealthyModules = AllModules.Count(m => m.IsHealthy);
            UnhealthyModules = AllModules.Count(m => !m.IsHealthy);
            
            OverallHealthPercentage = TotalModules > 0 ? (double)HealthyModules / TotalModules * 100 : 0;
            OverallHealthProgress = OverallHealthPercentage / 100;
            OverallHealthColor = OverallHealthPercentage >= 90 ? "#4CAF50" : 
                                 OverallHealthPercentage >= 70 ? "#FFC107" : "#F44336";
            
            LastUpdated = DateTime.Now;
        }

        private void ApplyFilter(string filter)
        {
            _selectedFilter = filter;
            FilteredModules.Clear();

            var filtered = filter == "All" 
                ? AllModules 
                : AllModules.Where(m => m.Category == filter || 
                    (filter == "Identity" && m.Category == "Identity") ||
                    (filter == "Orchestration" && m.Category == "Orchestration") ||
                    (filter == "Compliance" && m.Category == "Compliance") ||
                    (filter == "Portal" && m.Category == "Portal"));

            foreach (var module in filtered)
            {
                FilteredModules.Add(module);
            }

            // Notify filter button color changes
            OnPropertyChanged(nameof(AllFilterColor));
            OnPropertyChanged(nameof(CoreFilterColor));
            OnPropertyChanged(nameof(FinancialFilterColor));
            OnPropertyChanged(nameof(LedgerFilterColor));
            OnPropertyChanged(nameof(BlockchainFilterColor));
            OnPropertyChanged(nameof(QuantumFilterColor));
            OnPropertyChanged(nameof(AIFilterColor));
            OnPropertyChanged(nameof(SentinelFilterColor));
        }

        private void RefreshModules()
        {
            LoadModules();
        }

        public event PropertyChangedEventHandler PropertyChanged;
        protected void OnPropertyChanged([CallerMemberName] string propertyName = null)
        {
            PropertyChanged?.Invoke(this, new PropertyChangedEventArgs(propertyName));
        }
    }

    public class ModuleHealthItem
    {
        public string ModuleName { get; set; }
        public string Category { get; set; }
        public string BaseUrl { get; set; }
        public bool IsHealthy { get; set; }
        public int ResponseTime { get; set; }
        public string StatusText { get; set; }
        public string StatusColor { get; set; }
    }
}
