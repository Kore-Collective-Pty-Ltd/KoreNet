namespace KoreNetMobileApp.Views;

public partial class BeneficiariesPage : ContentPage
{
    private readonly ViewModels.BeneficiariesViewModel _viewModel;

    public BeneficiariesPage(ViewModels.BeneficiariesViewModel viewModel)
    {
        InitializeComponent();
        BindingContext = _viewModel = viewModel;
    }

    protected override void OnAppearing()
    {
        base.OnAppearing();
        if (_viewModel.Items.Count == 0) _viewModel.LoadCommand.Execute(null);
    }
}
