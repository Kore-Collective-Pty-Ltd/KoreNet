using KoreNetMobileApp.ViewModels;

namespace KoreNetMobileApp.Views;

public partial class VaultPage : ContentPage
{
    public VaultPage(VaultViewModel viewModel)
    {
        InitializeComponent();
        BindingContext = viewModel;
    }

    protected override async void OnAppearing()
    {
        base.OnAppearing();
        if (BindingContext is VaultViewModel vm)
        {
            await vm.LoadVaultsCommand.ExecuteAsync(null);
        }
    }
}
