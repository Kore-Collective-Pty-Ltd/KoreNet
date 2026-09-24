using System.ComponentModel;
using System.Runtime.CompilerServices;
using KoreNet.Companion.Core;

namespace KoreNet.Companion;

/// <summary>Drives the mission-control page from the offline-first CompanionService.</summary>
public sealed class MainViewModel : INotifyPropertyChanged
{
    private readonly CompanionService _service;

    public MainViewModel(CompanionService service)
    {
        _service = service;
        RefreshCommand = new RelayCommand(RefreshAsync);
    }

    public event PropertyChangedEventHandler? PropertyChanged;

    public RelayCommand RefreshCommand { get; }

    private string _posture = "…";
    public string PostureText
    {
        get => _posture;
        private set => Set(ref _posture, value);
    }

    private Color _postureColor = Color.FromArgb("#57606A");
    public Color PostureColor
    {
        get => _postureColor;
        private set => Set(ref _postureColor, value);
    }

    private string _postureLabel = "Connecting to KoreNet Prime…";
    public string PostureLabel
    {
        get => _postureLabel;
        private set => Set(ref _postureLabel, value);
    }

    private string _fleetLine = "";
    public string FleetLine
    {
        get => _fleetLine;
        private set => Set(ref _fleetLine, value);
    }

    private string _threatLine = "";
    public string ThreatLine
    {
        get => _threatLine;
        private set => Set(ref _threatLine, value);
    }

    private string _complianceLine = "";
    public string ComplianceLine
    {
        get => _complianceLine;
        private set => Set(ref _complianceLine, value);
    }

    private string _riskLine = "";
    public string RiskLine
    {
        get => _riskLine;
        private set => Set(ref _riskLine, value);
    }

    private bool _isStale;
    public bool IsStale
    {
        get => _isStale;
        private set => Set(ref _isStale, value);
    }

    private string _statusMessage = "";
    public string StatusMessage
    {
        get => _statusMessage;
        private set => Set(ref _statusMessage, value);
    }

    public async Task RefreshAsync()
    {
        try
        {
            var snap = await _service.RefreshAsync();
            var ov = snap.Overview;
            PostureText = snap.Posture.ToString().ToUpperInvariant();
            PostureColor = Color.FromArgb(PostureMap.Color(snap.Posture));
            PostureLabel = PostureMap.Label(snap.Posture);
            FleetLine =
                $"{ov.Fleet.Total} agents · {(ov.Fleet.HealthyRatio * 100):0}% healthy · "
                + $"down {ov.Fleet.Counts.Down}, stale {ov.Fleet.Counts.Stale}";
            ThreatLine = $"{ov.Threats.Active} active alerts";
            ComplianceLine =
                $"{ov.Compliance.Total} checks · "
                + $"{ov.Compliance.ByStatus.GetValueOrDefault("FAIL")} failing";
            RiskLine = $"{ov.Risk.Total} risk items";
            IsStale = snap.FromCache;
            StatusMessage = snap.FromCache
                ? $"Offline — showing cached data ({snap.CacheAge?.TotalSeconds:0}s old)"
                : "Live";
        }
        catch (Exception ex)
        {
            IsStale = true;
            StatusMessage = $"Unreachable: {ex.Message}";
        }
    }

    private void Set<T>(ref T field, T value, [CallerMemberName] string? name = null)
    {
        if (Equals(field, value))
        {
            return;
        }
        field = value;
        PropertyChanged?.Invoke(this, new PropertyChangedEventArgs(name));
    }
}
