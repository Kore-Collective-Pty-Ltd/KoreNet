using SentinelMobileApp.ViewModels;

namespace SentinelMobileApp.Views;

public partial class InspectorGadgetPage : ContentPage
{
    public InspectorGadgetPage(InspectorGadgetViewModel viewModel)
    {
        InitializeComponent();
        BindingContext = viewModel;
    }
}