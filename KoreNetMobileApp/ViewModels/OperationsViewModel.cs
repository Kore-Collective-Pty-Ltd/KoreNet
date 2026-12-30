using System.Collections.ObjectModel;
using CommunityToolkit.Mvvm.ComponentModel;
using CommunityToolkit.Mvvm.Input;
using KoreNetMobileApp.Models;
using KoreNetMobileApp.Services;
using KoreNetMobileApp.Services.Api;

namespace KoreNetMobileApp.ViewModels;

/// <summary>
/// Network operations surface — payment corridors, the payment-pipeline
/// orchestrator, the sovereign agent fleet (missions wiring) and marketing
/// campaigns. Read-only: corridor creation, pipeline execution, mission
/// dispatch and campaign creation are gated server-side and deliberately not
/// exposed on the device.
/// </summary>
public partial class OperationsViewModel : ViewModelBase
{
    private readonly IKoreNetApiService _api;

    public OperationsViewModel(IKoreNetApiService api)
    {
        _api = api;
    }

    public ObservableCollection<CorridorInfo> Corridors { get; } = new();
    public ObservableCollection<PipelineExecutionInfo> PipelineExecutions { get; } = new();
    public ObservableCollection<FleetAgentInfo> FleetAgents { get; } = new();
    public ObservableCollection<MarketingCampaignInfo> Campaigns { get; } = new();

    [ObservableProperty] private string _corridorStatus = string.Empty;
    [ObservableProperty] private string _pipelineStatus = string.Empty;
    [ObservableProperty] private string _missionStatus = string.Empty;
    [ObservableProperty] private string _campaignStatus = string.Empty;

    [ObservableProperty] private PipelineDashboardInfo? _pipelineDashboard;
    [ObservableProperty] private FleetDashboardInfo? _fleetDashboard;

    [RelayCommand]
    private async Task LoadAsync()
    {
        if (IsBusy) return;
        try
        {
            IsBusy = true;
            ErrorMessage = string.Empty;
            CorridorStatus = PipelineStatus = MissionStatus = CampaignStatus = "Loading…";

            var corridorsTask = _api.GetCorridorsAsync();
            var pipelineDashTask = _api.GetPipelineDashboardAsync();
            var executionsTask = _api.GetPipelineExecutionsAsync();
            var fleetDashTask = _api.GetFleetDashboardAsync();
            var agentsTask = _api.GetFleetAgentsAsync();
            var campaignsTask = _api.GetMarketingCampaignsAsync();
            await Task.WhenAll(corridorsTask, pipelineDashTask, executionsTask,
                fleetDashTask, agentsTask, campaignsTask);

            Apply(corridorsTask.Result, v => CorridorStatus = v, Corridors);
            Apply(executionsTask.Result, v => { }, PipelineExecutions);
            Apply(agentsTask.Result, v => { }, FleetAgents);
            Apply(campaignsTask.Result, v => CampaignStatus = v, Campaigns);

            PipelineDashboard = pipelineDashTask.Result.Success ? pipelineDashTask.Result.Data : null;
            FleetDashboard = fleetDashTask.Result.Success ? fleetDashTask.Result.Data : null;

            PipelineStatus = pipelineDashTask.Result.Success
                ? $"{pipelineDashTask.Result.Data?.TotalExecuted ?? 0} executed · " +
                  $"{pipelineDashTask.Result.Data?.SuccessRateText} · {PipelineExecutions.Count} recent"
                : pipelineDashTask.Result.Error?.UserMessage ?? "Unavailable";

            MissionStatus = agentsTask.Result.Success
                ? $"{FleetAgents.Count} agent(s)" +
                  (fleetDashTask.Result.Success && fleetDashTask.Result.Data is { } fd
                      ? $" · {fd.TotalBots} bots · {fd.TotalCampaigns} campaigns" : string.Empty)
                : agentsTask.Result.Error?.UserMessage ?? "Unavailable";
        }
        catch (Exception ex)
        {
            ErrorMessage = $"Could not load network operations: {ex.Message}";
        }
        finally
        {
            IsBusy = false;
        }
    }

    private void Apply<T>(ApiResult<List<T>> result, Action<string> setStatus,
        ObservableCollection<T> target)
    {
        if (!result.Success || result.Data is null)
        {
            setStatus(result.Error?.UserMessage ?? "Unavailable");
            return;
        }
        target.Clear();
        foreach (var item in result.Data) target.Add(item);
        setStatus(result.Data.Count == 0 ? "None reported" : $"{result.Data.Count} item(s)");
    }
}
