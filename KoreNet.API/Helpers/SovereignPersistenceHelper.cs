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

        public static List<object> DefaultPipelineStages() =>
            new()
            {
                new { id = "stage-lead-default", name = "Lead", position = 1, stage_type = "OPEN", pipeline_name = "DEFAULT" },
                new { id = "stage-qualified-default", name = "Qualified", position = 2, stage_type = "OPEN", pipeline_name = "DEFAULT" },
                new { id = "stage-proposal-default", name = "Proposal", position = 3, stage_type = "OPEN", pipeline_name = "DEFAULT" },
                new { id = "stage-negotiation-default", name = "Negotiation", position = 4, stage_type = "OPEN", pipeline_name = "DEFAULT" },
                new { id = "stage-won-default", name = "Closed Won", position = 5, stage_type = "WON", pipeline_name = "DEFAULT" },
                new { id = "stage-lost-default", name = "Closed Lost", position = 6, stage_type = "LOST", pipeline_name = "DEFAULT" },
                new { id = "stage-onboarding-banking", name = "Onboarding", position = 1, stage_type = "OPEN", pipeline_name = "BANKING" },
                new { id = "stage-kyc-banking", name = "KYC Review", position = 2, stage_type = "OPEN", pipeline_name = "BANKING" },
                new { id = "stage-credit-banking", name = "Credit Assessment", position = 3, stage_type = "OPEN", pipeline_name = "BANKING" },
                new { id = "stage-approved-banking", name = "Approved", position = 4, stage_type = "WON", pipeline_name = "BANKING" },
                new { id = "stage-declined-banking", name = "Declined", position = 5, stage_type = "LOST", pipeline_name = "BANKING" },
            };

        public static async Task<JsonElement?> GetModuleConfigurationAsync(
            FabricDbContext db,
            string moduleId,
            CancellationToken ct = default)
        {
            var row = await db.ModuleRegistrations.AsNoTracking()
                .FirstOrDefaultAsync(m => m.ModuleId == moduleId, ct);
            if (row == null || string.IsNullOrWhiteSpace(row.Configuration))
                return null;

            using var doc = JsonDocument.Parse(row.Configuration);
            return doc.RootElement.Clone();
        }

        public static async Task<List<JsonElement>> ListModuleConfigurationsAsync(
            FabricDbContext db,
            string moduleType,
            int limit,
            int offset,
            CancellationToken ct = default)
        {
            var take = Math.Clamp(limit, 1, 500);
            var skip = Math.Max(0, offset);
            var rows = await db.ModuleRegistrations.AsNoTracking()
                .Where(m => m.ModuleType == moduleType)
                .OrderByDescending(m => m.UpdatedAt)
                .Skip(skip)
                .Take(take)
                .Select(m => m.Configuration)
                .ToListAsync(ct);

            var configs = new List<JsonElement>(rows.Count);
            foreach (var json in rows)
            {
                if (string.IsNullOrWhiteSpace(json))
                    continue;
                using var doc = JsonDocument.Parse(json);
                configs.Add(doc.RootElement.Clone());
            }

            return configs;
        }

        public static Task<int> CountModuleRecordsAsync(
            FabricDbContext db,
            string moduleType,
            CancellationToken ct = default) =>
            db.ModuleRegistrations.AsNoTracking()
                .CountAsync(m => m.ModuleType == moduleType, ct);

        public static async Task<JsonElement?> FindModuleByRecordIdAsync(
            FabricDbContext db,
            string moduleType,
            string recordId,
            CancellationToken ct = default)
        {
            if (string.IsNullOrWhiteSpace(recordId))
                return null;

            var direct = await db.ModuleRegistrations.AsNoTracking()
                .FirstOrDefaultAsync(m => m.ModuleType == moduleType && m.ModuleId == recordId, ct);
            if (direct != null && !string.IsNullOrWhiteSpace(direct.Configuration))
            {
                using var directDoc = JsonDocument.Parse(direct.Configuration);
                return directDoc.RootElement.Clone();
            }

            var rows = await db.ModuleRegistrations.AsNoTracking()
                .Where(m => m.ModuleType == moduleType)
                .Select(m => m.Configuration)
                .ToListAsync(ct);

            foreach (var json in rows)
            {
                if (string.IsNullOrWhiteSpace(json))
                    continue;

                using var doc = JsonDocument.Parse(json);
                var root = doc.RootElement;
                if (MatchesRecordId(root, recordId))
                    return root.Clone();
            }

            return null;
        }

        private static bool MatchesRecordId(JsonElement root, string recordId)
        {
            foreach (var key in new[] { "id", "deal_ref", "essl_ref" })
            {
                if (root.TryGetProperty(key, out var value) &&
                    string.Equals(value.GetString(), recordId, StringComparison.OrdinalIgnoreCase))
                    return true;
            }

            return false;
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
