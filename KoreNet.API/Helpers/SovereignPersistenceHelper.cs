using System;
using System.Collections.Generic;
using System.Linq;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Fabric.Data.Data;
using Fabric.Data.Entities;
using Fabric.Data.Entities.CorePlatform;
using Microsoft.EntityFrameworkCore;

namespace KoreNet.API.Helpers
{
    public static class SovereignPersistenceHelper
    {
        public static async Task UpsertModuleRegistrationAsync(
            FabricDbContext db,
            string moduleId,
            string moduleType,
            string moduleName,
            object configuration,
            string tenantId = "korenet",
            CancellationToken ct = default)
        {
            var now = DateTime.UtcNow;
            var json = JsonSerializer.Serialize(configuration);
            var row = await db.ModuleRegistrations.FirstOrDefaultAsync(m => m.ModuleId == moduleId, ct);
            if (row == null)
            {
                db.ModuleRegistrations.Add(new ModuleRegistrationEntity
                {
                    ModuleId = moduleId,
                    TenantId = tenantId,
                    ModuleName = moduleName,
                    ModuleType = moduleType,
                    Status = "active",
                    Configuration = json,
                    RegisteredAt = now,
                    UpdatedAt = now,
                    Endpoint = $"/api/v1/{moduleType.ToLowerInvariant()}",
                });
            }
            else
            {
                row.Configuration = json;
                row.ModuleName = moduleName;
                row.ModuleType = moduleType;
                row.Status = "active";
                row.UpdatedAt = now;
            }
        }

        public static void AddAuditEvent(
            FabricDbContext db,
            string eventType,
            string entityId,
            string entityType,
            string action,
            object details,
            string? actor = null)
        {
            var now = DateTime.UtcNow;
            db.AuditEvents.Add(new AuditEventEntity
            {
                Id = Guid.NewGuid(),
                EventType = eventType,
                EntityId = entityId,
                EntityType = entityType,
                Action = action,
                UserId = actor ?? "system",
                DetailsJson = JsonSerializer.Serialize(details),
                Timestamp = now,
                CreatedAt = now,
            });
        }

        public static async Task PersistModuleRecordAsync(
            FabricDbContext db,
            string moduleId,
            string moduleType,
            string moduleName,
            object configuration,
            string tenantId = "korenet",
            string? actor = null,
            CancellationToken ct = default)
        {
            await UpsertModuleRegistrationAsync(db, moduleId, moduleType, moduleName, configuration, tenantId, ct);
            AddAuditEvent(db, $"{moduleType}_UPSERT", moduleId, moduleType, "UPSERT", configuration, actor);
            await db.SaveChangesAsync(ct);
        }

        public static async Task PersistCrmContactAsync(
            FabricDbContext db,
            string contactId,
            CrmContactFields fields,
            string? actor = null,
            CancellationToken ct = default)
        {
            var now = DateTime.UtcNow;
            var contactName = $"{fields.FirstName} {fields.LastName}".Trim();
            var row = await db.TreasuryOpsContacts.FirstOrDefaultAsync(c => c.ContactId == contactId, ct);
            if (row == null)
            {
                db.TreasuryOpsContacts.Add(new TreasuryOpsContactEntity
                {
                    ContactId = contactId,
                    Country = fields.Country ?? "GLOBAL",
                    InstitutionName = fields.Organization ?? "KoreNet CRM",
                    ContactName = contactName,
                    ContactEmail = fields.Email ?? string.Empty,
                    ContactPhone = fields.Phone ?? string.Empty,
                    ContactType = fields.Persona ?? "ENTERPRISE",
                    Status = "ACTIVE",
                    VerificationLevel = "WORLD-EXPERT",
                    Metadata = JsonSerializer.Serialize(fields),
                    CreatedAt = now,
                    UpdatedAt = now,
                    CreatedBy = actor ?? "crm-sovereign",
                    UpdatedBy = actor ?? "crm-sovereign",
                });
            }
            else
            {
                row.ContactName = contactName;
                row.ContactEmail = fields.Email ?? row.ContactEmail;
                row.ContactPhone = fields.Phone ?? row.ContactPhone;
                row.InstitutionName = fields.Organization ?? row.InstitutionName;
                row.ContactType = fields.Persona ?? row.ContactType;
                row.Status = "ACTIVE";
                row.UpdatedAt = now;
                row.UpdatedBy = actor ?? "crm-sovereign";
                row.Metadata = JsonSerializer.Serialize(fields);
            }

            await UpsertModuleRegistrationAsync(
                db,
                contactId,
                "CRM_CONTACT",
                contactName,
                fields,
                "korenet",
                ct);
            AddAuditEvent(db, "CRM_CONTACT_UPSERT", contactId, "CRM_CONTACT", "UPSERT", fields, actor);
            await db.SaveChangesAsync(ct);
        }
    }

    public record CrmContactFields(
        string FirstName,
        string LastName,
        string Email,
        string? Phone,
        string? Organization,
        string? Persona,
        string? Country);

    public static class SentinelAuditQuery
    {
        public static async Task<List<object>> ListEventsAsync(
            FabricDbContext db,
            string eventTypeContains,
            int limit,
            string? status = null,
            CancellationToken ct = default)
        {
            var take = Math.Clamp(limit, 1, 200);
            var query = db.AuditEvents.AsNoTracking()
                .Where(e => e.EventType.Contains(eventTypeContains));

            if (!string.IsNullOrWhiteSpace(status) && !status.Equals("ALL", StringComparison.OrdinalIgnoreCase))
                query = query.Where(e => e.DetailsJson != null && e.DetailsJson.Contains($"\"status\":\"{status}\""));

            var rows = await query
                .OrderByDescending(e => e.Timestamp)
                .Take(take)
                .Select(e => new
                {
                    eventId = e.Id,
                    eventType = e.EventType,
                    entityId = e.EntityId,
                    entityType = e.EntityType,
                    action = e.Action,
                    userId = e.UserId,
                    details = e.DetailsJson,
                    timestamp = e.Timestamp,
                })
                .ToListAsync(ct);
            return rows.Cast<object>().ToList();
        }

        public static async Task<AuditEventEntity?> GetByEntityIdAsync(
            FabricDbContext db,
            string entityId,
            CancellationToken ct = default) =>
            await db.AuditEvents.AsNoTracking()
                .Where(e => e.EntityId == entityId)
                .OrderByDescending(e => e.Timestamp)
                .FirstOrDefaultAsync(ct);

        public static async Task<int> CountSinceAsync(
            FabricDbContext db,
            string eventTypeContains,
            DateTime sinceUtc,
            CancellationToken ct = default) =>
            await db.AuditEvents.AsNoTracking()
                .CountAsync(e => e.EventType.Contains(eventTypeContains) && e.Timestamp >= sinceUtc, ct);
    }
}
