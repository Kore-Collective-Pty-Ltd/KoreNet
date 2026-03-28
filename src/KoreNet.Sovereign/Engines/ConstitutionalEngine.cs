using System;
using System.Collections.Concurrent;
using System.Collections.Generic;
using System.Linq;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using KoreNet.Sovereign.Models;

namespace KoreNet.Sovereign.Engines
{
    public interface IConstitutionalEngine
    {
        Task<ConstitutionalArticle> RegisterArticleAsync(
            ConstitutionalArticleType articleType,
            string title,
            string content,
            string preamble,
            CancellationToken ct = default);

        Task<ConstitutionalArticle?> GetArticleAsync(
            string articleId,
            CancellationToken ct = default);

        Task<List<ConstitutionalArticle>> GetArticlesByTypeAsync(
            ConstitutionalArticleType articleType,
            CancellationToken ct = default);

        Task<List<ConstitutionalArticle>> GetAllActiveArticlesAsync(
            CancellationToken ct = default);

        Task<ConstitutionalArticle> AmendArticleAsync(
            string articleId,
            string newContent,
            string amendedBy,
            CancellationToken ct = default);

        Task<ConstitutionalManifest> GenerateManifestAsync(
            CancellationToken ct = default);

        Task<ConstitutionalValidationResult> ValidateContentAsync(
            string content,
            CancellationToken ct = default);

        Task CrossLinkArticlesAsync(
            string articleId,
            List<string> linkedArticleIds,
            CancellationToken ct = default);
    }

    public class ConstitutionalEngine : IConstitutionalEngine
    {
        private readonly ILogger<ConstitutionalEngine> _logger;
        private readonly IMonetaryGuardrailEngine _guardrailEngine;
        private readonly ConcurrentDictionary<string, ConstitutionalArticle> _articles;
        private int _sequenceCounter;

        public ConstitutionalEngine(
            ILogger<ConstitutionalEngine> logger,
            IMonetaryGuardrailEngine guardrailEngine)
        {
            _logger = logger;
            _guardrailEngine = guardrailEngine;
            _articles = new ConcurrentDictionary<string, ConstitutionalArticle>();
            _sequenceCounter = 0;

            _logger.LogInformation("ConstitutionalEngine initialized - Version 7777.7.7");
        }

        public Task<ConstitutionalArticle> RegisterArticleAsync(
            ConstitutionalArticleType articleType,
            string title,
            string content,
            string preamble,
            CancellationToken ct = default)
        {
            var sequence = Interlocked.Increment(ref _sequenceCounter);
            var articleId = GenerateArticleId(articleType, sequence);

            var article = new ConstitutionalArticle
            {
                ArticleId = articleId,
                ArticleType = articleType,
                Title = title,
                Content = content,
                Preamble = preamble,
                Status = ConstitutionalStatus.Draft,
                Version = "7777.7.7",
                SequenceNumber = sequence,
                GenesisAnchorHash = ComputeAnchorHash(articleId, content),
                CreatedAt = DateTime.UtcNow,
                LastModifiedAt = DateTime.UtcNow
            };

            _articles[articleId] = article;

            _logger.LogInformation(
                "Registered constitutional article {ArticleId} of type {ArticleType}",
                articleId, articleType);

            return Task.FromResult(article);
        }

        public Task<ConstitutionalArticle?> GetArticleAsync(
            string articleId,
            CancellationToken ct = default)
        {
            _articles.TryGetValue(articleId, out var article);
            return Task.FromResult(article);
        }

        public Task<List<ConstitutionalArticle>> GetArticlesByTypeAsync(
            ConstitutionalArticleType articleType,
            CancellationToken ct = default)
        {
            var results = _articles.Values
                .Where(a => a.ArticleType == articleType)
                .OrderBy(a => a.SequenceNumber)
                .ToList();

            return Task.FromResult(results);
        }

        public Task<List<ConstitutionalArticle>> GetAllActiveArticlesAsync(
            CancellationToken ct = default)
        {
            var results = _articles.Values
                .Where(a => a.Status == ConstitutionalStatus.Active || a.Status == ConstitutionalStatus.Ratified)
                .OrderBy(a => a.SequenceNumber)
                .ToList();

            return Task.FromResult(results);
        }

        public async Task<ConstitutionalArticle> AmendArticleAsync(
            string articleId,
            string newContent,
            string amendedBy,
            CancellationToken ct = default)
        {
            if (!_articles.TryGetValue(articleId, out var existing))
                throw new InvalidOperationException($"Article {articleId} not found");

            var validation = await ValidateContentAsync(newContent, ct);
            if (!validation.IsValid)
            {
                throw new InvalidOperationException(
                    $"Amendment content violates constitutional guardrails: {string.Join(", ", validation.Violations)}");
            }

            existing.Status = ConstitutionalStatus.Amended;
            existing.LastModifiedAt = DateTime.UtcNow;

            var sequence = Interlocked.Increment(ref _sequenceCounter);
            var amendedArticle = new ConstitutionalArticle
            {
                ArticleId = GenerateArticleId(existing.ArticleType, sequence),
                ArticleType = existing.ArticleType,
                Title = existing.Title,
                Content = newContent,
                Preamble = existing.Preamble,
                Status = ConstitutionalStatus.Active,
                Version = "7777.7.7",
                SequenceNumber = sequence,
                ParentArticleId = articleId,
                CrossLinkedArticleIds = new List<string>(existing.CrossLinkedArticleIds),
                GenesisAnchorHash = ComputeAnchorHash(existing.ArticleType.ToString(), newContent),
                RatifiedAt = DateTime.UtcNow,
                RatifiedBy = amendedBy,
                CreatedAt = DateTime.UtcNow,
                LastModifiedAt = DateTime.UtcNow
            };

            _articles[amendedArticle.ArticleId] = amendedArticle;

            _logger.LogInformation(
                "Amended article {OriginalId} -> {NewId} by {AmendedBy}",
                articleId, amendedArticle.ArticleId, amendedBy);

            return amendedArticle;
        }

        public Task<ConstitutionalManifest> GenerateManifestAsync(
            CancellationToken ct = default)
        {
            var allArticles = _articles.Values.OrderBy(a => a.SequenceNumber).ToList();
            var activeArticles = allArticles
                .Where(a => a.Status == ConstitutionalStatus.Active || a.Status == ConstitutionalStatus.Ratified)
                .ToList();

            var manifest = new ConstitutionalManifest
            {
                ManifestId = $"MANIFEST-{DateTime.UtcNow:yyyyMMddHHmmss}-{ComputeShortHash(Guid.NewGuid().ToString())}",
                Version = "7777.7.7",
                Articles = allArticles,
                Exemptions = new List<SovereignExemption>(),
                Guardrails = _guardrailEngine.GetAllGuardrails(),
                TerritorialOptions = new List<TerritorialOptionality>(),
                ConflictOfLawHierarchy = new List<ConflictOfLawEntry>(),
                TotalArticles = allArticles.Count,
                ActiveArticles = activeArticles.Count,
                GenesisAnchorHash = ComputeManifestHash(allArticles),
                GeneratedAt = DateTime.UtcNow
            };

            _logger.LogInformation(
                "Generated constitutional manifest {ManifestId} with {Total} articles ({Active} active)",
                manifest.ManifestId, manifest.TotalArticles, manifest.ActiveArticles);

            return Task.FromResult(manifest);
        }

        public Task<ConstitutionalValidationResult> ValidateContentAsync(
            string content,
            CancellationToken ct = default)
        {
            var result = new ConstitutionalValidationResult
            {
                IsValid = true,
                ValidatedAt = DateTime.UtcNow,
                ValidatedBy = "ConstitutionalEngine"
            };

            var canonBlocks = _guardrailEngine.ScanForViolations(content);

            if (canonBlocks.Count > 0)
            {
                result.IsValid = false;
                result.CanonBlocks = canonBlocks;
                foreach (var block in canonBlocks)
                {
                    result.Violations.Add(
                        $"[{block.ViolatedGuardrail}] {block.BlockReason}");
                }
            }

            return Task.FromResult(result);
        }

        public Task CrossLinkArticlesAsync(
            string articleId,
            List<string> linkedArticleIds,
            CancellationToken ct = default)
        {
            if (!_articles.TryGetValue(articleId, out var article))
                throw new InvalidOperationException($"Article {articleId} not found");

            foreach (var linkedId in linkedArticleIds)
            {
                if (!_articles.ContainsKey(linkedId))
                {
                    _logger.LogWarning("Cannot cross-link to non-existent article {LinkedId}", linkedId);
                    continue;
                }

                if (!article.CrossLinkedArticleIds.Contains(linkedId))
                    article.CrossLinkedArticleIds.Add(linkedId);

                if (_articles.TryGetValue(linkedId, out var linked) &&
                    !linked.CrossLinkedArticleIds.Contains(articleId))
                {
                    linked.CrossLinkedArticleIds.Add(articleId);
                }
            }

            article.LastModifiedAt = DateTime.UtcNow;

            _logger.LogInformation(
                "Cross-linked article {ArticleId} with {Count} articles",
                articleId, linkedArticleIds.Count);

            return Task.CompletedTask;
        }

        private string GenerateArticleId(ConstitutionalArticleType articleType, int sequence)
        {
            var prefix = articleType switch
            {
                ConstitutionalArticleType.DigitalSovereigntyDoctrine => "SOV-DSD",
                ConstitutionalArticleType.VoluntaryJurisdictionClause => "SOV-VJC",
                ConstitutionalArticleType.RegulatedSovereignMemberExemption => "SOV-RSE",
                ConstitutionalArticleType.MonetaryDelimitationGuardrail => "SOV-MDG",
                ConstitutionalArticleType.TerritorialOptionalityClause => "SOV-TOC",
                ConstitutionalArticleType.ConflictOfLawHierarchy => "SOV-CLH",
                ConstitutionalArticleType.TransparencyMandate => "SOV-TRM",
                ConstitutionalArticleType.TreasuryGovernanceMandate => "SOV-TGM",
                ConstitutionalArticleType.AmendmentSupermajorityRule => "SOV-ASR",
                ConstitutionalArticleType.CanonBlockUnauthorizedCurrency => "SOV-CBC",
                _ => "SOV-GEN"
            };

            return $"{prefix}-{sequence:D4}-{DateTime.UtcNow:yyyyMMdd}";
        }

        private string ComputeAnchorHash(string identifier, string content)
        {
            using var sha256 = SHA256.Create();
            var data = $"{identifier}|{content}|{DateTime.UtcNow:O}|KORENET_SOVEREIGN_V7";
            var hash = sha256.ComputeHash(Encoding.UTF8.GetBytes(data));
            return Convert.ToHexString(hash);
        }

        private string ComputeManifestHash(List<ConstitutionalArticle> articles)
        {
            using var sha256 = SHA256.Create();
            var serialized = JsonSerializer.Serialize(articles.Select(a => new { a.ArticleId, a.GenesisAnchorHash }));
            var hash = sha256.ComputeHash(Encoding.UTF8.GetBytes(serialized));
            return Convert.ToHexString(hash);
        }

        private string ComputeShortHash(string input)
        {
            using var sha256 = SHA256.Create();
            var hash = sha256.ComputeHash(Encoding.UTF8.GetBytes(input));
            return Convert.ToHexString(hash)[..12].ToUpper();
        }
    }
}
