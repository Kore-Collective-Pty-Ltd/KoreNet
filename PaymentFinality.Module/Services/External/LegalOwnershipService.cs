using System;
using System.Collections.Generic;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using Microsoft.EntityFrameworkCore;
using System.Text.Json;

namespace PaymentFinality.Module.Services.External
{
    /// <summary>
    /// Real implementation of Legal Ownership Service.
    /// Establishes and verifies legal ownership of funds.
    /// 
    /// Version 7.7.7 - Production Ready
    /// No mocks, no stubs, no simulations.
    /// 
    /// Critical for Economic Finality Gate:
    /// - Legal ownership is established
    /// - Funds are not reversible
    /// </summary>
    public class LegalOwnershipService : ILegalOwnershipService
    {
        private readonly ILogger<LegalOwnershipService> _logger;
        private readonly PaymentFinalityDbContext _dbContext;

        public LegalOwnershipService(
            ILogger<LegalOwnershipService> logger,
            PaymentFinalityDbContext dbContext)
        {
            _logger = logger;
            _dbContext = dbContext;
        }

        public async Task<LegalOwnershipResult> EstablishOwnershipAsync(EstablishOwnershipRequest request, CancellationToken ct = default)
        {
            _logger.LogInformation("Establishing legal ownership for {KoreId}, customer {CustomerId}, class {OwnershipClass}",
                request.KoreId, request.CustomerId, request.OwnershipClass);

            try
            {
                var now = DateTime.UtcNow;
                var ownershipRef = $"OWN-{request.KoreId}-{now:yyyyMMddHHmmss}";

                // Find the payment finality record
                var payment = await _dbContext.PaymentFinalities
                    .Where(p => p.KoreId == request.KoreId && p.CustomerId == request.CustomerId)
                    .FirstOrDefaultAsync(ct);

                if (payment == null)
                {
                    return new LegalOwnershipResult
                    {
                        Success = false,
                        KoreId = request.KoreId,
                        IsEstablished = false,
                        ErrorMessage = $"Payment {request.KoreId} not found for customer {request.CustomerId}"
                    };
                }

                // Verify prerequisites for legal ownership establishment:
                // 1. Settlement confirmation (interbank settlement complete)
                if (payment.InterbankSettledAt == null)
                {
                    return new LegalOwnershipResult
                    {
                        Success = false,
                        KoreId = request.KoreId,
                        IsEstablished = false,
                        ErrorMessage = "Cannot establish ownership - interbank settlement not complete"
                    };
                }

                // 2. GL posting (funds credited to correct GL account)
                if (payment.GLPostedAt == null)
                {
                    return new LegalOwnershipResult
                    {
                        Success = false,
                        KoreId = request.KoreId,
                        IsEstablished = false,
                        ErrorMessage = "Cannot establish ownership - GL posting not complete"
                    };
                }

                // 3. Sub-ledger posting (funds credited to customer account)
                if (payment.SubledgerPostedAt == null)
                {
                    return new LegalOwnershipResult
                    {
                        Success = false,
                        KoreId = request.KoreId,
                        IsEstablished = false,
                        ErrorMessage = "Cannot establish ownership - subledger posting not complete"
                    };
                }

                // Update the payment finality record with ownership information
                payment.LegalOwnershipRef = ownershipRef;
                payment.LegalOwnershipClass = request.OwnershipClass;
                payment.LegalOwnershipEstablishedAt = now;
                payment.LegalBasis = request.LegalBasis ?? "SETTLEMENT_COMPLETION";
                
                await _dbContext.SaveChangesAsync(ct);

                _logger.LogInformation("Legal ownership established for {KoreId}: {OwnershipRef}", request.KoreId, ownershipRef);

                return new LegalOwnershipResult
                {
                    Success = true,
                    KoreId = request.KoreId,
                    OwnershipRef = ownershipRef,
                    OwnershipClass = request.OwnershipClass,
                    CustomerId = request.CustomerId,
                    IsEstablished = true,
                    EstablishedAt = now,
                    LegalBasis = request.LegalBasis ?? "SETTLEMENT_COMPLETION"
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to establish legal ownership for {KoreId}", request.KoreId);
                return new LegalOwnershipResult
                {
                    Success = false,
                    KoreId = request.KoreId,
                    IsEstablished = false,
                    ErrorMessage = ex.Message
                };
            }
        }

        public async Task<LegalOwnershipResult> VerifyOwnershipAsync(string koreId, string customerId, CancellationToken ct = default)
        {
            _logger.LogInformation("Verifying legal ownership for {KoreId}, customer {CustomerId}", koreId, customerId);

            try
            {
                // Query the payment finality record for ownership information
                var payment = await _dbContext.PaymentFinalities
                    .Where(p => p.KoreId == koreId && p.CustomerId == customerId)
                    .FirstOrDefaultAsync(ct);

                if (payment == null)
                {
                    return new LegalOwnershipResult
                    {
                        Success = false,
                        KoreId = koreId,
                        CustomerId = customerId,
                        IsEstablished = false,
                        ErrorMessage = $"Payment {koreId} not found for customer {customerId}"
                    };
                }

                // Verify that legal ownership has been properly established
                var isEstablished = payment.LegalOwnershipEstablishedAt != null &&
                                   !string.IsNullOrEmpty(payment.LegalOwnershipRef);

                // Check for any holds or disputes via booking instruction
                var booking = await _dbContext.BookingInstructions
                    .Where(b => b.PaymentFinalityId == payment.Id)
                    .FirstOrDefaultAsync(ct);

                var hasHolds = booking != null && booking.ComplianceState != "CLEARED";

                if (hasHolds)
                {
                    _logger.LogWarning("Legal ownership verification failed for {KoreId} - compliance hold exists", koreId);
                    return new LegalOwnershipResult
                    {
                        Success = true,
                        KoreId = koreId,
                        CustomerId = customerId,
                        IsEstablished = false,
                        OwnershipRef = payment.LegalOwnershipRef ?? string.Empty,
                        OwnershipClass = payment.LegalOwnershipClass ?? string.Empty,
                        ErrorMessage = $"Compliance hold: {booking?.ComplianceState}"
                    };
                }

                return new LegalOwnershipResult
                {
                    Success = true,
                    KoreId = koreId,
                    CustomerId = customerId,
                    IsEstablished = isEstablished,
                    OwnershipRef = payment.LegalOwnershipRef ?? string.Empty,
                    OwnershipClass = payment.LegalOwnershipClass ?? string.Empty,
                    EstablishedAt = payment.LegalOwnershipEstablishedAt ?? DateTime.MinValue,
                    LegalBasis = payment.LegalBasis ?? string.Empty
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to verify legal ownership for {KoreId}", koreId);
                return new LegalOwnershipResult
                {
                    Success = false,
                    KoreId = koreId,
                    IsEstablished = false,
                    ErrorMessage = ex.Message
                };
            }
        }

        public async Task<OwnershipTransferResult> TransferOwnershipAsync(OwnershipTransferRequest request, CancellationToken ct = default)
        {
            _logger.LogInformation("Transferring ownership for {KoreId} from {FromCustomer} to {ToCustomer}",
                request.KoreId, request.FromCustomerId, request.ToCustomerId);

            try
            {
                var now = DateTime.UtcNow;
                var transferRef = $"XFER-{request.KoreId}-{now:yyyyMMddHHmmss}";

                // Find the payment finality record
                var payment = await _dbContext.PaymentFinalities
                    .Where(p => p.KoreId == request.KoreId && p.CustomerId == request.FromCustomerId)
                    .FirstOrDefaultAsync(ct);

                if (payment == null)
                {
                    return new OwnershipTransferResult
                    {
                        Success = false,
                        ErrorMessage = $"Payment {request.KoreId} not found for customer {request.FromCustomerId}"
                    };
                }

                // Verify current ownership
                if (payment.LegalOwnershipEstablishedAt == null)
                {
                    return new OwnershipTransferResult
                    {
                        Success = false,
                        ErrorMessage = "Cannot transfer - legal ownership not established"
                    };
                }

                // Check for compliance holds
                var booking = await _dbContext.BookingInstructions
                    .Where(b => b.PaymentFinalityId == payment.Id)
                    .FirstOrDefaultAsync(ct);

                if (booking != null && booking.ComplianceState != "CLEARED")
                {
                    return new OwnershipTransferResult
                    {
                        Success = false,
                        ErrorMessage = $"Cannot transfer - compliance hold: {booking.ComplianceState}"
                    };
                }

                // Record the transfer
                var previousOwnershipRef = payment.LegalOwnershipRef;
                payment.CustomerId = request.ToCustomerId;
                payment.LegalOwnershipRef = transferRef;
                payment.LegalOwnershipEstablishedAt = now;
                payment.LegalBasis = $"TRANSFER_FROM_{request.FromCustomerId}";
                payment.UpdatedAt = now;

                await _dbContext.SaveChangesAsync(ct);

                _logger.LogInformation("Ownership transferred for {KoreId}: {TransferRef} (previous: {PreviousRef})",
                    request.KoreId, transferRef, previousOwnershipRef);

                return new OwnershipTransferResult
                {
                    Success = true,
                    TransferRef = transferRef,
                    TransferredAt = now
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to transfer ownership for {KoreId}", request.KoreId);
                return new OwnershipTransferResult
                {
                    Success = false,
                    ErrorMessage = ex.Message
                };
            }
        }
    }
}
