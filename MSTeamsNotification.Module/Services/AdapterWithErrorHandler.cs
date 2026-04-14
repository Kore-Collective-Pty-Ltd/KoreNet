using Microsoft.Bot.Builder;
using Microsoft.Bot.Builder.Integration.AspNet.Core;
using Microsoft.Bot.Builder.TraceExtensions;
using Microsoft.Bot.Connector.Authentication;
using Microsoft.Bot.Schema;
using Microsoft.Extensions.Logging;

namespace MSTeamsNotification.Module.Services;

public class AdapterWithErrorHandler : CloudAdapter
{
    public AdapterWithErrorHandler(
        BotFrameworkAuthentication auth,
        ILogger<AdapterWithErrorHandler> logger)
        : base(auth, logger)
    {
        OnTurnError = async (turnContext, exception) =>
        {
            logger.LogError(exception, "KoreNet Bot error in conversation {ConversationId}: {Message}",
                turnContext.Activity.Conversation?.Id, exception.Message);

            var errorCard = new Attachment
            {
                ContentType = "application/vnd.microsoft.card.adaptive",
                Content = new
                {
                    type = "AdaptiveCard",
                    version = "1.4",
                    body = new object[]
                    {
                        new
                        {
                            type = "TextBlock",
                            text = "\u26a0\ufe0f KoreNet Agent Error",
                            weight = "Bolder",
                            size = "Medium",
                            color = "Attention"
                        },
                        new
                        {
                            type = "TextBlock",
                            text = "An error occurred processing your request. Please try again — if the issue persists contact KoreNet support.",
                            wrap = true
                        },
                        new
                        {
                            type = "TextBlock",
                            text = $"Ref: {exception.GetType().Name} | {DateTime.UtcNow:yyyy-MM-dd HH:mm:ss UTC}",
                            size = "Small",
                            isSubtle = true,
                            wrap = true
                        }
                    }
                }
            };

            await turnContext.SendActivityAsync(MessageFactory.Attachment(errorCard));

            await turnContext.TraceActivityAsync(
                "OnTurnError Trace",
                exception.Message,
                "https://www.botframework.com/schemas/error",
                "TurnError");
        };
    }
}
