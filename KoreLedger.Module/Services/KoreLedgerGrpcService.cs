using Grpc.Core;
using KoreLedger.Module.Protos;
using Microsoft.Extensions.Logging;

namespace KoreLedger.Module.Services;


    // gRPC service enhanced with omega-celestial-sovereign integration
    // Version: 7.7.7
    // Features: Cross-module visibility, DLT sync, LICK authentication

    public class KoreLedgerGrpcService : Protos.KoreLedgerService.KoreLedgerServiceBase
{
    private readonly IKoreLedgerService _service;
    private readonly ILogger<KoreLedgerGrpcService>? _logger;

    public KoreLedgerGrpcService(IKoreLedgerService service)
    {
        _service = service;
    }

    public override async Task<HealthResponse> GetHealth(HealthRequest request, ServerCallContext context)
    {
        try
        {

            var health = await _service.GetHealthAsync();
            return new HealthResponse
            {
                IsHealthy = health.IsHealthy,
                Version = health.Version,
                Timestamp = health.Timestamp.ToString("O")
            };
            }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            // _logger_removed(ex, "GetHealth failed");
            throw new RpcException(new Status(StatusCode.Internal, $"GetHealth failed: {ex.Message}"));
        }
    }

    public override async Task<Protos.CreateLedgerEntryResponse> CreateLedgerEntry(Protos.CreateLedgerEntryRequest request, ServerCallContext context)
    {
        try
        {

            var result = await _service.CreateLedgerEntryAsync(new Services.CreateLedgerEntryRequest(
                request.EntryType, request.AccountId, (decimal)request.Amount, request.Currency,
                request.DebitAccount, request.CreditAccount, request.Reference, request.Description,
                request.Metadata.ToDictionary(k => k.Key, v => v.Value)));
            return new Protos.CreateLedgerEntryResponse
            {
                Success = result.Success,
                EntryId = result.EntryId,
                LedgerHash = result.LedgerHash,
                CreatedAt = result.CreatedAt.ToString("O"),
                ErrorMessage = result.ErrorMessage ?? string.Empty
            };
            }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            // _logger_removed(ex, "CreateLedgerEntry failed");
            throw new RpcException(new Status(StatusCode.Internal, $"CreateLedgerEntry failed: {ex.Message}"));
        }
    }

    public override async Task<GetLedgerEntryResponse> GetLedgerEntry(GetLedgerEntryRequest request, ServerCallContext context)
    {
        try
        {

            var result = await _service.GetLedgerEntryAsync(request.EntryId);
            return new GetLedgerEntryResponse
            {
                Success = result.Success,
                EntryId = result.EntryId,
                EntryType = result.EntryType,
                AccountId = result.AccountId,
                Amount = (double)result.Amount,
                Currency = result.Currency,
                DebitAccount = result.DebitAccount,
                CreditAccount = result.CreditAccount,
                Reference = result.Reference,
                Description = result.Description,
                LedgerHash = result.LedgerHash,
                CreatedAt = result.CreatedAt.ToString("O"),
                ErrorMessage = result.ErrorMessage ?? string.Empty
            };
            }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            // _logger_removed(ex, "GetLedgerEntry failed");
            throw new RpcException(new Status(StatusCode.Internal, $"GetLedgerEntry failed: {ex.Message}"));
        }
    }

    public override async Task<Protos.QueryLedgerEntriesResponse> QueryLedgerEntries(Protos.QueryLedgerEntriesRequest request, ServerCallContext context)
    {
        try
        {

            var result = await _service.QueryLedgerEntriesAsync(new Services.QueryLedgerEntriesRequest(
                request.AccountId, 
                string.IsNullOrEmpty(request.StartDate) ? null : DateTime.Parse(request.StartDate),
                string.IsNullOrEmpty(request.EndDate) ? null : DateTime.Parse(request.EndDate),
                request.EntryType, request.PageSize, request.PageToken));
            var response = new Protos.QueryLedgerEntriesResponse
            {
                Success = result.Success,
                NextPageToken = result.NextPageToken ?? string.Empty,
                TotalCount = result.TotalCount,
                ErrorMessage = result.ErrorMessage ?? string.Empty
            };
            foreach (var entry in result.Entries)
            {
                response.Entries.Add(new Protos.LedgerEntry
                {
                    EntryId = entry.EntryId,
                    EntryType = entry.EntryType,
                    AccountId = entry.AccountId,
                    Amount = (double)entry.Amount,
                    Currency = entry.Currency,
                    DebitAccount = entry.DebitAccount,
                    CreditAccount = entry.CreditAccount,
                    Reference = entry.Reference,
                    Description = entry.Description,
                    LedgerHash = entry.LedgerHash,
                    CreatedAt = entry.CreatedAt.ToString("O")
                });
            }
            return response;
            }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            // _logger_removed(ex, "QueryLedgerEntries failed");
            throw new RpcException(new Status(StatusCode.Internal, $"QueryLedgerEntries failed: {ex.Message}"));
        }
    }

    public override async Task<Protos.LogTransactionResponse> LogTransaction(Protos.LogTransactionRequest request, ServerCallContext context)
    {
        try
        {

            var result = await _service.LogTransactionAsync(new Services.LogTransactionRequest(
                request.TransactionId, request.TransactionType, request.SourceAccount, request.DestinationAccount,
                (decimal)request.Amount, request.Currency, request.Status,
                request.Metadata.ToDictionary(k => k.Key, v => v.Value)));
            return new Protos.LogTransactionResponse
            {
                Success = result.Success,
                LogId = result.LogId,
                TransactionHash = result.TransactionHash,
                LoggedAt = result.LoggedAt.ToString("O"),
                ErrorMessage = result.ErrorMessage ?? string.Empty
            };
            }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            // _logger_removed(ex, "LogTransaction failed");
            throw new RpcException(new Status(StatusCode.Internal, $"LogTransaction failed: {ex.Message}"));
        }
    }

    public override async Task<GetTransactionLogResponse> GetTransactionLog(GetTransactionLogRequest request, ServerCallContext context)
    {
        try
        {

            var result = await _service.GetTransactionLogAsync(request.TransactionId);
            var response = new GetTransactionLogResponse
            {
                Success = result.Success,
                ErrorMessage = result.ErrorMessage ?? string.Empty
            };
            foreach (var log in result.Logs)
            {
                response.Logs.Add(new TransactionLogEntry
                {
                    LogId = log.LogId,
                    TransactionId = log.TransactionId,
                    TransactionType = log.TransactionType,
                    Status = log.Status,
                    TransactionHash = log.TransactionHash,
                    LoggedAt = log.LoggedAt.ToString("O")
                });
            }
            return response;
            }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            // _logger_removed(ex, "GetTransactionLog failed");
            throw new RpcException(new Status(StatusCode.Internal, $"GetTransactionLog failed: {ex.Message}"));
        }
    }

    public override async Task<Protos.SyncLedgerResponse> SyncLedger(Protos.SyncLedgerRequest request, ServerCallContext context)
    {
        try
        {

            var result = await _service.SyncLedgerAsync(new Services.SyncLedgerRequest(
                request.TargetSystem,
                request.LastSyncHash,
                request.BatchSize,
                request.Metadata.ToDictionary(k => k.Key, v => v.Value)));
            return new Protos.SyncLedgerResponse
            {
                Success = result.Success,
                EntriesSynced = result.EntriesSynced,
                NewSyncHash = result.NewSyncHash,
                SyncedAt = result.SyncedAt.ToString("O"),
                HasMore = result.HasMore,
                ErrorMessage = result.ErrorMessage ?? string.Empty
            };
            }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            // _logger_removed(ex, "SyncLedger failed");
            throw new RpcException(new Status(StatusCode.Internal, $"SyncLedger failed: {ex.Message}"));
        }
    }

    public override async Task<GetLedgerStateResponse> GetLedgerState(GetLedgerStateRequest request, ServerCallContext context)
    {
        try
        {

            var result = await _service.GetLedgerStateAsync(request.LedgerId);
            return new GetLedgerStateResponse
            {
                Success = result.Success,
                LedgerId = result.LedgerId,
                CurrentHash = result.CurrentHash,
                EntryCount = result.EntryCount,
                LastEntryAt = result.LastEntryAt?.ToString("O") ?? string.Empty,
                State = result.State,
                ErrorMessage = result.ErrorMessage ?? string.Empty
            };
            }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            // _logger_removed(ex, "GetLedgerState failed");
            throw new RpcException(new Status(StatusCode.Internal, $"GetLedgerState failed: {ex.Message}"));
        }
    }

    public override async Task<Protos.CreateAuditEntryResponse> CreateAuditEntry(Protos.CreateAuditEntryRequest request, ServerCallContext context)
    {
        try
        {

            var result = await _service.CreateAuditEntryAsync(new Services.CreateAuditEntryRequest(
                request.Action, request.ActorId, request.ResourceType, request.ResourceId,
                request.OldValue, request.NewValue, request.IpAddress,
                request.Context.ToDictionary(k => k.Key, v => v.Value)));
            return new Protos.CreateAuditEntryResponse
            {
                Success = result.Success,
                AuditId = result.AuditId,
                AuditHash = result.AuditHash,
                CreatedAt = result.CreatedAt.ToString("O"),
                ErrorMessage = result.ErrorMessage ?? string.Empty
            };
            }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            // _logger_removed(ex, "CreateAuditEntry failed");
            throw new RpcException(new Status(StatusCode.Internal, $"CreateAuditEntry failed: {ex.Message}"));
        }
    }

    public override async Task<Protos.QueryAuditTrailResponse> QueryAuditTrail(Protos.QueryAuditTrailRequest request, ServerCallContext context)
    {
        try
        {

            var result = await _service.QueryAuditTrailAsync(new Services.QueryAuditTrailRequest(
                request.ResourceType, request.ResourceId, request.ActorId,
                string.IsNullOrEmpty(request.StartDate) ? null : DateTime.Parse(request.StartDate),
                string.IsNullOrEmpty(request.EndDate) ? null : DateTime.Parse(request.EndDate),
                request.PageSize, request.PageToken));
            var response = new Protos.QueryAuditTrailResponse
            {
                Success = result.Success,
                NextPageToken = result.NextPageToken ?? string.Empty,
                TotalCount = result.TotalCount,
                ErrorMessage = result.ErrorMessage ?? string.Empty
            };
            foreach (var entry in result.Entries)
            {
                response.Entries.Add(new Protos.AuditEntry
                {
                    AuditId = entry.AuditId,
                    Action = entry.Action,
                    ActorId = entry.ActorId,
                    ResourceType = entry.ResourceType,
                    ResourceId = entry.ResourceId,
                    OldValue = entry.OldValue ?? string.Empty,
                    NewValue = entry.NewValue ?? string.Empty,
                    IpAddress = entry.IpAddress ?? string.Empty,
                    AuditHash = entry.AuditHash,
                    CreatedAt = entry.CreatedAt.ToString("O")
                });
            }
            return response;
            }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            // _logger_removed(ex, "QueryAuditTrail failed");
            throw new RpcException(new Status(StatusCode.Internal, $"QueryAuditTrail failed: {ex.Message}"));
        }
    }

    public override async Task<Protos.AnchorToBlockchainResponse> AnchorToBlockchain(Protos.AnchorToBlockchainRequest request, ServerCallContext context)
    {
        try
        {

            var result = await _service.AnchorToBlockchainAsync(new Services.AnchorToBlockchainRequest(
                request.DataHash, request.Chain, request.AnchorType,
                request.Metadata.ToDictionary(k => k.Key, v => v.Value)));
            return new Protos.AnchorToBlockchainResponse
            {
                Success = result.Success,
                AnchorId = result.AnchorId,
                TransactionHash = result.TransactionHash,
                BlockNumber = result.BlockNumber,
                AnchoredAt = result.AnchoredAt.ToString("O"),
                ErrorMessage = result.ErrorMessage ?? string.Empty
            };
            }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            // _logger_removed(ex, "AnchorToBlockchain failed");
            throw new RpcException(new Status(StatusCode.Internal, $"AnchorToBlockchain failed: {ex.Message}"));
        }
    }

    public override async Task<VerifyAnchorResponse> VerifyAnchor(VerifyAnchorRequest request, ServerCallContext context)
    {
        try
        {

            var result = await _service.VerifyAnchorAsync(request.AnchorId, request.DataHash);
            return new VerifyAnchorResponse
            {
                Success = result.Success,
                IsValid = result.IsValid,
                AnchorId = result.AnchorId,
                TransactionHash = result.TransactionHash,
                BlockNumber = result.BlockNumber,
                VerifiedAt = result.VerifiedAt.ToString("O"),
                ErrorMessage = result.ErrorMessage ?? string.Empty
            };
            }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            // _logger_removed(ex, "VerifyAnchor failed");
            throw new RpcException(new Status(StatusCode.Internal, $"VerifyAnchor failed: {ex.Message}"));
        }
    }

    public override async Task<Protos.ReconcileLedgerResponse> ReconcileLedger(Protos.ReconcileLedgerRequest request, ServerCallContext context)
    {
        try
        {

            var result = await _service.ReconcileLedgerAsync(new Services.ReconcileLedgerRequest(
                request.SourceLedger, request.TargetLedger,
                DateTime.Parse(request.StartDate),
                DateTime.Parse(request.EndDate),
                request.Metadata.ToDictionary(k => k.Key, v => v.Value)));
            var response = new Protos.ReconcileLedgerResponse
            {
                Success = result.Success,
                ReconciliationId = result.ReconciliationId,
                MatchedEntries = result.MatchedEntries,
                UnmatchedEntries = result.UnmatchedEntries,
                ReconciledAt = result.ReconciledAt.ToString("O"),
                ErrorMessage = result.ErrorMessage ?? string.Empty
            };
            response.Discrepancies.AddRange(result.Discrepancies);
            return response;
            }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            // _logger_removed(ex, "ReconcileLedger failed");
            throw new RpcException(new Status(StatusCode.Internal, $"ReconcileLedger failed: {ex.Message}"));
        }
    }

    public override async Task<GetReconciliationStatusResponse> GetReconciliationStatus(GetReconciliationStatusRequest request, ServerCallContext context)
    {
        try
        {

            var result = await _service.GetReconciliationStatusAsync(request.ReconciliationId);
            return new GetReconciliationStatusResponse
            {
                Success = result.Success,
                ReconciliationId = result.ReconciliationId,
                Status = result.Status,
                ProgressPercent = result.ProgressPercent,
                MatchedEntries = result.MatchedEntries,
                UnmatchedEntries = result.UnmatchedEntries,
                StartedAt = result.StartedAt.ToString("O"),
                CompletedAt = result.CompletedAt?.ToString("O") ?? string.Empty,
                ErrorMessage = result.ErrorMessage ?? string.Empty
            };
            }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            // _logger_removed(ex, "GetReconciliationStatus failed");
            throw new RpcException(new Status(StatusCode.Internal, $"GetReconciliationStatus failed: {ex.Message}"));
        }
    }
}
