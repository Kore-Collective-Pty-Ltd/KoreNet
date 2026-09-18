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

        public async Task<bool> HasConfirmationAsync(string? uetr, CancellationToken ct = default)
        {
            if (string.IsNullOrWhiteSpace(uetr))
                return false;

            var matches = await _context.Database
                .SqlQueryRaw<long>(
                    @"SELECT count(*) AS ""Value"" FROM settlement.inward_confirmations WHERE uetr = {0}",
                    uetr)
                .SingleAsync(ct);

            return matches > 0;
        }
    }
}
