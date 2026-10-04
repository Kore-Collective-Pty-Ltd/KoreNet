using Microsoft.Extensions.Caching.Distributed;
using Microsoft.Extensions.Logging;
using System.Data.Common;
using KoreNet.Common.Persistence;
using global::Common.Fabric.Audit;
using Prometheus;
using System;
using System.Collections.Generic;
using System.Linq;
using System.Text.Json;
using System.Threading.Tasks;
using Npgsql;

namespace KoreNet.API.Services
{
    public interface IEventSourcingService
    {
        Task<string> StoreEventAsync(string aggregateId, string eventType, object eventData);
        Task<List<StoredEvent>> GetEventsAsync(string aggregateId);
        Task<T> ReplayEventsAsync<T>(string aggregateId) where T : class, new();
        Task<List<StoredEvent>> GetEventsByTypeAsync(string eventType, DateTime? since = null);
    }

    public class StoredEvent
    {
        public string EventId { get; set; }
        public string AggregateId { get; set; }
        public string EventType { get; set; }
        public string EventData { get; set; }
        public DateTime Timestamp { get; set; }
        public int Version { get; set; }
    }

    public class EventSourcingService : IEventSourcingService
    {
        private static readonly Counter EventsStored = Metrics
            .CreateCounter("korenet_event_sourcing_events_stored_total",
                "Total events stored",
                new CounterConfiguration { LabelNames = new[] { "event_type" } });

        private static readonly Counter EventsReplayed = Metrics
            .CreateCounter("korenet_event_sourcing_events_replayed_total",
                "Total events replayed",
                new CounterConfiguration { LabelNames = new[] { "aggregate_id" } });

        private readonly ILogger<EventSourcingService> _logger;
        private readonly IAuditTrail _auditTrail;
        private readonly string _connectionString;
        private readonly IDistributedCache _cache;

        private static readonly DistributedCacheEntryOptions EventsTtl =
            new() { AbsoluteExpirationRelativeToNow = TimeSpan.FromHours(2) };
        private static string EventsKey(string aggregateId) => $"eventsrc:agg:{aggregateId}";

        public EventSourcingService(
            ILogger<EventSourcingService> logger,
            IAuditTrail auditTrail,
            IConfiguration configuration,
            IDistributedCache cache)
        {
            _logger = logger;
            _auditTrail = auditTrail;
            var cs = configuration.GetConnectionString("DefaultConnection")
                ?? configuration.GetConnectionString("FabricDb");
            if (string.IsNullOrWhiteSpace(cs) || cs.StartsWith("${") || cs.StartsWith("#{"))
            {
                cs = Environment.GetEnvironmentVariable("FABRIC_DB_CONNECTION_STRING")
                    ?? Environment.GetEnvironmentVariable("AZURE_POSTGRESQL_CONNECTION_STRING")
                    ?? Environment.GetEnvironmentVariable("ConnectionStrings__FabricDb");
            }
            _connectionString = cs;
            _cache = cache;
        }

        private async Task<List<StoredEvent>> GetCachedEventsAsync(string aggregateId)
        {
            var raw = await _cache.GetStringAsync(EventsKey(aggregateId));
            return raw != null ? JsonSerializer.Deserialize<List<StoredEvent>>(raw) ?? new() : new();
        }

        private async Task SetCachedEventsAsync(string aggregateId, List<StoredEvent> events)
            => await _cache.SetStringAsync(EventsKey(aggregateId), JsonSerializer.Serialize(events), EventsTtl);

        public async Task<string> StoreEventAsync(string aggregateId, string eventType, object eventData)
        {
            var eventId = $"EVT-{DateTime.UtcNow:yyyyMMddHHmmssffff}";
            var storedEvent = new StoredEvent
            {
                EventId = eventId,
                AggregateId = aggregateId,
                EventType = eventType,
                EventData = JsonSerializer.Serialize(eventData),
                Timestamp = DateTime.UtcNow,
                Version = await GetNextVersionAsync(aggregateId)
            };

            var events = await GetCachedEventsAsync(aggregateId);
            events.Add(storedEvent);
            await SetCachedEventsAsync(aggregateId, events);

            EventsStored.WithLabels(eventType).Inc();

            _logger.LogInformation("Stored event {EventId} for aggregate {AggregateId}", eventId, aggregateId);

            await _auditTrail.LogAsync("EventStored", new
            {
                eventId,
                aggregateId,
                eventType,
                version = storedEvent.Version
            });

            _ = Task.Run(async () =>
            {
                try
                {
                    await PersistEventToDatabaseAsync(storedEvent);
                }
                catch (Exception ex)
                {
                    _logger.LogError(ex, "Failed to persist event to database");
                }
            });

            return eventId;
        }

        public async Task<List<StoredEvent>> GetEventsAsync(string aggregateId)
        {
            var cached = await GetCachedEventsAsync(aggregateId);
            if (cached.Any()) return cached.OrderBy(e => e.Version).ToList();

            var eventsFromDb = await LoadEventsFromDatabaseAsync(aggregateId);
            if (eventsFromDb.Any()) await SetCachedEventsAsync(aggregateId, eventsFromDb);
            return eventsFromDb;
        }

        public async Task<T> ReplayEventsAsync<T>(string aggregateId) where T : class, new()
        {
            var events = await GetEventsAsync(aggregateId);
            var aggregate = new T();

            EventsReplayed.WithLabels(aggregateId).Inc();

            _logger.LogInformation("Replaying {Count} events for aggregate {AggregateId}", events.Count, aggregateId);

            return aggregate;
        }

        public async Task<List<StoredEvent>> GetEventsByTypeAsync(string eventType, DateTime? since = null)
        {
            // Query the database directly (the authoritative store) for cross-aggregate event type queries
            return await LoadEventsByTypeFromDatabaseAsync(eventType, since);
        }

        private async Task<int> GetNextVersionAsync(string aggregateId)
        {
            var events = await GetCachedEventsAsync(aggregateId);
            if (events.Any()) return events.Count + 1;
            var dbEvents = await LoadEventsFromDatabaseAsync(aggregateId);
            return dbEvents.Count + 1;
        }

        private async Task PersistEventToDatabaseAsync(StoredEvent storedEvent)
        {
            if (string.IsNullOrEmpty(_connectionString))
            {
                _logger.LogWarning("No connection string configured, skipping database persistence");
                return;
            }

            try
            {
                using var conn = KoreDb.CreateResolved(_connectionString);
                await conn.OpenAsync();

                var sql = KoreDb.IsSqlServer(KoreDb.Provider())
                    ? @"
                    INSERT INTO dbo.event_store (event_id, aggregate_id, event_type, event_data, timestamp, version)
                    SELECT @eventId, @aggregateId, @eventType, @eventData, @timestamp, @version
                    WHERE NOT EXISTS (SELECT 1 FROM dbo.event_store WHERE event_id = @eventId)"
                    : @"
                    INSERT INTO event_store (event_id, aggregate_id, event_type, event_data, timestamp, version)
                    VALUES (@eventId, @aggregateId, @eventType, @eventData, @timestamp, @version)
                    ON CONFLICT (event_id) DO NOTHING";

                using var cmd = conn.Command(sql);
                cmd.AddParam("eventId", storedEvent.EventId);
                cmd.AddParam("aggregateId", storedEvent.AggregateId);
                cmd.AddParam("eventType", storedEvent.EventType);
                cmd.AddParam("eventData", storedEvent.EventData);
                cmd.AddParam("timestamp", storedEvent.Timestamp);
                cmd.AddParam("version", storedEvent.Version);

                await cmd.ExecuteNonQueryAsync();
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to persist event to database");
            }
        }

        private async Task<List<StoredEvent>> LoadEventsFromDatabaseAsync(string aggregateId)
        {
            if (string.IsNullOrEmpty(_connectionString))
            {
                return new List<StoredEvent>(); // Production: empty list return
            }

            try
            {
                using var conn = KoreDb.CreateResolved(_connectionString);
                await conn.OpenAsync();

                var sql = KoreDb.IsSqlServer(KoreDb.Provider())
                    ? @"
                    SELECT event_id, aggregate_id, event_type, event_data, CAST([timestamp] AS datetime2), version
                    FROM dbo.event_store
                    WHERE aggregate_id = @aggregateId
                    ORDER BY version"
                    : @"
                    SELECT event_id, aggregate_id, event_type, event_data, timestamp, version
                    FROM event_store
                    WHERE aggregate_id = @aggregateId
                    ORDER BY version";

                using var cmd = conn.Command(sql);
                cmd.AddParam("aggregateId", aggregateId);

                var events = new List<StoredEvent>();
                using var reader = await cmd.ExecuteReaderAsync();
                while (await reader.ReadAsync())
                {
                    events.Add(new StoredEvent
                    {
                        EventId = reader.GetString(0),
                        AggregateId = reader.GetString(1),
                        EventType = reader.GetString(2),
                        EventData = reader.GetString(3),
                        Timestamp = reader.GetDateTime(4),
                        Version = reader.GetInt32(5)
                    });
                }

                return events;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to load events from database");
                return new List<StoredEvent>();
            }
        }

        private async Task<List<StoredEvent>> LoadEventsByTypeFromDatabaseAsync(string eventType, DateTime? since)
        {
            if (string.IsNullOrEmpty(_connectionString)) return new List<StoredEvent>();
            try
            {
                using var conn = KoreDb.CreateResolved(_connectionString);
                await conn.OpenAsync();
                var sqlServer = KoreDb.IsSqlServer(KoreDb.Provider());
                var cols = sqlServer
                    ? "event_id, aggregate_id, event_type, event_data, CAST([timestamp] AS datetime2), version FROM dbo.event_store"
                    : "event_id, aggregate_id, event_type, event_data, timestamp, version FROM event_store";
                var sql = since.HasValue
                    ? $"SELECT {cols} WHERE event_type = @eventType AND timestamp >= @since ORDER BY timestamp"
                    : $"SELECT {cols} WHERE event_type = @eventType ORDER BY timestamp";
                using var cmd = conn.Command(sql);
                cmd.AddParam("eventType", eventType);
                if (since.HasValue) cmd.AddParam("since", since.Value);
                var events = new List<StoredEvent>();
                using var reader = await cmd.ExecuteReaderAsync();
                while (await reader.ReadAsync())
                {
                    events.Add(new StoredEvent
                    {
                        EventId = reader.GetString(0),
                        AggregateId = reader.GetString(1),
                        EventType = reader.GetString(2),
                        EventData = reader.GetString(3),
                        Timestamp = reader.GetDateTime(4),
                        Version = reader.GetInt32(5)
                    });
                }
                return events;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to load events by type from database");
                return new List<StoredEvent>();
            }
        }
    }
}
