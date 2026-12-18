using KoreCard.Module.Models;
using Common.Fabric.Services;
using Common.Fabric.Audit;
using Common.Fabric.Security;
using Fabric.Data.Data;
using Microsoft.Extensions.Logging;
using Microsoft.EntityFrameworkCore;
using System;
using System.Security.Cryptography;
using System.Text;
using System.Threading.Tasks;

namespace KoreCard.Module.Services
{
    public class CardSecurityService : ICardSecurityService
    {
        private readonly FabricDbContext _dbContext;
        private readonly IEncryptionService _encryption;
        private readonly IAuditTrail _auditTrail;
        private readonly ILogger<CardSecurityService> _logger;

        public CardSecurityService(
            FabricDbContext dbContext,
            IEncryptionService encryption,
            IAuditTrail auditTrail,
            ILogger<CardSecurityService> logger)
        {
            _dbContext = dbContext;
            _encryption = encryption;
            _auditTrail = auditTrail;
            _logger = logger;
        }

        public async Task SetPinAsync(string cardKoreId, SetPinRequest request)
        {
            try
            {
                var cardRecord = await _dbContext.CardRecords
                    .FirstOrDefaultAsync(c => c.Id == cardKoreId);

                if (cardRecord == null)
                    throw new KeyNotFoundException($"Card {cardKoreId} not found");

                _logger.LogInformation("Setting PIN for card {CardKoreId}", cardKoreId);

                var pinHash = await _encryption.GenerateHashAsync(request.EncryptedPinBlock);

                cardRecord.LastModified = DateTime.UtcNow;
                cardRecord.AuditTrail += $"\n{DateTime.UtcNow:O}: PIN {request.Action}";

                await _dbContext.SaveChangesAsync();

                await _auditTrail.LogAsync("CardPinSet", new
                {
                    cardKoreId,
                    action = request.Action,
                    timestamp = DateTime.UtcNow
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error setting PIN for card {CardKoreId}: {Message}", cardKoreId, ex.Message);
                await _auditTrail.LogAsync("CardPinSetError", new { error = ex.Message, cardKoreId });
                throw;
            }
        }

        public async Task<string> GenerateDynamicCvvAsync(string cardKoreId)
        {
            try
            {
                var cardRecord = await _dbContext.CardRecords
                    .FirstOrDefaultAsync(c => c.Id == cardKoreId);

                if (cardRecord == null)
                    throw new KeyNotFoundException($"Card {cardKoreId} not found");

                _logger.LogInformation("Generating dynamic CVV for card {CardKoreId}", cardKoreId);

                var timestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
                var seed = $"{cardKoreId}:{timestamp}";
                var hash = await _encryption.GenerateHashAsync(seed);
                var dcvv = Math.Abs(hash.GetHashCode() % 1000).ToString("D3");

                await _auditTrail.LogAsync("DynamicCvvGenerated", new
                {
                    cardKoreId,
                    timestamp = DateTime.UtcNow,
                    expiresAt = DateTime.UtcNow.AddMinutes(5)
                });

                return dcvv;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error generating dynamic CVV for card {CardKoreId}: {Message}", cardKoreId, ex.Message);
                await _auditTrail.LogAsync("DynamicCvvGenerationError", new { error = ex.Message, cardKoreId });
                throw;
            }
        }

        public async Task SetCardControlsAsync(string cardKoreId, CardControlsRequest request)
        {
            try
            {
                var cardRecord = await _dbContext.CardRecords
                    .FirstOrDefaultAsync(c => c.Id == cardKoreId);

                if (cardRecord == null)
                    throw new KeyNotFoundException($"Card {cardKoreId} not found");

                _logger.LogInformation("Setting card controls for card {CardKoreId}", cardKoreId);

                if (request.VelocityLimits != null)
                {
                    cardRecord.DailyLimit = request.VelocityLimits.DailySpend.HasValue ? (double?)request.VelocityLimits.DailySpend.Value : null;
                    cardRecord.PerTransactionLimit = request.VelocityLimits.TransactionSpend.HasValue ? (double?)request.VelocityLimits.TransactionSpend.Value : null;
                    cardRecord.AtmDailyLimit = request.VelocityLimits.AtmWithdrawal.HasValue ? (double?)request.VelocityLimits.AtmWithdrawal.Value : null;
                }

                cardRecord.LastModified = DateTime.UtcNow;
                cardRecord.AuditTrail += $"\n{DateTime.UtcNow:O}: Card controls updated";

                await _dbContext.SaveChangesAsync();

                await _auditTrail.LogAsync("CardControlsSet", new
                {
                    cardKoreId,
                    velocityLimits = request.VelocityLimits,
                    geoBlocking = request.GeoBlocking,
                    merchantCategoryBlocking = request.MerchantCategoryBlocking,
                    metadata = request.Metadata
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error setting card controls for card {CardKoreId}: {Message}", cardKoreId, ex.Message);
                await _auditTrail.LogAsync("CardControlsSetError", new { error = ex.Message, cardKoreId, request });
                throw;
            }
        }
    }
}
