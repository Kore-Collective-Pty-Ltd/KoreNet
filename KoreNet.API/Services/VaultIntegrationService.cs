using System;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using Common.Fabric.Audit;
using Common.Fabric.Services;
using KoreNet.API.Handlers;
using KoreNet.API.Models;

namespace KoreNet.API.Services
{
    public interface IVaultIntegrationService
    {
        Task<VaultCreationResult> CreateProductionVaultForUserAsync(string userId, string vaultType, decimal initialBalance, CancellationToken ct = default);
        Task<bool> AssociateVaultWithUserAsync(string userId, string vaultId, CancellationToken ct = default);
    }

    public class VaultIntegrationService : IVaultIntegrationService
    {
        private readonly ILogger<VaultIntegrationService> _logger;
        private readonly IVaultHandler _vaultHandler;
        private readonly IKoreIdService _koreIdService;
        private readonly IAuditTrail _auditTrail;

        public VaultIntegrationService(
            ILogger<VaultIntegrationService> logger,
            IVaultHandler vaultHandler,
            IKoreIdService koreIdService,
            IAuditTrail auditTrail)
        {
            _logger = logger;
            _vaultHandler = vaultHandler;
            _koreIdService = koreIdService;
            _auditTrail = auditTrail;
        }

        public async Task<VaultCreationResult> CreateProductionVaultForUserAsync(
            string userId, 
            string vaultType, 
            decimal initialBalance, 
            CancellationToken ct = default)
        {
            _logger.LogInformation("Creating production vault for user {UserId}, type {VaultType}", userId, vaultType);

            try
            {
                var vaultKoreId = _koreIdService.GenerateKoreId("VAULT", "PRODUCTION", "USER");

                var result = await _vaultHandler.CreateInstitutionalVaultAsync(
                    userId,
                    (double)initialBalance,
                    vaultType,
                    "Global",
                    (double)(initialBalance * 0.1m),
                    new[] { userId },
                    1,
                    "production"
                );

                await _auditTrail.LogAsync("VAULT_CREATED_FOR_USER", new
                {
                    userId,
                    vaultId = result.VaultId,
                    vaultType,
                    initialBalance,
                    koreId = vaultKoreId,
                    timestamp = DateTime.UtcNow
                });

                return new VaultCreationResult
                {
                    Success = true,
                    VaultId = result.VaultId,
                    KoreId = vaultKoreId,
                    InitialBalance = initialBalance,
                    Currency = "EUR",
                    CreatedAt = DateTime.UtcNow
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to create production vault for user {UserId}", userId);
                
                await _auditTrail.LogSecurityEventAsync("VAULT_CREATION_FAILED", userId, new
                {
                    error = ex.Message,
                    vaultType,
                    initialBalance
                });

                return new VaultCreationResult
                {
                    Success = false,
                    ErrorMessage = ex.Message
                };
            }
        }

        public async Task<bool> AssociateVaultWithUserAsync(string userId, string vaultId, CancellationToken ct = default)
        {
            _logger.LogInformation("Associating vault {VaultId} with user {UserId}", vaultId, userId);

            await _auditTrail.LogAsync("VAULT_USER_ASSOCIATION", new
            {
                userId,
                vaultId,
                timestamp = DateTime.UtcNow
            });

            return true;
        }
    }

    public class VaultCreationResult
    {
        public bool Success { get; set; }
        public string VaultId { get; set; } = string.Empty;
        public string KoreId { get; set; } = string.Empty;
        public decimal InitialBalance { get; set; }
        public string Currency { get; set; } = string.Empty;
        public DateTime CreatedAt { get; set; }
        public string? ErrorMessage { get; set; }
    }
}
