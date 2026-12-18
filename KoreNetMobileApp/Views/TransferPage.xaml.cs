using KoreNetMobileApp.ViewModels;

namespace KoreNetMobileApp.Views;

public partial class TransferPage : ContentPage
{
    public TransferPage(TransferViewModel viewModel)
    {
        InitializeComponent();
        BindingContext = viewModel;
    }

    protected override async void OnAppearing()
    {
        base.OnAppearing();
        if (BindingContext is TransferViewModel vm)
        {
            await vm.LoadTransfersCommand.ExecuteAsync(null);
        }
    }
}
