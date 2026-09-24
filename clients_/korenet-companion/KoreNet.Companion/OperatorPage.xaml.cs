namespace KoreNet.Companion;

public partial class OperatorPage : ContentPage
{
    private readonly OperatorViewModel _viewModel;

    public OperatorPage(OperatorViewModel viewModel)
    {
        InitializeComponent();
        _viewModel = viewModel;
        BindingContext = viewModel;
    }

    protected override async void OnAppearing()
    {
        base.OnAppearing();
        await _viewModel.RefreshAsync();
    }
}