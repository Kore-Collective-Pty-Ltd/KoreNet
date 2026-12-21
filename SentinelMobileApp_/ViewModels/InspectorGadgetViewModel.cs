using System.Collections.ObjectModel;
using System.ComponentModel;
using System.Runtime.CompilerServices;
using System.Windows.Input;
using SentinelMobileApp.Services;

namespace SentinelMobileApp.ViewModels;

public class InspectorGadgetViewModel : INotifyPropertyChanged
{
    private readonly IInspectorGadgetService _inspectorGadgetService;

    private bool _isLoading;
    private bool _hasError;
    private string _statusMessage = string.Empty;
    private string _hoursWindowText = "24";
    private string _posture = "Not generated";
    private string _riskScoreText = "-";
    private string _correlationId = "-";
    private string _previewText = "Tap \"Generate Rapid Audit Pack\" to produce a compliance-ready summary.";

    private string? _latestMarkdown;
    private string? _latestFilePath;

    public InspectorGadgetViewModel(IInspectorGadgetService inspectorGadgetService)
    {
        _inspectorGadgetService = inspectorGadgetService;
        Findings = new ObservableCollection<string>();
        Recommendations = new ObservableCollection<string>();

        GeneratePackCommand = new Command(async () => await GeneratePackAsync(), () => !IsLoading);
        SharePackCommand = new Command(async () => await SharePackAsync(), () => !IsLoading);
        ClearCommand = new Command(ClearPack, () => !IsLoading);
    }

    public ObservableCollection<string> Findings { get; }
    public ObservableCollection<string> Recommendations { get; }

    public bool IsLoading
    {
        get => _isLoading;
        set
        {
            _isLoading = value;
            OnPropertyChanged();
            OnPropertyChanged(nameof(IsNotLoading));
            ((Command)GeneratePackCommand).ChangeCanExecute();
            ((Command)SharePackCommand).ChangeCanExecute();
            ((Command)ClearCommand).ChangeCanExecute();
        }
    }

    public bool IsNotLoading => !IsLoading;

    public bool HasError
    {
        get => _hasError;
        set { _hasError = value; OnPropertyChanged(); }
    }

    public string StatusMessage
    {
        get => _statusMessage;
        set
        {
            _statusMessage = value;
            OnPropertyChanged();
            OnPropertyChanged(nameof(HasStatusMessage));
        }
    }

    public bool HasStatusMessage => !string.IsNullOrWhiteSpace(StatusMessage);

    public string HoursWindowText
    {
        get => _hoursWindowText;
        set { _hoursWindowText = value; OnPropertyChanged(); }
    }

    public string Posture
    {
        get => _posture;
        set { _posture = value; OnPropertyChanged(); }
    }

    public string RiskScoreText
    {
        get => _riskScoreText;
        set { _riskScoreText = value; OnPropertyChanged(); }
    }

    public string CorrelationId
    {
        get => _correlationId;
        set { _correlationId = value; OnPropertyChanged(); }
    }

    public string PreviewText
    {
        get => _previewText;
        set { _previewText = value; OnPropertyChanged(); }
    }

    public ICommand GeneratePackCommand { get; }
    public ICommand SharePackCommand { get; }
    public ICommand ClearCommand { get; }

    private async Task GeneratePackAsync()
    {
        if (!int.TryParse(HoursWindowText, out var hoursWindow) || hoursWindow <= 0)
        {
            StatusMessage = "Please enter a valid hour window (e.g. 24).";
            HasError = true;
            return;
        }

        IsLoading = true;
        HasError = false;
        StatusMessage = string.Empty;

        try
        {
            var pack = await _inspectorGadgetService.GenerateRapidAuditPackAsync(hoursWindow);

            Posture = pack.Posture;
            RiskScoreText = $"{pack.RiskScore}/100";
            CorrelationId = pack.CorrelationId;

            Findings.Clear();
            foreach (var item in pack.Findings)
            {
                Findings.Add(item);
            }

            Recommendations.Clear();
            foreach (var item in pack.Recommendations)
            {
                Recommendations.Add(item);
            }

            _latestMarkdown = _inspectorGadgetService.BuildMarkdown(pack);
            PreviewText = _latestMarkdown;
            _latestFilePath = await PersistLatestPackAsync(pack.CorrelationId, _latestMarkdown);

            StatusMessage = "Rapid audit pack generated. Ready to share.";
            HasError = false;
        }
        catch (Exception ex)
        {
            StatusMessage = $"Failed to generate pack: {ex.Message}";
            HasError = true;
        }
        finally
        {
            IsLoading = false;
        }
    }

    private async Task SharePackAsync()
    {
        if (string.IsNullOrWhiteSpace(_latestFilePath) || !File.Exists(_latestFilePath))
        {
            await GeneratePackAsync();
            if (string.IsNullOrWhiteSpace(_latestFilePath) || !File.Exists(_latestFilePath))
            {
                return;
            }
        }

        await Share.RequestAsync(new ShareFileRequest
        {
            Title = "Share Inspector Gadget Audit Pack",
            File = new ShareFile(_latestFilePath)
        });
    }

    private void ClearPack()
    {
        Findings.Clear();
        Recommendations.Clear();
        Posture = "Not generated";
        RiskScoreText = "-";
        CorrelationId = "-";
        PreviewText = "Tap \"Generate Rapid Audit Pack\" to produce a compliance-ready summary.";
        StatusMessage = "";
        HasError = false;
        _latestMarkdown = null;
        _latestFilePath = null;
    }

    private static async Task<string> PersistLatestPackAsync(string correlationId, string markdown)
    {
        var fileName = $"inspector-audit-pack-{correlationId}-{DateTime.UtcNow:yyyyMMddHHmmss}.md";
        var fullPath = Path.Combine(FileSystem.CacheDirectory, fileName);
        await File.WriteAllTextAsync(fullPath, markdown);
        return fullPath;
    }

    public event PropertyChangedEventHandler? PropertyChanged;

    protected virtual void OnPropertyChanged([CallerMemberName] string? propertyName = null)
    {
        PropertyChanged?.Invoke(this, new PropertyChangedEventArgs(propertyName));
    }
}