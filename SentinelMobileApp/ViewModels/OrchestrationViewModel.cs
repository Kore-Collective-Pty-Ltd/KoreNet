using System.Collections.ObjectModel;
using CommunityToolkit.Mvvm.ComponentModel;
using CommunityToolkit.Mvvm.Input;
using SentinelMobileApp.Services;

namespace SentinelMobileApp.ViewModels;

public partial class OrchestrationViewModel : ObservableObject
{
    private readonly IOrchestrationService _orchestrationService;

    [ObservableProperty]
    private bool _isBusy;

    [ObservableProperty]
    private double _cycleProgress;

    [ObservableProperty]
    private string _cycleStatus = "Ready to execute";

    public ObservableCollection<OrchestrationResult> ExecutionResults { get; } = new();

    public OrchestrationViewModel(IOrchestrationService orchestrationService)
    {
        _orchestrationService = orchestrationService;
    }

    [RelayCommand]
    private async Task ExecuteGenesisAsync()
    {
        if (IsBusy) return;
        IsBusy = true;

        try
        {
            var result = await _orchestrationService.ExecuteGenesisApexSovereignAsync();
            ExecutionResults.Insert(0, result);
        }
        finally
        {
            IsBusy = false;
        }
    }

    [RelayCommand]
    private async Task ExecuteQuantumAsync()
    {
        if (IsBusy) return;
        IsBusy = true;

        try
        {
            var result = await _orchestrationService.ExecuteQuantumGlobalGrandmasterAsync();
            ExecutionResults.Insert(0, result);
        }
        finally
        {
            IsBusy = false;
        }
    }

    [RelayCommand]
    private async Task ExecuteMilitaryAsync()
    {
        if (IsBusy) return;
        IsBusy = true;

        try
        {
            var result = await _orchestrationService.ExecuteWorldExpertMilitaryUltraAsync();
            ExecutionResults.Insert(0, result);
        }
        finally
        {
            IsBusy = false;
        }
    }

    [RelayCommand]
    private async Task ExecuteOmegaAsync()
    {
        if (IsBusy) return;
        IsBusy = true;

        try
        {
            var result = await _orchestrationService.ExecuteOmegaInfiniteAuditAsync();
            ExecutionResults.Insert(0, result);
        }
        finally
        {
            IsBusy = false;
        }
    }

    [RelayCommand]
    private async Task ExecutePassportAsync()
    {
        if (IsBusy) return;
        IsBusy = true;

        try
        {
            var result = await _orchestrationService.ExecutePassportSymbolicOmnivisionAsync();
            ExecutionResults.Insert(0, result);
        }
        finally
        {
            IsBusy = false;
        }
    }

    [RelayCommand]
    private async Task ExecuteUniversalAsync()
    {
        if (IsBusy) return;
        IsBusy = true;

        try
        {
            var result = await _orchestrationService.ExecuteUniversalOmniversalOneKoreAsync();
            ExecutionResults.Insert(0, result);
        }
        finally
        {
            IsBusy = false;
        }
    }

    [RelayCommand]
    private async Task ExecuteExchangeAsync()
    {
        if (IsBusy) return;
        IsBusy = true;

        try
        {
            var result = await _orchestrationService.ExecuteKoreExchangeKoreDexAsync();
            ExecutionResults.Insert(0, result);
        }
        finally
        {
            IsBusy = false;
        }
    }

    [RelayCommand]
    private async Task ExecuteFullCycleAsync()
    {
        if (IsBusy) return;
        IsBusy = true;
        CycleProgress = 0;
        CycleStatus = "Executing 30 parallel enhancement cycles...";

        try
        {
            var results = await _orchestrationService.ExecuteFullEnhancementCycleAsync(30);
            
            for (int i = 0; i < results.Count; i++)
            {
                ExecutionResults.Insert(0, results[i]);
                CycleProgress = (double)(i + 1) / results.Count;
                CycleStatus = $"Completed {i + 1} of {results.Count} cycles";
                await Task.Delay(50); // Production: controlled delay for rate limiting
            }

            CycleStatus = $"All 30 enhancement cycles completed successfully!";
        }
        catch (Exception ex)
        {
            CycleStatus = $"Error: {ex.Message}";
        }
        finally
        {
            IsBusy = false;
        }
    }

    [RelayCommand]
    private async Task ValidateCrossIntegrationAsync()
    {
        if (IsBusy) return;
        IsBusy = true;

        try
        {
            var result = await _orchestrationService.ValidateCrossIntegrationAsync();
            ExecutionResults.Insert(0, new OrchestrationResult
            {
                WorkflowName = "Cross-Integration Validation",
                Status = result.OverallStatus,
                ExecutionTime = 0.5m,
                ValidationScore = result.ValidationScore,
                Timestamp = result.Timestamp
            });
        }
        finally
        {
            IsBusy = false;
        }
    }

    [RelayCommand]
    private async Task GetMonitoringStatusAsync()
    {
        if (IsBusy) return;
        IsBusy = true;

        try
        {
            var result = await _orchestrationService.GetMonitoringStatusAsync();
            ExecutionResults.Insert(0, new OrchestrationResult
            {
                WorkflowName = "Monitoring Status Check",
                Status = result.OverallHealth,
                ExecutionTime = 0.2m,
                ValidationScore = result.HealthScore,
                Timestamp = result.Timestamp
            });
        }
        finally
        {
            IsBusy = false;
        }
    }
}
