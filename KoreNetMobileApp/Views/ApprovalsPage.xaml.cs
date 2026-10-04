namespace KoreNetMobileApp.Views;

public partial class ApprovalsPage : ContentPage
{
    private readonly ViewModels.ApprovalsViewModel _viewModel;

    public ApprovalsPage(ViewModels.ApprovalsViewModel viewModel)
    {
        InitializeComponent();
        BindingContext = _viewModel = viewModel;
    }

    protected override void OnAppearing()
    {
        base.OnAppearing();
        _viewModel.LoadCommand.Execute(null);
    }
}
