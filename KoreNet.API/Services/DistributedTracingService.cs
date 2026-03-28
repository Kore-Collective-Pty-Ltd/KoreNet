using Microsoft.Extensions.Logging;
using System;
using System.Diagnostics;
using System.Threading.Tasks;

namespace KoreNet.API.Services
{
    public interface IDistributedTracingService
    {
        Activity StartActivity(string activityName, ActivityKind kind = ActivityKind.Internal);
        void AddEvent(Activity activity, string eventName, params (string key, object value)[] attributes);
        void SetStatus(Activity activity, ActivityStatusCode statusCode, string description = null);
        void AddTag(Activity activity, string key, object value);
    }

    public class DistributedTracingService : IDistributedTracingService
    {
        private readonly ILogger<DistributedTracingService> _logger;
        private readonly ActivitySource _activitySource;

        public DistributedTracingService(ILogger<DistributedTracingService> logger)
        {
            _logger = logger;
            _activitySource = new ActivitySource("KoreNet.Orchestration", "1.0.0");
        }

        public Activity StartActivity(string activityName, ActivityKind kind = ActivityKind.Internal)
        {
            var activity = _activitySource.StartActivity(activityName, kind);

            if (activity != null)
            {
                activity.SetTag("service.name", "korenet-orchestration");
                activity.SetTag("service.version", "77777.7.7");
                activity.SetTag("environment", "production");
            }

            _logger.LogDebug("Started activity: {ActivityName}", activityName);

            return activity;
        }

        public void AddEvent(Activity activity, string eventName, params (string key, object value)[] attributes)
        {
            if (activity == null) return;

            var tags = new ActivityTagsCollection();
            foreach (var (key, value) in attributes)
            {
                tags.Add(key, value);
            }

            activity.AddEvent(new ActivityEvent(eventName, tags: tags));
        }

        public void SetStatus(Activity activity, ActivityStatusCode statusCode, string description = null)
        {
            if (activity == null) return;

            activity.SetStatus(statusCode, description);

            if (statusCode == ActivityStatusCode.Error)
            {
                _logger.LogError("Activity error: {Description}", description);
            }
        }

        public void AddTag(Activity activity, string key, object value)
        {
            activity?.SetTag(key, value);
        }
    }
}
