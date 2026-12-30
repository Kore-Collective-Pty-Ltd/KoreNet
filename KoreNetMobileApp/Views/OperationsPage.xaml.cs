namespace KoreNetMobileApp.Views;

public partial class OperationsPage : ContentPage
{
    private readonly ViewModels.OperationsViewModel _viewModel;

    public OperationsPage(ViewModels.OperationsViewModel viewModel)
    {
        InitializeComponent();
        BindingContext = _viewModel = viewModel;
    }

    protected override void OnAppearing()
    {
        base.OnAppearing();
        if (_viewModel.Corridors.Count == 0
            && _viewModel.PipelineExecutions.Count == 0
            && _viewModel.FleetAgents.Count == 0
            && _viewModel.Campaigns.Count == 0)
            _viewModel.LoadCommand.Execute(null);
    }
}
