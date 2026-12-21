namespace KoreNetMobileApp.Views;

public partial class ReconciliationPage : ContentPage
{
    private readonly ViewModels.ReconciliationViewModel _viewModel;

    public ReconciliationPage(ViewModels.ReconciliationViewModel viewModel)
    {
        InitializeComponent();
        BindingContext = _viewModel = viewModel;
    }

    protected override void OnAppearing()
    {
        base.OnAppearing();
        if (_viewModel.Exceptions.Count == 0) _viewModel.LoadCommand.Execute(null);
    }
}
