using System;
using Microsoft.EntityFrameworkCore.Migrations;

#nullable disable

#pragma warning disable CA1814 // Prefer jagged arrays over multidimensional

namespace Fabric.Data.Migrations._inspect
{
    /// <inheritdoc />
    public partial class ModelAuthorityResync : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            // Model-authority resync: all real DDL was applied live via the
            // numbered SQL authority files under db/azure-sql/ (20261213 ops
            // snake_case alignment, rowversion repair, 20261214 contract
            // alignment). This migration deliberately performs no operations;
            // applying it records the convergence point in __EFMigrationsHistory
            // so the regenerated model snapshot becomes the new EF authority
            // without re-executing DDL against production data.
        }

        /// <inheritdoc />
        protected override void Down(MigrationBuilder migrationBuilder)
        {
            // Model-authority resync: all real DDL was applied live via the
            // numbered SQL authority files under db/azure-sql/ (20261213 ops
            // snake_case alignment, rowversion repair, 20261214 contract
            // alignment). This migration deliberately performs no operations;
            // applying it records the convergence point in __EFMigrationsHistory
            // so the regenerated model snapshot becomes the new EF authority
            // without re-executing DDL against production data.
        }
    }
}
