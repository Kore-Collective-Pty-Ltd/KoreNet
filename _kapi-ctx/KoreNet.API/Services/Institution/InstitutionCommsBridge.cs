using KoreNet.API.Messaging;
using Microsoft.Extensions.Logging;

namespace KoreNet.API.Services.Institution;

public interface IInstitutionCommsBridge
{
    Task<InstitutionCommsResult> PublishInboundAsync(
        string institutionId,
        string eventType,
        IReadOnlyDictionary<string, object?> payload,
        string correlationId,
        CancellationToken ct = default);

    Task<InstitutionCommsResult> RouteToControlPlanesAsync(
        string institutionId,
        string eventType,
        IReadOnlyDictionary<string, object?> payload,
        IReadOnlyList<string>? controlPlaneIds,
        string correlationId,
        CancellationToken ct = default);
}

public sealed class InstitutionCommsResult
{
    public bool Success { get; init; }
    public string CorrelationId { get; init; } = "";
    public string? InstitutionId { get; init; }
    public IReadOnlyList<string> PublishedTopics { get; init; } = Array.Empty<string>();
    public string? Error { get; init; }
}

public sealed class InstitutionCommsBridge : IInstitutionCommsBridge
{
    private readonly IInstitutionRegistryService _registry;
    private readonly IEventPublisher _eventPublisher;
    private readonly ILogger<InstitutionCommsBridge> _logger;

    public InstitutionCommsBridge(
        IInstitutionRegistryService registry,
        IEventPublisher eventPublisher,
        ILogger<InstitutionCommsBridge> logger)
    {
        _registry = registry;
        _eventPublisher = eventPublisher;
        _logger = logger;
    }

    public async Task<InstitutionCommsResult> PublishInboundAsync(
        string institutionId,
        string eventType,
        IReadOnlyDictionary<string, object?> payload,
        string correlationId,
        CancellationToken ct = default)
    {
        var institution = _registry.GetById(institutionId);
        if (institution == null)
        {
            return new InstitutionCommsResult
            {
                Success = false,
                CorrelationId = correlationId,
                Error = $"Unknown institution: {institutionId}",
            };
        }

        var envelope = new Dictionary<string, object?>
        {
            ["eventType"] = "INSTITUTION_INBOUND",
            ["sourceEventType"] = eventType,
            ["correlationId"] = correlationId,
            ["institutionId"] = institution.Id,
            ["institutionType"] = institution.Type,
            ["payload"] = payload,
            ["timestamp"] = DateTime.UtcNow,
        };

        var topics = institution.InboundTopics.ToList();
        if (topics.Count == 0)
            topics.Add($"institution.{institution.Id.ToLowerInvariant()}.inbound");

        foreach (var topic in topics.Distinct(StringComparer.OrdinalIgnoreCase))
            await _eventPublisher.PublishAsync(topic, envelope, ct);

        await _eventPublisher.PublishAsync("korenet-registry-events", envelope, ct);

        _logger.LogInformation(
            "Institution inbound published institution={InstitutionId} correlationId={CorrelationId} topics={TopicCount}",
            institution.Id, correlationId, topics.Count);

        return new InstitutionCommsResult
        {
            Success = true,
            CorrelationId = correlationId,
            InstitutionId = institution.Id,
            PublishedTopics = topics,
        };
    }

    public async Task<InstitutionCommsResult> RouteToControlPlanesAsync(
        string institutionId,
        string eventType,
        IReadOnlyDictionary<string, object?> payload,
        IReadOnlyList<string>? controlPlaneIds,
        string correlationId,
        CancellationToken ct = default)
    {
        var targets = controlPlaneIds?.Where(t => !string.IsNullOrWhiteSpace(t)).ToList()
            ?? new List<string> { "KORENET", "TEAMS", "GBCC", "SENTINEL" };

        var published = new List<string>();
        foreach (var target in targets)
        {
            var routePayload = new Dictionary<string, object?>(payload)
            {
                ["sourceInstitutionId"] = institutionId,
                ["eventType"] = eventType,
            };
            var result = await PublishInboundAsync(target, eventType, routePayload, correlationId, ct);
            if (result.Success)
                published.AddRange(result.PublishedTopics);
        }

        return new InstitutionCommsResult
        {
            Success = true,
            CorrelationId = correlationId,
            InstitutionId = institutionId,
            PublishedTopics = published.Distinct(StringComparer.OrdinalIgnoreCase).ToList(),
        };
    }
}
