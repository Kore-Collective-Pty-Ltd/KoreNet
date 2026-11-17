using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Design;

namespace KoreNet.Posting.Data;

public sealed class PostingDbContextFactory : IDesignTimeDbContextFactory<PostingDbContext>
{
    public PostingDbContext CreateDbContext(string[] args)
    {
        var options = new DbContextOptionsBuilder<PostingDbContext>()
            .UseSqlServer("Server=(localdb)\\mssqllocaldb;Database=KoreNetPostingDesign;Trusted_Connection=True;TrustServerCertificate=True")
            .Options;
        return new PostingDbContext(options);
    }
}
