using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Threading.Tasks;
using Fabric.Data.Data;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Caching.Memory;
using Microsoft.Extensions.Logging;

namespace KoreNet.API.Services.CorePlatform
{
    public interface IPlaybookService
    {
        Task<PlaybookDocument> GetPlaybookAsync(string slug);
        Task<PlaybookDocument[]> ListPlaybooksAsync();
        Task<PlaybookVersion[]> GetVersionHistoryAsync(string slug);
        Task<PlaybookSearchResult[]> SearchAsync(string query);
        Task<PlaybookSyncResult> SyncFromSystemAsync();
        Task<PlaybookAuditEntry[]> GetAuditLogAsync(string slug, int limit = 50);
    }

    public class PlaybookService : IPlaybookService
    {
        private readonly FabricDbContext _db;
        private readonly IMemoryCache _cache;
        private readonly ILogger<PlaybookService> _logger;
        private static readonly TimeSpan CacheDuration = TimeSpan.FromMinutes(5);

        public PlaybookService(FabricDbContext db, IMemoryCache cache, ILogger<PlaybookService> logger)
        {
            _db = db;
            _cache = cache;
            _logger = logger;
        }

        public async Task<PlaybookDocument> GetPlaybookAsync(string slug)
        {
            var cacheKey = $"playbook:{slug}";
            if (_cache.TryGetValue(cacheKey, out PlaybookDocument? cached) && cached != null)
            {
                _logger.LogInformation("Playbook cache hit: {Slug}", slug);
                return cached;
            }

            var entity = await _db.PlaybookDocuments
                .Where(p => p.Slug == slug && p.Status == "published")
                .OrderByDescending(p => p.Version)
                .FirstOrDefaultAsync();

            if (entity == null)
            {
                return new PlaybookDocument
                {
                    Slug = slug,
                    Title = "Not Found",
                    Content = "",
                    Version = 0,
                    Status = "not_found"
                };
            }

            var doc = new PlaybookDocument
            {
                DocumentId = entity.DocumentId,
                Slug = entity.Slug,
                Title = entity.Title,
                Content = entity.Content,
                ContentHash = entity.ContentHash,
                Version = entity.Version,
                Status = entity.Status,
                Category = entity.Category,
                Tags = entity.Tags,
                LastSyncedAt = entity.LastSyncedAt,
                UpdatedAt = entity.UpdatedAt,
                CreatedAt = entity.CreatedAt
            };

            _cache.Set(cacheKey, doc, CacheDuration);
            return doc;
        }

        public async Task<PlaybookDocument[]> ListPlaybooksAsync()
        {
            var cacheKey = "playbook:list";
            if (_cache.TryGetValue(cacheKey, out PlaybookDocument[]? cached) && cached != null)
                return cached;

            var entities = await _db.PlaybookDocuments
                .Where(p => p.Status == "published")
                .GroupBy(p => p.Slug)
                .Select(g => g.OrderByDescending(p => p.Version).First())
                .ToArrayAsync();

            var docs = entities.Select(e => new PlaybookDocument
            {
                DocumentId = e.DocumentId,
                Slug = e.Slug,
                Title = e.Title,
                Content = "",
                ContentHash = e.ContentHash,
                Version = e.Version,
                Status = e.Status,
                Category = e.Category,
                Tags = e.Tags,
                LastSyncedAt = e.LastSyncedAt,
                UpdatedAt = e.UpdatedAt,
                CreatedAt = e.CreatedAt
            }).ToArray();

            _cache.Set(cacheKey, docs, CacheDuration);
            return docs;
        }

        public async Task<PlaybookVersion[]> GetVersionHistoryAsync(string slug)
        {
            var entities = await _db.PlaybookDocuments
                .Where(p => p.Slug == slug)
                .OrderByDescending(p => p.Version)
                .Take(50)
                .ToArrayAsync();

            return entities.Select(e => new PlaybookVersion
            {
                Version = e.Version,
                ContentHash = e.ContentHash,
                Status = e.Status,
                UpdatedAt = e.UpdatedAt,
                ChangeReason = e.ChangeReason
            }).ToArray();
        }

        public async Task<PlaybookSearchResult[]> SearchAsync(string query)
        {
            var normalizedQuery = query.ToLowerInvariant().Trim();

            var entities = await _db.PlaybookDocuments
                .Where(p => p.Status == "published" &&
                    (p.Title.ToLower().Contains(normalizedQuery) ||
                     p.Content.ToLower().Contains(normalizedQuery) ||
                     p.Tags.ToLower().Contains(normalizedQuery)))
                .GroupBy(p => p.Slug)
                .Select(g => g.OrderByDescending(p => p.Version).First())
                .ToArrayAsync();

            return entities.Select(e =>
            {
                var contentLower = e.Content.ToLowerInvariant();
                var idx = contentLower.IndexOf(normalizedQuery, StringComparison.Ordinal);
                var snippet = idx >= 0
                    ? e.Content.Substring(Math.Max(0, idx - 80), Math.Min(200, e.Content.Length - Math.Max(0, idx - 80)))
                    : e.Content.Length > 200 ? e.Content.Substring(0, 200) : e.Content;

                return new PlaybookSearchResult
                {
                    Slug = e.Slug,
                    Title = e.Title,
                    Snippet = snippet,
                    Version = e.Version,
                    Category = e.Category
                };
            }).ToArray();
        }

        public async Task<PlaybookSyncResult> SyncFromSystemAsync()
        {
            var result = new PlaybookSyncResult
            {
                SyncedAt = DateTime.UtcNow,
                DocumentsSynced = new List<string>()
            };

            var playbookDir = Path.Combine(AppContext.BaseDirectory, "..", "..", "..", "..", "docs", "playbooks");
            if (!Directory.Exists(playbookDir))
            {
                playbookDir = Path.Combine(AppContext.BaseDirectory, "docs", "playbooks");
            }

            if (!Directory.Exists(playbookDir))
            {
                result.Status = "no_playbook_directory";
                return result;
            }

            var mdFiles = Directory.GetFiles(playbookDir, "*.md");
            foreach (var filePath in mdFiles)
            {
                var content = await File.ReadAllTextAsync(filePath);
                var fileName = Path.GetFileNameWithoutExtension(filePath);
                var slug = fileName.ToLowerInvariant().Replace(' ', '-');
                var contentHash = ComputeHash(content);

                var existing = await _db.PlaybookDocuments
                    .Where(p => p.Slug == slug)
                    .OrderByDescending(p => p.Version)
                    .FirstOrDefaultAsync();

                if (existing != null && existing.ContentHash == contentHash)
                    continue;

                var title = ExtractTitle(content);
                var newVersion = (existing?.Version ?? 0) + 1;

                var entity = new Fabric.Data.Entities.CorePlatform.PlaybookDocumentEntity
                {
                    DocumentId = $"PB-{Guid.NewGuid():N}".Substring(0, 64),
                    Slug = slug,
                    Title = title,
                    Content = content,
                    ContentHash = contentHash,
                    Version = newVersion,
                    Status = "published",
                    Category = "operations",
                    Tags = "[]",
                    ChangeReason = existing == null ? "Initial sync from filesystem" : "Content updated on filesystem",
                    ModifiedBy = "system-sync",
                    LastSyncedAt = DateTime.UtcNow,
                    CreatedAt = DateTime.UtcNow,
                    UpdatedAt = DateTime.UtcNow
                };

                _db.PlaybookDocuments.Add(entity);
                result.DocumentsSynced.Add(slug);

                var auditEntry = new Fabric.Data.Entities.CorePlatform.PlaybookAuditEntity
                {
                    AuditId = $"PBA-{Guid.NewGuid():N}".Substring(0, 64),
                    DocumentSlug = slug,
                    Action = existing == null ? "created" : "updated",
                    ActorId = "system-sync",
                    ActorType = "system",
                    Version = newVersion,
                    ContentHash = contentHash,
                    Details = JsonSerializer.Serialize(new { source = filePath, previousVersion = existing?.Version }),
                    Timestamp = DateTime.UtcNow
                };
                _db.PlaybookAuditEntries.Add(auditEntry);
            }

            var modules = await _db.ModuleRegistrations.ToArrayAsync();
            var tenants = await _db.TenantProvisions.ToArrayAsync();
            var rails = await _db.RailProvisions.ToArrayAsync();
            var configs = await _db.ConfigMapEntries
                .Where(c => c.Status == "active")
                .GroupBy(c => c.ConfigType)
                .Select(g => new { Type = g.Key, Count = g.Count() })
                .ToArrayAsync();

            var systemMetadata = new
            {
                syncTimestamp = DateTime.UtcNow.ToString("o"),
                moduleCount = modules.Length,
                tenantCount = tenants.Length,
                railCount = rails.Length,
                configTypes = configs.Select(c => new { c.Type, c.Count }).ToArray(),
                activeModules = modules.Where(m => m.Status == "active").Select(m => m.ModuleName).ToArray(),
                activeTenants = tenants.Where(t => t.Status == "active").Select(t => t.BankSlug).ToArray()
            };

            var metadataSlug = "system-metadata";
            var metadataContent = JsonSerializer.Serialize(systemMetadata, new JsonSerializerOptions { WriteIndented = true });
            var metadataHash = ComputeHash(metadataContent);

            var existingMetadata = await _db.PlaybookDocuments
                .Where(p => p.Slug == metadataSlug)
                .OrderByDescending(p => p.Version)
                .FirstOrDefaultAsync();

            if (existingMetadata == null || existingMetadata.ContentHash != metadataHash)
            {
                var metadataEntity = new Fabric.Data.Entities.CorePlatform.PlaybookDocumentEntity
                {
                    DocumentId = $"PB-{Guid.NewGuid():N}".Substring(0, 64),
                    Slug = metadataSlug,
                    Title = "System Metadata",
                    Content = metadataContent,
                    ContentHash = metadataHash,
                    Version = (existingMetadata?.Version ?? 0) + 1,
                    Status = "published",
                    Category = "metadata",
                    Tags = "[\"auto-generated\",\"system-sync\"]",
                    ChangeReason = "Auto-synced from live system state",
                    ModifiedBy = "system-sync",
                    LastSyncedAt = DateTime.UtcNow,
                    CreatedAt = DateTime.UtcNow,
                    UpdatedAt = DateTime.UtcNow
                };
                _db.PlaybookDocuments.Add(metadataEntity);
                result.DocumentsSynced.Add(metadataSlug);
            }

            await _db.SaveChangesAsync();

            _cache.Remove("playbook:list");
            foreach (var slug in result.DocumentsSynced)
                _cache.Remove($"playbook:{slug}");

            result.Status = "completed";
            result.ModuleCount = modules.Length;
            result.TenantCount = tenants.Length;
            result.RailCount = rails.Length;
            return result;
        }

        public async Task<PlaybookAuditEntry[]> GetAuditLogAsync(string slug, int limit = 50)
        {
            var entries = await _db.PlaybookAuditEntries
                .Where(a => a.DocumentSlug == slug)
                .OrderByDescending(a => a.Timestamp)
                .Take(limit)
                .ToArrayAsync();

            return entries.Select(e => new PlaybookAuditEntry
            {
                AuditId = e.AuditId,
                Action = e.Action,
                ActorId = e.ActorId,
                ActorType = e.ActorType,
                Version = e.Version,
                ContentHash = e.ContentHash,
                Details = e.Details,
                Timestamp = e.Timestamp
            }).ToArray();
        }

        private static string ComputeHash(string content)
        {
            var bytes = SHA256.HashData(Encoding.UTF8.GetBytes(content));
            return Convert.ToHexString(bytes).ToLowerInvariant();
        }

        private static string ExtractTitle(string markdown)
        {
            using var reader = new StringReader(markdown);
            string? line;
            while ((line = reader.ReadLine()) != null)
            {
                line = line.Trim();
                if (line.StartsWith("# "))
                    return line.Substring(2).Trim();
            }
            return "Untitled";
        }
    }

    public class PlaybookDocument
    {
        public string DocumentId { get; set; } = string.Empty;
        public string Slug { get; set; } = string.Empty;
        public string Title { get; set; } = string.Empty;
        public string Content { get; set; } = string.Empty;
        public string ContentHash { get; set; } = string.Empty;
        public int Version { get; set; }
        public string Status { get; set; } = string.Empty;
        public string Category { get; set; } = string.Empty;
        public string Tags { get; set; } = "[]";
        public DateTime? LastSyncedAt { get; set; }
        public DateTime UpdatedAt { get; set; }
        public DateTime CreatedAt { get; set; }
    }

    public class PlaybookVersion
    {
        public int Version { get; set; }
        public string ContentHash { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public DateTime UpdatedAt { get; set; }
        public string ChangeReason { get; set; } = string.Empty;
    }

    public class PlaybookSearchResult
    {
        public string Slug { get; set; } = string.Empty;
        public string Title { get; set; } = string.Empty;
        public string Snippet { get; set; } = string.Empty;
        public int Version { get; set; }
        public string Category { get; set; } = string.Empty;
    }

    public class PlaybookSyncResult
    {
        public string Status { get; set; } = string.Empty;
        public DateTime SyncedAt { get; set; }
        public List<string> DocumentsSynced { get; set; } = new();
        public int ModuleCount { get; set; }
        public int TenantCount { get; set; }
        public int RailCount { get; set; }
    }

    public class PlaybookAuditEntry
    {
        public string AuditId { get; set; } = string.Empty;
        public string Action { get; set; } = string.Empty;
        public string ActorId { get; set; } = string.Empty;
        public string ActorType { get; set; } = string.Empty;
        public int Version { get; set; }
        public string ContentHash { get; set; } = string.Empty;
        public string Details { get; set; } = "{}";
        public DateTime Timestamp { get; set; }
    }
}
