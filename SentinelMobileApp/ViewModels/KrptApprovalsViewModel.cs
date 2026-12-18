using System.Collections.ObjectModel;
using System.ComponentModel;
using System.Net.Http.Json;
using System.Text.Json;
using System.Windows.Input;
using Microsoft.Extensions.Logging;

namespace SentinelMobileApp.ViewModels;

public class KrptApprovalsViewModel : INotifyPropertyChanged
{
    private readonly HttpClient _httpClient;
    private readonly ILogger<KrptApprovalsViewModel> _logger;
    private bool _isLoading;
    private int _pendingCount;
    private int _highRiskCount;
    private int _approvedToday = 12;

    public KrptApprovalsViewModel(HttpClient httpClient, ILogger<KrptApprovalsViewModel> logger)
    {
        _httpClient = httpClient;
        _logger = logger;
        
        PendingApprovals = new ObservableCollection<KrptApprovalItem>();
        
        RefreshCommand = new Command(async () => await LoadPendingApprovals());
        ApproveCommand = new Command<KrptApprovalItem>(async (item) => await ProcessApproval(item, true));
        RejectCommand = new Command<KrptApprovalItem>(async (item) => await ProcessApproval(item, false));
        ViewDetailsCommand = new Command<KrptApprovalItem>(async (item) => await ViewDetails(item));
        
        _ = LoadPendingApprovals();
    }

    public ObservableCollection<KrptApprovalItem> PendingApprovals { get; }

    public bool IsLoading
    {
        get => _isLoading;
        set
        {
            _isLoading = value;
            OnPropertyChanged();
        }
    }

    public int PendingCount
    {
        get => _pendingCount;
        set
        {
            _pendingCount = value;
            OnPropertyChanged();
        }
    }

    public int HighRiskCount
    {
        get => _highRiskCount;
        set
        {
            _highRiskCount = value;
            OnPropertyChanged();
        }
    }

    public int ApprovedToday
    {
        get => _approvedToday;
        set
        {
            _approvedToday = value;
            OnPropertyChanged();
        }
    }

    public bool HasPendingApprovals => PendingApprovals.Count > 0;
    public bool HasNoPendingApprovals => PendingApprovals.Count == 0;

    public ICommand RefreshCommand { get; }
    public ICommand ApproveCommand { get; }
    public ICommand RejectCommand { get; }
    public ICommand ViewDetailsCommand { get; }

    private async Task LoadPendingApprovals()
    {
        try
        {
            IsLoading = true;
            
            var response = await _httpClient.GetAsync("https://sentinelapi.korenet.cloud/api/krpt/pending-approvals");
            
            if (response.IsSuccessStatusCode)
            {
                var content = await response.Content.ReadAsStringAsync();
                var result = JsonSerializer.Deserialize<JsonElement>(content);
                
                if (result.TryGetProperty("approvals", out var approvalsElement))
                {
                    var approvals = JsonSerializer.Deserialize<List<KrptApprovalData>>(
                        approvalsElement.GetRawText(),
                        new JsonSerializerOptions { PropertyNameCaseInsensitive = true }
                    ) ?? new List<KrptApprovalData>();

                    PendingApprovals.Clear();
                    foreach (var approval in approvals)
                    {
                        PendingApprovals.Add(new KrptApprovalItem(approval));
                    }

                    PendingCount = PendingApprovals.Count;
                    HighRiskCount = PendingApprovals.Count(a => a.RiskScore > 0.7);
                    
                    OnPropertyChanged(nameof(HasPendingApprovals));
                    OnPropertyChanged(nameof(HasNoPendingApprovals));
                }
            }
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error loading pending approvals");
            await Application.Current.MainPage.DisplayAlert("Error", "Failed to load pending approvals", "OK");
        }
        finally
        {
            IsLoading = false;
        }
    }

    private async Task ProcessApproval(KrptApprovalItem item, bool approve)
    {
        try
        {
            var action = approve ? "approve" : "reject";
            var confirmed = await Application.Current.MainPage.DisplayAlert(
                $"{action.ToUpper()} KRPT Trigger",
                $"Are you sure you want to {action} this KRPT trigger?\n\nAction: {item.ActionRequired}",
                "Yes", "No");

            if (!confirmed) return;

            var approverName = await Application.Current.MainPage.DisplayPromptAsync(
                "Approver Name",
                "Enter your name:",
                "OK", "Cancel",
                placeholder: "Bryan, GeneralBenjii, Lara, or Luke");

            if (string.IsNullOrEmpty(approverName)) return;

            var lickSignature = await Application.Current.MainPage.DisplayPromptAsync(
                "LICK Signature",
                "Enter your LICK signature:",
                "OK", "Cancel",
                placeholder: "Enter signature");

            if (string.IsNullOrEmpty(lickSignature)) return;

            string rejectionReason = "";
            if (!approve)
            {
                rejectionReason = await Application.Current.MainPage.DisplayPromptAsync(
                    "Rejection Reason",
                    "Why are you rejecting this trigger?",
                    "OK", "Cancel",
                    placeholder: "Enter reason") ?? "";
            }

            var approvalResponse = new
            {
                ApprovalId = item.Id,
                ApproverName = approverName,
                Signature = lickSignature,
                Decision = approve ? "approve" : "reject",
                Reason = approve ? "Approved via mobile app" : rejectionReason
            };

            var response = await _httpClient.PostAsJsonAsync(
                $"https://sentinelapi.korenet.cloud/api/krpt/approve/{item.Id}", 
                approvalResponse);

            if (response.IsSuccessStatusCode)
            {
                await Application.Current.MainPage.DisplayAlert(
                    "Success", 
                    $"KRPT trigger {action}d successfully!", 
                    "OK");
                
                PendingApprovals.Remove(item);
                PendingCount = PendingApprovals.Count;
                HighRiskCount = PendingApprovals.Count(a => a.RiskScore > 0.7);
                
                OnPropertyChanged(nameof(HasPendingApprovals));
                OnPropertyChanged(nameof(HasNoPendingApprovals));
            }
            else
            {
                await Application.Current.MainPage.DisplayAlert("Error", "Failed to process approval", "OK");
            }
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error processing approval");
            await Application.Current.MainPage.DisplayAlert("Error", "An error occurred while processing the approval", "OK");
        }
    }

    private async Task ViewDetails(KrptApprovalItem item)
    {
        var details = $"Trigger Details:\n\n" +
                     $"ID: {item.TriggerId.ToString()[..8]}...\n" +
                     $"Type: {item.TriggerType}\n" +
                     $"Action: {item.ActionRequired}\n" +
                     $"Summary: {item.PayloadSummary}\n" +
                     $"Risk Score: {item.RiskScore:P0}\n" +
                     $"Submitted: {item.Timestamp:yyyy-MM-dd HH:mm}\n" +
                     $"Required Approvals: {item.RequiredApprovalCount}";

        await Application.Current.MainPage.DisplayAlert("KRPT Trigger Details", details, "OK");
    }

    public event PropertyChangedEventHandler? PropertyChanged;

    protected virtual void OnPropertyChanged([System.Runtime.CompilerServices.CallerMemberName] string? propertyName = null)
    {
        PropertyChanged?.Invoke(this, new PropertyChangedEventArgs(propertyName));
    }
}

public class KrptApprovalItem
{
    public KrptApprovalItem(KrptApprovalData data)
    {
        Id = data.Id;
        TriggerId = data.TriggerId;
        TriggerType = data.TriggerType.Replace("_", " ").ToUpper();
        ActionRequired = data.ActionRequired;
        PayloadSummary = data.PayloadSummary;
        RiskScore = data.RiskScore;
        Timestamp = data.Timestamp;
        RequiredApprovalCount = data.RequiredApprovalCount;
        
        RiskLevel = RiskScore switch
        {
            > 0.7 => "HIGH",
            > 0.4 => "MEDIUM",
            _ => "LOW"
        };
        
        RiskColor = RiskScore switch
        {
            > 0.7 => Color.FromArgb("#dc3545"),
            > 0.4 => Color.FromArgb("#ffc107"),
            _ => Color.FromArgb("#28a745")
        };
    }

    public Guid Id { get; set; }
    public Guid TriggerId { get; set; }
    public string TriggerType { get; set; }
    public string ActionRequired { get; set; }
    public string PayloadSummary { get; set; }
    public double RiskScore { get; set; }
    public DateTime Timestamp { get; set; }
    public int RequiredApprovalCount { get; set; }
    public string RiskLevel { get; set; }
    public Color RiskColor { get; set; }
}

public class KrptApprovalData
{
    public Guid Id { get; set; }
    public Guid TriggerId { get; set; }
    public string TriggerType { get; set; } = string.Empty;
    public string ActionRequired { get; set; } = string.Empty;
    public string PayloadSummary { get; set; } = string.Empty;
    public double RiskScore { get; set; }
    public DateTime Timestamp { get; set; }
    public int RequiredApprovalCount { get; set; }
}
