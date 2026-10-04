namespace KoreNetMobileApp.Views;

public partial class LedgerExplorerPage : ContentPage
{
    public LedgerExplorerPage(ViewModels.LedgerExplorerViewModel viewModel)
    {
        InitializeComponent();
        BindingContext = viewModel;
    }
}
