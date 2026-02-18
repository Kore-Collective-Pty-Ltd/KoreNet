using KoreNet.API.Utilities;
using Fabric.Data.Data;
using Fabric.Data.Data.Models;
using global::Common.Fabric.Audit;
using System;
using System.Threading.Tasks;

namespace KoreNet.API.Services
{
    public class TreasuryTransferService : ITreasuryTransferService
    {
        private readonly FabricDbContext _context;
        private readonly IAuditTrail _auditTrail;

        public TreasuryTransferService(FabricDbContext context, IAuditTrail auditTrail)
        {
            _context = context;
            _auditTrail = auditTrail;
        }

        public async Task<TreasuryTransfer> CreateTransferAsync(TreasuryTransfer transfer)
        {
            transfer.TransferId = $"ID-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid():N}".Substring(0, 32);
            transfer.CreatedAt = DateTime.UtcNow;
            transfer.Status = "processing";

            _context.TreasuryTransfers.Add(transfer);
            await _context.SaveChangesAsync();

            await _auditTrail.LogAsync("TransferCreated", new
            {
                transferId = transfer.TransferId,
                fromVaultId = LogSanitizer.MaskVaultId(transfer.FromVaultId),
                toRecipientCode = transfer.ToRecipientCode,
                amount = transfer.Amount,
                currency = transfer.Currency,
                transferType = transfer.TransferType
            });

            return transfer;
        }

        public async Task<TreasuryTransfer?> GetTransferAsync(string transferId)
        {
            return await _context.TreasuryTransfers.FindAsync(transferId);
        }

        public async Task<TreasuryTransfer> UpdateTransferStatusAsync(string transferId, string status, string? providerReference = null, string? errorMessage = null)
        {
            var transfer = await _context.TreasuryTransfers.FindAsync(transferId);
            if (transfer == null)
                throw new InvalidOperationException($"Transfer {transferId} not found");

            transfer.Status = status;
            transfer.ProviderReference = providerReference;
            transfer.ErrorMessage = errorMessage;

            if (status == "success" || status == "failed")
                transfer.CompletedAt = DateTime.UtcNow;

            await _context.SaveChangesAsync();

            await _auditTrail.LogAsync("TransferStatusUpdated", new
            {
                transferId,
                status,
                providerReference = LogSanitizer.SanitizeForLog(providerReference ?? ""),
                errorMessage = LogSanitizer.SanitizeForLog(errorMessage ?? "")
            });

            return transfer;
        }
    }
}
