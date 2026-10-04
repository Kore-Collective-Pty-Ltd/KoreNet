using KoreNetMobileApp.ViewModels;

namespace KoreNetMobileApp.Views;

public partial class OrchestrationDashboardPage : ContentPage
{
    public OrchestrationDashboardPage(OrchestrationDashboardViewModel viewModel)
    {
        InitializeComponent();
        BindingContext = viewModel;
    }

    protected override async void OnAppearing()
    {
        base.OnAppearing();
        if (BindingContext is OrchestrationDashboardViewModel vm)
            await vm.RefreshAllCommand.ExecuteAsync(null);
    }
}
