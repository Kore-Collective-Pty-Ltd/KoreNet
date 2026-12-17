namespace KoreNetMobileApp.Views;

public partial class PaymentDetailPage : ContentPage
{
    public PaymentDetailPage(ViewModels.PaymentDetailViewModel viewModel)
    {
        InitializeComponent();
        BindingContext = viewModel;
    }

    protected override void OnAppearing()
    {
        base.OnAppearing();
#if ANDROID
        Platforms.Android.ScreenSecurity.Protect();
#endif
    }

    protected override void OnDisappearing()
    {
#if ANDROID
        Platforms.Android.ScreenSecurity.Unprotect();
#endif
        base.OnDisappearing();
    }
}
