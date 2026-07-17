using SentinelMobileApp.ViewModels;

namespace SentinelMobileApp.Views;

public partial class DeployPage : ContentPage
{
    public DeployPage(DeployViewModel viewModel)
    {
        InitializeComponent();
        BindingContext = viewModel;
    }
}
