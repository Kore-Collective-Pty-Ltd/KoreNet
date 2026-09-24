using System.ComponentModel;
using System.Runtime.CompilerServices;
using System.Text.Json;
using System.Windows.Input;
using SentinelMobileApp.Services;

namespace SentinelMobileApp.ViewModels;

public class SubmitKrptTriggerViewModel : INotifyPropertyChanged
{
    private readonly ITriggerService _triggerService;
    
    private string _triggerType = "payment_instruction";
    private string _actionRequired = string.Empty;
    private string _payloadJson = "{}";
    private string _signerId = string.Empty;
    private bool _isLoading;
    private string _statusMessage = string.Empty;
    private bool _hasError;

    public SubmitKrptTriggerViewModel(ITriggerService triggerService)
    {
        _triggerService = triggerService;
        SubmitCommand = new Command(async () => await SubmitTriggerAsync());
        ResetCommand = new Command(ResetForm);
    }

    public string TriggerType
    {
        get => _triggerType;
        set { _triggerType = value; OnPropertyChanged(); }
    }

    public string ActionRequired
    {
        get => _actionRequired;
        set { _actionRequired = value; OnPropertyChanged(); }
    }

    public string PayloadJson
    {
        get => _payloadJson;
        set { _payloadJson = value; OnPropertyChanged(); }
    }

    public string SignerId
    {
        get => _signerId;
        set { _signerId = value; OnPropertyChanged(); }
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

    public List<string> TriggerTypes { get; } = new()
    {
        "payment_instruction",
        "infrastructure_deployment",
        "vault_operation",
        "compliance_check",
        "settlement_request",
        "liquidity_movement",
        "key_rotation",
        "emergency_action"
    };

    public ICommand SubmitCommand { get; }
    public ICommand ResetCommand { get; }

    private async Task SubmitTriggerAsync()
    {
        if (string.IsNullOrWhiteSpace(ActionRequired))
        {
            StatusMessage = "Action Required is mandatory";
            HasError = true;
            return;
        }

        JsonElement payload;
        try
        {
            payload = JsonSerializer.Deserialize<JsonElement>(PayloadJson);
        }
        catch
        {
            StatusMessage = "Invalid JSON in Payload field";
            HasError = true;
            return;
        }

        IsLoading = true;
        HasError = false;
        StatusMessage = string.Empty;

        try
        {
            var trigger = new SentinelMobileApp.Models.KrptTrigger
            {
                Id = Guid.Empty,
                Type = TriggerType,
                ActionRequired = ActionRequired,
                Payload = payload,
                SignerId = Guid.TryParse(SignerId, out var sid) ? sid : Guid.Empty,
                Timestamp = DateTime.UtcNow
            };

            var result = await _triggerService.SendTriggerAsync(trigger);
            StatusMessage = $"Trigger submitted successfully! Response: {result}";
            HasError = false;
            ResetForm();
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
        TriggerType = "payment_instruction";
        ActionRequired = string.Empty;
        PayloadJson = "{}";
        SignerId = string.Empty;
    }

    public event PropertyChangedEventHandler? PropertyChanged;

    protected virtual void OnPropertyChanged([CallerMemberName] string? propertyName = null)
    {
        PropertyChanged?.Invoke(this, new PropertyChangedEventArgs(propertyName));
    }
}
