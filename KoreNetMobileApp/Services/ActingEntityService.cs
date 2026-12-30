using KoreNetMobileApp.Models;
using KoreNetMobileApp.Services.Api;

namespace KoreNetMobileApp.Services;

/// <summary>
/// The organisation/legal entity the user is currently acting as. Sent as
/// `X-Acting-Entity` on every request so the backend remains authoritative on
/// whether the caller may act for that entity. Selection persists in
/// SecureStorage and never overrides backend entitlement checks.
/// </summary>
public interface IActingEntityService
{
    /// <summary>Currently selected entity id; null = no explicit context.</summary>
    string? CurrentEntityId { get; }

    /// <summary>Currently selected entity, if resolvable from the last list.</summary>
    OrganisationContext? Current { get; }

    /// <summary>Entities the caller is entitled to act for (from backend).</summary>
    IReadOnlyList<OrganisationContext> Organisations { get; }

    string? LoadError { get; }
    event EventHandler? EntityChanged;

    /// <summary>Load/refresh the organisation list. Returns an error message or null.</summary>
    Task<string?> LoadOrganisationsAsync(CancellationToken cancellationToken = default);

    /// <summary>Select the active entity. Only ids present in Organisations are accepted.</summary>
    Task<bool> SelectAsync(string entityId, CancellationToken cancellationToken = default);

    Task ClearAsync();
}

public sealed class ActingEntityService : IActingEntityService
{
    private const string StorageKey = "korenet.acting_entity";

    // Lazy resolve to break the DI cycle: this service feeds KoreNetApiClient
    // (X-Acting-Entity header) while also consuming the API surface itself.
    private readonly IServiceProvider _services;
    private long _generation;
    private List<OrganisationContext> _organisations = new();

    public ActingEntityService(IServiceProvider services)
    {
        _services = services;
    }

    private IKoreNetApiService Api => _services.GetRequiredService<IKoreNetApiService>();

    public string? CurrentEntityId { get; private set; }
    public OrganisationContext? Current { get; private set; }
    public IReadOnlyList<OrganisationContext> Organisations => _organisations;

    public string? LoadError { get; private set; }
    public event EventHandler? EntityChanged;

    public async Task<string?> LoadOrganisationsAsync(CancellationToken cancellationToken = default)
    {
        var generation = ++_generation;
        ApiResult<List<OrganisationContext>> result;
        string? stored;
        try
        {
            result = await Api.GetOrganisationsAsync(cancellationToken);
            stored = result.Success && result.Data is { Count: > 0 }
                ? await SecureStorage.Default.GetAsync(StorageKey) : null;
        }
        catch (OperationCanceledException) when (cancellationToken.IsCancellationRequested) { throw; }
        catch (Exception)
        {
            result = ApiResult<List<OrganisationContext>>.Fail(new KoreNetError(ApiErrorKind.Unknown,
                "Organisation refresh failed", "Could not load organisations. Refresh to try again."));
            stored = null;
        }
        if (generation != _generation) return "Organisation selection changed. Refresh.";
        Current = null;
        CurrentEntityId = null;
        _organisations.Clear();
        LoadError = result.Success
            ? OrganisationScope.Validate(result.Data)
            : OrganisationScope.Failure(result.Error);
        if (LoadError is not null)
        {
            EntityChanged?.Invoke(this, EventArgs.Empty);
            return LoadError;
        }
        _organisations = result.Data!;

        // Restore a persisted selection only if still entitled.
        if (stored is not null)
        {
            var match = _organisations.FirstOrDefault(o => o.Id == stored);
            if (match is not null)
            {
                CurrentEntityId = stored;
                Current = match;
            }
            else
            {
                SecureStorage.Default.Remove(StorageKey);
            }
        }
        if (Current is null && _organisations.Count == 1)
        {
            // Single-entity users default to it without being asked.
            CurrentEntityId = _organisations[0].Id;
            Current = _organisations[0];
        }

        EntityChanged?.Invoke(this, EventArgs.Empty);
        return null;
    }

    public async Task<bool> SelectAsync(string entityId, CancellationToken cancellationToken = default)
    {
        var match = _organisations.FirstOrDefault(o => o.Id == entityId);
        if (match is null) return false; // not entitled / unknown — refuse silently selecting it

        ++_generation;
        CurrentEntityId = entityId;
        Current = match;
        await SecureStorage.Default.SetAsync(StorageKey, entityId);
        EntityChanged?.Invoke(this, EventArgs.Empty);
        return true;
    }

    public Task ClearAsync()
    {
        ++_generation;
        LoadError = null;
        _organisations.Clear();
        CurrentEntityId = null;
        Current = null;
        SecureStorage.Default.Remove(StorageKey);
        EntityChanged?.Invoke(this, EventArgs.Empty);
        return Task.CompletedTask;
    }
}
