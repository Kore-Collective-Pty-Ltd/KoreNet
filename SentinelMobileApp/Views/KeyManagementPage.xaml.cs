using SentinelMobileApp.Services;

namespace SentinelMobileApp.Views;

public partial class KeyManagementPage : ContentPage
{
    private readonly IKeyVaultService _keyVaultService;

    public KeyManagementPage(IKeyVaultService keyVaultService)
    {
        InitializeComponent();
        _keyVaultService = keyVaultService;
        LoadBuildVariant();
    }

    private async void LoadBuildVariant()
    {
        try
        {
            var variant = await _keyVaultService.GetBuildVariantAsync();
            BuildVariantLabel.Text = string.IsNullOrEmpty(variant) ? "Not Set" : variant;
        }
        catch (Exception ex)
        {
            BuildVariantLabel.Text = $"Error: {ex.Message}";
        }
    }

    private async void OnValidateKeyClicked(object sender, EventArgs e)
    {
        if (string.IsNullOrWhiteSpace(BuildKeyEntry.Text))
        {
            StatusLabel.Text = "Please enter a build key";
            StatusLabel.TextColor = Colors.Red;
            return;
        }

        try
        {
            ValidateKeyButton.IsEnabled = false;
            StatusLabel.Text = "Validating key...";
            StatusLabel.TextColor = Colors.Blue;

            var isValid = await _keyVaultService.ValidateBuildKeyAsync(BuildKeyEntry.Text);
            
            if (isValid)
            {
                StatusLabel.Text = "✅ Build key is valid";
                StatusLabel.TextColor = Colors.Green;
            }
            else
            {
                StatusLabel.Text = "❌ Build key is invalid";
                StatusLabel.TextColor = Colors.Red;
            }
        }
        catch (Exception ex)
        {
            StatusLabel.Text = $"Validation error: {ex.Message}";
            StatusLabel.TextColor = Colors.Red;
        }
        finally
        {
            ValidateKeyButton.IsEnabled = true;
        }
    }

    private async void OnStoreKeyClicked(object sender, EventArgs e)
    {
        if (string.IsNullOrWhiteSpace(NewBuildKeyEntry.Text))
        {
            StatusLabel.Text = "Please enter a new build key";
            StatusLabel.TextColor = Colors.Red;
            return;
        }

        if (VariantPicker.SelectedItem == null)
        {
            StatusLabel.Text = "Please select a build variant";
            StatusLabel.TextColor = Colors.Red;
            return;
        }

        try
        {
            StoreKeyButton.IsEnabled = false;
            StatusLabel.Text = "Storing key...";
            StatusLabel.TextColor = Colors.Blue;

            await _keyVaultService.StoreBuildKeyAsync(NewBuildKeyEntry.Text, VariantPicker.SelectedItem.ToString());
            
            StatusLabel.Text = "✅ Build key stored successfully";
            StatusLabel.TextColor = Colors.Green;
            
            NewBuildKeyEntry.Text = string.Empty;
            VariantPicker.SelectedItem = null;
            
            LoadBuildVariant();
        }
        catch (Exception ex)
        {
            StatusLabel.Text = $"Storage error: {ex.Message}";
            StatusLabel.TextColor = Colors.Red;
        }
        finally
        {
            StoreKeyButton.IsEnabled = true;
        }
    }
}
