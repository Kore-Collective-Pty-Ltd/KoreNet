using System;
using System.Collections.Generic;
using System.Linq;
using System.Threading.Tasks;
using Microsoft.Azure.Cosmos;
using Microsoft.Extensions.Logging;
using Sentinel.ForceClear.Domain.Models;

namespace Sentinel.ForceClear.Infrastructure.CosmosDb;

/// <summary>
/// Decision repository interface
/// </summary>
public interface IDecisionRepository
{
    Task<Decision> CreateAsync(Decision decision);
    Task<Decision> UpdateAsync(Decision decision);
    Task<Decision?> GetByIdAsync(string id);
    Task<IEnumerable<Decision>> GetByBankNameAsync(string bankName, int limit = 100);
    Task<IEnumerable<Decision>> GetByEventIdAsync(string eventId);
}

/// <summary>
/// Evidence repository interface
/// </summary>
public interface IEvidenceRepository
{
    Task<EvidenceRecord> CreateAsync(EvidenceRecord evidence);
    Task<EvidenceRecord?> GetByIdAsync(string id);
    Task<EvidenceRecord?> GetLastByDecisionIdAsync(string decisionId);
    Task<IEnumerable<EvidenceRecord>> GetByDecisionIdAsync(string decisionId);
    Task<IEnumerable<EvidenceRecord>> GetByPeriodAsync(DateTime start, DateTime end);
}

/// <summary>
/// Merkle root repository interface
/// </summary>
public interface IMerkleRootRepository
{
    Task<MerkleRootRecord> CreateAsync(MerkleRootRecord record);
    Task<MerkleRootRecord?> GetByPeriodAsync(DateTime periodStart, DateTime periodEnd);
    Task<IEnumerable<MerkleRootRecord>> GetByDateAsync(DateTime date);
}

/// <summary>
/// Cosmos DB decision repository implementation
/// </summary>
public class CosmosDecisionRepository : IDecisionRepository
{
    private readonly Container _container;
    private readonly ILogger<CosmosDecisionRepository> _logger;

    public CosmosDecisionRepository(CosmosClient cosmosClient, string databaseName, ILogger<CosmosDecisionRepository> logger)
    {
        _container = cosmosClient.GetContainer(databaseName, "Decisions");
        _logger = logger;
    }

    public async Task<Decision> CreateAsync(Decision decision)
    {
        _logger.LogDebug("Creating decision {DecisionId}", decision.Id);
        var response = await _container.CreateItemAsync(decision, new PartitionKey(decision.PartitionKey));
        return response.Resource;
    }

    public async Task<Decision> UpdateAsync(Decision decision)
    {
        _logger.LogDebug("Updating decision {DecisionId}", decision.Id);
        decision.UpdatedAt = DateTime.UtcNow;
        var response = await _container.ReplaceItemAsync(decision, decision.Id, new PartitionKey(decision.PartitionKey));
        return response.Resource;
    }

    public async Task<Decision?> GetByIdAsync(string id)
    {
        try
        {
            var query = new QueryDefinition("SELECT * FROM c WHERE c.id = @id")
                .WithParameter("@id", id);

            var iterator = _container.GetItemQueryIterator<Decision>(query);
            var results = new List<Decision>();

            while (iterator.HasMoreResults)
            {
                var response = await iterator.ReadNextAsync();
                results.AddRange(response);
            }

            return results.FirstOrDefault();
        }
        catch (CosmosException ex) when (ex.StatusCode == System.Net.HttpStatusCode.NotFound)
        {
            return null;
        }
    }

    public async Task<IEnumerable<Decision>> GetByBankNameAsync(string bankName, int limit = 100)
    {
        var query = new QueryDefinition("SELECT TOP @limit * FROM c WHERE c.bankName = @bankName ORDER BY c.createdAt DESC")
            .WithParameter("@limit", limit)
            .WithParameter("@bankName", bankName);

        var iterator = _container.GetItemQueryIterator<Decision>(query, requestOptions: new QueryRequestOptions
        {
            PartitionKey = new PartitionKey(bankName)
        });

        var results = new List<Decision>();
        while (iterator.HasMoreResults)
        {
            var response = await iterator.ReadNextAsync();
            results.AddRange(response);
        }

        return results;
    }

    public async Task<IEnumerable<Decision>> GetByEventIdAsync(string eventId)
    {
        var query = new QueryDefinition("SELECT * FROM c WHERE c.eventId = @eventId")
            .WithParameter("@eventId", eventId);

        var iterator = _container.GetItemQueryIterator<Decision>(query);
        var results = new List<Decision>();

        while (iterator.HasMoreResults)
        {
            var response = await iterator.ReadNextAsync();
            results.AddRange(response);
        }

        return results;
    }
}

/// <summary>
/// Cosmos DB evidence repository implementation
/// </summary>
public class CosmosEvidenceRepository : IEvidenceRepository
{
    private readonly Container _container;
    private readonly ILogger<CosmosEvidenceRepository> _logger;

    public CosmosEvidenceRepository(CosmosClient cosmosClient, string databaseName, ILogger<CosmosEvidenceRepository> logger)
    {
        _container = cosmosClient.GetContainer(databaseName, "Evidence");
        _logger = logger;
    }

    public async Task<EvidenceRecord> CreateAsync(EvidenceRecord evidence)
    {
        _logger.LogDebug("Creating evidence {EvidenceId} for decision {DecisionId}", evidence.Id, evidence.DecisionId);
        var response = await _container.CreateItemAsync(evidence, new PartitionKey(evidence.PartitionKey));
        return response.Resource;
    }

    public async Task<EvidenceRecord?> GetByIdAsync(string id)
    {
        try
        {
            var query = new QueryDefinition("SELECT * FROM c WHERE c.id = @id")
                .WithParameter("@id", id);

            var iterator = _container.GetItemQueryIterator<EvidenceRecord>(query);
            var results = new List<EvidenceRecord>();

            while (iterator.HasMoreResults)
            {
                var response = await iterator.ReadNextAsync();
                results.AddRange(response);
            }

            return results.FirstOrDefault();
        }
        catch (CosmosException ex) when (ex.StatusCode == System.Net.HttpStatusCode.NotFound)
        {
            return null;
        }
    }

    public async Task<EvidenceRecord?> GetLastByDecisionIdAsync(string decisionId)
    {
        var query = new QueryDefinition("SELECT TOP 1 * FROM c WHERE c.decisionId = @decisionId ORDER BY c.sequenceNumber DESC")
            .WithParameter("@decisionId", decisionId);

        var iterator = _container.GetItemQueryIterator<EvidenceRecord>(query, requestOptions: new QueryRequestOptions
        {
            PartitionKey = new PartitionKey(decisionId)
        });

        var results = new List<EvidenceRecord>();
        while (iterator.HasMoreResults)
        {
            var response = await iterator.ReadNextAsync();
            results.AddRange(response);
        }

        return results.FirstOrDefault();
    }

    public async Task<IEnumerable<EvidenceRecord>> GetByDecisionIdAsync(string decisionId)
    {
        var query = new QueryDefinition("SELECT * FROM c WHERE c.decisionId = @decisionId ORDER BY c.sequenceNumber ASC")
            .WithParameter("@decisionId", decisionId);

        var iterator = _container.GetItemQueryIterator<EvidenceRecord>(query, requestOptions: new QueryRequestOptions
        {
            PartitionKey = new PartitionKey(decisionId)
        });

        var results = new List<EvidenceRecord>();
        while (iterator.HasMoreResults)
        {
            var response = await iterator.ReadNextAsync();
            results.AddRange(response);
        }

        return results;
    }

    public async Task<IEnumerable<EvidenceRecord>> GetByPeriodAsync(DateTime start, DateTime end)
    {
        var query = new QueryDefinition("SELECT * FROM c WHERE c.createdAt >= @start AND c.createdAt <= @end ORDER BY c.createdAt ASC")
            .WithParameter("@start", start)
            .WithParameter("@end", end);

        var iterator = _container.GetItemQueryIterator<EvidenceRecord>(query);
        var results = new List<EvidenceRecord>();

        while (iterator.HasMoreResults)
        {
            var response = await iterator.ReadNextAsync();
            results.AddRange(response);
        }

        return results;
    }
}

/// <summary>
/// Cosmos DB merkle root repository implementation
/// </summary>
public class CosmosMerkleRootRepository : IMerkleRootRepository
{
    private readonly Container _container;
    private readonly ILogger<CosmosMerkleRootRepository> _logger;

    public CosmosMerkleRootRepository(CosmosClient cosmosClient, string databaseName, ILogger<CosmosMerkleRootRepository> logger)
    {
        _container = cosmosClient.GetContainer(databaseName, "EvidenceMerkleRoots");
        _logger = logger;
    }

    public async Task<MerkleRootRecord> CreateAsync(MerkleRootRecord record)
    {
        _logger.LogDebug("Creating merkle root for period {PeriodStart} to {PeriodEnd}", record.PeriodStart, record.PeriodEnd);
        var response = await _container.CreateItemAsync(record, new PartitionKey(record.PartitionKey));
        return response.Resource;
    }

    public async Task<MerkleRootRecord?> GetByPeriodAsync(DateTime periodStart, DateTime periodEnd)
    {
        var query = new QueryDefinition("SELECT * FROM c WHERE c.periodStart = @periodStart AND c.periodEnd = @periodEnd")
            .WithParameter("@periodStart", periodStart)
            .WithParameter("@periodEnd", periodEnd);

        var iterator = _container.GetItemQueryIterator<MerkleRootRecord>(query, requestOptions: new QueryRequestOptions
        {
            PartitionKey = new PartitionKey(periodStart.ToString("yyyy-MM-dd"))
        });

        var results = new List<MerkleRootRecord>();
        while (iterator.HasMoreResults)
        {
            var response = await iterator.ReadNextAsync();
            results.AddRange(response);
        }

        return results.FirstOrDefault();
    }

    public async Task<IEnumerable<MerkleRootRecord>> GetByDateAsync(DateTime date)
    {
        var query = new QueryDefinition("SELECT * FROM c WHERE c.partitionKey = @partitionKey ORDER BY c.periodStart ASC")
            .WithParameter("@partitionKey", date.ToString("yyyy-MM-dd"));

        var iterator = _container.GetItemQueryIterator<MerkleRootRecord>(query, requestOptions: new QueryRequestOptions
        {
            PartitionKey = new PartitionKey(date.ToString("yyyy-MM-dd"))
        });

        var results = new List<MerkleRootRecord>();
        while (iterator.HasMoreResults)
        {
            var response = await iterator.ReadNextAsync();
            results.AddRange(response);
        }

        return results;
    }
}
