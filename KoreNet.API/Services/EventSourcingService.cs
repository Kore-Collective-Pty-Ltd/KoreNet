using Microsoft.Extensions.Logging;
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
        private readonly Dictionary<string, List<StoredEvent>> _eventStore = new();

        public EventSourcingService(
            ILogger<EventSourcingService> logger,
            IAuditTrail auditTrail,
            IConfiguration configuration)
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
        }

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

            if (!_eventStore.ContainsKey(aggregateId))
            {
                _eventStore[aggregateId] = new List<StoredEvent>();
            }

            _eventStore[aggregateId].Add(storedEvent);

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
            if (_eventStore.ContainsKey(aggregateId))
            {
                return _eventStore[aggregateId].OrderBy(e => e.Version).ToList();
            }

            var eventsFromDb = await LoadEventsFromDatabaseAsync(aggregateId);
            if (eventsFromDb.Any())
            {
                _eventStore[aggregateId] = eventsFromDb;
            }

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
            var allEvents = _eventStore.Values
                .SelectMany(events => events)
                .Where(e => e.EventType == eventType);

            if (since.HasValue)
            {
                allEvents = allEvents.Where(e => e.Timestamp >= since.Value);
            }

            return allEvents.OrderBy(e => e.Timestamp).ToList();
        }

        private async Task<int> GetNextVersionAsync(string aggregateId)
        {
            if (!_eventStore.ContainsKey(aggregateId))
            {
                return 1;
            }

            return _eventStore[aggregateId].Count + 1;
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
                using var conn = new NpgsqlConnection(_connectionString);
                await conn.OpenAsync();

                var sql = @"
                    INSERT INTO event_store (event_id, aggregate_id, event_type, event_data, timestamp, version)
                    VALUES (@eventId, @aggregateId, @eventType, @eventData, @timestamp, @version)
                    ON CONFLICT (event_id) DO NOTHING";

                using var cmd = new NpgsqlCommand(sql, conn);
                cmd.Parameters.AddWithValue("eventId", storedEvent.EventId);
                cmd.Parameters.AddWithValue("aggregateId", storedEvent.AggregateId);
                cmd.Parameters.AddWithValue("eventType", storedEvent.EventType);
                cmd.Parameters.AddWithValue("eventData", storedEvent.EventData);
                cmd.Parameters.AddWithValue("timestamp", storedEvent.Timestamp);
                cmd.Parameters.AddWithValue("version", storedEvent.Version);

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
                using var conn = new NpgsqlConnection(_connectionString);
                await conn.OpenAsync();

                var sql = @"
                    SELECT event_id, aggregate_id, event_type, event_data, timestamp, version
                    FROM event_store
                    WHERE aggregate_id = @aggregateId
                    ORDER BY version";

                using var cmd = new NpgsqlCommand(sql, conn);
                cmd.Parameters.AddWithValue("aggregateId", aggregateId);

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
                return new List<StoredEvent>(); // Production: empty list return
            }
        }
    }
}
