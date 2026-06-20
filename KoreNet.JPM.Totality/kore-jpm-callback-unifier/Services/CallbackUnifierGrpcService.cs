using System.Threading.Tasks;
using Grpc.Core;
using Microsoft.Extensions.Logging;
using KoreNet.JPM.CallbackUnifier.Models;

namespace KoreNet.JPM.CallbackUnifier.Services
{
    public class CallbackUnifierGrpcService
    {
        private readonly ILogger<CallbackUnifierGrpcService> _logger;
        private readonly ICallbackUnifierService _callbackService;
        private readonly IWebhookService _webhookService;
        private readonly INotificationService _notificationService;

        public CallbackUnifierGrpcService(
            ILogger<CallbackUnifierGrpcService> logger,
            ICallbackUnifierService callbackService,
            IWebhookService webhookService,
            INotificationService notificationService)
        {
            _logger = logger;
            _callbackService = callbackService;
            _webhookService = webhookService;
            _notificationService = notificationService;
        }
    }
}
