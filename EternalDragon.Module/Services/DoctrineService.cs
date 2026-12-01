using Fabric.Data.Data;
using Fabric.Data.Data.Models;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging;

namespace EternalDragon.Module.Services;

public interface IDoctrineService
{
    Task<DoctrineDocument> RatifyAsync(string doctrineKey, string title, string scope, string canonicalJson, string custodianId, CancellationToken ct = default);
    Task<DoctrineDocument?> GetActiveAsync(string doctrineKey, CancellationToken ct = default);
    Task<DoctrineDocument?> GetByIdAsync(Guid doctrineId, CancellationToken ct = default);
    Task<DoctrineDocument> SupersedeAsync(string doctrineKey, string newCanonicalJson, string custodianId, string reason, CancellationToken ct = default);
}

public sealed class DoctrineService : IDoctrineService
{
    private readonly FabricDbContext _db;
    private readonly IChronicleService _chronicle;
    private readonly ICustodianSigningService _custodianSigning;
    private readonly ILogger<DoctrineService> _logger;

    public DoctrineService(
        FabricDbContext db,
        IChronicleService chronicle,
        ICustodianSigningService custodianSigning,
        ILogger<DoctrineService> logger)
    {
        _db = db;
        _chronicle = chronicle;
        _custodianSigning = custodianSigning;
        _logger = logger;
    }

    public async Task<DoctrineDocument> RatifyAsync(
        string doctrineKey, string title, string scope, string canonicalJson,
        string custodianId, CancellationToken ct = default)
    {
        ArgumentException.ThrowIfNullOrWhiteSpace(doctrineKey);
        ArgumentException.ThrowIfNullOrWhiteSpace(title);
        ArgumentException.ThrowIfNullOrWhiteSpace(scope);
        ArgumentException.ThrowIfNullOrWhiteSpace(canonicalJson);
        ArgumentException.ThrowIfNullOrWhiteSpace(custodianId);

        await using var tx = await _db.Database.BeginTransactionAsync(ct);

        // Determine version number
        var latestVersion = await _db.EternalDragonDoctrines
            .Where(d => d.DoctrineKey == doctrineKey)
            .MaxAsync(d => (int?)d.Version, ct) ?? 0;

        var hash = Convert.ToHexString(
            System.Security.Cryptography.SHA256.HashData(
                System.Text.Encoding.UTF8.GetBytes(canonicalJson)));

        var sig = await _custodianSigning.SignCustodianPayloadAsync(hash, custodianId, ct);

        var doctrine = new DoctrineDocument
        {
            DoctrineKey = doctrineKey,
            Version = latestVersion + 1,
            Title = title,
            Scope = scope,
            CanonicalJson = canonicalJson,
            Sha256Hash = hash,
            RsaPssCustodianSignature = sig,
            SigningCustodianId = custodianId,
        };

        _db.EternalDragonDoctrines.Add(doctrine);
        await _db.SaveChangesAsync(ct);
        await tx.CommitAsync(ct);

        await _chronicle.AppendAsync("DOCTRINE_RATIFIED", "DoctrineService", new
        {
            doctrineId = doctrine.DoctrineId,
            doctrineKey,
            version = doctrine.Version,
            title,
            scope,
            sha256 = hash,
            custodianId
        }, custodianId, ct);

        _logger.LogInformation(
            "Doctrine ratified. Key={DoctrineKey} Version={Version} DoctrineId={DoctrineId}",
            doctrineKey, doctrine.Version, doctrine.DoctrineId);

        return doctrine;
    }

    public async Task<DoctrineDocument?> GetActiveAsync(string doctrineKey, CancellationToken ct = default)
    {
        return await _db.EternalDragonDoctrines.AsNoTracking()
            .Where(d => d.DoctrineKey == doctrineKey && d.Status == "ACTIVE")
            .OrderByDescending(d => d.Version)
            .FirstOrDefaultAsync(ct);
    }

    public async Task<DoctrineDocument?> GetByIdAsync(Guid doctrineId, CancellationToken ct = default)
    {
        return await _db.EternalDragonDoctrines.AsNoTracking()
            .FirstOrDefaultAsync(d => d.DoctrineId == doctrineId, ct);
    }

    public async Task<DoctrineDocument> SupersedeAsync(
        string doctrineKey, string newCanonicalJson, string custodianId,
        string reason, CancellationToken ct = default)
    {
        await using var tx = await _db.Database.BeginTransactionAsync(ct);

        var active = await _db.EternalDragonDoctrines
            .Where(d => d.DoctrineKey == doctrineKey && d.Status == "ACTIVE")
            .OrderByDescending(d => d.Version)
            .FirstOrDefaultAsync(ct)
            ?? throw new KeyNotFoundException($"No active doctrine found for key '{doctrineKey}'.");

        // Mark previous as superseded — raw SQL because Status is init-only.
        // Schema/table resolved from the EF model so it follows HasDefaultSchema
        // (dbo on current images, fabric after commit 642df05d34).
        var entityType = _db.Model.FindEntityType(typeof(DoctrineDocument));
        var schema = entityType?.GetSchema() ?? "dbo";
        var table = entityType?.GetTableName() ?? "Doctrines";
        if (!System.Text.RegularExpressions.Regex.IsMatch($"{schema}.{table}", @"^[A-Za-z0-9_]+\.[A-Za-z0-9_]+$"))
            throw new InvalidOperationException($"Unexpected DoctrineDocument mapping '{schema}.{table}'.");
#pragma warning disable EF1002 // schema/table are EF-model metadata, validated above; only {0} is user input
        await _db.Database.ExecuteSqlRawAsync(
            $"UPDATE [{schema}].[{table}] SET [Status] = 'SUPERSEDED' WHERE [DoctrineId] = {{0}}", active.DoctrineId);
#pragma warning restore EF1002

        var hash = Convert.ToHexString(
            System.Security.Cryptography.SHA256.HashData(
                System.Text.Encoding.UTF8.GetBytes(newCanonicalJson)));

        var sig = await _custodianSigning.SignCustodianPayloadAsync(hash, custodianId, ct);

        var successor = new DoctrineDocument
        {
            DoctrineKey = doctrineKey,
            Version = active.Version + 1,
            Title = active.Title,
            Scope = active.Scope,
            CanonicalJson = newCanonicalJson,
            Sha256Hash = hash,
            RsaPssCustodianSignature = sig,
            SigningCustodianId = custodianId,
            PreviousVersionId = active.DoctrineId
        };

        _db.EternalDragonDoctrines.Add(successor);
        await _db.SaveChangesAsync(ct);
        await tx.CommitAsync(ct);

        await _chronicle.AppendAsync("DOCTRINE_SUPERSEDED", "DoctrineService", new
        {
            predecessorId = active.DoctrineId,
            successorId = successor.DoctrineId,
            doctrineKey,
            newVersion = successor.Version,
            reason,
            custodianId
        }, custodianId, ct);

        _logger.LogInformation(
            "Doctrine superseded. Key={DoctrineKey} OldVersion={OldVersion} NewVersion={NewVersion}",
            doctrineKey, active.Version, successor.Version);

        return successor;
    }
}
