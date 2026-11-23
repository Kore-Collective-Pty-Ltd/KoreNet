using System.Collections.ObjectModel;
using System.ComponentModel;
using System.Runtime.CompilerServices;

namespace KoreNet.Companion;

public sealed class OperatorViewModel : INotifyPropertyChanged
{
    private readonly OperatorConsoleClient _client;

    public OperatorViewModel(OperatorConsoleClient client)
    {
        _client = client;
        RefreshCommand = new RelayCommand(RefreshAsync);
    }

    public event PropertyChangedEventHandler? PropertyChanged;
    public RelayCommand RefreshCommand { get; }
    public ObservableCollection<OperatorItem> Gates { get; } = [];
    public ObservableCollection<OperatorItem> Dlq { get; } = [];

    private string _status = "Operator evidence has not been loaded.";
    public string Status { get => _status; private set => Set(ref _status, value); }

    private string _runbookSummary = "Registered runbooks unavailable.";
    public string RunbookSummary { get => _runbookSummary; private set => Set(ref _runbookSummary, value); }

    private bool _isStale = true;
    public bool IsStale { get => _isStale; private set => Set(ref _isStale, value); }

    public async Task RefreshAsync()
    {
        var snapshot = await _client.GetOverviewAsync();
        Status = snapshot.Status;
        IsStale = snapshot.FromCache;
        Gates.Clear();
        Dlq.Clear();

        if (snapshot.Overview is null)
        {
            RunbookSummary = "Authorization remains blocked until live gate evidence is available.";
            return;
        }

        foreach (var gate in snapshot.Overview.Gates)
        {
            Gates.Add(new OperatorItem(gate.Label, gate.Detail, gate.State));
        }
        foreach (var queue in snapshot.Overview.Dlq)
        {
            Dlq.Add(new OperatorItem(queue.Entity, $"{queue.DeadLetterCount} dead-letter messages", queue.Status));
        }

        RunbookSummary = $"{snapshot.Overview.Runbooks.Count} registered actions. Signing stays server-side; every execution rechecks PNR, approval evidence, and confirmation.";
    }

    private void Set<T>(ref T field, T value, [CallerMemberName] string? name = null)
    {
        if (Equals(field, value)) return;
        field = value;
        PropertyChanged?.Invoke(this, new PropertyChangedEventArgs(name));
    }
}

public sealed record OperatorItem(string Label, string Detail, string State);