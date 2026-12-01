using System;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using Fabric.Data.Data;
using Microsoft.EntityFrameworkCore;

namespace Fabric.Data.Repositories
{
    /// <summary>
    /// Reads <c>settlement.inward_confirmations</c>, the table the Inward Confirmation
    /// Ingestor writes from real MT910 / camt.054 / gpi messages. There is no EF entity
    /// for it because the ingestor owns the schema, so this issues one parameterized
    /// read.
    /// </summary>
    public sealed class InwardConfirmationLookup : IBankConfirmationLookup
    {
        private readonly FabricDbContext _context;

        public InwardConfirmationLookup(FabricDbContext context)
        {
            _context = context;
        }

        /// <summary>
        /// Legacy UETR-scoped check. Retained for backward compatibility; callers
        /// that know the instructed amount/currency should use the strict overload
        /// so a confirmation captured for a different amount or currency cannot
        /// satisfy the gate.
        /// </summary>
        public Task<bool> HasConfirmationAsync(string? uetr, CancellationToken ct = default)
            => HasConfirmationAsync(uetr, null, null, ct);

        /// <summary>
        /// Credit-grade bank evidence only. Mirrors the classification in
        /// RailsyncCanonicalPaymentController: a settlement/GL-post gate must not
        /// be satisfied by a rejection (RJCT/RJCK/REJECTED) or by debit-only
        /// evidence (MT900 / DEBIT_ADVICE). Credit-grade means an explicit
        /// credit ack status (ACSC/CREDITED/SETTLED/COMPLETED) or a credit-source
        /// message (PACS002/MT910/CREDIT_ADVICE/CAMT054/IMAD) that is not a
        /// rejection.
        ///
        /// When <paramref name="amount"/> or <paramref name="currency"/> is
        /// supplied, the captured confirmation must also match it: the
        /// <c>amount</c> column holds the bank's exact decimal string and is
        /// compared numerically, and <c>currency</c> is compared case-insensitively.
        /// A row with a NULL/unparseable amount or a different currency does not
        /// match — fail-closed, since the evidence cannot prove it covers this
        /// payment.
        /// </summary>
        public async Task<bool> HasConfirmationAsync(string? uetr, decimal? amount, string? currency, CancellationToken ct = default)
        {
            if (string.IsNullOrWhiteSpace(uetr))
                return false;

            var matches = await _context.Database
                .SqlQueryRaw<long>(
                    @"SELECT count_big(*) AS ""Value"" FROM settlement.inward_confirmations
                      WHERE uetr = {0}
                        AND (
                            UPPER(COALESCE(ack_status, '')) IN ('ACSC','CREDITED','SETTLED','COMPLETED')
                            OR (
                                UPPER(COALESCE(source, '')) IN ('PACS002','MT910','CREDIT_ADVICE','CAMT054','IMAD')
                                AND UPPER(COALESCE(ack_status, '')) NOT IN ('RJCT','RJCK','REJECTED')
                            )
                        )
                        AND ({1} IS NULL OR TRY_CAST(amount AS decimal(38,10)) = {1})
                        AND ({2} IS NULL OR UPPER(LTRIM(RTRIM(currency))) = UPPER(LTRIM(RTRIM({2}))))",
                    uetr, amount, currency)
                .SingleAsync(ct);

            return matches > 0;
        }
    }
}