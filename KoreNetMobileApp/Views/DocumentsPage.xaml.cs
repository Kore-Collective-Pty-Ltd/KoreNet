namespace KoreNetMobileApp.Views;

public partial class DocumentsPage : ContentPage
{
    private readonly ViewModels.DocumentsViewModel _viewModel;

    public DocumentsPage(ViewModels.DocumentsViewModel viewModel)
    {
        InitializeComponent();
        BindingContext = _viewModel = viewModel;
    }

    protected override void OnAppearing()
    {
        base.OnAppearing();
#if ANDROID
        Platforms.Android.ScreenSecurity.Protect();
#endif
        if (_viewModel.Documents.Count == 0) _viewModel.LoadCommand.Execute(null);
    }

    protected override void OnDisappearing()
    {
#if ANDROID
        Platforms.Android.ScreenSecurity.Unprotect();
#endif
        base.OnDisappearing();
    }
}
