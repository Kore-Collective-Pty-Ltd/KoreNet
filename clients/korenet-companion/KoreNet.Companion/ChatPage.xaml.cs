namespace KoreNet.Companion;

public partial class ChatPage : ContentPage
{
    public ChatPage()
    {
        InitializeComponent();
    }

    private async void OpenChat(object? sender, EventArgs eventArgs)
    {
        await Launcher.Default.OpenAsync(new Uri("https://chat.korenet.cloud"));
    }
}