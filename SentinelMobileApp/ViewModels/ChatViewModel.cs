using System.Collections.ObjectModel;
using System.Net.Http;
using CommunityToolkit.Mvvm.ComponentModel;
using CommunityToolkit.Mvvm.Input;
using SentinelMobileApp.Services;

namespace SentinelMobileApp.ViewModels;

public partial class ChatViewModel : ObservableObject
{
    private readonly ISentinelChatService _chatService;

    [ObservableProperty]
    private string _userMessage = "";

    [ObservableProperty]
    private string _selectedPersona = "Sentinel";

    [ObservableProperty]
    private string _selectedModel = "GPT-4 Turbo";

    [ObservableProperty]
    private bool _isBusy;

    [ObservableProperty]
    private bool _isNotBusy = true;

    public ObservableCollection<ChatMessage> Messages { get; } = new();

    public ObservableCollection<string> Personas { get; } = new()
    {
        "Sentinel",
        "Benjii",
        "KoreAssist",
        "Quantum",
        "Grandmaster",
        "Omniversal",
        "Apex Sovereign",
        "Military",
        "Passport",
        "Symbolic"
    };

    public ObservableCollection<string> Models { get; } = new()
    {
        "GPT-4 Turbo",
        "GPT-4",
        "GPT-3.5 Turbo",
        "Claude 3 Opus",
        "Claude 3 Sonnet",
        "Claude 3 Haiku",
        "Gemini Pro",
        "Llama 3 70B",
        "Mistral Large",
        "KoreNet Sovereign"
    };

    public ChatViewModel() : this(new SentinelChatService(new HttpClient()))
    {
    }

    public ChatViewModel(ISentinelChatService chatService)
    {
        _chatService = chatService;
        AddWelcomeMessage();
    }

    private void AddWelcomeMessage()
    {
        Messages.Add(new ChatMessage
        {
            Role = "system",
            Content = "Connected to KoreNet ecosystem",
            Timestamp = DateTime.Now
        });

        Messages.Add(new ChatMessage
        {
            Role = "assistant",
            Sender = SelectedPersona,
            Avatar = GetPersonaAvatar(SelectedPersona),
            Content = $"Hi! I'm {SelectedPersona}, your AI assistant. How can I help you today?",
            Timestamp = DateTime.Now
        });
    }

    [RelayCommand]
    private async Task SendMessageAsync()
    {
        if (string.IsNullOrWhiteSpace(UserMessage) || IsBusy)
            return;

        IsBusy = true;
        IsNotBusy = false;

        var userMsg = UserMessage;
        UserMessage = "";

        Messages.Add(new ChatMessage
        {
            Role = "user",
            Sender = "You",
            Avatar = "U",
            Content = userMsg,
            Timestamp = DateTime.Now,
            IsUser = true
        });

        try
        {
            var response = await _chatService.SendMessageAsync(userMsg, SelectedPersona, SelectedModel);

            Messages.Add(new ChatMessage
            {
                Role = "assistant",
                Sender = SelectedPersona,
                Avatar = GetPersonaAvatar(SelectedPersona),
                Content = response,
                Timestamp = DateTime.Now
            });
        }
        catch (Exception ex)
        {
            Messages.Add(new ChatMessage
            {
                Role = "assistant",
                Sender = "System",
                Avatar = "!",
                Content = $"Error: {ex.Message}",
                Timestamp = DateTime.Now
            });
        }
        finally
        {
            IsBusy = false;
            IsNotBusy = true;
        }
    }

    [RelayCommand]
    private void ClearChat()
    {
        Messages.Clear();
        AddWelcomeMessage();
    }

    [RelayCommand]
    private async Task QuickActionAsync(string action)
    {
        UserMessage = action;
        await SendMessageAsync();
    }

    partial void OnSelectedPersonaChanged(string value)
    {
        Messages.Add(new ChatMessage
        {
            Role = "system",
            Content = $"Switched to {value}",
            Timestamp = DateTime.Now
        });
    }

    partial void OnSelectedModelChanged(string value)
    {
        Messages.Add(new ChatMessage
        {
            Role = "system",
            Content = $"Using {value}",
            Timestamp = DateTime.Now
        });
    }

    private string GetPersonaAvatar(string persona)
    {
        return persona switch
        {
            "Sentinel" => "S",
            "Benjii" => "B",
            "KoreAssist" => "K",
            "Quantum" => "Q",
            "Grandmaster" => "G",
            "Omniversal" => "O",
            "Apex Sovereign" => "A",
            "Military" => "M",
            "Passport" => "P",
            "Symbolic" => "Y",
            _ => "?"
        };
    }
}
