using Grpc.Core;

namespace KoreVault.Module.Services;


    // gRPC service enhanced with omega-celestial-sovereign integration
    // Version: 7.7.77.7.7-omega-celestial-sovereign-grandmaster
    // Features: Cross-module visibility, DLT sync, LICK authentication

    public class KoreVaultGrpcService : KoreVaultService.KoreVaultServiceBase
{
    private readonly IKoreVaultService _service;

    public KoreVaultGrpcService(IKoreVaultService service)
    {
        _service = service;
    }

    public override async Task<VaultOperationResponse> CreateVault(CreateVaultRequest request, ServerCallContext context)
    {
        var result = await _service.CreateVaultAsync(new CreateVaultRequestDto(request.VaultName, request.VaultType, request.Currency, (decimal)request.InitialBalance, request.OwnerId, request.RequiredSignatures, request.AuthorizedSigners.ToArray(), request.Metadata.ToDictionary(k => k.Key, v => v.Value)));
        var response = new VaultOperationResponse { Success = result.Success, OperationId = result.OperationId, VaultId = result.VaultId, Message = result.Message, ProcessedAt = result.ProcessedAt.ToString("O") };
        foreach (var kvp in result.Details) response.Details[kvp.Key] = kvp.Value?.ToString() ?? "";
        return response;
    }

    public override async Task<VaultOperationResponse> UpdateVault(UpdateVaultRequest request, ServerCallContext context)
    {
        var result = await _service.UpdateVaultAsync(new UpdateVaultRequestDto(request.VaultId, request.VaultName, request.RequiredSignatures, request.AuthorizedSigners.ToArray(), request.Metadata.ToDictionary(k => k.Key, v => v.Value)));
        var response = new VaultOperationResponse { Success = result.Success, OperationId = result.OperationId, VaultId = result.VaultId, Message = result.Message, ProcessedAt = result.ProcessedAt.ToString("O") };
        foreach (var kvp in result.Details) response.Details[kvp.Key] = kvp.Value?.ToString() ?? "";
        return response;
    }

    public override async Task<VaultOperationResponse> LockVault(LockVaultRequest request, ServerCallContext context)
    {
        var result = await _service.LockVaultAsync(request.VaultId, request.Reason, request.AuthorizedSigners.ToArray());
        var response = new VaultOperationResponse { Success = result.Success, OperationId = result.OperationId, VaultId = result.VaultId, Message = result.Message, ProcessedAt = result.ProcessedAt.ToString("O") };
        foreach (var kvp in result.Details) response.Details[kvp.Key] = kvp.Value?.ToString() ?? "";
        return response;
    }

    public override async Task<VaultOperationResponse> UnlockVault(UnlockVaultRequest request, ServerCallContext context)
    {
        var result = await _service.UnlockVaultAsync(request.VaultId, request.AuthorizedSigners.ToArray());
        var response = new VaultOperationResponse { Success = result.Success, OperationId = result.OperationId, VaultId = result.VaultId, Message = result.Message, ProcessedAt = result.ProcessedAt.ToString("O") };
        foreach (var kvp in result.Details) response.Details[kvp.Key] = kvp.Value?.ToString() ?? "";
        return response;
    }

    public override async Task<VaultBalanceResponse> GetVaultBalance(GetVaultBalanceRequest request, ServerCallContext context)
    {
        var result = await _service.GetVaultBalanceAsync(request.VaultId);
        var response = new VaultBalanceResponse { Success = result.Success, VaultId = result.VaultId, TotalBalance = (double)result.TotalBalance, AvailableBalance = (double)result.AvailableBalance, LockedBalance = (double)result.LockedBalance, PendingBalance = (double)result.PendingBalance, Currency = result.Currency, AsOf = result.AsOf.ToString("O") };
        foreach (var kvp in result.BalancesByAsset) response.BalancesByAsset[kvp.Key] = (double)kvp.Value;
        return response;
    }

    public override async Task<VaultBalanceResponse> GetAggregatedBalance(GetAggregatedBalanceRequest request, ServerCallContext context)
    {
        var result = await _service.GetAggregatedBalanceAsync(request.VaultIds.ToArray());
        var response = new VaultBalanceResponse { Success = result.Success, VaultId = result.VaultId, TotalBalance = (double)result.TotalBalance, AvailableBalance = (double)result.AvailableBalance, LockedBalance = (double)result.LockedBalance, PendingBalance = (double)result.PendingBalance, Currency = result.Currency, AsOf = result.AsOf.ToString("O") };
        foreach (var kvp in result.BalancesByAsset) response.BalancesByAsset[kvp.Key] = (double)kvp.Value;
        return response;
    }

    public override async Task<VaultOperationResponse> TransferBetweenVaults(TransferBetweenVaultsRequest request, ServerCallContext context)
    {
        var result = await _service.TransferBetweenVaultsAsync(new VaultTransferRequestDto(request.SourceVaultId, request.DestinationVaultId, (decimal)request.Amount, request.Currency, request.Purpose, request.AuthorizedSigners.ToArray()));
        var response = new VaultOperationResponse { Success = result.Success, OperationId = result.OperationId, VaultId = result.VaultId, Message = result.Message, ProcessedAt = result.ProcessedAt.ToString("O") };
        foreach (var kvp in result.Details) response.Details[kvp.Key] = kvp.Value?.ToString() ?? "";
        return response;
    }

    public override async Task<MultiSigResponse> InitiateMultiSigOperation(InitiateMultiSigRequest request, ServerCallContext context)
    {
        var result = await _service.InitiateMultiSigOperationAsync(new MultiSigRequestDto(request.VaultId, request.OperationType, (decimal)request.Amount, request.Currency, request.DestinationVaultId, request.RequiredSignatures, request.AuthorizedSigners.ToArray(), new Dictionary<string, object>()));
        var response = new MultiSigResponse { Success = result.Success, OperationId = result.OperationId, Status = result.Status, RequiredSignatures = result.RequiredSignatures, CollectedSignatures = result.CollectedSignatures, Message = result.Message, UpdatedAt = result.UpdatedAt.ToString("O") };
        response.PendingSigners.AddRange(result.PendingSigners);
        return response;
    }

    public override async Task<MultiSigResponse> AddSignature(AddSignatureRequest request, ServerCallContext context)
    {
        var result = await _service.AddSignatureAsync(request.OperationId, request.SignerId, request.Signature);
        var response = new MultiSigResponse { Success = result.Success, OperationId = result.OperationId, Status = result.Status, RequiredSignatures = result.RequiredSignatures, CollectedSignatures = result.CollectedSignatures, Message = result.Message, UpdatedAt = result.UpdatedAt.ToString("O") };
        response.PendingSigners.AddRange(result.PendingSigners);
        return response;
    }

    public override async Task<MultiSigResponse> ExecuteMultiSigOperation(ExecuteMultiSigRequest request, ServerCallContext context)
    {
        var result = await _service.ExecuteMultiSigOperationAsync(request.OperationId);
        var response = new MultiSigResponse { Success = result.Success, OperationId = result.OperationId, Status = result.Status, RequiredSignatures = result.RequiredSignatures, CollectedSignatures = result.CollectedSignatures, Message = result.Message, UpdatedAt = result.UpdatedAt.ToString("O") };
        response.PendingSigners.AddRange(result.PendingSigners);
        return response;
    }

    public override async Task<VaultComplianceResponse> ValidateVaultCompliance(ValidateVaultComplianceRequest request, ServerCallContext context)
    {
        var result = await _service.ValidateVaultComplianceAsync(request.VaultId);
        var response = new VaultComplianceResponse { IsCompliant = result.IsCompliant, VaultId = result.VaultId, ComplianceScore = result.ComplianceScore, CheckedAt = result.CheckedAt.ToString("O") };
        response.PassedChecks.AddRange(result.PassedChecks);
        response.FailedChecks.AddRange(result.FailedChecks);
        response.Warnings.AddRange(result.Warnings);
        return response;
    }

    public override async Task<VaultAuditResponse> GetVaultAuditTrail(GetVaultAuditTrailRequest request, ServerCallContext context)
    {
        var startDate = DateTime.TryParse(request.StartDate, out var sd) ? sd : DateTime.UtcNow.AddDays(-30);
        var endDate = DateTime.TryParse(request.EndDate, out var ed) ? ed : DateTime.UtcNow;
        var result = await _service.GetVaultAuditTrailAsync(request.VaultId, startDate, endDate);
        var response = new VaultAuditResponse { Success = result.Success, VaultId = result.VaultId, TotalEntries = result.TotalEntries, StartDate = result.StartDate.ToString("O"), EndDate = result.EndDate.ToString("O") };
        foreach (var entry in result.Entries) response.Entries.Add(new VaultAuditEntry { EntryId = entry.EntryId, OperationType = entry.OperationType, PerformedBy = entry.PerformedBy, Amount = (double)(entry.Amount ?? 0), Currency = entry.Currency ?? "", Description = entry.Description, Timestamp = entry.Timestamp.ToString("O") });
        return response;
    }

    public override async Task<HealthResponse> GetHealth(HealthRequest request, ServerCallContext context)
    {
        var health = await _service.GetHealthAsync();
        return new HealthResponse { IsHealthy = health.IsHealthy, Version = health.Version, Timestamp = health.Timestamp.ToString("O") };
    }
}
