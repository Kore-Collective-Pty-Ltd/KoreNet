using CommunityToolkit.Mvvm.ComponentModel;

namespace KoreNetMobileApp.ViewModels;

/// <summary>Shared busy/error/alert plumbing for screen ViewModels.</summary>
public abstract partial class ViewModelBase : ObservableObject
{
    [ObservableProperty] private bool _isBusy;
    [ObservableProperty] private string _errorMessage = string.Empty;

    protected static Task ShowAlert(string title, string message)
    {
        var page = Application.Current?.Windows.FirstOrDefault()?.Page;
        return page is null ? Task.CompletedTask : page.DisplayAlertAsync(title, message, "OK");
    }

    protected Task ShowError(string message) => ShowAlert("KoreNet", message);
}
