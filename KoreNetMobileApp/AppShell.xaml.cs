using KoreNetMobileApp.Views;

namespace KoreNetMobileApp;

public partial class AppShell : Shell
{
    public AppShell()
    {
        InitializeComponent();

        // Detail routes are navigated to, not shown in the flyout.
        Routing.RegisterRoute("paymentdetail", typeof(PaymentDetailPage));
    }
}
