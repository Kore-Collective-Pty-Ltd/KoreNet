using System;

namespace Fabric.Data.Data.Models
{
    /// <summary>Base class for all vault reservation domain exceptions.</summary>
    public abstract class VaultReservationException : Exception
    {
        public string ReasonCode { get; }

        protected VaultReservationException(string reasonCode, string message)
            : base(message)
        {
            ReasonCode = reasonCode;
        }
    }

    /// <summary>Input validation failed (amount ≤ 0, missing fields, currency mismatch).</summary>
    public sealed class ReservationValidationException : VaultReservationException
    {
        public ReservationValidationException(string reasonCode, string message)
            : base(reasonCode, message) { }
    }

    /// <summary>
    /// Idempotency key already used by a request with a different payload hash,
    /// or two concurrent prepares collided.
    /// </summary>
    public sealed class ReservationConflictException : VaultReservationException
    {
        public ReservationConflictException(string reasonCode, string message)
            : base(reasonCode, message) { }
    }

    /// <summary>Available balance is below the requested amount.</summary>
    public sealed class InsufficientFundsException : VaultReservationException
    {
        public decimal Available { get; }
        public decimal Required  { get; }

        public InsufficientFundsException(decimal available, decimal required, string message)
            : base("INSUFFICIENT_FUNDS", message)
        {
            Available = available;
            Required  = required;
        }
    }

    /// <summary>Reservation ID does not exist.</summary>
    public sealed class ReservationNotFoundException : VaultReservationException
    {
        public string ReservationId { get; }

        public ReservationNotFoundException(string reservationId)
            : base("RESERVATION_NOT_FOUND", $"Reservation '{reservationId}' not found.")
        {
            ReservationId = reservationId;
        }
    }

    /// <summary>Reservation is in a state that does not permit the requested transition.</summary>
    public sealed class ReservationStateException : VaultReservationException
    {
        public string ReservationId  { get; }
        public string CurrentStatus  { get; }

        public ReservationStateException(string reasonCode, string reservationId, string currentStatus, string message)
            : base(reasonCode, message)
        {
            ReservationId = reservationId;
            CurrentStatus = currentStatus;
        }
    }

    /// <summary>Reservation TTL elapsed before commit was received.</summary>
    public sealed class ReservationExpiredException : VaultReservationException
    {
        public string   ReservationId { get; }
        public DateTime ExpiredAt     { get; }

        public ReservationExpiredException(string reservationId, DateTime expiredAt)
            : base("RESERVATION_EXPIRED",
                   $"Reservation '{reservationId}' expired at {expiredAt:O} and funds have been restored.")
        {
            ReservationId = reservationId;
            ExpiredAt     = expiredAt;
        }
    }
}
