using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Text.RegularExpressions;
using Fabric.Data.Data;
using Fabric.Data.Entities;
using KoreNet.Sovereign.Models;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging;

namespace KoreNet.Sovereign.Engines
{
    /// <summary>
    /// EF-backed durable replacements for the in-memory sovereign governance
    /// engines. Articles, amendment proposals/votes, exemptions, guardrails
    /// and canon blocks persist in the fabric database — governance state
    /// survives pod restarts and is consistent across replicas.
    /// Register each as scoped (they consume the scoped FabricDbContext);
    /// the in-memory engines remain available for unit tests and local dev.
    /// </summary>
    public sealed class EfConstitutionalEngine : IConstitutionalEngine
    {
        private readonly FabricDbContext _db;
        private readonly ILogger<EfConstitutionalEngine> _logger;
        private readonly IMonetaryGuardrailEngine _guardrailEngine;

        public EfConstitutionalEngine(
            FabricDbContext db,
            ILogger<EfConstitutionalEngine> logger,
            IMonetaryGuardrailEngine guardrailEngine)
        {
            _db = db;
            _logger = logger;
            _guardrailEngine = guardrailEngine;
        }

        public async Task<ConstitutionalArticle> RegisterArticleAsync(
            ConstitutionalArticleType articleType, string title, string content, string preamble,
            CancellationToken ct = default)
        {
            var sequence = await NextSequenceAsync(ct);
            var articleId = GenerateArticleId(articleType, sequence);

            var entity = new SovereignArticleEntity
            {
                ArticleId = articleId,
                ArticleType = articleType.ToString(),
                Title = title,
                Content = content,
                Preamble = preamble,
                Status = ConstitutionalStatus.Draft.ToString(),
                Version = "7.7.7",
                SequenceNumber = sequence,
                GenesisAnchorHash = ComputeAnchorHash(articleId, content),
                CreatedAtUtc = DateTime.UtcNow,
                LastModifiedAtUtc = DateTime.UtcNow,
            };
            _db.SovereignArticles.Add(entity);
            await _db.SaveChangesAsync(ct);

            _logger.LogInformation(
                "Registered constitutional article {ArticleId} of type {ArticleType}",
                articleId, articleType);

            return ToModel(entity);
        }

        public async Task<ConstitutionalArticle?> GetArticleAsync(string articleId, CancellationToken ct = default)
        {
            var row = await _db.SovereignArticles.AsNoTracking()
                .FirstOrDefaultAsync(a => a.ArticleId == articleId, ct);
            return row == null ? null : ToModel(row);
        }

        public async Task<List<ConstitutionalArticle>> GetArticlesByTypeAsync(
            ConstitutionalArticleType articleType, CancellationToken ct = default)
            => await _db.SovereignArticles.AsNoTracking()
                .Where(a => a.ArticleType == articleType.ToString())
                .OrderBy(a => a.SequenceNumber)
                .Select(a => ToModel(a))
                .ToListAsync(ct);

        public async Task<List<ConstitutionalArticle>> GetAllActiveArticlesAsync(CancellationToken ct = default)
        {
            var active = ConstitutionalStatus.Active.ToString();
            var ratified = ConstitutionalStatus.Ratified.ToString();
            return await _db.SovereignArticles.AsNoTracking()
                .Where(a => a.Status == active || a.Status == ratified)
                .OrderBy(a => a.SequenceNumber)
                .Select(a => ToModel(a))
                .ToListAsync(ct);
        }

        public async Task<ConstitutionalArticle> AmendArticleAsync(
            string articleId, string newContent, string amendedBy, CancellationToken ct = default)
        {
            var existing = await _db.SovereignArticles
                .FirstOrDefaultAsync(a => a.ArticleId == articleId, ct)
                ?? throw new InvalidOperationException($"Article {articleId} not found");

            var validation = await ValidateContentAsync(newContent, ct);
            if (!validation.IsValid)
                throw new InvalidOperationException(
                    $"Amendment content violates constitutional guardrails: {string.Join(", ", validation.Violations)}");

            existing.Status = ConstitutionalStatus.Amended.ToString();
            existing.LastModifiedAtUtc = DateTime.UtcNow;

            var sequence = await NextSequenceAsync(ct);
            var amended = new SovereignArticleEntity
            {
                ArticleId = GenerateArticleId(Enum.Parse<ConstitutionalArticleType>(existing.ArticleType), sequence),
                ArticleType = existing.ArticleType,
                Title = existing.Title,
                Content = newContent,
                Preamble = existing.Preamble,
                Status = ConstitutionalStatus.Active.ToString(),
                Version = "7.7.7",
                SequenceNumber = sequence,
                ParentArticleId = articleId,
                CrossLinksJson = existing.CrossLinksJson,
                GenesisAnchorHash = ComputeAnchorHash(existing.ArticleType, newContent),
                RatifiedAtUtc = DateTime.UtcNow,
                RatifiedBy = amendedBy,
                CreatedAtUtc = DateTime.UtcNow,
                LastModifiedAtUtc = DateTime.UtcNow,
            };
            _db.SovereignArticles.Add(amended);
            await _db.SaveChangesAsync(ct);

            _logger.LogInformation(
                "Amended article {OriginalId} -> {NewId} by {AmendedBy}",
                articleId, amended.ArticleId, amendedBy);

            return ToModel(amended);
        }

        public async Task<ConstitutionalManifest> GenerateManifestAsync(CancellationToken ct = default)
        {
            var allRows = await _db.SovereignArticles.AsNoTracking()
                .OrderBy(a => a.SequenceNumber).ToListAsync(ct);
            var allArticles = allRows.Select(ToModel).ToList();
            var activeArticles = allArticles
                .Where(a => a.Status is ConstitutionalStatus.Active or ConstitutionalStatus.Ratified)
                .ToList();

            var manifest = new ConstitutionalManifest
            {
                ManifestId = $"MANIFEST-{DateTime.UtcNow:yyyyMMddHHmmss}-{ComputeShortHash(Guid.NewGuid().ToString())}",
                Version = "7.7.7",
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

            return manifest;
        }

        public Task<ConstitutionalValidationResult> ValidateContentAsync(
            string content, CancellationToken ct = default)
        {
            var result = new ConstitutionalValidationResult
            {
                IsValid = true,
                ValidatedAt = DateTime.UtcNow,
                ValidatedBy = "EfConstitutionalEngine"
            };

            var canonBlocks = _guardrailEngine.ScanForViolations(content);
            if (canonBlocks.Count > 0)
            {
                result.IsValid = false;
                result.CanonBlocks = canonBlocks;
                foreach (var block in canonBlocks)
                    result.Violations.Add($"[{block.ViolatedGuardrail}] {block.BlockReason}");
            }

            return Task.FromResult(result);
        }

        public async Task CrossLinkArticlesAsync(
            string articleId, List<string> linkedArticleIds, CancellationToken ct = default)
        {
            var article = await _db.SovereignArticles
                .FirstOrDefaultAsync(a => a.ArticleId == articleId, ct)
                ?? throw new InvalidOperationException($"Article {articleId} not found");

            var links = JsonSerializer.Deserialize<List<string>>(article.CrossLinksJson) ?? new();
            foreach (var linkedId in linkedArticleIds)
            {
                var linked = await _db.SovereignArticles
                    .FirstOrDefaultAsync(a => a.ArticleId == linkedId, ct);
                if (linked == null)
                {
                    _logger.LogWarning("Cannot cross-link to non-existent article {LinkedId}", linkedId);
                    continue;
                }

                if (!links.Contains(linkedId))
                    links.Add(linkedId);

                var linkedLinks = JsonSerializer.Deserialize<List<string>>(linked.CrossLinksJson) ?? new();
                if (!linkedLinks.Contains(articleId))
                {
                    linkedLinks.Add(articleId);
                    linked.CrossLinksJson = JsonSerializer.Serialize(linkedLinks);
                }
            }

            article.CrossLinksJson = JsonSerializer.Serialize(links);
            article.LastModifiedAtUtc = DateTime.UtcNow;
            await _db.SaveChangesAsync(ct);

            _logger.LogInformation(
                "Cross-linked article {ArticleId} with {Count} articles",
                articleId, linkedArticleIds.Count);
        }

        private async Task<int> NextSequenceAsync(CancellationToken ct)
        {
            await using var cmd = _db.Database.GetDbConnection().CreateCommand();
            cmd.CommandText = "SELECT nextval('\"SovereignArticleSeq\"')";
            if (cmd.Connection!.State != System.Data.ConnectionState.Open)
                await cmd.Connection.OpenAsync(ct);
            var result = await cmd.ExecuteScalarAsync(ct);
            return Convert.ToInt32(result);
        }

        private static string GenerateArticleId(ConstitutionalArticleType articleType, int sequence)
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

        internal static string ComputeAnchorHash(string identifier, string content)
        {
            var data = $"{identifier}|{content}|{DateTime.UtcNow:O}|KORENET_SOVEREIGN_V7";
            return Convert.ToHexString(SHA256.HashData(Encoding.UTF8.GetBytes(data)));
        }

        private static string ComputeManifestHash(List<ConstitutionalArticle> articles)
        {
            var serialized = JsonSerializer.Serialize(articles.Select(a => new { a.ArticleId, a.GenesisAnchorHash }));
            return Convert.ToHexString(SHA256.HashData(Encoding.UTF8.GetBytes(serialized)));
        }

        internal static string ComputeShortHash(string input)
            => Convert.ToHexString(SHA256.HashData(Encoding.UTF8.GetBytes(input)))[..12].ToUpper();

        internal static ConstitutionalArticle ToModel(SovereignArticleEntity e) => new()
        {
            ArticleId = e.ArticleId,
            ArticleType = Enum.Parse<ConstitutionalArticleType>(e.ArticleType),
            Title = e.Title,
            Content = e.Content,
            Preamble = e.Preamble,
            Status = Enum.Parse<ConstitutionalStatus>(e.Status),
            Version = e.Version,
            SequenceNumber = e.SequenceNumber,
            ParentArticleId = e.ParentArticleId,
            CrossLinkedArticleIds = JsonSerializer.Deserialize<List<string>>(e.CrossLinksJson) ?? new(),
            GenesisAnchorHash = e.GenesisAnchorHash,
            RatifiedAt = e.RatifiedAtUtc,
            CreatedAt = e.CreatedAtUtc,
            LastModifiedAt = e.LastModifiedAtUtc,
            RatifiedBy = e.RatifiedBy,
            Metadata = JsonSerializer.Deserialize<Dictionary<string, string>>(e.MetadataJson) ?? new(),
        };
    }

    public sealed class EfAmendmentEngine : IAmendmentEngine
    {
        private readonly FabricDbContext _db;
        private readonly ILogger<EfAmendmentEngine> _logger;

        public EfAmendmentEngine(FabricDbContext db, ILogger<EfAmendmentEngine> logger)
        {
            _db = db;
            _logger = logger;
        }

        public async Task<AmendmentProposal> ProposeAmendmentAsync(
            string targetArticleId, string proposedChange, string rationale, string proposedBy,
            int totalEligibleVoters, double supermajorityThreshold, CancellationToken ct = default)
        {
            if (supermajorityThreshold < 0.5 || supermajorityThreshold > 1.0)
                throw new ArgumentOutOfRangeException(nameof(supermajorityThreshold),
                    "Supermajority threshold must be between 0.5 and 1.0");
            if (totalEligibleVoters < 1)
                throw new ArgumentOutOfRangeException(nameof(totalEligibleVoters),
                    "Total eligible voters must be at least 1");

            var proposalId = $"AMEND-{DateTime.UtcNow:yyyyMMddHHmmss}-{EfConstitutionalEngine.ComputeShortHash(targetArticleId + proposedChange)}";

            var entity = new SovereignAmendmentEntity
            {
                ProposalId = proposalId,
                TargetArticleId = targetArticleId,
                ProposedChange = proposedChange,
                Rationale = rationale,
                ProposedBy = proposedBy,
                ProposedAtUtc = DateTime.UtcNow,
                TotalEligibleVoters = totalEligibleVoters,
                SupermajorityThreshold = supermajorityThreshold,
                Outcome = AmendmentVoteOutcome.Pending.ToString(),
                GenesisAnchorHash = ComputeAnchorHash(proposalId, proposedChange),
            };
            _db.SovereignAmendments.Add(entity);
            await _db.SaveChangesAsync(ct);

            _logger.LogInformation(
                "Amendment proposed: {ProposalId} targeting {TargetArticleId} by {ProposedBy} (threshold: {Threshold})",
                proposalId, targetArticleId, proposedBy, supermajorityThreshold);

            return ToModel(entity);
        }

        public async Task<AmendmentProposal?> GetProposalAsync(string proposalId, CancellationToken ct = default)
        {
            var row = await _db.SovereignAmendments.AsNoTracking()
                .FirstOrDefaultAsync(p => p.ProposalId == proposalId, ct);
            return row == null ? null : ToModel(row);
        }

        public async Task<AmendmentProposal> CastVoteAsync(
            string proposalId, bool voteFor, string voterId, CancellationToken ct = default)
        {
            var proposal = await _db.SovereignAmendments
                .FirstOrDefaultAsync(p => p.ProposalId == proposalId, ct)
                ?? throw new InvalidOperationException($"Proposal {proposalId} not found");

            if (proposal.Outcome != AmendmentVoteOutcome.Pending.ToString())
                throw new InvalidOperationException($"Proposal {proposalId} is already resolved with outcome {proposal.Outcome}");

            _db.SovereignAmendmentVotes.Add(new SovereignAmendmentVoteEntity
            {
                ProposalId = proposalId,
                VoterId = voterId,
                VoteFor = voteFor,
                CastAtUtc = DateTime.UtcNow,
            });
            try
            {
                await _db.SaveChangesAsync(ct);
            }
            catch (DbUpdateException)
            {
                throw new InvalidOperationException(
                    $"Voter {voterId} has already cast a vote on proposal {proposalId}");
            }

            // Atomic tally increment
            var affected = voteFor
                ? await _db.Database.ExecuteSqlInterpolatedAsync(
                    $"UPDATE \"SovereignAmendments\" SET \"VotesFor\" = \"VotesFor\" + 1 WHERE \"ProposalId\" = {proposalId} AND \"Outcome\" = 'Pending'", ct)
                : await _db.Database.ExecuteSqlInterpolatedAsync(
                    $"UPDATE \"SovereignAmendments\" SET \"VotesAgainst\" = \"VotesAgainst\" + 1 WHERE \"ProposalId\" = {proposalId} AND \"Outcome\" = 'Pending'", ct);
            if (affected == 0)
                throw new InvalidOperationException($"Proposal {proposalId} is already resolved");

            _db.Entry(proposal).Reload();
            _logger.LogInformation(
                "Vote cast on {ProposalId} by {VoterId}: {Vote} (For: {For}, Against: {Against})",
                proposalId, voterId, voteFor ? "FOR" : "AGAINST", proposal.VotesFor, proposal.VotesAgainst);

            return ToModel(proposal);
        }

        public async Task<AmendmentProposal> ResolveProposalAsync(string proposalId, CancellationToken ct = default)
        {
            var proposal = await _db.SovereignAmendments
                .FirstOrDefaultAsync(p => p.ProposalId == proposalId, ct)
                ?? throw new InvalidOperationException($"Proposal {proposalId} not found");

            if (proposal.Outcome != AmendmentVoteOutcome.Pending.ToString())
                throw new InvalidOperationException($"Proposal {proposalId} is already resolved");

            var totalVotesCast = proposal.VotesFor + proposal.VotesAgainst;
            var requiredVotes = (int)Math.Ceiling(proposal.TotalEligibleVoters * proposal.SupermajorityThreshold);

            if (proposal.VotesFor >= requiredVotes)
                proposal.Outcome = AmendmentVoteOutcome.Approved.ToString();
            else if (proposal.VotesAgainst > proposal.TotalEligibleVoters - requiredVotes)
                proposal.Outcome = AmendmentVoteOutcome.Rejected.ToString();
            else if (totalVotesCast >= proposal.TotalEligibleVoters)
                proposal.Outcome = proposal.VotesFor >= requiredVotes
                    ? AmendmentVoteOutcome.Approved.ToString()
                    : AmendmentVoteOutcome.Rejected.ToString();
            else
            {
                _logger.LogInformation(
                    "Proposal {ProposalId} cannot be resolved yet: {Cast}/{Total} votes cast, {Required} required for supermajority",
                    proposalId, totalVotesCast, proposal.TotalEligibleVoters, requiredVotes);
                return ToModel(proposal);
            }

            proposal.ResolvedAtUtc = DateTime.UtcNow;
            await _db.SaveChangesAsync(ct);

            _logger.LogInformation(
                "Proposal {ProposalId} resolved: {Outcome} (For: {For}, Against: {Against}, Required: {Required})",
                proposalId, proposal.Outcome, proposal.VotesFor, proposal.VotesAgainst, requiredVotes);

            return ToModel(proposal);
        }

        public async Task<List<AmendmentProposal>> GetPendingProposalsAsync(CancellationToken ct = default)
            => await _db.SovereignAmendments.AsNoTracking()
                .Where(p => p.Outcome == "Pending")
                .OrderBy(p => p.ProposedAtUtc)
                .Select(p => ToModel(p))
                .ToListAsync(ct);

        public async Task<List<AmendmentProposal>> GetProposalHistoryAsync(CancellationToken ct = default)
            => await _db.SovereignAmendments.AsNoTracking()
                .OrderByDescending(p => p.ProposedAtUtc)
                .Select(p => ToModel(p))
                .ToListAsync(ct);

        private static string ComputeAnchorHash(string identifier, string content)
        {
            var data = $"{identifier}|{content}|KORENET_AMENDMENT_V7";
            return Convert.ToHexString(SHA256.HashData(Encoding.UTF8.GetBytes(data)));
        }

        private static AmendmentProposal ToModel(SovereignAmendmentEntity e) => new()
        {
            ProposalId = e.ProposalId,
            TargetArticleId = e.TargetArticleId,
            ProposedChange = e.ProposedChange,
            Rationale = e.Rationale,
            ProposedBy = e.ProposedBy,
            ProposedAt = e.ProposedAtUtc,
            VotesFor = e.VotesFor,
            VotesAgainst = e.VotesAgainst,
            TotalEligibleVoters = e.TotalEligibleVoters,
            SupermajorityThreshold = e.SupermajorityThreshold,
            Outcome = Enum.Parse<AmendmentVoteOutcome>(e.Outcome),
            ResolvedAt = e.ResolvedAtUtc,
            GenesisAnchorHash = e.GenesisAnchorHash,
            Metadata = JsonSerializer.Deserialize<Dictionary<string, string>>(e.MetadataJson) ?? new(),
        };
    }

    public sealed class EfSovereignExemptionEngine : ISovereignExemptionEngine
    {
        private static int _seeded;

        private readonly FabricDbContext _db;
        private readonly ILogger<EfSovereignExemptionEngine> _logger;

        public EfSovereignExemptionEngine(FabricDbContext db, ILogger<EfSovereignExemptionEngine> logger)
        {
            _db = db;
            _logger = logger;
            EnsureStatutorySeeded();
        }

        public async Task<SovereignExemption> RegisterExemptionAsync(
            ExemptionCategory category, string entityName, string entityIdentifier, string jurisdiction,
            string exemptionScope, string legalBasis, string grantedBy, CancellationToken ct = default)
        {
            var exemptionId = GenerateExemptionId(category, entityIdentifier);

            var entity = new SovereignExemptionEntity
            {
                ExemptionId = exemptionId,
                Category = category.ToString(),
                EntityName = entityName,
                EntityIdentifier = entityIdentifier,
                Jurisdiction = jurisdiction,
                ExemptionScope = exemptionScope,
                LegalBasis = legalBasis,
                IsActive = true,
                GrantedAtUtc = DateTime.UtcNow,
                GrantedBy = grantedBy,
                GenesisAnchorHash = ComputeAnchorHash(exemptionId, entityName),
            };
            _db.SovereignExemptions.Add(entity);
            await _db.SaveChangesAsync(ct);

            _logger.LogInformation(
                "Registered sovereign exemption {ExemptionId} for {EntityName} ({Category})",
                exemptionId, entityName, category);

            return ToModel(entity);
        }

        public async Task<SovereignExemption?> GetExemptionAsync(string exemptionId, CancellationToken ct = default)
        {
            var row = await _db.SovereignExemptions.AsNoTracking()
                .FirstOrDefaultAsync(e => e.ExemptionId == exemptionId, ct);
            return row == null ? null : ToModel(row);
        }

        public async Task<List<SovereignExemption>> GetExemptionsByCategoryAsync(
            ExemptionCategory category, CancellationToken ct = default)
            => await _db.SovereignExemptions.AsNoTracking()
                .Where(e => e.Category == category.ToString() && e.IsActive)
                .OrderBy(e => e.EntityName)
                .Select(e => ToModel(e))
                .ToListAsync(ct);

        public async Task<bool> IsEntityExemptAsync(string entityIdentifier, CancellationToken ct = default)
        {
            var now = DateTime.UtcNow;
            return await _db.SovereignExemptions.AsNoTracking()
                .AnyAsync(e => e.EntityIdentifier == entityIdentifier && e.IsActive
                    && (e.ExpiresAtUtc == null || e.ExpiresAtUtc > now), ct);
        }

        public async Task<bool> RevokeExemptionAsync(string exemptionId, string revokedBy, CancellationToken ct = default)
        {
            var row = await _db.SovereignExemptions
                .FirstOrDefaultAsync(e => e.ExemptionId == exemptionId, ct);
            if (row == null)
                return false;

            row.IsActive = false;
            var metadata = JsonSerializer.Deserialize<Dictionary<string, string>>(row.MetadataJson) ?? new();
            metadata["RevokedBy"] = revokedBy;
            metadata["RevokedAt"] = DateTime.UtcNow.ToString("O");
            row.MetadataJson = JsonSerializer.Serialize(metadata);
            await _db.SaveChangesAsync(ct);

            _logger.LogInformation("Revoked sovereign exemption {ExemptionId} by {RevokedBy}", exemptionId, revokedBy);
            return true;
        }

        public async Task<List<SovereignExemption>> GetAllActiveExemptionsAsync(CancellationToken ct = default)
        {
            var now = DateTime.UtcNow;
            return await _db.SovereignExemptions.AsNoTracking()
                .Where(e => e.IsActive && (e.ExpiresAtUtc == null || e.ExpiresAtUtc > now))
                .OrderBy(e => e.Category).ThenBy(e => e.EntityName)
                .Select(e => ToModel(e))
                .ToListAsync(ct);
        }

        /// <summary>Idempotent statutory seed — deterministic IDs, race-safe.</summary>
        private void EnsureStatutorySeeded()
        {
            if (Interlocked.Exchange(ref _seeded, 1) == 1)
                return;

            var statutoryEntities = new[]
            {
                (ExemptionCategory.CentralBank, "South African Reserve Bank", "SARB", "ZA",
                    "Excluded from internal monetary restriction per Regulated Sovereign Member Exemption",
                    "SARB Act No. 90 of 1989; Constitution of the Republic of South Africa Section 224"),
                (ExemptionCategory.CentralBank, "Federal Reserve System", "FED", "US",
                    "Excluded from internal monetary restriction per Regulated Sovereign Member Exemption",
                    "Federal Reserve Act of 1913; 12 U.S.C. Chapter 3"),
                (ExemptionCategory.CentralBank, "European Central Bank", "ECB", "EU",
                    "Excluded from internal monetary restriction per Regulated Sovereign Member Exemption",
                    "Treaty on the Functioning of the European Union, Articles 127-133"),
                (ExemptionCategory.CentralBank, "Bank of England", "BOE", "GB",
                    "Excluded from internal monetary restriction per Regulated Sovereign Member Exemption",
                    "Bank of England Act 1998"),
                (ExemptionCategory.CentralBank, "People's Bank of China", "PBOC", "CN",
                    "Excluded from internal monetary restriction per Regulated Sovereign Member Exemption",
                    "Law of the People's Republic of China on the People's Bank of China"),
                (ExemptionCategory.CentralBank, "Bank of Japan", "BOJ", "JP",
                    "Excluded from internal monetary restriction per Regulated Sovereign Member Exemption",
                    "Bank of Japan Act"),
                (ExemptionCategory.CentralBank, "Reserve Bank of India", "RBI", "IN",
                    "Excluded from internal monetary restriction per Regulated Sovereign Member Exemption",
                    "Reserve Bank of India Act, 1934"),
                (ExemptionCategory.CentralBank, "Central Bank of the UAE", "CBUAE", "AE",
                    "Excluded from internal monetary restriction per Regulated Sovereign Member Exemption",
                    "Federal Law No. 14 of 2018 Regarding the Central Bank"),
                (ExemptionCategory.StatutoryMonetaryAuthority, "Monetary Authority of Singapore", "MAS", "SG",
                    "Excluded from internal monetary restriction as statutory monetary authority",
                    "Monetary Authority of Singapore Act 1970"),
                (ExemptionCategory.StatutoryMonetaryAuthority, "Hong Kong Monetary Authority", "HKMA", "HK",
                    "Excluded from internal monetary restriction as statutory monetary authority",
                    "Exchange Fund Ordinance (Cap. 66)"),
                (ExemptionCategory.StatutoryMonetaryAuthority, "Swiss Financial Market Supervisory Authority", "FINMA", "CH",
                    "Excluded from internal monetary restriction as statutory monetary authority",
                    "Financial Market Supervision Act (FINMASA) of 2007"),
                (ExemptionCategory.InternationalMonetaryBody, "International Monetary Fund", "IMF", "INTL",
                    "Excluded from internal monetary restriction as international monetary body",
                    "Articles of Agreement of the International Monetary Fund"),
                (ExemptionCategory.InternationalMonetaryBody, "Bank for International Settlements", "BIS", "INTL",
                    "Excluded from internal monetary restriction as international monetary body",
                    "Convention Respecting the Bank for International Settlements 1930"),
                (ExemptionCategory.SupernationalFinancialInstitution, "World Bank Group", "WBG", "INTL",
                    "Excluded from internal monetary restriction as supranational financial institution",
                    "Articles of Agreement of the International Bank for Reconstruction and Development"),
            };

            foreach (var (category, name, identifier, jurisdiction, scope, legalBasis) in statutoryEntities)
            {
                var exemptionId = GenerateExemptionId(category, identifier);
                if (_db.SovereignExemptions.Local.Any(e => e.ExemptionId == exemptionId)
                    || _db.SovereignExemptions.Any(e => e.ExemptionId == exemptionId))
                    continue;

                _db.SovereignExemptions.Add(new SovereignExemptionEntity
                {
                    ExemptionId = exemptionId,
                    Category = category.ToString(),
                    EntityName = name,
                    EntityIdentifier = identifier,
                    Jurisdiction = jurisdiction,
                    ExemptionScope = scope,
                    LegalBasis = legalBasis,
                    IsActive = true,
                    GrantedAtUtc = DateTime.UtcNow,
                    GrantedBy = "ConstitutionalEngine",
                    GenesisAnchorHash = ComputeAnchorHash(exemptionId, name),
                });
            }

            try
            {
                _db.SaveChanges();
            }
            catch (DbUpdateException)
            {
                // Racing replica seeded concurrently — idempotent, safe to ignore
            }

            _logger.LogInformation("EfSovereignExemptionEngine seeded statutory exemptions");
        }

        private static string GenerateExemptionId(ExemptionCategory category, string entityIdentifier)
            => $"EXM-{category.ToString()[..3].ToUpper()}-{entityIdentifier.ToUpper()}-{DateTime.UtcNow:yyyyMMdd}";

        private static string ComputeAnchorHash(string identifier, string content)
        {
            var data = $"{identifier}|{content}|KORENET_EXEMPTION_V7";
            return Convert.ToHexString(SHA256.HashData(Encoding.UTF8.GetBytes(data)));
        }

        private static SovereignExemption ToModel(SovereignExemptionEntity e) => new()
        {
            ExemptionId = e.ExemptionId,
            Category = Enum.Parse<ExemptionCategory>(e.Category),
            EntityName = e.EntityName,
            EntityIdentifier = e.EntityIdentifier,
            Jurisdiction = e.Jurisdiction,
            ExemptionScope = e.ExemptionScope,
            LegalBasis = e.LegalBasis,
            IsActive = e.IsActive,
            GrantedAt = e.GrantedAtUtc,
            ExpiresAt = e.ExpiresAtUtc,
            GrantedBy = e.GrantedBy,
            GenesisAnchorHash = e.GenesisAnchorHash,
            Metadata = JsonSerializer.Deserialize<Dictionary<string, string>>(e.MetadataJson) ?? new(),
        };
    }

    public sealed class EfMonetaryGuardrailEngine : IMonetaryGuardrailEngine
    {
        private static int _seeded;

        private readonly FabricDbContext _db;
        private readonly ILogger<EfMonetaryGuardrailEngine> _logger;

        private static readonly List<GuardrailPattern> _enforcementPatterns = new()
        {
            new GuardrailPattern
            {
                GuardrailType = MonetaryGuardrailType.NoFiatDeclaration,
                Patterns = new List<string>
                {
                    @"\b(?:declare[sd]?\s+(?:as\s+)?fiat)\b",
                    @"\b(?:fiat\s+currency\s+declaration)\b",
                    @"\b(?:issue[sd]?\s+fiat)\b",
                    @"\b(?:create[sd]?\s+fiat\s+money)\b"
                },
                BlockReason = "Content contains fiat currency declaration which violates the Monetary Delimitation Guardrail"
            },
            new GuardrailPattern
            {
                GuardrailType = MonetaryGuardrailType.NoLegalTenderClaim,
                Patterns = new List<string>
                {
                    @"\b(?:legal\s+tender)\b",
                    @"\b(?:compulsory\s+acceptance)\b",
                    @"\b(?:forced\s+acceptance\s+of\s+currency)\b",
                    @"\b(?:mandatory\s+legal\s+tender)\b"
                },
                BlockReason = "Content contains legal tender claim which violates the Monetary Delimitation Guardrail"
            },
            new GuardrailPattern
            {
                GuardrailType = MonetaryGuardrailType.NoUnlicensedBankingRepresentation,
                Patterns = new List<string>
                {
                    @"\b(?:licensed\s+bank(?:ing)?)\b",
                    @"\b(?:banking\s+license\s+holder)\b",
                    @"\b(?:deposit-taking\s+institution)\b",
                    @"\b(?:regulated\s+bank)\b"
                },
                BlockReason = "Content contains unlicensed banking representation which violates the Monetary Delimitation Guardrail"
            },
            new GuardrailPattern
            {
                GuardrailType = MonetaryGuardrailType.NoUnauthorizedCurrencyClaim,
                Patterns = new List<string>
                {
                    @"\b(?:national\s+currency)\b",
                    @"\b(?:sovereign\s+currency\s+issuance)\b",
                    @"\b(?:central\s+bank\s+(?:of\s+)?kore)\b",
                    @"\b(?:kore\s+(?:nation(?:al)?)\s+currency)\b"
                },
                BlockReason = "Content contains unauthorized currency claim which violates the Canon Block on Unauthorized Currency Claims"
            },
            new GuardrailPattern
            {
                GuardrailType = MonetaryGuardrailType.NoCentralBankImpersonation,
                Patterns = new List<string>
                {
                    @"\b(?:kore(?:net)?\s+(?:central|reserve)\s+bank)\b",
                    @"\b(?:monetary\s+authority\s+of\s+kore)\b",
                    @"\b(?:kore(?:net)?\s+monetary\s+policy)\b"
                },
                BlockReason = "Content contains central bank impersonation which violates the Monetary Delimitation Guardrail"
            },
            new GuardrailPattern
            {
                GuardrailType = MonetaryGuardrailType.NoSovereignDebtIssuance,
                Patterns = new List<string>
                {
                    @"\b(?:sovereign\s+debt\s+(?:issuance|offering))\b",
                    @"\b(?:government\s+bond\s+(?:issuance|offering))\b",
                    @"\b(?:kore\s+nation(?:al)?\s+(?:treasury\s+)?bond)\b"
                },
                BlockReason = "Content contains sovereign debt issuance claim which violates the Monetary Delimitation Guardrail"
            }
        };

        public EfMonetaryGuardrailEngine(FabricDbContext db, ILogger<EfMonetaryGuardrailEngine> logger)
        {
            _db = db;
            _logger = logger;
            EnsureDefaultsSeeded();
        }

        public async Task<MonetaryGuardrail> RegisterGuardrailAsync(
            MonetaryGuardrailType guardrailType, string description, string enforcementRule,
            string violationConsequence, CancellationToken ct = default)
        {
            var guardrailId = $"GRL-{guardrailType}-{DateTime.UtcNow:yyyyMMdd}-{ComputeShortHash(description)}";

            var entity = new SovereignGuardrailEntity
            {
                GuardrailId = guardrailId,
                GuardrailType = guardrailType.ToString(),
                Description = description,
                EnforcementRule = enforcementRule,
                ViolationConsequence = violationConsequence,
                IsEnforced = true,
                EffectiveFromUtc = DateTime.UtcNow,
                GenesisAnchorHash = ComputeAnchorHash(guardrailId, description),
            };
            _db.SovereignGuardrails.Add(entity);
            await _db.SaveChangesAsync(ct);

            _logger.LogInformation("Registered guardrail {GuardrailId} of type {Type}", guardrailId, guardrailType);
            return ToModel(entity);
        }

        public List<MonetaryGuardrail> GetAllGuardrails()
            => _db.SovereignGuardrails.AsNoTracking().ToList().Select(ToModel).ToList();

        public List<CanonBlock> ScanForViolations(string content)
        {
            var blocks = new List<CanonBlock>();
            if (string.IsNullOrWhiteSpace(content))
                return blocks;

            var normalizedContent = content.ToLowerInvariant();

            foreach (var pattern in _enforcementPatterns)
            {
                foreach (var regex in pattern.Patterns)
                {
                    if (Regex.IsMatch(normalizedContent, regex, RegexOptions.IgnoreCase))
                    {
                        var entity = new SovereignCanonBlockEntity
                        {
                            BlockId = $"CANON-{DateTime.UtcNow:yyyyMMddHHmmss}-{ComputeShortHash(content[..Math.Min(64, content.Length)])}",
                            ViolationType = pattern.GuardrailType.ToString(),
                            BlockedContent = content.Length > 500 ? content[..500] + "..." : content,
                            DetectedBy = "EfMonetaryGuardrailEngine",
                            BlockReason = pattern.BlockReason,
                            ViolatedGuardrail = pattern.GuardrailType.ToString(),
                            BlockedAtUtc = DateTime.UtcNow,
                            GenesisAnchorHash = ComputeAnchorHash("CANON_BLOCK", content),
                        };

                        // Sync persist — interface is synchronous; block record is the audit trail
                        _db.SovereignCanonBlocks.Add(entity);
                        try { _db.SaveChanges(); }
                        catch (DbUpdateException ex)
                        {
                            _logger.LogWarning(ex, "Canon block {BlockId} already recorded", entity.BlockId);
                        }

                        var block = ToModel(entity);
                        blocks.Add(block);

                        _logger.LogWarning(
                            "Canon block triggered: {BlockId} for violation {ViolationType}",
                            block.BlockId, block.ViolationType);
                        break;
                    }
                }
            }

            return blocks;
        }

        public async Task<CanonBlock?> EnforceCanonBlockAsync(
            string content, string detectedBy, CancellationToken ct = default)
        {
            var violations = ScanForViolations(content);
            if (violations.Count == 0)
                return null;

            var primaryBlock = violations[0];
            primaryBlock.DetectedBy = detectedBy;

            _logger.LogWarning("Canon block enforced by {DetectedBy}: {BlockId}", detectedBy, primaryBlock.BlockId);
            return await Task.FromResult<CanonBlock?>(primaryBlock);
        }

        public async Task<List<CanonBlock>> GetCanonBlockHistoryAsync(CancellationToken ct = default)
            => await _db.SovereignCanonBlocks.AsNoTracking()
                .OrderByDescending(b => b.BlockedAtUtc)
                .Select(b => ToModel(b))
                .ToListAsync(ct);

        private void EnsureDefaultsSeeded()
        {
            if (Interlocked.Exchange(ref _seeded, 1) == 1)
                return;

            var defaults = new[]
            {
                (MonetaryGuardrailType.NoFiatDeclaration,
                    "Kore Nation digital tokens and internal units of account shall not be declared, represented, or marketed as fiat currency",
                    "System must block any content or transaction metadata that declares or implies fiat currency status",
                    "Content blocked, audit trail logged, escalation to governance council"),
                (MonetaryGuardrailType.NoLegalTenderClaim,
                    "No instrument issued or managed within KoreNet shall claim legal tender status in any jurisdiction",
                    "System must reject any claim of compulsory acceptance or legal tender designation",
                    "Content blocked, audit trail logged, regulatory compliance review triggered"),
                (MonetaryGuardrailType.NoUnlicensedBankingRepresentation,
                    "KoreNet and Kore Nation shall not represent themselves as a licensed bank or deposit-taking institution unless explicitly licensed",
                    "System must prevent any representation of banking license or deposit-taking authority",
                    "Content blocked, audit trail logged, legal review triggered"),
                (MonetaryGuardrailType.NoUnauthorizedCurrencyClaim,
                    "No entity within the KoreNet ecosystem shall claim to issue a national or sovereign currency without recognized statehood",
                    "System must block any unauthorized currency issuance claims",
                    "Content blocked, audit trail logged, constitutional review triggered"),
                (MonetaryGuardrailType.NoCentralBankImpersonation,
                    "KoreNet shall not impersonate or represent itself as a central bank or monetary authority",
                    "System must prevent any central bank or monetary authority impersonation",
                    "Content blocked, immediate escalation to governance council"),
                (MonetaryGuardrailType.NoSovereignDebtIssuance,
                    "Kore Nation shall not issue sovereign debt instruments without recognized statehood and proper regulatory framework",
                    "System must block sovereign debt issuance without proper authorization",
                    "Content blocked, audit trail logged, regulatory compliance review triggered"),
            };

            foreach (var (type, desc, rule, consequence) in defaults)
            {
                var guardrailId = $"GRL-{type}-DEFAULT";
                if (_db.SovereignGuardrails.Local.Any(g => g.GuardrailId == guardrailId)
                    || _db.SovereignGuardrails.Any(g => g.GuardrailId == guardrailId))
                    continue;

                _db.SovereignGuardrails.Add(new SovereignGuardrailEntity
                {
                    GuardrailId = guardrailId,
                    GuardrailType = type.ToString(),
                    Description = desc,
                    EnforcementRule = rule,
                    ViolationConsequence = consequence,
                    IsEnforced = true,
                    EffectiveFromUtc = DateTime.UtcNow,
                    GenesisAnchorHash = ComputeAnchorHash(guardrailId, desc),
                });
            }

            try { _db.SaveChanges(); }
            catch (DbUpdateException) { /* racing replica seeded concurrently */ }

            _logger.LogInformation("EfMonetaryGuardrailEngine seeded {Count} enforcement patterns", _enforcementPatterns.Count);
        }

        private static string ComputeAnchorHash(string identifier, string content)
        {
            var data = $"{identifier}|{content}|KORENET_GUARDRAIL_V7";
            return Convert.ToHexString(SHA256.HashData(Encoding.UTF8.GetBytes(data)));
        }

        private static string ComputeShortHash(string input)
            => Convert.ToHexString(SHA256.HashData(Encoding.UTF8.GetBytes(input)))[..12].ToUpper();

        private static MonetaryGuardrail ToModel(SovereignGuardrailEntity e) => new()
        {
            GuardrailId = e.GuardrailId,
            GuardrailType = Enum.Parse<MonetaryGuardrailType>(e.GuardrailType),
            Description = e.Description,
            EnforcementRule = e.EnforcementRule,
            ViolationConsequence = e.ViolationConsequence,
            IsEnforced = e.IsEnforced,
            EffectiveFrom = e.EffectiveFromUtc,
            GenesisAnchorHash = e.GenesisAnchorHash,
            Metadata = JsonSerializer.Deserialize<Dictionary<string, string>>(e.MetadataJson) ?? new(),
        };

        private static CanonBlock ToModel(SovereignCanonBlockEntity e) => new()
        {
            BlockId = e.BlockId,
            ViolationType = e.ViolationType,
            BlockedContent = e.BlockedContent,
            DetectedBy = e.DetectedBy,
            BlockReason = e.BlockReason,
            ViolatedGuardrail = Enum.TryParse<MonetaryGuardrailType>(e.ViolatedGuardrail, out var g) ? g : default,
            BlockedAt = e.BlockedAtUtc,
            IsResolved = e.IsResolved,
            ResolutionNotes = e.ResolutionNotes,
            GenesisAnchorHash = e.GenesisAnchorHash,
            Metadata = JsonSerializer.Deserialize<Dictionary<string, string>>(e.MetadataJson) ?? new(),
        };
    }

    /// <summary>
    /// Optional durable sink for genesis audit results. When bound,
    /// <see cref="GenesisGlobalAuditEngine"/> persists every audit result to
    /// the fabric database in addition to its in-memory history.
    /// </summary>
    public interface ISovereignAuditSink
    {
        Task RecordAsync(GenesisAuditResult result, CancellationToken ct = default);
        Task<GenesisAuditResult?> GetAsync(string auditId, CancellationToken ct = default);
        Task<List<GenesisAuditResult>> GetHistoryAsync(int limit, CancellationToken ct = default);
    }

    public sealed class EfSovereignAuditSink : ISovereignAuditSink
    {
        private readonly FabricDbContext _db;

        public EfSovereignAuditSink(FabricDbContext db) => _db = db;

        public async Task RecordAsync(GenesisAuditResult result, CancellationToken ct = default)
        {
            _db.SovereignAuditResults.Add(new SovereignAuditResultEntity
            {
                AuditId = result.AuditId,
                AuditType = result.AuditType,
                OperationId = result.OperationId,
                Initiator = result.Initiator,
                Version = result.Version,
                StartTimeUtc = result.StartTime,
                EndTimeUtc = result.EndTime,
                OverallPass = result.OverallPass,
                AllDomainsPass = result.AllDomainsPass,
                AllLickVariantsPass = result.AllLickVariantsPass,
                AllCompliancePass = result.AllCompliancePass,
                TotalDomainsAudited = result.TotalDomainsAudited,
                TotalLickVariantsVerified = result.TotalLickVariantsVerified,
                TotalComplianceChecks = result.TotalComplianceChecks,
                ResultsJson = JsonSerializer.Serialize(new { result.DomainResults, result.Errors }),
                GenesisAnchorHash = result.GenesisAnchorHash,
                QuantumSignature = result.QuantumSignature,
            });
            await _db.SaveChangesAsync(ct);
        }

        public async Task<GenesisAuditResult?> GetAsync(string auditId, CancellationToken ct = default)
        {
            var row = await _db.SovereignAuditResults.AsNoTracking()
                .FirstOrDefaultAsync(a => a.AuditId == auditId, ct);
            return row == null ? null : ToModel(row);
        }

        public async Task<List<GenesisAuditResult>> GetHistoryAsync(int limit, CancellationToken ct = default)
            => await _db.SovereignAuditResults.AsNoTracking()
                .OrderByDescending(a => a.StartTimeUtc)
                .Take(limit)
                .Select(a => ToModel(a))
                .ToListAsync(ct);

        private static GenesisAuditResult ToModel(SovereignAuditResultEntity e)
        {
            var payload = JsonSerializer.Deserialize<AuditPayload>(e.ResultsJson) ?? new();
            return new GenesisAuditResult
            {
                AuditId = e.AuditId,
                AuditType = e.AuditType,
                OperationId = e.OperationId,
                Initiator = e.Initiator,
                Version = e.Version,
                StartTime = e.StartTimeUtc,
                EndTime = e.EndTimeUtc,
                OverallPass = e.OverallPass,
                AllDomainsPass = e.AllDomainsPass,
                AllLickVariantsPass = e.AllLickVariantsPass,
                AllCompliancePass = e.AllCompliancePass,
                TotalDomainsAudited = e.TotalDomainsAudited,
                TotalLickVariantsVerified = e.TotalLickVariantsVerified,
                TotalComplianceChecks = e.TotalComplianceChecks,
                DomainResults = payload.DomainResults ?? new(),
                Errors = payload.Errors ?? new(),
                GenesisAnchorHash = e.GenesisAnchorHash,
                QuantumSignature = e.QuantumSignature,
            };
        }

        private sealed class AuditPayload
        {
            public Dictionary<string, GenesisAuditDomainResult>? DomainResults { get; set; }
            public List<string>? Errors { get; set; }
        }
    }
}
