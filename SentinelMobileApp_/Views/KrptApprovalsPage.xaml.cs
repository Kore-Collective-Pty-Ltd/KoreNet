using SentinelMobileApp.ViewModels;

namespace SentinelMobileApp.Views;

public partial class KrptApprovalsPage : ContentPage
{
    public KrptApprovalsPage(KrptApprovalsViewModel viewModel)
    {
        InitializeComponent();
        BindingContext = viewModel;
    }
}
