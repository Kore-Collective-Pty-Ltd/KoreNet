using System.Collections.ObjectModel;
using System.Text.Json;
using CommunityToolkit.Mvvm.ComponentModel;
using CommunityToolkit.Mvvm.Input;
using Sentinel.Core.Models;
using Sentinel.Core.Services;
using SentinelMobileApp.Services;

namespace SentinelMobileApp.ViewModels;

public partial class MainViewModel : ObservableObject
{
    private readonly ITriggerService _triggerService;
    private readonly IKeyVaultService _keyVaultService;

    [ObservableProperty] 
    private bool _isBusy;
    
    [ObservableProperty]
    private string _userPrompt = string.Empty;
    
    [ObservableProperty]
    private string _selectedModel = "gpt-4o-mini";

    public bool IsNotBusy => !IsBusy;

    public ObservableCollection<LogEntry> LogEntries { get; } = new();
    public ObservableCollection<ChatMessage> ChatMessages { get; } = new();
    
    public ObservableCollection<string> AvailableModels { get; } = new()
    {
        "gpt-4o-mini", 
        "gpt-4o", 
        "gpt-4o-turbo",
        "gpt-4-turbo",
        "gpt-4-turbo-preview",
        "gpt-4.1-preview",
        "o3-pro",
        "o4-mini", 
        "o3",
        "o3-mini",
        "o1",
        "o1-preview",
        "o1-mini",
        "computer-use-preview",
        "gpt-4.5-preview",
        "claude-3.5-sonnet",
        "claude-3-opus",
        "claude-3-sonnet", 
        "claude-3-haiku",
        "gemini-pro",
        "gemini-ultra",
        "gemini-1.5-pro",
        "gemini-1.5-flash",
        "azure-gpt-4o",
        "azure-gpt-4-turbo",
        "azure-gpt-35-turbo",
        "mistral-large",
        "llama-3-70b",
        "code-llama-34b",
        "deepseek-coder",
        "perplexity-sonar",
        "model-router", 
        "dalle-3",
        "dalle-2",
        "midjourney-v6",
        "stable-diffusion-xl",
        "sora-1",
        "runway-gen2",
        "world-class-expert",
        "banking-specialist",
        "compliance-master",
        "security-architect"
    };

    public MainViewModel(ITriggerService triggerService, IKeyVaultService keyVaultService)
    {
        _triggerService = triggerService;
        _keyVaultService = keyVaultService;
        
        LogEntries.Add(new LogEntry { Message = "Sentinel Mobile App initialized with enhanced agent training", Timestamp = DateTime.Now });
        LogEntries.Add(new LogEntry { Message = "✅ Oracle persona integrated - Predictive Intelligence active", Timestamp = DateTime.Now });
        LogEntries.Add(new LogEntry { Message = "🎬 Video generation ready - All 7 personas with banking integrity oath", Timestamp = DateTime.Now });
    }

    partial void OnIsBusyChanged(bool value)
    {
        OnPropertyChanged(nameof(IsNotBusy));
    }

    [RelayCommand]
    private async Task SendChatAsync()
    {
        if (string.IsNullOrWhiteSpace(UserPrompt))
        {
            await ShowAlert("Please enter a prompt");
            return;
        }

        IsBusy = true;
        try
        {
            var trigger = new KrptTrigger
            {
                Type = "chat",
                ActionRequired = "AI_CHAT_REQUEST",
                Signature = await _keyVaultService.GetSignatureAsync(),
                SignerId = await _keyVaultService.GetSignerIdAsync(),
                Payload = JsonSerializer.SerializeToElement(new {
                    model = SelectedModel,
                    prompt = UserPrompt
                })
            };
            
            ChatMessages.Add(new ChatMessage
            {
                Content = UserPrompt,
                Sender = "You",
                Avatar = "👤",
                IsUser = true,
                Timestamp = DateTime.Now
            });

            var result = await _triggerService.SendTriggerAsync(trigger);
            
            ChatMessages.Add(new ChatMessage
            {
                Content = result,
                Sender = SelectedModel,
                Avatar = "🤖",
                IsUser = false,
                Timestamp = DateTime.Now
            });
            
            LogEntries.Add(new LogEntry 
            { 
                Message = $"AI ({SelectedModel}): {result}", 
                Timestamp = DateTime.Now 
            });
            
            UserPrompt = string.Empty;
        }
        catch (Exception ex)
        {
            LogEntries.Add(new LogEntry 
            { 
                Message = $"Error: {ex.Message}", 
                Timestamp = DateTime.Now 
            });
        }
        finally
        {
            IsBusy = false;
        }
    }

    [RelayCommand]
    private async Task RunBicepAsync()
    {
        IsBusy = true;
        try
        {
            var trigger = new KrptTrigger
            {
                Type = "infrastructure_deployment",
                ActionRequired = "DEPLOY_BICEP_TEMPLATE",
                Signature = await _keyVaultService.GetSignatureAsync(),
                SignerId = await _keyVaultService.GetSignerIdAsync(),
                Payload = JsonSerializer.SerializeToElement(new {
                    template = "main.bicep",
                    environment = "production",
                    location = "southafricanorth"
                })
            };
            
            var result = await _triggerService.SendTriggerAsync(trigger);
            LogEntries.Add(new LogEntry 
            { 
                Message = $"Bicep Deployment: {result}", 
                Timestamp = DateTime.Now 
            });
        }
        catch (Exception ex)
        {
            LogEntries.Add(new LogEntry 
            { 
                Message = $"Bicep Error: {ex.Message}", 
                Timestamp = DateTime.Now 
            });
        }
        finally
        {
            IsBusy = false;
        }
    }

    [RelayCommand]
    private async Task RunHelmAsync()
    {
        IsBusy = true;
        try
        {
            var trigger = new KrptTrigger
            {
                Type = "infrastructure_deployment",
                ActionRequired = "DEPLOY_HELM_CHART",
                Signature = await _keyVaultService.GetSignatureAsync(),
                SignerId = await _keyVaultService.GetSignerIdAsync(),
                Payload = JsonSerializer.SerializeToElement(new {
                    chart = "sentinel-api",
                    @namespace = "sentinel-prod",
                    values = new { replicas = 3, image = "korenetsaacr.azurecr.io/sentinel-api:latest" }
                })
            };
            
            var result = await _triggerService.SendTriggerAsync(trigger);
            LogEntries.Add(new LogEntry 
            { 
                Message = $"Helm Deployment: {result}", 
                Timestamp = DateTime.Now 
            });
        }
        catch (Exception ex)
        {
            LogEntries.Add(new LogEntry 
            { 
                Message = $"Helm Error: {ex.Message}", 
                Timestamp = DateTime.Now 
            });
        }
        finally
        {
            IsBusy = false;
        }
    }

    [RelayCommand]
    private async Task RunChaosTestAsync()
    {
        IsBusy = true;
        try
        {
            var trigger = new KrptTrigger
            {
                Type = "chaos_test",
                ActionRequired = "EXECUTE_CHAOS_TEST",
                Signature = await _keyVaultService.GetSignatureAsync(),
                SignerId = await _keyVaultService.GetSignerIdAsync(),
                Payload = JsonSerializer.SerializeToElement(new {
                    testType = "network_partition",
                    duration = "5m",
                    target = "sentinel-api"
                })
            };
            
            var result = await _triggerService.SendTriggerAsync(trigger);
            LogEntries.Add(new LogEntry 
            { 
                Message = $"Chaos Test: {result}", 
                Timestamp = DateTime.Now 
            });
        }
        catch (Exception ex)
        {
            LogEntries.Add(new LogEntry 
            { 
                Message = $"Chaos Test Error: {ex.Message}", 
                Timestamp = DateTime.Now 
            });
        }
        finally
        {
            IsBusy = false;
        }
    }

    [RelayCommand]
    private async Task GenerateVideoAsync()
    {
        IsBusy = true;
        try
        {
            var trigger = new KrptTrigger
            {
                Type = "video_generation",
                ActionRequired = "GENERATE_SORA_VIDEO",
                Signature = await _keyVaultService.GetSignatureAsync(),
                SignerId = await _keyVaultService.GetSignerIdAsync(),
                Payload = JsonSerializer.SerializeToElement(new {
                    prompt = @"Professional corporate boardroom with mahogany table and city skyline backdrop. 
                        Seven distinguished personas enter one by one: Bryan Fury (Lead Orchestrator), 
                        The Trickster (Chaos Engineer), The Dominatrix (Compliance Guardian), The Scribe (Documentation Specialist), 
                        Frontliners (Operational Excellence), Hardkore Team (Performance Optimization), 
                        and Oracle (Predictive Intelligence). Each introduces their role and expertise. 
                        All seven then raise hands in unison and recite: 
                        'We uphold the highest standards of banking integrity, compliance, and security—user trust above all.' 
                        Epic orchestral finale with golden light. 4K corporate presentation style.",
                    duration = "10 minutes",
                    resolution = "3840x2160",
                    style = "corporate_professional",
                    personas = new[] { "Bryan Fury", "The Trickster", "The Dominatrix", "The Scribe", "Frontliners", "Hardkore Team", "Oracle" },
                    endpoint = "SoraVideoEndpoint"
                })
            };
            
            var result = await _triggerService.SendTriggerAsync(trigger);
            LogEntries.Add(new LogEntry 
            { 
                Message = $"✅ 10-minute personas introduction video submitted to SoraVideoEndpoint: {result}", 
                Timestamp = DateTime.Now 
            });
            LogEntries.Add(new LogEntry 
            { 
                Message = "📹 Video: All 7 personas introduce skills + banking integrity oath: 'We uphold the highest standards of banking integrity, compliance, and security—user trust above all.'", 
                Timestamp = DateTime.Now 
            });
        }
        catch (Exception ex)
        {
            LogEntries.Add(new LogEntry 
            { 
                Message = $"Video Generation Error: {ex.Message}", 
                Timestamp = DateTime.Now 
            });
        }
        finally
        {
            IsBusy = false;
        }
    }

    private async Task ShowAlert(string message)
    {
        if (Application.Current?.MainPage != null)
        {
            await Application.Current.MainPage.DisplayAlert("Alert", message, "OK");
        }
    }

    [RelayCommand]
    private void ClearChat()
    {
        ChatMessages.Clear();
        LogEntries.Add(new LogEntry 
        { 
            Message = "Chat conversation cleared", 
            Timestamp = DateTime.Now 
        });
    }

    [RelayCommand]
    private async Task RunEnhancedTrainingAsync()
    {
        IsBusy = true;
        try
        {
            var trigger = new KrptTrigger
            {
                Type = "enhanced_training",
                ActionRequired = "EXECUTE_AGENT_TRAINING",
                Signature = await _keyVaultService.GetSignatureAsync(),
                SignerId = await _keyVaultService.GetSignerIdAsync(),
                Payload = JsonSerializer.SerializeToElement(new {
                    trainingType = "comprehensive_persona_integration",
                    personas = new[] { "Bryan Fury", "The Trickster", "The Dominatrix", "The Scribe", "Frontliners", "Hardkore Team", "Oracle" },
                    features = new[] { "video_generation", "banking_compliance", "predictive_intelligence", "chaos_engineering" },
                    oath = "We uphold the highest standards of banking integrity, compliance, and security—user trust above all.",
                    version = "2025.07.01-enhanced"
                })
            };
            
            var result = await _triggerService.SendTriggerAsync(trigger);
            LogEntries.Add(new LogEntry 
            { 
                Message = $"🚀 Enhanced Agent Training Completed: {result}", 
                Timestamp = DateTime.Now 
            });
            LogEntries.Add(new LogEntry 
            { 
                Message = "📱 Mobile APK ready with Oracle persona + video generation capabilities", 
                Timestamp = DateTime.Now 
            });
        }
        catch (Exception ex)
        {
            LogEntries.Add(new LogEntry 
            { 
                Message = $"Enhanced Training Error: {ex.Message}", 
                Timestamp = DateTime.Now 
            });
        }
        finally
        {
            IsBusy = false;
        }
    }

    [RelayCommand]
    private async Task GetContextualAIHelp()
    {
        var contextualPrompt = DetermineContextualPrompt();
        UserPrompt = contextualPrompt;
        await SendChatAsync();
    }
    
    private string DetermineContextualPrompt()
    {
        var contextualPrompts = new[]
        {
            "Analyze current system performance and suggest optimizations",
            "Review security configurations and recommend improvements",
            "Provide guidance on vault management best practices",
            "Suggest persona training enhancements for maximum efficiency",
            "Recommend AI model selection for current task complexity",
            "Analyze deployment status and suggest next steps",
            "Review compliance status and suggest improvements",
            "Analyze infrastructure health and recommend actions"
        };
        
        var random = new Random();
        return contextualPrompts[random.Next(contextualPrompts.Length)];
    }
}

public class LogEntry
{
    public string Message { get; set; } = string.Empty;
    public DateTime Timestamp { get; set; }
}

public class ChatMessage
{
    public string Content { get; set; } = string.Empty;
    public string Sender { get; set; } = string.Empty;
    public string Avatar { get; set; } = string.Empty;
    public bool IsUser { get; set; }
    public DateTime Timestamp { get; set; }
}
