using KoreNetMobileApp.ViewModels;

namespace KoreNetMobileApp.Views;

public partial class ModuleHealthDashboardPage : ContentPage
{
    public ModuleHealthDashboardPage(ModuleHealthDashboardViewModel viewModel)
    {
        InitializeComponent();
        BindingContext = viewModel;
    }

    protected override async void OnAppearing()
    {
        base.OnAppearing();
        if (BindingContext is ModuleHealthDashboardViewModel vm)
            await vm.RefreshCommand.ExecuteAsync(null);
    }
}
