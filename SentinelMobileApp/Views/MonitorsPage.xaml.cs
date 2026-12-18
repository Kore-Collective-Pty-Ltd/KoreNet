using SentinelMobileApp.ViewModels;

namespace SentinelMobileApp.Views;

public partial class MonitorsPage : ContentPage
{
    public MonitorsPage(MonitorsViewModel viewModel)
    {
        InitializeComponent();
        BindingContext = viewModel;
    }
}
