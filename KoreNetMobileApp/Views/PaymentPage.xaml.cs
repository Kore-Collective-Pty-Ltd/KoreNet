using KoreNetMobileApp.ViewModels;

namespace KoreNetMobileApp.Views;

public partial class PaymentPage : ContentPage
{
    public PaymentPage(PaymentViewModel viewModel)
    {
        InitializeComponent();
        BindingContext = viewModel;
    }

    protected override async void OnAppearing()
    {
        base.OnAppearing();
        if (BindingContext is PaymentViewModel vm)
        {
            await vm.LoadPaymentsCommand.ExecuteAsync(null);
        }
    }
}
