using System.Collections.ObjectModel;
using CommunityToolkit.Mvvm.ComponentModel;
using CommunityToolkit.Mvvm.Input;
using KoreNetMobileApp.Services;

namespace KoreNetMobileApp.ViewModels;

public partial class MainViewModel : ObservableObject
{
    private readonly IAuthenticationService _authService;

    [ObservableProperty]
    private bool _isBusy;

    [ObservableProperty]
    private string _welcomeMessage = "Welcome to KoreNet";

    public MainViewModel(IAuthenticationService authService)
    {
        _authService = authService;
        LoadUserInfo();
    }

    private async void LoadUserInfo()
    {
        var user = await _authService.GetCurrentUserAsync();
        if (user != null)
        {
            WelcomeMessage = $"Welcome, {user.Name}";
        }
    }

    [RelayCommand]
    private async Task NavigateToDashboard()
    {
        await Shell.Current.GoToAsync("//dashboard");
    }

    [RelayCommand]
    private async Task NavigateToVaults()
    {
        await Shell.Current.GoToAsync("//vaults");
    }

    [RelayCommand]
    private async Task NavigateToPayments()
    {
        await Shell.Current.GoToAsync("//payments");
    }
}
