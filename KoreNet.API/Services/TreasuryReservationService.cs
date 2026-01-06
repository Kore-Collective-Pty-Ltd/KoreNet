using KoreNet.API.Utilities;
using Fabric.Data.Data;
using Fabric.Data.Data.Models;
using global::Common.Fabric.Audit;
using KoreNet.API.Handlers;
using Microsoft.EntityFrameworkCore;
using System;
using System.Threading.Tasks;

namespace KoreNet.API.Services
{
    public class TreasuryReservationService : ITreasuryReservationService
    {
        private readonly FabricDbContext _context;
        private readonly IVaultHandler _vaultHandler;
        private readonly IAuditTrail _auditTrail;

        public TreasuryReservationService(FabricDbContext context, IVaultHandler vaultHandler, IAuditTrail auditTrail)
        {
            _context = context;
            _vaultHandler = vaultHandler;
            _auditTrail = auditTrail;
        }

        public async Task<TreasuryReservation> CreateReservationAsync(string vaultId, decimal amount, string currency, string purpose, string reference, string metadata, string initiatedBy)
        {
            var currentBalance = await _vaultHandler.GetBalanceAsync(vaultId);
            if (currentBalance < (double)amount)
            {
                await _auditTrail.LogAsync("ReservationFailed", new
                {
                    vaultId = LogSanitizer.MaskVaultId(vaultId),
                    amount,
                    currentBalance,
                    reason = "Insufficient balance"
                });

                throw new InvalidOperationException($"Insufficient vault balance. Available: {currentBalance}, Required: {amount}");
            }

            var reservation = new TreasuryReservation
            {
                ReservationId = $"ID-{DateTime.UtcNow:yyyyMMddHHmmss}",
                VaultId = vaultId,
                Amount = amount,
                Currency = currency,
                Status = "reserved",
                Purpose = purpose,
                Reference = reference,
                Metadata = metadata,
                CreatedAt = DateTime.UtcNow,
                ReservedAt = DateTime.UtcNow,
                InitiatedBy = initiatedBy
            };

            await _vaultHandler.UpdateBalanceAsync(vaultId, -(double)amount);

            _context.TreasuryReservations.Add(reservation);
            await _context.SaveChangesAsync();

            await _auditTrail.LogAsync("ReservationCreated", new
            {
                reservationId = reservation.ReservationId,
                vaultId = LogSanitizer.MaskVaultId(vaultId),
                amount,
                currency,
                purpose,
                reference = LogSanitizer.SanitizeForLog(reference)
            });

            return reservation;
        }

        public async Task<TreasuryReservation?> GetReservationAsync(string reservationId)
        {
            return await _context.TreasuryReservations.FindAsync(reservationId);
        }

        public async Task<TreasuryReservation> CommitReservationAsync(string reservationId)
        {
            var reservation = await _context.TreasuryReservations.FindAsync(reservationId);
            if (reservation == null)
                throw new InvalidOperationException($"Reservation {reservationId} not found");

            if (reservation.Status != "reserved")
                throw new InvalidOperationException($"Reservation {reservationId} is not in reserved state (current: {reservation.Status})");

            reservation.Status = "committed";
            reservation.CompletedAt = DateTime.UtcNow;
            await _context.SaveChangesAsync();

            await _auditTrail.LogAsync("ReservationCommitted", new
            {
                reservationId,
                vaultId = LogSanitizer.MaskVaultId(reservation.VaultId),
                amount = reservation.Amount,
                currency = reservation.Currency
            });

            return reservation;
        }

        public async Task<TreasuryReservation> RollbackReservationAsync(string reservationId)
        {
            var reservation = await _context.TreasuryReservations.FindAsync(reservationId);
            if (reservation == null)
                throw new InvalidOperationException($"Reservation {reservationId} not found");

            if (reservation.Status != "reserved")
                throw new InvalidOperationException($"Reservation {reservationId} is not in reserved state (current: {reservation.Status})");

            await _vaultHandler.UpdateBalanceAsync(reservation.VaultId, (double)reservation.Amount);

            reservation.Status = "rolled_back";
            reservation.CompletedAt = DateTime.UtcNow;
            await _context.SaveChangesAsync();

            await _auditTrail.LogAsync("ReservationRolledBack", new
            {
                reservationId,
                vaultId = LogSanitizer.MaskVaultId(reservation.VaultId),
                amount = reservation.Amount,
                currency = reservation.Currency
            });

            return reservation;
        }
    }
}
