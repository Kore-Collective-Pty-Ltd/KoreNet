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
        /// Credit-grade bank evidence only. Mirrors the classification in
        /// RailsyncCanonicalPaymentController: a settlement/GL-post gate must not
        /// be satisfied by a rejection (RJCT/RJCK/REJECTED) or by debit-only
        /// evidence (MT900 / DEBIT_ADVICE). Credit-grade means an explicit
        /// credit ack status (ACSC/CREDITED/SETTLED/COMPLETED) or a credit-source
        /// message (PACS002/MT910/CREDIT_ADVICE/CAMT054/IMAD) that is not a
        /// rejection.
        /// </summary>
        public async Task<bool> HasConfirmationAsync(string? uetr, CancellationToken ct = default)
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
                        )",
                    uetr)
                .SingleAsync(ct);

            return matches > 0;
        }
    }
}