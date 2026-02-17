using System;
using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Design;

namespace KoreNet.Payments.SA.Infrastructure.Persistence;

public class DesignTimePaymentsSADbContextFactory : IDesignTimeDbContextFactory<PaymentsSADbContext>
{
    public PaymentsSADbContext CreateDbContext(string[] args)
    {
        var cs = Environment.GetEnvironmentVariable("Payments_SA_DB_CONNECTION")
                 ?? $"Host={Environment.GetEnvironmentVariable("POSTGRES_HOST") ?? "korenetprog.postgres.database.azure.com"};Database=korenet_payments;Username={Environment.GetEnvironmentVariable("POSTGRES_USER") ?? "korenetadmin"};Password={Environment.GetEnvironmentVariable("POSTGRES_PASSWORD") ?? "S!exy!@#12345"};SSL Mode=Require;Trust Server Certificate=true";
        var opts = new DbContextOptionsBuilder<PaymentsSADbContext>()
            .UseNpgsql(cs)
            .Options;
        return new PaymentsSADbContext(opts);
    }
}
