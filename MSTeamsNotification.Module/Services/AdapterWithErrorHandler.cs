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

            var errorActivity = KoreNetMessageFactory.Card(
                "\u26a0\ufe0f KoreNet Agent Error",
                "An error occurred processing your request. Please try again — if the issue persists contact KoreNet support.",
                $"Ref: {exception.GetType().Name} | {DateTime.UtcNow:yyyy-MM-dd HH:mm:ss} UTC");

            await turnContext.SendActivityAsync(errorActivity);

            await turnContext.TraceActivityAsync(
                "OnTurnError Trace",
                exception.Message,
                "https://www.botframework.com/schemas/error",
                "TurnError");
        };
    }
}
