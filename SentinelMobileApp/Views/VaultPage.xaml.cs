using SentinelMobileApp.ViewModels;

namespace SentinelMobileApp.Views;

public partial class VaultPage : ContentPage
{
    public VaultPage(VaultViewModel viewModel)
    {
        InitializeComponent();
        BindingContext = viewModel;
    }
}
