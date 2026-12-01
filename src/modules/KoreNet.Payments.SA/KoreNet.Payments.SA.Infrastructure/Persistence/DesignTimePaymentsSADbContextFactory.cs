using System;
using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Design;
using KoreNet.Common.Persistence;

namespace KoreNet.Payments.SA.Infrastructure.Persistence;

public class DesignTimePaymentsSADbContextFactory : IDesignTimeDbContextFactory<PaymentsSADbContext>
{
    public PaymentsSADbContext CreateDbContext(string[] args)
    {
        var cs = Environment.GetEnvironmentVariable("Payments_SA_DB_CONNECTION")
                 ?? Environment.GetEnvironmentVariable("KORENET_SQL_CONNECTION_STRING")
                 ?? Environment.GetEnvironmentVariable("KORENET_SQL_SERVER_CONNECTION_STRING")
                 ?? throw new InvalidOperationException("PRODUCTION ENFORCEMENT: Set Payments_SA_DB_CONNECTION or KORENET_SQL_CONNECTION_STRING for EF migrations.");
        var opts = new DbContextOptionsBuilder<PaymentsSADbContext>()
            .UseKoreDb(cs, sqlserver: sqlOptions =>
                sqlOptions.MigrationsHistoryTable("__EFMigrationsHistory", "payments_sa"))
            .Options;
        return new PaymentsSADbContext(opts);
    }
}
