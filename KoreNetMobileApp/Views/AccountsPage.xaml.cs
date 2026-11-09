namespace KoreNetMobileApp.Views;

public partial class AccountsPage : ContentPage
{
    private readonly ViewModels.AccountsViewModel _viewModel;

    public AccountsPage(ViewModels.AccountsViewModel viewModel)
    {
        InitializeComponent();
        BindingContext = _viewModel = viewModel;
    }

    protected override void OnAppearing()
    {
        base.OnAppearing();
        if (_viewModel.Accounts.Count == 0) _viewModel.LoadCommand.Execute(null);
    }
}
