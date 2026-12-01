using System.Text.Json;
using System.Text.Json.Nodes;
using Microsoft.EntityFrameworkCore;
using UniversalOnboarding.Module.Data;
using UniversalOnboarding.Module.Entities;

namespace UniversalOnboarding.Module.Services;

/// <summary>
/// §2 operational systems of record — one compact dispatcher over the ten
/// registry tables (notifications, sla-definitions, support-cases, integrations,
/// configuration, documents, credentials, certificates, roles, permissions).
/// Fails closed on unknown registry names. Domain rules enforced here:
/// credential keyvault_ref is mandatory (kv:// only, never secret material),
/// credential transitions are guarded (ACTIVE→ROTATING→ACTIVE|EXPIRED|REVOKED),
/// notification delivery follows QUEUED→SENT|FAILED with SUPPRESSED terminal,
/// certificates sweep VALID→EXPIRING(&lt;30d)→EXPIRED, and configuration upserts
/// append version = max+1 per (scope, scope_ref, key) — never overwrite.
/// Every write is audit-fabric logged under a REG- correlation id (or the
/// row's own correlation id where it carries one).
/// </summary>
public class OperationalRegistryService : IScopedService
{
    private static readonly JsonSerializerOptions JsonOpts = new(JsonSerializerDefaults.Web);

    /// <summary>Result of an upsert — id of the stored row and whether it was inserted.</summary>
    public record UpsertResult(Guid Id, bool Created);

    /// <summary>Registry descriptor for GET /api/registries.</summary>
    public record RegistrySummary(string Name, string Entity, string Table, bool TenantScoped, int Count);

    /// <summary>Certificate sweep outcome.</summary>
    public record SweepResult(int Evaluated, int Expired, int Expiring, int Renewed);

    private readonly OnboardingDbContext _db;
    private readonly AuditFabric _audit;

    public OperationalRegistryService(OnboardingDbContext db, AuditFabric audit)
    {
        _db = db;
        _audit = audit;
    }

    // =====================================================================
    // Dispatch table — static name → entity metadata, built once.
    // =====================================================================

    /// <summary>Domain hooks: Validate(stored, previousState) → error or null; AfterUpsert(stored, previousState) post-merge fixups.</summary>
    private sealed record RegistryHooks(
        Func<object, string?, string?>? Validate = null,
        Action<object, string?>? AfterUpsert = null);

    private sealed record RegistryMeta(
        string Name,
        Type ClrType,
        string PkProperty,
        string? TenantProperty,
        string? StateProperty,
        Func<JsonObject, object> Materialize,
        Func<object, Guid> IdOf,
        Func<OnboardingDbContext, Guid, CancellationToken, Task<object?>> Find,
        Func<OnboardingDbContext, string?, int, CancellationToken, Task<List<object>>> List,
        Func<OnboardingDbContext, CancellationToken, Task<int>> Count,
        RegistryHooks Hooks);

    private static RegistryMeta Meta<T>(
        string name, string pkProperty, string? tenantProperty,
        string? stateProperty = null, RegistryHooks? hooks = null)
        where T : class, new()
    {
        var pk = typeof(T).GetProperty(pkProperty)
            ?? throw new InvalidOperationException($"{typeof(T).Name}.{pkProperty} missing");
        return new RegistryMeta(
            name, typeof(T), pkProperty, tenantProperty, stateProperty,
            Materialize: payload => payload.Deserialize<T>(JsonOpts)
                ?? throw new ArgumentException($"registry '{name}' payload did not materialise a {typeof(T).Name}"),
            IdOf: e => pk.GetValue(e) is Guid g ? g : Guid.Empty,
            Find: async (db, id, ct) => await db.Set<T>()
                .FirstOrDefaultAsync(e => EF.Property<Guid>(e, pkProperty) == id, ct),
            List: async (db, tenantId, take, ct) =>
            {
                IQueryable<T> q = db.Set<T>();
                if (tenantProperty is not null && !string.IsNullOrWhiteSpace(tenantId))
                    q = q.Where(e => EF.Property<string>(e, tenantProperty) == tenantId);
                return await q.OrderBy(e => EF.Property<Guid>(e, pkProperty))
                    .Take(take).Cast<object>().ToListAsync(ct);
            },
            Count: (db, ct) => db.Set<T>().CountAsync(ct),
            Hooks: hooks ?? new RegistryHooks());
    }

    private static readonly Dictionary<string, RegistryMeta> Registries =
        new(StringComparer.OrdinalIgnoreCase)
        {
            ["notifications"] = Meta<NotificationEntity>("notifications",
                nameof(NotificationEntity.NotificationId), tenantProperty: null,
                stateProperty: nameof(NotificationEntity.State),
                hooks: new RegistryHooks(ValidateNotification, AfterNotification)),
            ["sla-definitions"] = Meta<SlaDefinitionEntity>("sla-definitions",
                nameof(SlaDefinitionEntity.SlaId), nameof(SlaDefinitionEntity.TenantId),
                hooks: new RegistryHooks(ValidateSla)),
            ["support-cases"] = Meta<SupportCaseEntity>("support-cases",
                nameof(SupportCaseEntity.CaseId), nameof(SupportCaseEntity.TenantId),
                stateProperty: nameof(SupportCaseEntity.State),
                hooks: new RegistryHooks(ValidateSupportCase, AfterSupportCase)),
            ["integrations"] = Meta<IntegrationRegistryEntity>("integrations",
                nameof(IntegrationRegistryEntity.IntegrationId), nameof(IntegrationRegistryEntity.TenantId),
                stateProperty: nameof(IntegrationRegistryEntity.Status),
                hooks: new RegistryHooks(ValidateIntegration)),
            ["configuration"] = Meta<ConfigurationItemEntity>("configuration",
                nameof(ConfigurationItemEntity.ConfigId), tenantProperty: null),
            ["documents"] = Meta<DocumentMetadataEntity>("documents",
                nameof(DocumentMetadataEntity.DocMetaId), nameof(DocumentMetadataEntity.TenantId),
                hooks: new RegistryHooks(ValidateDocument)),
            ["credentials"] = Meta<CredentialMetadataEntity>("credentials",
                nameof(CredentialMetadataEntity.CredMetaId), nameof(CredentialMetadataEntity.TenantId),
                stateProperty: nameof(CredentialMetadataEntity.State),
                hooks: new RegistryHooks(ValidateCredential)),
            ["certificates"] = Meta<CertificateRegistryEntity>("certificates",
                nameof(CertificateRegistryEntity.CertId), nameof(CertificateRegistryEntity.TenantId),
                stateProperty: nameof(CertificateRegistryEntity.State),
                hooks: new RegistryHooks(ValidateCertificate)),
            ["roles"] = Meta<RoleDefinitionEntity>("roles",
                nameof(RoleDefinitionEntity.RoleId), tenantProperty: null,
                hooks: new RegistryHooks(ValidateRole)),
            ["permissions"] = Meta<PermissionEntity>("permissions",
                nameof(PermissionEntity.PermissionId), tenantProperty: null,
                hooks: new RegistryHooks(ValidatePermission)),
        };

    /// <summary>The registry names the dispatcher accepts — anything else fails closed.</summary>
    public static IReadOnlyCollection<string> Names => Registries.Keys.ToList().AsReadOnly();

    private static RegistryMeta Resolve(string name)
        => Registries.TryGetValue((name ?? string.Empty).Trim(), out var meta)
            ? meta
            : throw new ArgumentException(
                $"unknown operational registry '{name}' — known registries: " +
                string.Join(", ", Registries.Keys.Order()));

    private static string NewCorrelation() => $"REG-{Guid.NewGuid():N}";

    // =====================================================================
    // Generic read surface
    // =====================================================================

    /// <summary>List rows of a registry, optionally tenant-filtered (tenant-less registries ignore the filter).</summary>
    public async Task<IReadOnlyList<object>> ListAsync(
        string name, string? tenantId = null, int take = 100, CancellationToken ct = default)
    {
        var meta = Resolve(name);
        take = take <= 0 ? 100 : Math.Min(take, 500);
        return await meta.List(_db, tenantId, take, ct);
    }

    /// <summary>Fetch one row by primary key; null when absent.</summary>
    public async Task<object?> GetAsync(string name, Guid id, CancellationToken ct = default)
    {
        var meta = Resolve(name);
        return await meta.Find(_db, id, ct);
    }

    /// <summary>Registry names + entity/table mapping + row counts (GET /api/registries).</summary>
    public async Task<IReadOnlyList<RegistrySummary>> SummariesAsync(CancellationToken ct = default)
    {
        var list = new List<RegistrySummary>();
        foreach (var meta in Registries.Values.OrderBy(m => m.Name))
        {
            var et = _db.Model.FindEntityType(meta.ClrType);
            var tableName = et?.GetTableName();
            var table = et is null || tableName is null ? meta.Name
                : et.GetSchema() is { } schema ? $"{schema}.{tableName}"
                : tableName;
            list.Add(new RegistrySummary(meta.Name, meta.ClrType.Name, table,
                meta.TenantProperty is not null, await meta.Count(_db, ct)));
        }
        return list;
    }

    // =====================================================================
    // Upsert — insert when the pk is absent/empty, merge otherwise.
    // =====================================================================

    /// <summary>
    /// Insert or merge a registry row from a JSON payload. On update only the
    /// properties present in the payload are applied (patch semantics); pk,
    /// row_version and creation timestamps are never overwritten. Domain hooks
    /// run after the merge so guards evaluate the resulting row. The
    /// 'configuration' registry is diverted to append-version semantics.
    /// </summary>
    public async Task<UpsertResult> UpsertAsync(
        string name, JsonObject payload, string actor, CancellationToken ct = default)
    {
        var meta = Resolve(name);
        payload ??= new JsonObject();

        // §54 configuration-as-data: append-only, version = max+1 — never overwrite.
        if (meta.Name == "configuration")
            return await UpsertConfigurationAsync(payload, actor, ct);

        var incoming = meta.Materialize(payload);
        var id = meta.IdOf(incoming);
        var existing = id != Guid.Empty ? await meta.Find(_db, id, ct) : null;

        object stored;
        string? previousState = null;
        var created = existing is null;
        if (created)
        {
            stored = incoming;
            _db.Add(stored);
        }
        else
        {
            stored = existing!;
            previousState = StateOf(meta, stored);
            ApplyPresent(payload, incoming, stored, meta);
        }

        if (meta.Hooks.Validate?.Invoke(stored, previousState) is { } error)
            throw new ArgumentException(error);
        meta.Hooks.AfterUpsert?.Invoke(stored, previousState);

        await _audit.LogAsync(
            created ? "OperationalRegistryCreated" : "OperationalRegistryUpdated",
            actor, CorrelationOf(stored) ?? NewCorrelation(),
            tenantId: TenantOf(meta, stored),
            entityRef: $"{meta.Name}/{meta.IdOf(stored)}",
            previousState: previousState,
            newState: StateOf(meta, stored),
            detailJson: JsonSerializer.Serialize(new
            {
                registry = meta.Name,
                id = meta.IdOf(stored),
                created
            }),
            ct: ct);
        await _db.SaveChangesAsync(ct);
        return new UpsertResult(meta.IdOf(stored), created);
    }

    /// <summary>Properties that may never be patched by an upsert.</summary>
    private static readonly HashSet<string> NeverCopied = new(StringComparer.Ordinal)
    {
        "RowVersion", "CreatedAt", "OpenedAt", "Version", "UpdatedBy", "UpdatedAt"
    };

    /// <summary>Copy only payload-present writable properties onto the tracked row.</summary>
    private static void ApplyPresent(JsonObject payload, object incoming, object stored, RegistryMeta meta)
    {
        var present = payload.Select(k => k.Key).ToHashSet(StringComparer.OrdinalIgnoreCase);
        foreach (var prop in meta.ClrType.GetProperties())
        {
            if (!prop.CanWrite || prop.Name == meta.PkProperty || NeverCopied.Contains(prop.Name))
                continue;
            var jsonName = JsonOpts.PropertyNamingPolicy?.ConvertName(prop.Name) ?? prop.Name;
            if (!present.Contains(jsonName) && !present.Contains(prop.Name))
                continue;
            prop.SetValue(stored, prop.GetValue(incoming));
        }
    }

    private static string? StateOf(RegistryMeta meta, object e)
        => meta.StateProperty is null ? null
            : meta.ClrType.GetProperty(meta.StateProperty)?.GetValue(e) as string;

    private static string? TenantOf(RegistryMeta meta, object e)
        => meta.TenantProperty is null ? null
            : meta.ClrType.GetProperty(meta.TenantProperty)?.GetValue(e) as string;

    /// <summary>Rows carrying a caller correlation id audit on it; others get a fresh REG- id.</summary>
    private static string? CorrelationOf(object e)
        => e switch
        {
            NotificationEntity n when !string.IsNullOrWhiteSpace(n.CorrelationId) => n.CorrelationId,
            SupportCaseEntity s when !string.IsNullOrWhiteSpace(s.CorrelationId) => s.CorrelationId,
            _ => null
        };

    // =====================================================================
    // Configuration — append-only versioning (§54). Never overwrites a row:
    // each upsert inserts version = max(version)+1 for (scope, scope_ref, key).
    // =====================================================================

    private async Task<UpsertResult> UpsertConfigurationAsync(
        JsonObject payload, string actor, CancellationToken ct)
    {
        var item = (ConfigurationItemEntity)Registries["configuration"].Materialize(payload);
        item.Scope = (item.Scope ?? string.Empty).Trim().ToLowerInvariant();
        item.ConfigKey = (item.ConfigKey ?? string.Empty).Trim();
        if (!ConfigurationScope.All.Contains(item.Scope))
            throw new ArgumentException(
                $"configuration scope '{item.Scope}' must be one of: " +
                string.Join(", ", ConfigurationScope.All));
        if (item.Scope != ConfigurationScope.Global && string.IsNullOrWhiteSpace(item.ScopeRef))
            throw new ArgumentException(
                $"configuration scope '{item.Scope}' requires a non-empty scope_ref");
        if (item.ConfigKey.Length == 0)
            throw new ArgumentException("configuration requires a non-empty config_key");

        var maxVersion = await _db.Set<ConfigurationItemEntity>()
            .Where(c => c.Scope == item.Scope && c.ScopeRef == item.ScopeRef && c.ConfigKey == item.ConfigKey)
            .Select(c => (int?)c.Version)
            .MaxAsync(ct) ?? 0;

        item.ConfigId = Guid.NewGuid();
        item.ScopeRef ??= string.Empty;
        item.Version = maxVersion + 1;
        item.UpdatedBy = actor;
        item.UpdatedAt = DateTime.UtcNow;
        _db.Add(item);

        await _audit.LogAsync("ConfigurationItemVersioned", actor, NewCorrelation(),
            tenantId: item.Scope == ConfigurationScope.Tenant ? item.ScopeRef : null,
            entityRef: $"configuration/{item.Scope}:{item.ScopeRef}:{item.ConfigKey}",
            detailJson: JsonSerializer.Serialize(new
            {
                item.Scope, item.ScopeRef, item.ConfigKey, item.Version
            }),
            ct: ct);
        await _db.SaveChangesAsync(ct);
        return new UpsertResult(item.ConfigId, true);
    }

    // =====================================================================
    // Notification send — QUEUED → SENT | FAILED(attempts++); SUPPRESSED terminal.
    // =====================================================================

    /// <summary>
    /// Attempt delivery of a QUEUED notification. delivered=true → SENT with
    /// sent_at stamped; delivered=false → FAILED with attempts incremented.
    /// SUPPRESSED is terminal and any non-QUEUED state fails closed.
    /// </summary>
    public async Task<NotificationEntity> SendAsync(
        Guid notificationId, bool delivered, string? error, string actor,
        CancellationToken ct = default)
    {
        var n = await _db.Set<NotificationEntity>()
                .FirstOrDefaultAsync(x => x.NotificationId == notificationId, ct)
            ?? throw new InvalidOperationException($"notification {notificationId} not found");
        if (n.State == NotificationState.Suppressed)
            throw new InvalidOperationException(
                $"notification {notificationId} is SUPPRESSED — terminal state cannot change");
        if (n.State != NotificationState.Queued)
            throw new InvalidOperationException(
                $"notification {notificationId} is {n.State} — only QUEUED notifications can be sent");

        var previous = n.State;
        if (delivered)
        {
            n.State = NotificationState.Sent;
            n.SentAt = DateTime.UtcNow;
        }
        else
        {
            n.State = NotificationState.Failed;
            n.Attempts++;
        }

        await _audit.LogAsync(delivered ? "NotificationSent" : "NotificationFailed",
            actor,
            string.IsNullOrWhiteSpace(n.CorrelationId) ? NewCorrelation() : n.CorrelationId,
            entityRef: $"notifications/{n.NotificationId}",
            previousState: previous,
            newState: n.State,
            detailJson: JsonSerializer.Serialize(new { delivered, error, n.Attempts }),
            ct: ct);
        await _db.SaveChangesAsync(ct);
        return n;
    }

    // =====================================================================
    // Certificate expiry sweep — VALID/EXPIRING → EXPIRED (not_after < now)
    // or EXPIRING (not_after < now + 30d). REVOKED rows are never touched;
    // a renewed EXPIRING cert (not_after pushed out) returns to VALID.
    // =====================================================================

    /// <summary>Sweep all live certificates and recompute expiry state.</summary>
    public async Task<SweepResult> MarkExpiredSweepAsync(
        string actor = "system", CancellationToken ct = default)
    {
        var now = DateTime.UtcNow;
        var horizon = now.AddDays(30);
        var certs = await _db.Set<CertificateRegistryEntity>()
            .Where(c => c.State == CertificateState.Valid || c.State == CertificateState.Expiring)
            .ToListAsync(ct);

        var expired = 0;
        var expiring = 0;
        var renewed = 0;
        foreach (var cert in certs)
        {
            if (cert.NotAfter <= now)
            {
                cert.State = CertificateState.Expired;
                expired++;
            }
            else if (cert.NotAfter <= horizon)
            {
                cert.State = CertificateState.Expiring;
                expiring++;
            }
            else if (cert.State == CertificateState.Expiring)
            {
                cert.State = CertificateState.Valid;
                renewed++;
            }
        }

        await _audit.LogAsync("CertificateExpirySweep", actor, NewCorrelation(),
            entityRef: "registry.certificates",
            detailJson: JsonSerializer.Serialize(new
            {
                evaluated = certs.Count, expired, expiring, renewed
            }),
            ct: ct);
        await _db.SaveChangesAsync(ct);
        return new SweepResult(certs.Count, expired, expiring, renewed);
    }

    // =====================================================================
    // Domain validation hooks — (stored entity, previousState) → error | null.
    // Enum-shaped fields are normalised to canonical casing before checks.
    // =====================================================================

    private static string? ValidateNotification(object stored, string? previousState)
    {
        var n = (NotificationEntity)stored;
        n.Channel = (n.Channel ?? string.Empty).Trim().ToLowerInvariant();
        n.State = (n.State ?? string.Empty).Trim().ToUpperInvariant();
        if (!NotificationChannel.All.Contains(n.Channel))
            return $"notification channel '{n.Channel}' must be one of: " +
                   string.Join(", ", NotificationChannel.All);
        if (!NotificationState.All.Contains(n.State))
            return $"notification state '{n.State}' must be one of: " +
                   string.Join(", ", NotificationState.All);
        if (string.IsNullOrWhiteSpace(n.RecipientRef))
            return "notification requires a non-empty recipient_ref";
        if (previousState is null || previousState == n.State)
            return null;
        var allowed = (previousState, n.State) is
            (NotificationState.Queued, NotificationState.Sent)
            or (NotificationState.Queued, NotificationState.Failed)
            or (NotificationState.Queued, NotificationState.Suppressed)
            or (NotificationState.Failed, NotificationState.Queued); // retry
        return allowed ? null
            : $"notification cannot transition {previousState} → {n.State} " +
              "(SUPPRESSED is terminal; FAILED may retry → QUEUED)";
    }

    private static void AfterNotification(object stored, string? previousState)
    {
        var n = (NotificationEntity)stored;
        if (previousState is not null && previousState != n.State)
        {
            if (n.State == NotificationState.Failed)
                n.Attempts++;
            if (n.State == NotificationState.Sent)
                n.SentAt ??= DateTime.UtcNow;
        }
    }

    private static string? ValidateSla(object stored, string? previousState)
    {
        var s = (SlaDefinitionEntity)stored;
        if (string.IsNullOrWhiteSpace(s.Name))
            return "sla_definition requires a non-empty name";
        if (string.IsNullOrWhiteSpace(s.Metric))
            return "sla_definition requires a non-empty metric";
        if (s.TargetValue < 0)
            return "sla_definition target_value must be >= 0";
        if (s.WindowMinutes <= 0)
            return "sla_definition window_minutes must be > 0";
        return null;
    }

    private static string? ValidateSupportCase(object stored, string? previousState)
    {
        var c = (SupportCaseEntity)stored;
        c.State = (c.State ?? string.Empty).Trim().ToUpperInvariant();
        if (!SupportCaseState.All.Contains(c.State))
            return $"support case state '{c.State}' must be one of: " +
                   string.Join(", ", SupportCaseState.All);
        if (string.IsNullOrWhiteSpace(c.Subject))
            return "support case requires a non-empty subject";
        if (previousState is SupportCaseState.Closed && c.State != SupportCaseState.Closed)
            return "support case is CLOSED — terminal state cannot change";
        return null;
    }

    private static void AfterSupportCase(object stored, string? previousState)
    {
        var c = (SupportCaseEntity)stored;
        if (previousState is not null && previousState != c.State &&
            c.State is SupportCaseState.Resolved or SupportCaseState.Closed)
            c.ResolvedAt ??= DateTime.UtcNow;
    }

    private static string? ValidateIntegration(object stored, string? previousState)
    {
        var i = (IntegrationRegistryEntity)stored;
        i.Type = (i.Type ?? string.Empty).Trim().ToLowerInvariant();
        i.Status = (i.Status ?? string.Empty).Trim().ToUpperInvariant();
        if (string.IsNullOrWhiteSpace(i.IntegrationKey))
            return "integration requires a non-empty integration_key";
        if (!IntegrationType.All.Contains(i.Type))
            return $"integration type '{i.Type}' must be one of: " +
                   string.Join(", ", IntegrationType.All);
        if (!IntegrationStatus.All.Contains(i.Status))
            return $"integration status '{i.Status}' must be one of: " +
                   string.Join(", ", IntegrationStatus.All);
        return null;
    }

    private static string? ValidateDocument(object stored, string? previousState)
    {
        var d = (DocumentMetadataEntity)stored;
        if (string.IsNullOrWhiteSpace(d.DocType))
            return "document_metadata requires a non-empty doc_type";
        if (string.IsNullOrWhiteSpace(d.Title))
            return "document_metadata requires a non-empty title";
        if (string.IsNullOrWhiteSpace(d.StorageRef))
            return "document_metadata requires a non-empty storage_ref";
        return null;
    }

    private static string? ValidateCredential(object stored, string? previousState)
    {
        var c = (CredentialMetadataEntity)stored;
        c.CredType = (c.CredType ?? string.Empty).Trim().ToLowerInvariant();
        c.State = (c.State ?? string.Empty).Trim().ToUpperInvariant();
        if (!CredentialMetadataType.All.Contains(c.CredType))
            return $"credential cred_type '{c.CredType}' must be one of: " +
                   string.Join(", ", CredentialMetadataType.All);
        // NEVER-STORE-SECRETS: only a kv:// reference may live on this row.
        if (string.IsNullOrWhiteSpace(c.KeyVaultRef))
            return "credential_metadata requires keyvault_ref — a kv:// reference, " +
                   "never secret material";
        if (!c.KeyVaultRef.StartsWith("kv://", StringComparison.Ordinal))
            return "credential_metadata keyvault_ref must be a kv:// reference — " +
                   "secret material may not be persisted";
        if (!CredentialMetadataState.All.Contains(c.State))
            return $"credential state '{c.State}' must be one of: " +
                   string.Join(", ", CredentialMetadataState.All);
        if (previousState is null || previousState == c.State)
            return null;
        // Guarded transitions: ACTIVE→ROTATING→ACTIVE|EXPIRED|REVOKED only.
        var allowed = (previousState, c.State) is
            (CredentialMetadataState.Active, CredentialMetadataState.Rotating)
            or (CredentialMetadataState.Rotating, CredentialMetadataState.Active)
            or (CredentialMetadataState.Rotating, CredentialMetadataState.Expired)
            or (CredentialMetadataState.Rotating, CredentialMetadataState.Revoked);
        return allowed ? null
            : $"credential cannot transition {previousState} → {c.State} " +
              "(allowed: ACTIVE→ROTATING→ACTIVE|EXPIRED|REVOKED)";
    }

    private static string? ValidateCertificate(object stored, string? previousState)
    {
        var c = (CertificateRegistryEntity)stored;
        c.State = (c.State ?? string.Empty).Trim().ToUpperInvariant();
        if (!CertificateState.All.Contains(c.State))
            return $"certificate state '{c.State}' must be one of: " +
                   string.Join(", ", CertificateState.All);
        if (string.IsNullOrWhiteSpace(c.Thumbprint))
            return "certificate requires a non-empty thumbprint";
        if (string.IsNullOrWhiteSpace(c.Subject))
            return "certificate requires a non-empty subject";
        if (c.NotAfter <= c.NotBefore)
            return "certificate not_after must be after not_before";
        // REVOKED is terminal — issue a replacement certificate instead.
        if (previousState == CertificateState.Revoked && c.State != CertificateState.Revoked)
            return "certificate is REVOKED — terminal state cannot change";
        return null;
    }

    private static string? ValidateRole(object stored, string? previousState)
    {
        var r = (RoleDefinitionEntity)stored;
        if (string.IsNullOrWhiteSpace(r.RoleKey))
            return "role requires a non-empty role_key";
        if (string.IsNullOrWhiteSpace(r.Name))
            return "role requires a non-empty name";
        return null;
    }

    private static string? ValidatePermission(object stored, string? previousState)
    {
        var p = (PermissionEntity)stored;
        if (string.IsNullOrWhiteSpace(p.PermissionKey))
            return "permission requires a non-empty permission_key";
        if (string.IsNullOrWhiteSpace(p.Resource))
            return "permission requires a non-empty resource";
        if (string.IsNullOrWhiteSpace(p.Action))
            return "permission requires a non-empty action";
        return null;
    }
}
