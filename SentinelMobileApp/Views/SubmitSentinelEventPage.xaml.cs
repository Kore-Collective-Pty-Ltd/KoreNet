using SentinelMobileApp.ViewModels;

namespace SentinelMobileApp.Views;

public partial class SubmitSentinelEventPage : ContentPage
{
    public SubmitSentinelEventPage(SubmitSentinelEventViewModel viewModel)
    {
        InitializeComponent();
        BindingContext = viewModel;
    }
}
