using System;
using System.Globalization;
using System.Linq;
using System.Threading.Tasks;
using Grpc.Core;
using Microsoft.AspNetCore.Authorization;
using Microsoft.Extensions.Logging;
using Microsoft.EntityFrameworkCore;
using Fabric.Data.Data;
using Korenet.Database;

namespace Fabric.Data.Services
{
    [AllowAnonymous]
    public class DatabaseGrpcService : DatabaseService.DatabaseServiceBase
    {
        private readonly ILogger<DatabaseGrpcService> _logger;
        private readonly FabricDbContext _dbContext;

        public DatabaseGrpcService(
            ILogger<DatabaseGrpcService> logger,
            FabricDbContext dbContext)
        {
            _logger = logger;
            _dbContext = dbContext;
        }

        public override async Task<TransactionListResponse> ListTransactions(
            ListTransactionsRequest request,
            ServerCallContext context)
        {
            try
            {
                _logger.LogInformation(
                    "ListTransactions called: page={Page}, limit={Limit}, status={Status}, from={From}, to={To}",
                    request.Page, request.Limit, request.StatusFilter, request.DateFrom, request.DateTo);

                var query = _dbContext.SettlementTransactions.AsQueryable();

                if (!string.IsNullOrEmpty(request.DateFrom) && DateTime.TryParse(request.DateFrom, out var dateFrom))
                {
                    var dateFromUtc = DateTime.SpecifyKind(dateFrom, DateTimeKind.Utc);
                    query = query.Where(t => t.CreatedAt >= dateFromUtc);
                }

                if (!string.IsNullOrEmpty(request.DateTo) && DateTime.TryParse(request.DateTo, out var dateTo))
                {
                    var dateToUtc = DateTime.SpecifyKind(dateTo, DateTimeKind.Utc);
                    query = query.Where(t => t.CreatedAt <= dateToUtc);
                }

                if (!string.IsNullOrEmpty(request.StatusFilter))
                {
                    query = query.Where(t => t.Status == request.StatusFilter);
                }

                var totalCount = await query.CountAsync(context.CancellationToken);

                var page = request.Page > 0 ? request.Page : 1;
                var limit = request.Limit > 0 ? request.Limit : 100;
                var skip = (page - 1) * limit;

                var transactions = await query
                    .OrderByDescending(t => t.CreatedAt)
                    .Skip(skip)
                    .Take(limit)
                    .ToListAsync(context.CancellationToken);

                var response = new TransactionListResponse
                {
                    TotalCount = totalCount,
                    Page = page,
                    Limit = limit
                };

                foreach (var tx in transactions)
                {
                    var txResponse = new TransactionResponse
                    {
                        TransactionId = tx.PaymentId ?? "",
                        Status = tx.Status ?? "",
                        Amount = tx.Amount.ToString(CultureInfo.InvariantCulture),
                        Currency = tx.Currency ?? "",
                        Sender = tx.CustomerId ?? "",
                        Receiver = tx.CustomerName ?? "",
                        CreatedAt = tx.CreatedAt.ToString("o"),
                        UpdatedAt = (tx.PostedAt ?? tx.SettledAt ?? tx.ReconciledAt ?? tx.CreatedAt).ToString("o"),
                        Message = ""
                    };

                    if (!string.IsNullOrEmpty(tx.Metadata))
                    {
                        try
                        {
                            var metadataDict = System.Text.Json.JsonSerializer.Deserialize<System.Collections.Generic.Dictionary<string, string>>(tx.Metadata);
                            if (metadataDict != null)
                            {
                                foreach (var kvp in metadataDict)
                                {
                                    txResponse.Metadata.Add(kvp.Key, kvp.Value);
                                }
                            }
                        }
                        catch (Exception ex)
                        {
                            _logger.LogWarning(ex, "Failed to parse metadata for transaction {PaymentId}", tx.PaymentId);
                        }
                    }

                    response.Transactions.Add(txResponse);
                }

                _logger.LogInformation(
                    "ListTransactions returning {Count} transactions out of {Total} total",
                    response.Transactions.Count, totalCount);

                return response;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error listing transactions");
                throw new RpcException(new Status(StatusCode.Internal, $"Failed to list transactions: {ex.Message}"));
            }
        }

        public override async Task<TransactionResponse> GetTransaction(
            GetTransactionRequest request,
            ServerCallContext context)
        {
            try
            {
                var tx = await _dbContext.SettlementTransactions
                    .FirstOrDefaultAsync(t => t.PaymentId == request.TransactionId, context.CancellationToken);

                if (tx == null)
                {
                    throw new RpcException(new Status(StatusCode.NotFound, $"Transaction {request.TransactionId} not found"));
                }

                var response = new TransactionResponse
                {
                    TransactionId = tx.PaymentId ?? "",
                    Status = tx.Status ?? "",
                    Amount = tx.Amount.ToString(CultureInfo.InvariantCulture),
                    Currency = tx.Currency ?? "",
                    Sender = tx.CustomerId ?? "",
                    Receiver = tx.CustomerName ?? "",
                    CreatedAt = tx.CreatedAt.ToString("o"),
                    UpdatedAt = (tx.PostedAt ?? tx.SettledAt ?? tx.ReconciledAt ?? tx.CreatedAt).ToString("o"),
                    Message = "Transaction found"
                };

                if (!string.IsNullOrEmpty(tx.Metadata))
                {
                    try
                    {
                        var metadataDict = System.Text.Json.JsonSerializer.Deserialize<System.Collections.Generic.Dictionary<string, string>>(tx.Metadata);
                        if (metadataDict != null)
                        {
                            foreach (var kvp in metadataDict)
                            {
                                response.Metadata.Add(kvp.Key, kvp.Value);
                            }
                        }
                    }
                    catch (Exception ex)
                    {
                        _logger.LogWarning(ex, "Failed to parse metadata for transaction {PaymentId}", tx.PaymentId);
                    }
                }

                return response;
            }
            catch (RpcException)
            {
                throw;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error getting transaction {TransactionId}", request.TransactionId);
                throw new RpcException(new Status(StatusCode.Internal, $"Failed to get transaction: {ex.Message}"));
            }
        }

        public override async Task<HealthCheckResponse> HealthCheck(
            HealthCheckRequest request,
            ServerCallContext context)
        {
            try
            {
                await _dbContext.Database.CanConnectAsync(context.CancellationToken);

                return new HealthCheckResponse
                {
                    Status = "healthy",
                    Version = "1.0.0",
                    Timestamp = DateTime.UtcNow.ToString("o")
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Health check failed");
                return new HealthCheckResponse
                {
                    Status = "unhealthy",
                    Version = "1.0.0",
                    Timestamp = DateTime.UtcNow.ToString("o")
                };
            }
        }
    }
}
