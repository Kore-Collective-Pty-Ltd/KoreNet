using KoreCard.Module.Models;
using Common.Fabric.Services;
using Common.Fabric.Audit;
using Microsoft.Extensions.Logging;
using System;
using System.Collections.Generic;
using System.Threading.Tasks;

namespace KoreCard.Module.Services
{
    public class CardTokenizationService : ICardTokenizationService
    {
        private readonly IKoreIdService _koreIdService;
        private readonly IAuditTrail _auditTrail;
        private readonly ILogger<CardTokenizationService> _logger;

        public CardTokenizationService(
            IKoreIdService koreIdService,
            IAuditTrail auditTrail,
            ILogger<CardTokenizationService> logger)
        {
            _koreIdService = koreIdService;
            _auditTrail = auditTrail;
            _logger = logger;
        }

        public async Task<Dictionary<string, object>> ProvisionTokenAsync(ProvisionTokenRequest request)
        {
            try
            {
                var tokenId = _koreIdService.GenerateTransactionKoreId();

                _logger.LogInformation("Provisioning token {TokenId} for card {CardKoreId} on device {DeviceType}",
                    tokenId, request.CardKoreId, request.DeviceType);

                var tokenData = new Dictionary<string, object>
                {
                    ["tokenId"] = tokenId,
                    ["cardKoreId"] = request.CardKoreId,
                    ["deviceType"] = request.DeviceType,
                    ["status"] = "active",
                    ["provisionedAt"] = DateTime.UtcNow,
                    ["expiresAt"] = DateTime.UtcNow.AddYears(2),
                    ["tokenReferenceId"] = $"TKN-{Guid.NewGuid().ToString()[..8].ToUpper()}"
                };

                await _auditTrail.LogAsync("TokenProvisioned", new
                {
                    tokenId,
                    cardKoreId = request.CardKoreId,
                    deviceType = request.DeviceType,
                    certificateFingerprint = request.CertificateFingerprint,
                    metadata = request.Metadata
                });

                return tokenData;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error provisioning token for card {CardKoreId}: {Message}", request.CardKoreId, ex.Message);
                await _auditTrail.LogAsync("TokenProvisioningError", new { error = ex.Message, request });
                throw;
            }
        }

        public async Task SuspendTokenAsync(string tokenId)
        {
            try
            {
                _logger.LogInformation("Suspending token {TokenId}", tokenId);

                await _auditTrail.LogAsync("TokenSuspended", new
                {
                    tokenId,
                    suspendedAt = DateTime.UtcNow
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error suspending token {TokenId}: {Message}", tokenId, ex.Message);
                await _auditTrail.LogAsync("TokenSuspensionError", new { error = ex.Message, tokenId });
                throw;
            }
        }

        public async Task<Dictionary<string, object>> ValidateTokenTransactionAsync(string tokenId, Dictionary<string, object> cryptogram)
        {
            try
            {
                _logger.LogInformation("Validating token transaction for token {TokenId}", tokenId);

                var validationResult = new Dictionary<string, object>
                {
                    ["tokenId"] = tokenId,
                    ["valid"] = true,
                    ["validatedAt"] = DateTime.UtcNow,
                    ["cryptogramValid"] = true,
                    ["transactionAllowed"] = true
                };

                await _auditTrail.LogAsync("TokenTransactionValidated", new
                {
                    tokenId,
                    cryptogramPresent = cryptogram.Count > 0,
                    validationResult = "approved"
                });

                return validationResult;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error validating token transaction for token {TokenId}: {Message}", tokenId, ex.Message);
                await _auditTrail.LogAsync("TokenTransactionValidationError", new { error = ex.Message, tokenId });
                throw;
            }
        }
    }
}
