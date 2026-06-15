using System.ComponentModel;
using System.Runtime.CompilerServices;
using System.Windows.Input;
using SentinelMobileApp.Services;

namespace SentinelMobileApp.ViewModels;

public class SubmitSentinelEventViewModel : INotifyPropertyChanged
{
    private readonly ISentinelEventService _eventService;
    
    private string _operationType = "LiquidityMovement";
    private string _vaultId = string.Empty;
    private string _transactionId = string.Empty;
    private string _correlationId = string.Empty;
    private bool _requireLickVerification = true;
    private bool _requireKrptVerification = true;
    private string _contextJson = "{}";
    private bool _isLoading;
    private string _statusMessage = string.Empty;
    private bool _hasError;

    public SubmitSentinelEventViewModel(ISentinelEventService eventService)
    {
        _eventService = eventService;
        SubmitCommand = new Command(async () => await SubmitEventAsync());
        ResetCommand = new Command(ResetForm);
    }

    public string OperationType
    {
        get => _operationType;
        set { _operationType = value; OnPropertyChanged(); }
    }

    public string VaultId
    {
        get => _vaultId;
        set { _vaultId = value; OnPropertyChanged(); }
    }

    public string TransactionId
    {
        get => _transactionId;
        set { _transactionId = value; OnPropertyChanged(); }
    }

    public string CorrelationId
    {
        get => _correlationId;
        set { _correlationId = value; OnPropertyChanged(); }
    }

    public bool RequireLickVerification
    {
        get => _requireLickVerification;
        set { _requireLickVerification = value; OnPropertyChanged(); }
    }

    public bool RequireKrptVerification
    {
        get => _requireKrptVerification;
        set { _requireKrptVerification = value; OnPropertyChanged(); }
    }

    public string ContextJson
    {
        get => _contextJson;
        set { _contextJson = value; OnPropertyChanged(); }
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

    public List<string> OperationTypes { get; } = new()
    {
        "LiquidityMovement",
        "Settlement",
        "Compliance",
        "VaultOperation",
        "KeyRotation",
        "AuthorityChainUpdate",
        "MirrorSync",
        "PostingQueue",
        "RecoveryAction"
    };

    public ICommand SubmitCommand { get; }
    public ICommand ResetCommand { get; }

    private async Task SubmitEventAsync()
    {
        if (string.IsNullOrWhiteSpace(OperationType))
        {
            StatusMessage = "Operation Type is required";
            HasError = true;
            return;
        }

        Dictionary<string, object> context;
        try
        {
            context = System.Text.Json.JsonSerializer.Deserialize<Dictionary<string, object>>(ContextJson) 
                ?? new Dictionary<string, object>();
        }
        catch
        {
            StatusMessage = "Invalid JSON in Context field";
            HasError = true;
            return;
        }

        IsLoading = true;
        HasError = false;
        StatusMessage = string.Empty;

        try
        {
            var request = new SentinelEventRequest
            {
                OperationId = $"ID-{DateTime.UtcNow:yyyyMMddHHmmss}",
                OperationType = OperationType,
                VaultId = string.IsNullOrWhiteSpace(VaultId) ? null : VaultId,
                TransactionId = string.IsNullOrWhiteSpace(TransactionId) ? null : TransactionId,
                CorrelationId = string.IsNullOrWhiteSpace(CorrelationId) ? $"ID-{DateTime.UtcNow:yyyyMMddHHmmss}" : CorrelationId,
                Context = context,
                RequireLICKVerification = RequireLickVerification,
                RequireKRPTVerification = RequireKrptVerification
            };

            var result = await _eventService.SubmitEventAsync(request);
            
            if (result.Success)
            {
                StatusMessage = $"Event submitted successfully! {result.Message}";
                HasError = false;
                ResetForm();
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

    private void ResetForm()
    {
        OperationType = "LiquidityMovement";
        VaultId = string.Empty;
        TransactionId = string.Empty;
        CorrelationId = string.Empty;
        RequireLickVerification = true;
        RequireKrptVerification = true;
        ContextJson = "{}";
    }

    public event PropertyChangedEventHandler? PropertyChanged;

    protected virtual void OnPropertyChanged([CallerMemberName] string? propertyName = null)
    {
        PropertyChanged?.Invoke(this, new PropertyChangedEventArgs(propertyName));
    }
}
