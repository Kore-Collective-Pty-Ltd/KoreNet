using Azure.Messaging.ServiceBus;
using Common.Fabric.Messaging;
using Fabric.Data.Data;
using Fabric.Data.Data.Models;
using Microsoft.EntityFrameworkCore;
using System.Text.Json;

namespace EternalGateway.Module.Services;

public interface ITreatyRegistryService
{
    Task<SovereignTreaty> RegisterAsync(
        string treatyName,
        string partAId, string partAJurisdiction, string partAConstitutionHash,
        string partBId, string partBJurisdiction, string partBConstitutionHash,
        string permittedScopes, DateTimeOffset? expiresAt, int withdrawalNoticeDays,
        CancellationToken ct);

    Task<SovereignTreaty?> GetAsync(Guid treatyId, CancellationToken ct);

    Task<IReadOnlyList<SovereignTreaty>> GetActiveTreatiesAsync(
        string sovereignId, string requiredScope, CancellationToken ct);

    Task<bool> IsAuthorizedAsync(
        string sovereignAId, string sovereignBId, string scope, CancellationToken ct);

    Task SuspendAsync(Guid treatyId, string reason, CancellationToken ct);
    Task WithdrawAsync(Guid treatyId, string reason, CancellationToken ct);
}

public sealed class TreatyRegistryService : ITreatyRegistryService
{
    private readonly FabricDbContext _db;
    private readonly ServiceBusSender _sender;
    private readonly ILogger<TreatyRegistryService> _logger;

    public TreatyRegistryService(
        FabricDbContext db,
        ServiceBusSender sender,
        ILogger<TreatyRegistryService> logger)
    {
        _db = db;
        _sender = sender;
        _logger = logger;
    }

    public async Task<SovereignTreaty> RegisterAsync(
        string treatyName,
        string partAId, string partAJurisdiction, string partAConstitutionHash,
        string partBId, string partBJurisdiction, string partBConstitutionHash,
        string permittedScopes, DateTimeOffset? expiresAt, int withdrawalNoticeDays,
        CancellationToken ct)
    {
        var correlationId = Guid.NewGuid();

        // The participant pair is symmetric, so (A,B) and (B,A) denote the same treaty.
        var existing = await _db.EternalGatewayTreaties
            .Where(t =>
                t.Status == "ACTIVE" &&
                t.TreatyName == treatyName &&
                ((t.ParticipantASovereignId == partAId && t.ParticipantBSovereignId == partBId) ||
                 (t.ParticipantASovereignId == partBId && t.ParticipantBSovereignId == partAId)))
            .ToListAsync(ct);

        if (existing.Count > 0)
        {
            var match = existing.FirstOrDefault(t => ScopesEquivalent(t.PermittedScopes, permittedScopes));
            if (match is null)
            {
                throw new InvalidOperationException(
                    $"An ACTIVE treaty '{treatyName}' already exists between {partAId} and {partBId} " +
                    "with different permitted scopes. Suspend or withdraw it before registering different terms.");
            }

            _logger.LogInformation(
                "Treaty registration is idempotent; returning existing treaty. TreatyId={TreatyId} ParticipantA={A} ParticipantB={B} CorrelationId={CorrelationId}",
                match.TreatyId, partAId, partBId, correlationId);

            return match;
        }

        var treaty = new SovereignTreaty
        {
            TreatyName = treatyName,
            ParticipantASovereignId = partAId,
            ParticipantAJurisdiction = partAJurisdiction,
            ParticipantAConstitutionHash = partAConstitutionHash,
            ParticipantBSovereignId = partBId,
            ParticipantBJurisdiction = partBJurisdiction,
            ParticipantBConstitutionHash = partBConstitutionHash,
            PermittedScopes = permittedScopes,
            ExpiresAt = expiresAt,
            WithdrawalNoticeDays = withdrawalNoticeDays
        };

        _db.EternalGatewayTreaties.Add(treaty);
        await _db.SaveChangesAsync(ct);

        _logger.LogInformation(
            "Treaty registered. TreatyId={TreatyId} ParticipantA={A} ParticipantB={B} Scopes={Scopes} CorrelationId={CorrelationId}",
            treaty.TreatyId, partAId, partBId, permittedScopes, correlationId);

        _ = PublishEventAsync(treaty, "TREATY_REGISTERED", correlationId);
        return treaty;
    }

    private static bool ScopesEquivalent(string left, string right)
    {
        var l = left.Split(',', StringSplitOptions.RemoveEmptyEntries | StringSplitOptions.TrimEntries);
        var r = right.Split(',', StringSplitOptions.RemoveEmptyEntries | StringSplitOptions.TrimEntries);
        return new HashSet<string>(l, StringComparer.OrdinalIgnoreCase)
            .SetEquals(new HashSet<string>(r, StringComparer.OrdinalIgnoreCase));
    }

    public Task<SovereignTreaty?> GetAsync(Guid treatyId, CancellationToken ct) =>
        _db.EternalGatewayTreaties.Include(t => t.Signatures)
            .FirstOrDefaultAsync(t => t.TreatyId == treatyId, ct);

    public async Task<IReadOnlyList<SovereignTreaty>> GetActiveTreatiesAsync(
        string sovereignId, string requiredScope, CancellationToken ct)
    {
        var now = DateTimeOffset.UtcNow;
        var treaties = await _db.EternalGatewayTreaties
            .Where(t =>
                t.Status == "ACTIVE" &&
                (t.ExpiresAt == null || t.ExpiresAt > now) &&
                (t.ParticipantASovereignId == sovereignId || t.ParticipantBSovereignId == sovereignId))
            .ToListAsync(ct);

        return treaties
            .Where(t => t.HasScope(requiredScope))
            .ToList()
            .AsReadOnly();
    }

    public async Task<bool> IsAuthorizedAsync(
        string sovereignAId, string sovereignBId, string scope, CancellationToken ct)
    {
        var now = DateTimeOffset.UtcNow;
        var candidates = await _db.EternalGatewayTreaties
            .Where(t =>
                t.Status == "ACTIVE" &&
                (t.ExpiresAt == null || t.ExpiresAt > now) &&
                ((t.ParticipantASovereignId == sovereignAId && t.ParticipantBSovereignId == sovereignBId) ||
                 (t.ParticipantASovereignId == sovereignBId && t.ParticipantBSovereignId == sovereignAId)))
            .ToListAsync(ct);

        return candidates.Any(t => t.HasScope(scope));
    }

    public async Task SuspendAsync(Guid treatyId, string reason, CancellationToken ct)
    {
        var treaty = await _db.EternalGatewayTreaties.FindAsync([treatyId], ct)
            ?? throw new KeyNotFoundException($"Treaty {treatyId} not found.");
        treaty.Suspend(reason);
        await _db.SaveChangesAsync(ct);
        _ = PublishEventAsync(treaty, "TREATY_SUSPENDED", Guid.NewGuid());
    }

    public async Task WithdrawAsync(Guid treatyId, string reason, CancellationToken ct)
    {
        var treaty = await _db.EternalGatewayTreaties.FindAsync([treatyId], ct)
            ?? throw new KeyNotFoundException($"Treaty {treatyId} not found.");
        treaty.Withdraw(reason);
        await _db.SaveChangesAsync(ct);
        _ = PublishEventAsync(treaty, "TREATY_WITHDRAWN", Guid.NewGuid());
    }

    private async Task PublishEventAsync(SovereignTreaty treaty, string eventType, Guid correlationId)
    {
        try
        {
            var payload = new
            {
                EventType = eventType,
                treaty.TreatyId,
                treaty.ParticipantASovereignId,
                treaty.ParticipantBSovereignId,
                treaty.Status,
                CorrelationId = correlationId,
                Timestamp = DateTimeOffset.UtcNow
            };
            var message = new ServiceBusMessage(JsonSerializer.Serialize(payload))
            {
                CorrelationId = correlationId.ToString(),
                Subject = eventType
            };
            EventEnvelopeStamping.Apply(message, payload, "service:eternal-gateway-module"); // PUB-05
            await _sender.SendMessageAsync(message);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex,
                "Failed to publish treaty event. EventType={EventType} TreatyId={TreatyId} CorrelationId={CorrelationId}",
                eventType, treaty.TreatyId, correlationId);
        }
    }
}
