using SentinelMobileApp.ViewModels;

namespace SentinelMobileApp.Views;

public partial class SubmitKrptTriggerPage : ContentPage
{
    public SubmitKrptTriggerPage(SubmitKrptTriggerViewModel viewModel)
    {
        InitializeComponent();
        BindingContext = viewModel;
    }
}
