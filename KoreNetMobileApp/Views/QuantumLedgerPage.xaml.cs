using KoreNetMobileApp.ViewModels;

namespace KoreNetMobileApp.Views;

public partial class QuantumLedgerPage : ContentPage
{
    public QuantumLedgerPage(QuantumLedgerViewModel viewModel)
    {
        InitializeComponent();
        BindingContext = viewModel;
    }

    protected override async void OnAppearing()
    {
        base.OnAppearing();
        if (BindingContext is QuantumLedgerViewModel vm)
            await vm.LoadDataCommand.ExecuteAsync(null);
    }
}
