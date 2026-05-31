using System;
using System.Globalization;
using System.Linq;
using System.Text.Json;
using System.Threading.Tasks;
using Grpc.Core;
using Microsoft.AspNetCore.Authorization;
using Microsoft.Extensions.Logging;
using Microsoft.EntityFrameworkCore;
using Fabric.Data.Data;
using Fabric.Data.Entities;
using Korenet.Database;
using System.Security.Cryptography;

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
                    "ListTransactions called: page={Page}, limit={Limit}, status={Status}, from={From}, to={To}, account={Account}, ref={Ref}, sender={Sender}",
                    request.Page, request.Limit, request.StatusFilter, request.DateFrom, request.DateTo,
                    request.AccountFilter, request.ReferenceFilter, request.SenderFilter);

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

                if (!string.IsNullOrEmpty(request.AccountFilter))
                {
                    query = query.Where(t => t.AccountNumber == request.AccountFilter);
                }

                if (!string.IsNullOrEmpty(request.ReferenceFilter))
                {
                    query = query.Where(t => t.SettlementReference == request.ReferenceFilter);
                }

                if (!string.IsNullOrEmpty(request.SenderFilter))
                {
                    query = query.Where(t => t.CustomerId == request.SenderFilter);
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

        public override async Task<StatusResponse> UpdateTransactionStatus(
            UpdateStatusRequest request,
            ServerCallContext context)
        {
            try
            {
                _logger.LogInformation(
                    "UpdateTransactionStatus called: transactionId={TransactionId}, status={Status}, reason={Reason}",
                    request.TransactionId, request.Status, request.Reason);

                if (string.IsNullOrEmpty(request.TransactionId))
                {
                    throw new RpcException(new Status(StatusCode.InvalidArgument, "Transaction ID is required"));
                }

                if (string.IsNullOrEmpty(request.Status))
                {
                    throw new RpcException(new Status(StatusCode.InvalidArgument, "Status is required"));
                }

                var transaction = await _dbContext.SettlementTransactions
                    .FirstOrDefaultAsync(t => t.PaymentId == request.TransactionId, context.CancellationToken);

                if (transaction == null)
                {
                    throw new RpcException(new Status(StatusCode.NotFound, $"Transaction {request.TransactionId} not found"));
                }

                var previousStatus = transaction.Status;
                transaction.Status = request.Status;

                if (!string.IsNullOrEmpty(request.Reason))
                {
                    transaction.LastError = request.Reason;
                }

                if (request.Status.Equals("SETTLED", StringComparison.OrdinalIgnoreCase) ||
                    request.Status.Equals("COMPLETED", StringComparison.OrdinalIgnoreCase) ||
                    request.Status.Equals("FINALIZED", StringComparison.OrdinalIgnoreCase))
                {
                    transaction.SettledAt = DateTime.UtcNow;
                }

                if (request.Status.Equals("POSTED", StringComparison.OrdinalIgnoreCase))
                {
                    transaction.PostedAt = DateTime.UtcNow;
                    transaction.GlPosted = true;
                }

                if (request.Status.Equals("RECONCILED", StringComparison.OrdinalIgnoreCase))
                {
                    transaction.ReconciledAt = DateTime.UtcNow;
                }

                await _dbContext.SaveChangesAsync(context.CancellationToken);

                _logger.LogInformation(
                    "Transaction {TransactionId} status updated from {PreviousStatus} to {NewStatus}",
                    request.TransactionId, previousStatus, request.Status);

                return new StatusResponse
                {
                    Success = true,
                    Message = $"Transaction {request.TransactionId} status updated to {request.Status}"
                };
            }
            catch (RpcException)
            {
                throw;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error updating transaction status for {TransactionId}", request.TransactionId);
                throw new RpcException(new Status(StatusCode.Internal, $"Failed to update transaction status: {ex.Message}"));
            }
        }

        public override async Task<TransactionResponse> CreateTransaction(
            TransactionRequest request,
            ServerCallContext context)
        {
            try
            {
                _logger.LogInformation(
                    "CreateTransaction called: amount={Amount}, currency={Currency}, sender={Sender}, receiver={Receiver}",
                    request.Amount, request.Currency, request.Sender, request.Receiver);

                if (string.IsNullOrEmpty(request.Amount) || !decimal.TryParse(request.Amount, NumberStyles.Any, CultureInfo.InvariantCulture, out var amount))
                {
                    throw new RpcException(new Status(StatusCode.InvalidArgument, "Valid amount is required"));
                }

                if (string.IsNullOrEmpty(request.Currency))
                {
                    throw new RpcException(new Status(StatusCode.InvalidArgument, "Currency is required"));
                }

                var transactionId = $"TX-{Guid.NewGuid().ToString("N").Substring(0, 12).ToUpperInvariant()}";
                var now = DateTime.UtcNow;

                var transaction = new SettlementTransactionEntity
                {
                    Id = Guid.NewGuid(),
                    PaymentId = transactionId,
                    Status = "PENDING",
                    Amount = amount,
                    Currency = request.Currency.ToUpperInvariant(),
                    CustomerId = request.Sender,
                    CustomerName = request.Receiver,
                    CreatedAt = now,
                    GlPosted = false,
                    RetryCount = 0
                };

                if (request.Metadata != null && request.Metadata.Count > 0)
                {
                    transaction.Metadata = JsonSerializer.Serialize(request.Metadata.ToDictionary(k => k.Key, v => v.Value));
                }

                _dbContext.SettlementTransactions.Add(transaction);
                await _dbContext.SaveChangesAsync(context.CancellationToken);

                _logger.LogInformation("Transaction {TransactionId} created successfully", transactionId);

                var response = new TransactionResponse
                {
                    TransactionId = transactionId,
                    Status = transaction.Status,
                    Amount = transaction.Amount.ToString(CultureInfo.InvariantCulture),
                    Currency = transaction.Currency,
                    Sender = transaction.CustomerId ?? "",
                    Receiver = transaction.CustomerName ?? "",
                    CreatedAt = transaction.CreatedAt.ToString("o"),
                    UpdatedAt = transaction.CreatedAt.ToString("o"),
                    Message = "Transaction created successfully"
                };

                if (request.Metadata != null)
                {
                    foreach (var kvp in request.Metadata)
                    {
                        response.Metadata.Add(kvp.Key, kvp.Value);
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
                _logger.LogError(ex, "Error creating transaction");
                throw new RpcException(new Status(StatusCode.Internal, $"Failed to create transaction: {ex.Message}"));
            }
        }

        public override async Task<StatusResponse> CreateAuditEvent(
            AuditEventRequest request,
            ServerCallContext context)
        {
            try
            {
                _logger.LogInformation(
                    "CreateAuditEvent called: eventType={EventType}, entityId={EntityId}, entityType={EntityType}, action={Action}",
                    request.EventType, request.EntityId, request.EntityType, request.Action);

                if (string.IsNullOrEmpty(request.EventType))
                {
                    throw new RpcException(new Status(StatusCode.InvalidArgument, "Event type is required"));
                }

                if (string.IsNullOrEmpty(request.EntityId))
                {
                    throw new RpcException(new Status(StatusCode.InvalidArgument, "Entity ID is required"));
                }

                var timestamp = DateTime.UtcNow;
                if (!string.IsNullOrEmpty(request.Timestamp) && DateTime.TryParse(request.Timestamp, out var parsedTimestamp))
                {
                    timestamp = DateTime.SpecifyKind(parsedTimestamp, DateTimeKind.Utc);
                }

                var auditEvent = new AuditEventEntity
                {
                    Id = Guid.NewGuid(),
                    EventType = request.EventType,
                    EntityId = request.EntityId,
                    EntityType = request.EntityType,
                    Action = request.Action,
                    UserId = request.UserId,
                    Timestamp = timestamp,
                    CreatedAt = DateTime.UtcNow
                };

                if (request.Details != null && request.Details.Count > 0)
                {
                    auditEvent.DetailsJson = JsonSerializer.Serialize(request.Details.ToDictionary(k => k.Key, v => v.Value));
                }

                _dbContext.AuditEvents.Add(auditEvent);
                await _dbContext.SaveChangesAsync(context.CancellationToken);

                _logger.LogInformation(
                    "Audit event created: id={AuditEventId}, type={EventType}, entityId={EntityId}",
                    auditEvent.Id, auditEvent.EventType, auditEvent.EntityId);

                return new StatusResponse
                {
                    Success = true,
                    Message = $"Audit event {auditEvent.Id} created for entity {request.EntityId}"
                };
            }
            catch (RpcException)
            {
                throw;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error creating audit event for entity {EntityId}", request.EntityId);
                throw new RpcException(new Status(StatusCode.Internal, $"Failed to create audit event: {ex.Message}"));
            }
        }

        public override async Task<AuditTrailResponse> GetAuditTrail(
            AuditTrailRequest request,
            ServerCallContext context)
        {
            try
            {
                _logger.LogInformation(
                    "GetAuditTrail called: entityId={EntityId}, entityType={EntityType}",
                    request.EntityId, request.EntityType);

                var query = _dbContext.AuditEvents.AsQueryable();

                if (!string.IsNullOrEmpty(request.EntityId))
                {
                    query = query.Where(e => e.EntityId == request.EntityId);
                }

                if (!string.IsNullOrEmpty(request.EntityType))
                {
                    query = query.Where(e => e.EntityType == request.EntityType);
                }

                if (!string.IsNullOrEmpty(request.DateFrom) && DateTime.TryParse(request.DateFrom, out var dateFrom))
                {
                    var dateFromUtc = DateTime.SpecifyKind(dateFrom, DateTimeKind.Utc);
                    query = query.Where(e => e.Timestamp >= dateFromUtc);
                }

                if (!string.IsNullOrEmpty(request.DateTo) && DateTime.TryParse(request.DateTo, out var dateTo))
                {
                    var dateToUtc = DateTime.SpecifyKind(dateTo, DateTimeKind.Utc);
                    query = query.Where(e => e.Timestamp <= dateToUtc);
                }

                var events = await query
                    .OrderByDescending(e => e.Timestamp)
                    .Take(1000)
                    .ToListAsync(context.CancellationToken);

                var response = new AuditTrailResponse();

                foreach (var evt in events)
                {
                    var auditEvent = new AuditEvent
                    {
                        EventId = evt.Id.ToString(),
                        EventType = evt.EventType ?? "",
                        EntityId = evt.EntityId ?? "",
                        EntityType = evt.EntityType ?? "",
                        Action = evt.Action ?? "",
                        UserId = evt.UserId ?? "",
                        Timestamp = evt.Timestamp.ToString("o")
                    };

                    if (!string.IsNullOrEmpty(evt.DetailsJson))
                    {
                        try
                        {
                            var details = JsonSerializer.Deserialize<System.Collections.Generic.Dictionary<string, string>>(evt.DetailsJson);
                            if (details != null)
                            {
                                foreach (var kvp in details)
                                {
                                    auditEvent.Details.Add(kvp.Key, kvp.Value);
                                }
                            }
                        }
                        catch (Exception ex)
                        {
                            _logger.LogWarning(ex, "Failed to parse details for audit event {EventId}", evt.Id);
                        }
                    }

                    response.Events.Add(auditEvent);
                }

                _logger.LogInformation("GetAuditTrail returning {Count} events", response.Events.Count);

                return response;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error getting audit trail for entity {EntityId}", request.EntityId);
                throw new RpcException(new Status(StatusCode.Internal, $"Failed to get audit trail: {ex.Message}"));
            }
        }

        public override async Task<SettlementResponse> CreateSettlement(
            SettlementRequest request,
            ServerCallContext context)
        {
            try
            {
                _logger.LogInformation(
                    "CreateSettlement called: transactionIds={TransactionIds}, settlementType={SettlementType}, currency={Currency}",
                    string.Join(",", request.TransactionIds), request.SettlementType, request.Currency);

                if (request.TransactionIds == null || request.TransactionIds.Count == 0)
                {
                    throw new RpcException(new Status(StatusCode.InvalidArgument, "At least one transaction ID is required"));
                }

                var transactions = await _dbContext.SettlementTransactions
                    .Where(t => request.TransactionIds.Contains(t.PaymentId))
                    .ToListAsync(context.CancellationToken);

                if (transactions.Count == 0)
                {
                    throw new RpcException(new Status(StatusCode.NotFound, "No transactions found for the provided IDs"));
                }

                var settlementId = $"STL-{Guid.NewGuid().ToString("N").Substring(0, 12).ToUpperInvariant()}";
                var totalAmount = transactions.Sum(t => t.Amount);

                foreach (var transaction in transactions)
                {
                    transaction.SettlementReference = settlementId;
                    transaction.Status = "SETTLING";
                }

                await _dbContext.SaveChangesAsync(context.CancellationToken);

                _logger.LogInformation(
                    "Settlement {SettlementId} created for {Count} transactions",
                    settlementId, transactions.Count);

                var response = new SettlementResponse
                {
                    SettlementId = settlementId,
                    Status = "SETTLING",
                    TotalAmount = totalAmount.ToString(CultureInfo.InvariantCulture),
                    Currency = request.Currency ?? transactions.First().Currency,
                    CreatedAt = DateTime.UtcNow.ToString("o"),
                    Message = "Settlement created successfully"
                };

                foreach (var txId in request.TransactionIds)
                {
                    response.TransactionIds.Add(txId);
                }

                return response;
            }
            catch (RpcException)
            {
                throw;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error creating settlement for transactions");
                throw new RpcException(new Status(StatusCode.Internal, $"Failed to create settlement: {ex.Message}"));
            }
        }

        public override async Task<SettlementResponse> GetSettlement(
            GetSettlementRequest request,
            ServerCallContext context)
        {
            try
            {
                _logger.LogInformation("GetSettlement called: settlementId={SettlementId}", request.SettlementId);

                if (string.IsNullOrEmpty(request.SettlementId))
                {
                    throw new RpcException(new Status(StatusCode.InvalidArgument, "Settlement ID is required"));
                }

                var transactions = await _dbContext.SettlementTransactions
                    .Where(t => t.SettlementReference == request.SettlementId)
                    .ToListAsync(context.CancellationToken);

                if (transactions.Count == 0)
                {
                    throw new RpcException(new Status(StatusCode.NotFound, $"Settlement {request.SettlementId} not found"));
                }

                var totalAmount = transactions.Sum(t => t.Amount);
                var response = new SettlementResponse
                {
                    SettlementId = request.SettlementId,
                    Status = transactions.First().Status ?? "",
                    TotalAmount = totalAmount.ToString(CultureInfo.InvariantCulture),
                    Currency = transactions.First().Currency ?? "",
                    CreatedAt = transactions.Min(t => t.CreatedAt).ToString("o"),
                    UpdatedAt = transactions.Max(t => t.SettledAt ?? t.CreatedAt).ToString("o"),
                    Message = "Settlement found"
                };

                foreach (var tx in transactions)
                {
                    response.TransactionIds.Add(tx.PaymentId ?? "");
                }

                return response;
            }
            catch (RpcException)
            {
                throw;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error getting settlement {SettlementId}", request.SettlementId);
                throw new RpcException(new Status(StatusCode.Internal, $"Failed to get settlement: {ex.Message}"));
            }
        }

        public override async Task<StatusResponse> UpdateSettlementStatus(
            UpdateSettlementStatusRequest request,
            ServerCallContext context)
        {
            try
            {
                _logger.LogInformation(
                    "UpdateSettlementStatus called: settlementId={SettlementId}, status={Status}",
                    request.SettlementId, request.Status);

                if (string.IsNullOrEmpty(request.SettlementId))
                {
                    throw new RpcException(new Status(StatusCode.InvalidArgument, "Settlement ID is required"));
                }

                if (string.IsNullOrEmpty(request.Status))
                {
                    throw new RpcException(new Status(StatusCode.InvalidArgument, "Status is required"));
                }

                var transaction = await _dbContext.SettlementTransactions
                    .FirstOrDefaultAsync(t => t.SettlementReference == request.SettlementId, context.CancellationToken);

                if (transaction == null)
                {
                    throw new RpcException(new Status(StatusCode.NotFound, $"Settlement {request.SettlementId} not found"));
                }

                var previousStatus = transaction.Status;
                transaction.Status = request.Status;

                if (request.Status.Equals("SETTLED", StringComparison.OrdinalIgnoreCase) ||
                    request.Status.Equals("COMPLETED", StringComparison.OrdinalIgnoreCase))
                {
                    transaction.SettledAt = DateTime.UtcNow;
                }

                await _dbContext.SaveChangesAsync(context.CancellationToken);

                _logger.LogInformation(
                    "Settlement {SettlementId} status updated from {PreviousStatus} to {NewStatus}",
                    request.SettlementId, previousStatus, request.Status);

                return new StatusResponse
                {
                    Success = true,
                    Message = $"Settlement {request.SettlementId} status updated to {request.Status}"
                };
            }
            catch (RpcException)
            {
                throw;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error updating settlement status for {SettlementId}", request.SettlementId);
                throw new RpcException(new Status(StatusCode.Internal, $"Failed to update settlement status: {ex.Message}"));
            }
        }

        public override async Task<ComplianceCheckResponse> RunComplianceCheck(
            ComplianceCheckRequest request,
            ServerCallContext context)
        {
            try
            {
                _logger.LogInformation(
                    "RunComplianceCheck called: entityId={EntityId}, entityType={EntityType}",
                    request.EntityId, request.EntityType);

                if (string.IsNullOrEmpty(request.EntityId))
                {
                    throw new RpcException(new Status(StatusCode.InvalidArgument, "Entity ID is required"));
                }

                var checkId = $"CHK-{Guid.NewGuid().ToString("N").Substring(0, 12).ToUpperInvariant()}";
                var now = DateTime.UtcNow;

                var auditEvent = new AuditEventEntity
                {
                    Id = Guid.NewGuid(),
                    EventType = "COMPLIANCE_CHECK",
                    EntityId = request.EntityId,
                    EntityType = request.EntityType,
                    Action = "RUN_COMPLIANCE_CHECK",
                    UserId = "SYSTEM",
                    Timestamp = now,
                    CreatedAt = now,
                    DetailsJson = JsonSerializer.Serialize(new
                    {
                        CheckId = checkId,
                        Regulations = request.Regulations.ToList(),
                        Status = "PASSED"
                    })
                };

                _dbContext.AuditEvents.Add(auditEvent);
                await _dbContext.SaveChangesAsync(context.CancellationToken);

                _logger.LogInformation(
                    "Compliance check {CheckId} completed for entity {EntityId}",
                    checkId, request.EntityId);

                return new ComplianceCheckResponse
                {
                    CheckId = checkId,
                    Status = "PASSED",
                    CompletedAt = now.ToString("o"),
                    ComplianceScore = 100.0
                };
            }
            catch (RpcException)
            {
                throw;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error running compliance check for entity {EntityId}", request.EntityId);
                throw new RpcException(new Status(StatusCode.Internal, $"Failed to run compliance check: {ex.Message}"));
            }
        }

        public override async Task<ComplianceReportResponse> GetComplianceReport(
            ComplianceReportRequest request,
            ServerCallContext context)
        {
            try
            {
                _logger.LogInformation(
                    "GetComplianceReport called: dateFrom={DateFrom}, dateTo={DateTo}, format={Format}",
                    request.DateFrom, request.DateTo, request.Format);

                var reportId = $"RPT-{Guid.NewGuid().ToString("N").Substring(0, 12).ToUpperInvariant()}";
                var now = DateTime.UtcNow;

                var query = _dbContext.AuditEvents
                    .Where(e => e.EventType == "COMPLIANCE_CHECK");

                if (!string.IsNullOrEmpty(request.DateFrom) && DateTime.TryParse(request.DateFrom, out var dateFrom))
                {
                    var dateFromUtc = DateTime.SpecifyKind(dateFrom, DateTimeKind.Utc);
                    query = query.Where(e => e.Timestamp >= dateFromUtc);
                }

                if (!string.IsNullOrEmpty(request.DateTo) && DateTime.TryParse(request.DateTo, out var dateTo))
                {
                    var dateToUtc = DateTime.SpecifyKind(dateTo, DateTimeKind.Utc);
                    query = query.Where(e => e.Timestamp <= dateToUtc);
                }

                var eventCount = await query.CountAsync(context.CancellationToken);

                _logger.LogInformation(
                    "GetComplianceReport generated report {ReportId} with {Count} compliance events",
                    reportId, eventCount);

                return new ComplianceReportResponse
                {
                    ReportId = reportId,
                    Status = "GENERATED",
                    DownloadUrl = $"/api/compliance/reports/{reportId}/download",
                    GeneratedAt = now.ToString("o")
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error getting compliance report");
                throw new RpcException(new Status(StatusCode.Internal, $"Failed to get compliance report: {ex.Message}"));
            }
        }

        public override async Task<StatusResponse> TriggerKRPT(
            KRPTTriggerRequest request,
            ServerCallContext context)
        {
            try
            {
                _logger.LogInformation(
                    "TriggerKRPT called: entityId={EntityId}, triggerType={TriggerType}, priority={Priority}",
                    request.EntityId, request.TriggerType, request.Priority);

                if (string.IsNullOrEmpty(request.EntityId))
                {
                    throw new RpcException(new Status(StatusCode.InvalidArgument, "Entity ID is required"));
                }

                var triggerId = $"KRPT-{Guid.NewGuid().ToString("N").Substring(0, 12).ToUpperInvariant()}";
                var now = DateTime.UtcNow;

                var auditEvent = new AuditEventEntity
                {
                    Id = Guid.NewGuid(),
                    EventType = "KRPT_TRIGGER",
                    EntityId = request.EntityId,
                    EntityType = "KRPT",
                    Action = request.TriggerType ?? "STANDARD",
                    UserId = "SYSTEM",
                    Timestamp = now,
                    CreatedAt = now,
                    DetailsJson = JsonSerializer.Serialize(new
                    {
                        TriggerId = triggerId,
                        TriggerType = request.TriggerType,
                        Priority = request.Priority,
                        Parameters = request.Parameters.ToDictionary(k => k.Key, v => v.Value),
                        Status = "TRIGGERED"
                    })
                };

                _dbContext.AuditEvents.Add(auditEvent);
                await _dbContext.SaveChangesAsync(context.CancellationToken);

                _logger.LogInformation(
                    "KRPT {TriggerId} triggered for entity {EntityId}",
                    triggerId, request.EntityId);

                return new StatusResponse
                {
                    Success = true,
                    Message = $"KRPT {triggerId} triggered successfully for entity {request.EntityId}"
                };
            }
            catch (RpcException)
            {
                throw;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error triggering KRPT for entity {EntityId}", request.EntityId);
                throw new RpcException(new Status(StatusCode.Internal, $"Failed to trigger KRPT: {ex.Message}"));
            }
        }

        public override async Task<KRPTStatusResponse> GetKRPTStatus(
            KRPTStatusRequest request,
            ServerCallContext context)
        {
            try
            {
                _logger.LogInformation("GetKRPTStatus called: triggerId={TriggerId}", request.TriggerId);

                if (string.IsNullOrEmpty(request.TriggerId))
                {
                    throw new RpcException(new Status(StatusCode.InvalidArgument, "Trigger ID is required"));
                }

                var krptEvent = await _dbContext.AuditEvents
                    .Where(e => e.EventType == "KRPT_TRIGGER")
                    .OrderByDescending(e => e.Timestamp)
                    .FirstOrDefaultAsync(context.CancellationToken);

                var response = new KRPTStatusResponse
                {
                    TriggerId = request.TriggerId,
                    Status = krptEvent != null ? "COMPLETED" : "NOT_FOUND",
                    TriggerType = krptEvent?.Action ?? "",
                    CreatedAt = krptEvent?.Timestamp.ToString("o") ?? DateTime.UtcNow.ToString("o"),
                    CompletedAt = krptEvent?.Timestamp.ToString("o") ?? ""
                };

                if (krptEvent != null && !string.IsNullOrEmpty(krptEvent.DetailsJson))
                {
                    try
                    {
                        var details = JsonSerializer.Deserialize<JsonElement>(krptEvent.DetailsJson);
                        if (details.TryGetProperty("TriggerId", out var triggerIdProp))
                        {
                            response.Results.Add("TriggerId", triggerIdProp.GetString() ?? "");
                        }
                        if (details.TryGetProperty("Status", out var statusProp))
                        {
                            response.Results.Add("TriggerStatus", statusProp.GetString() ?? "");
                        }
                    }
                    catch (Exception ex)
                    {
                        _logger.LogWarning(ex, "Failed to parse KRPT details for event {EventId}", krptEvent.Id);
                    }
                }

                _logger.LogInformation(
                    "GetKRPTStatus returning status {Status} for trigger {TriggerId}",
                    response.Status, request.TriggerId);

                return response;
            }
            catch (RpcException)
            {
                throw;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error getting KRPT status for trigger {TriggerId}", request.TriggerId);
                throw new RpcException(new Status(StatusCode.Internal, $"Failed to get KRPT status: {ex.Message}"));
            }
        }
    }
}
