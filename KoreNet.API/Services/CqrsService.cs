using Microsoft.Extensions.Logging;
using MediatR;
using System;
using System.Threading;
using System.Threading.Tasks;
using Prometheus;

namespace KoreNet.API.Services
{
    public interface ICqrsService
    {
        Task<TResponse> SendCommandAsync<TResponse>(IRequest<TResponse> command);
        Task<TResponse> SendQueryAsync<TResponse>(IRequest<TResponse> query);
    }

    public class CqrsService : ICqrsService
    {
        private static readonly Counter CommandsExecuted = Metrics
            .CreateCounter("korenet_cqrs_commands_executed_total",
                "Total commands executed",
                new CounterConfiguration { LabelNames = new[] { "command_type" } });

        private static readonly Counter QueriesExecuted = Metrics
            .CreateCounter("korenet_cqrs_queries_executed_total",
                "Total queries executed",
                new CounterConfiguration { LabelNames = new[] { "query_type" } });

        private readonly ILogger<CqrsService> _logger;
        private readonly IMediator _mediator;

        public CqrsService(ILogger<CqrsService> logger, IMediator mediator)
        {
            _logger = logger;
            _mediator = mediator;
        }

        public async Task<TResponse> SendCommandAsync<TResponse>(IRequest<TResponse> command)
        {
            var commandType = command.GetType().Name;
            _logger.LogInformation("Executing command: {CommandType}", commandType);

            CommandsExecuted.WithLabels(commandType).Inc();

            return await _mediator.Send(command);
        }

        public async Task<TResponse> SendQueryAsync<TResponse>(IRequest<TResponse> query)
        {
            var queryType = query.GetType().Name;
            _logger.LogInformation("Executing query: {QueryType}", queryType);

            QueriesExecuted.WithLabels(queryType).Inc();

            return await _mediator.Send(query);
        }
    }

    public class CreateVaultCommand : IRequest<CreateVaultCommandResult>
    {
        public string OwnerKoreId { get; set; }
        public string Currency { get; set; }
        public decimal InitialBalance { get; set; }
    }

    public class CreateVaultCommandResult
    {
        public string VaultId { get; set; }
        public bool Success { get; set; }
        public string Error { get; set; }
    }

    public class CreateVaultCommandHandler : IRequestHandler<CreateVaultCommand, CreateVaultCommandResult>
    {
        private readonly ILogger<CreateVaultCommandHandler> _logger;
        private readonly IEventSourcingService _eventSourcing;

        public CreateVaultCommandHandler(
            ILogger<CreateVaultCommandHandler> logger,
            IEventSourcingService eventSourcing)
        {
            _logger = logger;
            _eventSourcing = eventSourcing;
        }

        public async Task<CreateVaultCommandResult> Handle(CreateVaultCommand request, CancellationToken cancellationToken)
        {
            try
            {
                // PRODUCTION: ID generation requires real KoreID service integration
                _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
                throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");

                await _eventSourcing.StoreEventAsync(vaultId, "VaultCreated", new
                {
                    vaultId,
                    ownerKoreId = request.OwnerKoreId,
                    currency = request.Currency,
                    initialBalance = request.InitialBalance,
                    createdAt = DateTime.UtcNow
                });

                return new CreateVaultCommandResult
                {
                    VaultId = vaultId,
                    Success = true
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to create vault");
                return new CreateVaultCommandResult
                {
                    Success = false,
                    Error = ex.Message
                };
            }
        }
    }

    public class GetVaultBalanceQuery : IRequest<GetVaultBalanceQueryResult>
    {
        public string VaultId { get; set; }
    }

    public class GetVaultBalanceQueryResult
    {
        public decimal Balance { get; set; }
        public string Currency { get; set; }
        public bool Success { get; set; }
    }

    public class GetVaultBalanceQueryHandler : IRequestHandler<GetVaultBalanceQuery, GetVaultBalanceQueryResult>
    {
        private readonly ILogger<GetVaultBalanceQueryHandler> _logger;
        private readonly IEventSourcingService _eventSourcing;

        public GetVaultBalanceQueryHandler(
            ILogger<GetVaultBalanceQueryHandler> logger,
            IEventSourcingService eventSourcing)
        {
            _logger = logger;
            _eventSourcing = eventSourcing;
        }

        public async Task<GetVaultBalanceQueryResult> Handle(GetVaultBalanceQuery request, CancellationToken cancellationToken)
        {
            try
            {
                var events = await _eventSourcing.GetEventsAsync(request.VaultId);

                decimal balance = 0;
                string currency = "ZAR";

                foreach (var evt in events)
                {
                    if (evt.EventType == "VaultCreated")
                    {
                        var data = System.Text.Json.JsonSerializer.Deserialize<dynamic>(evt.EventData);
                        balance = data.GetProperty("initialBalance").GetDecimal();
                        currency = data.GetProperty("currency").GetString();
                    }
                }

                return new GetVaultBalanceQueryResult
                {
                    Balance = balance,
                    Currency = currency,
                    Success = true
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to get vault balance");
                return new GetVaultBalanceQueryResult { Success = false };
            }
        }
    }
}
