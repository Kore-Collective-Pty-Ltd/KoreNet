using KoreNet.API.Utilities;
using Fabric.Data.Data;
using Fabric.Data.Data.Models;
using global::Common.Fabric.Audit;
using Microsoft.EntityFrameworkCore;
using System;
using System.Threading.Tasks;

namespace KoreNet.API.Services
{
    public class TreasuryRecipientService : ITreasuryRecipientService
    {
        private readonly FabricDbContext _context;
        private readonly IAuditTrail _auditTrail;

        public TreasuryRecipientService(FabricDbContext context, IAuditTrail auditTrail)
        {
            _context = context;
            _auditTrail = auditTrail;
        }

        public async Task<TreasuryRecipient?> GetRecipientByExternalReferenceAsync(string externalReference)
        {
            await _auditTrail.LogAsync("GetRecipientByExternalReference", new
            {
                externalReference = LogSanitizer.MaskEmail(externalReference)
            });

            return await _context.TreasuryRecipients
                .FirstOrDefaultAsync(r => r.ExternalReference == externalReference && r.Status == "active");
        }

        public async Task<TreasuryRecipient?> GetRecipientByCodeAsync(string recipientCode)
        {
            await _auditTrail.LogAsync("GetRecipientByCode", new { recipientCode });

            return await _context.TreasuryRecipients
                .FirstOrDefaultAsync(r => r.RecipientCode == recipientCode);
        }

        public async Task<TreasuryRecipient> CreateRecipientAsync(TreasuryRecipient recipient)
        {
            recipient.RecipientId = $"ID-{DateTime.UtcNow:yyyyMMddHHmmss}";
            recipient.RecipientCode = $"ID-{DateTime.UtcNow:yyyyMMddHHmmss}";
            recipient.CreatedAt = DateTime.UtcNow;

            _context.TreasuryRecipients.Add(recipient);
            await _context.SaveChangesAsync();

            await _auditTrail.LogAsync("RecipientCreated", new
            {
                recipientId = recipient.RecipientId,
                recipientCode = recipient.RecipientCode,
                externalReference = LogSanitizer.MaskEmail(recipient.ExternalReference),
                provider = recipient.Provider
            });

            return recipient;
        }

        public async Task<TreasuryRecipient> UpdateRecipientAsync(TreasuryRecipient recipient)
        {
            recipient.UpdatedAt = DateTime.UtcNow;
            _context.TreasuryRecipients.Update(recipient);
            await _context.SaveChangesAsync();

            await _auditTrail.LogAsync("RecipientUpdated", new
            {
                recipientId = recipient.RecipientId,
                recipientCode = recipient.RecipientCode
            });

            return recipient;
        }
    }
}
