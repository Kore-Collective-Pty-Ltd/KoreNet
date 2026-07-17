using System.Collections.ObjectModel;
using System.ComponentModel;
using System.Runtime.CompilerServices;
using System.Windows.Input;
using SentinelMobileApp.Services;

namespace SentinelMobileApp.ViewModels;

public class MonitorsViewModel : INotifyPropertyChanged
{
    private readonly IMonitorService _monitorService;
    
    private string _selectedMode = "LiquidityMovementOversight";
    private bool _monitorEnabled = true;
    private bool _autoRecover = true;
    private bool _lickVerify = true;
    private bool _krptVerify = true;
    private int _monitoringIntervalMs = 5000;
    private int _maxRecoveryAttempts = 3;
    private bool _isLoading;
    private string _statusMessage = string.Empty;
    private bool _hasError;
    private MonitorStatusResponse? _currentStatus;

    public MonitorsViewModel(IMonitorService monitorService)
    {
        _monitorService = monitorService;
        Alerts = new ObservableCollection<MonitorAlert>();
        SelectedAlertConditions = new ObservableCollection<string>();
        
        CreateMonitorCommand = new Command(async () => await CreateMonitorAsync());
        RefreshStatusCommand = new Command(async () => await RefreshStatusAsync());
        RefreshAlertsCommand = new Command(async () => await RefreshAlertsAsync());
        AcknowledgeAlertCommand = new Command<MonitorAlert>(async (alert) => await AcknowledgeAlertAsync(alert));
        ResolveAlertCommand = new Command<MonitorAlert>(async (alert) => await ResolveAlertAsync(alert));
        
        _ = RefreshStatusAsync();
    }

    public string SelectedMode
    {
        get => _selectedMode;
        set { _selectedMode = value; OnPropertyChanged(); }
    }

    public bool MonitorEnabled
    {
        get => _monitorEnabled;
        set { _monitorEnabled = value; OnPropertyChanged(); }
    }

    public bool AutoRecover
    {
        get => _autoRecover;
        set { _autoRecover = value; OnPropertyChanged(); }
    }

    public bool LickVerify
    {
        get => _lickVerify;
        set { _lickVerify = value; OnPropertyChanged(); }
    }

    public bool KrptVerify
    {
        get => _krptVerify;
        set { _krptVerify = value; OnPropertyChanged(); }
    }

    public int MonitoringIntervalMs
    {
        get => _monitoringIntervalMs;
        set { _monitoringIntervalMs = value; OnPropertyChanged(); }
    }

    public int MaxRecoveryAttempts
    {
        get => _maxRecoveryAttempts;
        set { _maxRecoveryAttempts = value; OnPropertyChanged(); }
    }

    public bool IsLoading
    {
        get => _isLoading;
        set { _isLoading = value; OnPropertyChanged(); OnPropertyChanged(nameof(IsNotLoading)); }
    }

    public bool IsNotLoading => !IsLoading;

    public string StatusMessage
    {
        get => _statusMessage;
        set { _statusMessage = value; OnPropertyChanged(); OnPropertyChanged(nameof(HasStatusMessage)); }
    }

    public bool HasStatusMessage => !string.IsNullOrEmpty(StatusMessage);

    public bool HasError
    {
        get => _hasError;
        set { _hasError = value; OnPropertyChanged(); }
    }

    public MonitorStatusResponse? CurrentStatus
    {
        get => _currentStatus;
        set { _currentStatus = value; OnPropertyChanged(); OnPropertyChanged(nameof(HasCurrentStatus)); }
    }

    public bool HasCurrentStatus => CurrentStatus != null;

    public ObservableCollection<MonitorAlert> Alerts { get; }
    public ObservableCollection<string> SelectedAlertConditions { get; }

    public bool HasAlerts => Alerts.Count > 0;

    public List<string> MonitorModes { get; } = new()
    {
        "LiquidityMovementOversight",
        "SettlementOversight",
        "ComplianceOversight",
        "FullSystemOversight",
        "ReadOnlySweep",
        "ActiveIntervention"
    };

    public List<string> AlertConditions { get; } = new()
    {
        "AUTH_CHAIN_STALE",
        "MIRROR_DRIFT_DETECTED",
        "DOWNSTREAM_NO_ACK",
        "POSTING_QUEUE_STALL",
        "LICK_VERIFY_FAILED",
        "KRPT_VERIFY_FAILED",
        "VAULT_BALANCE_MISMATCH",
        "SETTLEMENT_TIMEOUT",
        "COMPLIANCE_FAILURE",
        "MULTISIG_THRESHOLD_NOT_MET",
        "ULL_BROADCAST_FAILURE",
        "LEDGER_RECONCILIATION_MISMATCH"
    };

    public ICommand CreateMonitorCommand { get; }
    public ICommand RefreshStatusCommand { get; }
    public ICommand RefreshAlertsCommand { get; }
    public ICommand AcknowledgeAlertCommand { get; }
    public ICommand ResolveAlertCommand { get; }

    private async Task CreateMonitorAsync()
    {
        IsLoading = true;
        HasError = false;
        StatusMessage = string.Empty;

        try
        {
            var request = new MonitorConfigRequest
            {
                Mode = SelectedMode,
                Monitor = MonitorEnabled,
                AutoRecover = AutoRecover,
                LICKVerify = LickVerify,
                KRPTVerify = KrptVerify,
                AlertOn = SelectedAlertConditions.ToList(),
                MonitoringIntervalMs = MonitoringIntervalMs,
                MaxRecoveryAttempts = MaxRecoveryAttempts
            };

            var result = await _monitorService.CreateMonitorConfigAsync(request);
            
            if (result.Success)
            {
                StatusMessage = "Monitor configuration created successfully!";
                HasError = false;
                await RefreshStatusAsync();
            }
            else
            {
                StatusMessage = result.Message;
                HasError = true;
            }
        }
        catch (Exception ex)
        {
            StatusMessage = $"Error: {ex.Message}";
            HasError = true;
        }
        finally
        {
            IsLoading = false;
        }
    }

    private async Task RefreshStatusAsync()
    {
        IsLoading = true;
        
        try
        {
            CurrentStatus = await _monitorService.GetStatusAsync();
            await RefreshAlertsAsync();
        }
        catch (Exception ex)
        {
            StatusMessage = $"Error refreshing status: {ex.Message}";
            HasError = true;
        }
        finally
        {
            IsLoading = false;
        }
    }

    private async Task RefreshAlertsAsync()
    {
        try
        {
            var alerts = await _monitorService.GetAlertsAsync();
            Alerts.Clear();
            foreach (var alert in alerts)
            {
                Alerts.Add(alert);
            }
            OnPropertyChanged(nameof(HasAlerts));
        }
        catch (Exception ex)
        {
            StatusMessage = $"Error refreshing alerts: {ex.Message}";
            HasError = true;
        }
    }

    private async Task AcknowledgeAlertAsync(MonitorAlert? alert)
    {
        if (alert == null) return;

        IsLoading = true;
        try
        {
            var success = await _monitorService.AcknowledgeAlertAsync(alert.AlertId, "Mobile User");
            if (success)
            {
                StatusMessage = "Alert acknowledged successfully";
                HasError = false;
                await RefreshAlertsAsync();
            }
            else
            {
                StatusMessage = "Failed to acknowledge alert";
                HasError = true;
            }
        }
        catch (Exception ex)
        {
            StatusMessage = $"Error: {ex.Message}";
            HasError = true;
        }
        finally
        {
            IsLoading = false;
        }
    }

    private async Task ResolveAlertAsync(MonitorAlert? alert)
    {
        if (alert == null) return;

        IsLoading = true;
        try
        {
            var success = await _monitorService.ResolveAlertAsync(alert.AlertId, "Mobile User");
            if (success)
            {
                StatusMessage = "Alert resolved successfully";
                HasError = false;
                await RefreshAlertsAsync();
            }
            else
            {
                StatusMessage = "Failed to resolve alert";
                HasError = true;
            }
        }
        catch (Exception ex)
        {
            StatusMessage = $"Error: {ex.Message}";
            HasError = true;
        }
        finally
        {
            IsLoading = false;
        }
    }

    public event PropertyChangedEventHandler? PropertyChanged;

    protected virtual void OnPropertyChanged([CallerMemberName] string? propertyName = null)
    {
        PropertyChanged?.Invoke(this, new PropertyChangedEventArgs(propertyName));
    }
}
