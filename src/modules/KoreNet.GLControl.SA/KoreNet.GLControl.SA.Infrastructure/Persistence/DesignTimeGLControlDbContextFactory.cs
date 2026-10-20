using System;
using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Design;
using KoreNet.Common.Persistence;

namespace KoreNet.GLControl.SA.Infrastructure.Persistence;

public class DesignTimeGLControlDbContextFactory : IDesignTimeDbContextFactory<GLControlDbContext>
{
    public GLControlDbContext CreateDbContext(string[] args)
    {
        var cs = Environment.GetEnvironmentVariable("GLControl_SA_DB_CONNECTION")
                 ?? Environment.GetEnvironmentVariable("KORENET_SQL_CONNECTION_STRING")
                 ?? Environment.GetEnvironmentVariable("KORENET_SQL_SERVER_CONNECTION_STRING")
                 ?? throw new InvalidOperationException("PRODUCTION ENFORCEMENT: Set GLControl_SA_DB_CONNECTION or KORENET_SQL_CONNECTION_STRING for EF migrations.");
        var opts = new DbContextOptionsBuilder<GLControlDbContext>()
            .UseKoreDb(cs)
            .Options;
        return new GLControlDbContext(opts);
    }
}
