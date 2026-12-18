using System.Collections.ObjectModel;
using CommunityToolkit.Mvvm.ComponentModel;
using CommunityToolkit.Mvvm.Input;
using KoreNetMobileApp.Services;

namespace KoreNetMobileApp.ViewModels
{
    /// <summary>
    /// Ledger synchronisation and transaction tracing. The previous version
    /// rendered invented quantum coherence figures, hardcoded block heights,
    /// fabricated "fund flow VERIFIED" trace output and a sync button that set
    /// everything to 100%. All of that was fabricated operational state and has
    /// been removed. This view now shows real observability data or an explicit
    /// "Unavailable" state — there is no simulated green anywhere.
    /// </summary>
    public partial class QuantumLedgerViewModel : ObservableObject
    {
        private readonly OmniViewService _omniView;

        public QuantumLedgerViewModel(OmniViewService omniView)
        {
            _omniView = omniView;
            LedgerStatuses = new ObservableCollection<LedgerStatusItem>();
            QuantumProofs = new ObservableCollection<string>();
            TraceLevels = new ObservableCollection<string>
            {
                "Level 1 - Surface", "Level 2 - Shallow", "Level 3 - Deep Ledger",
                "Level 4 - Deep Downstream", "Level 5 - Hummingbird", "Level 6 - SniffSniff"
            };
            SelectedTraceLevel = TraceLevels[2];

            // No authoritative quantum-state feed exists: these read as
            // Unavailable rather than invented values.
            QuantumCoherence = double.NaN;
            EntanglementStrength = double.NaN;
            SovereignQuantumStatus = "UNAVAILABLE";
            OmegaCelestialStatus = "UNAVAILABLE";
            TotalityEngineStatus = "UNAVAILABLE";
            PrimevalStatus = "UNAVAILABLE";
            SyncPercentage = 0;
            SyncProgress = 0;
        }

        public ObservableCollection<LedgerStatusItem> LedgerStatuses { get; }
        public ObservableCollection<string> QuantumProofs { get; }
        public ObservableCollection<string> TraceLevels { get; }

        [ObservableProperty] private double _quantumCoherence;
        [ObservableProperty] private double _entanglementStrength;
        [ObservableProperty] private double _syncPercentage;
        [ObservableProperty] private double _syncProgress;
        [ObservableProperty] private string _sovereignQuantumStatus = string.Empty;
        [ObservableProperty] private string _omegaCelestialStatus = string.Empty;
        [ObservableProperty] private string _totalityEngineStatus = string.Empty;
        [ObservableProperty] private string _primevalStatus = string.Empty;
        [ObservableProperty] private string _transactionIdToTrace = string.Empty;
        [ObservableProperty] private string _selectedTraceLevel = string.Empty;
        [ObservableProperty] private bool _hasTraceResults;
        [ObservableProperty] private string _traceStatus = string.Empty;
        [ObservableProperty] private string _traceStatusColor = "#9E9E9E";
        [ObservableProperty] private string _traceDetails = string.Empty;
        [ObservableProperty] private bool _isBusy;

        [RelayCommand]
        private async Task LoadData()
        {
            if (IsBusy) return;
            IsBusy = true;
            try
            {
                var ledger = await _omniView.GetLedgerStatusAsync();
                LedgerStatuses.Clear();

                if (ledger is null)
                {
                    // Honest empty state: observability backend unreachable.
                    LedgerStatuses.Add(new LedgerStatusItem
                    {
                        LayerName = "Ledger observability",
                        IsOnline = false,
                        LastSyncTime = null,
                        StatusColor = "#9E9E9E"
                    });
                    SyncPercentage = 0;
                    SyncProgress = 0;
                }
                else
                {
                    AddLayer(ledger.ULLStatus, "Universal Ledger Layer (ULL)");
                    AddLayer(ledger.UALStatus, "Universal Account Layer (UAL)");
                    AddLayer(ledger.UBLStatus, "Universal Balance Layer (UBL)");
                    AddLayer(ledger.KoreLedgerStatus, "KoreLedger");
                    AddLayer(ledger.CoreLedgerStatus, "CoreLedger");

                    if (ledger.SyncPercentage is { } pct)
                    {
                        SyncPercentage = pct;
                        SyncProgress = pct / 100.0;
                    }
                }

                QuantumProofs.Clear();
            }
            finally
            {
                IsBusy = false;
            }

            void AddLayer(LedgerLayerStatus? layer, string fallbackName)
            {
                if (layer is null)
                {
                    LedgerStatuses.Add(new LedgerStatusItem
                    {
                        LayerName = fallbackName,
                        IsOnline = false,
                        LastSyncTime = null,
                        StatusColor = "#9E9E9E"
                    });
                    return;
                }

                LedgerStatuses.Add(new LedgerStatusItem
                {
                    LayerName = layer.LayerName ?? fallbackName,
                    IsOnline = layer.IsOnline,
                    BlockHeight = layer.BlockHeight,
                    PendingTransactions = layer.PendingTransactions,
                    LastSyncTime = layer.LastSyncTime,
                    StatusColor = layer.IsOnline ? "#4CAF50" : "#F44336"
                });
            }
        }

        [RelayCommand]
        private async Task ExecuteTrace()
        {
            if (string.IsNullOrWhiteSpace(TransactionIdToTrace))
            {
                TraceStatus = "Enter a Transaction ID or UETR";
                TraceStatusColor = "#F44336";
                HasTraceResults = true;
                return;
            }

            IsBusy = true;
            try
            {
                var trace = await _omniView.GetTransactionTraceAsync(TransactionIdToTrace.Trim());

                if (trace.Status == "UNAVAILABLE" || trace.TraceLevels is null)
                {
                    TraceStatus = "Trace unavailable";
                    TraceStatusColor = "#9E9E9E";
                    TraceDetails = $"Transaction: {TransactionIdToTrace}\n" +
                                   "The observability service could not return a trace.\n" +
                                   (trace.Error ?? "The transaction may not exist, or tracing is offline.");
                }
                else
                {
                    TraceStatus = $"Trace result — {trace.Status}";
                    TraceStatusColor = trace.Status == "TRACED" ? "#4CAF50" : "#FFC107";
                    var lines = trace.TraceLevels
                        .Select(l => $"Level {l.Level} {l.LevelName}: {l.Status}");
                    TraceDetails = $"Transaction: {trace.TransactionId}\n" + string.Join("\n", lines);
                }
                HasTraceResults = true;
            }
            finally
            {
                IsBusy = false;
            }
        }

        /// <summary>
        /// Refresh view from the backend. There is deliberately no client-side
        /// "sync" action — synchronisation is a backend operation; this button
        /// only re-reads observed state.
        /// </summary>
        [RelayCommand]
        private Task SyncAllLedgers() => LoadData();
    }

    public class LedgerStatusItem
    {
        public string LayerName { get; set; } = string.Empty;
        public bool IsOnline { get; set; }
        public long? BlockHeight { get; set; }
        public int? PendingTransactions { get; set; }
        public DateTime? LastSyncTime { get; set; }
        public string StatusColor { get; set; } = "#9E9E9E";
    }
}
