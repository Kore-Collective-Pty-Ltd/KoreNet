namespace KoreNetMobileApp.Views;

public partial class SettlementPage : ContentPage
{
    public SettlementPage(ViewModels.SettlementViewModel viewModel)
    {
        InitializeComponent();
        BindingContext = viewModel;
    }
}
