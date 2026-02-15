using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Design;

namespace KoreNet.Data;

public class DesignTimeKoreNetLedgerDbContextFactory : IDesignTimeDbContextFactory<KoreNetLedgerDbContext>
{
    public KoreNetLedgerDbContext CreateDbContext(string[] args)
    {
        var optionsBuilder = new DbContextOptionsBuilder<KoreNetLedgerDbContext>();
        optionsBuilder.UseSqlServer("Server=localhost;Database=KoreNet_Design;Trusted_Connection=True;TrustServerCertificate=True;");
        return new KoreNetLedgerDbContext(optionsBuilder.Options);
    }
}
