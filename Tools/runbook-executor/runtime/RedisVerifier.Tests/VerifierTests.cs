using KoreNet.RedisVerifier;
using Xunit;

public sealed class VerifierTests
{
    [Fact]
    public void UsesRealDotNetParserAndSecureBoundedOptions()
    {
        var options = Program.Parse("korenet-redis.redis.cache.windows.net:6380,password=synthetic,ssl=true,abortConnect=false,connectTimeout=90000");
        Assert.True(options.Ssl);
        Assert.Equal("korenet-redis.redis.cache.windows.net", options.SslHost);
        Assert.Equal(5000, options.ConnectTimeout);
        Assert.Equal(5000, options.AsyncTimeout);
        Assert.Equal(0, options.ConnectRetry);
        Assert.True(options.AbortOnConnectFail);
        Assert.False(options.AllowAdmin);
    }

    [Theory]
    [InlineData("")]
    [InlineData("localhost:6380,password=synthetic,ssl=true")]
    [InlineData("korenet-redis.redis.cache.windows.net:6379,password=synthetic,ssl=true")]
    [InlineData("korenet-redis.redis.cache.windows.net:6380,password=synthetic,ssl=false")]
    [InlineData("korenet-redis.redis.cache.windows.net:6380,ssl=true")]
    [InlineData("korenet-redis.redis.cache.windows.net:6380,password=synthetic,ssl=true,sslHost=other.invalid")]
    [InlineData("korenet-redis.redis.cache.windows.net:6380,other.invalid:6380,password=synthetic,ssl=true")]
    [InlineData("korenet-redis.redis.cache.windows.net:6380,password=synthetic,ssl=true,unknownOption=true")]
    public void RejectsUnsafeOrUnsupportedConfigurationWithoutNetwork(string value)
    {
        Assert.ThrowsAny<Exception>(() => Program.Parse(value));
    }

    [Fact]
    public async Task CliRedactsMalformedInputWithoutNetwork()
    {
        var originalIn = Console.In;
        var originalError = Console.Error;
        using var error = new StringWriter();
        try
        {
            Console.SetIn(new StringReader("localhost:6380,password=synthetic-sensitive,ssl=true"));
            Console.SetError(error);
            Assert.Equal(Program.ExitConfigRejected, await Program.Main([]));
            Assert.Equal("REDIS_CONFIG_REJECTED" + Environment.NewLine, error.ToString());
        }
        finally
        {
            Console.SetIn(originalIn);
            Console.SetError(originalError);
        }
    }

    [Theory]
    [InlineData("localhost:6380,password=synthetic-sensitive,ssl=true")]
    [InlineData("korenet-redis.redis.cache.windows.net:6379,password=synthetic-sensitive,ssl=true")]
    [InlineData("korenet-redis.redis.cache.windows.net:6380,password=synthetic-sensitive,ssl=false")]
    public async Task ReportsConfigRejectionWithoutRevealingTheConnectionString(string value)
    {
        var originalIn = Console.In;
        var originalError = Console.Error;
        var originalOut = Console.Out;
        using var error = new StringWriter();
        using var output = new StringWriter();
        try
        {
            Console.SetIn(new StringReader(value));
            Console.SetError(error);
            Console.SetOut(output);
            Assert.Equal(Program.ExitConfigRejected, await Program.Main([]));
            foreach (var stream in new[] { error.ToString(), output.ToString() })
            {
                Assert.DoesNotContain("synthetic-sensitive", stream);
                Assert.DoesNotContain("password", stream, StringComparison.OrdinalIgnoreCase);
            }
        }
        finally
        {
            Console.SetIn(originalIn);
            Console.SetError(originalError);
            Console.SetOut(originalOut);
        }
    }

    [Fact]
    public async Task RejectsSuppliedArgumentsBeforeReadingAnyInput()
    {
        Assert.Equal(Program.ExitInputRejected, await Program.Main(["unexpected"]));
    }

    [Fact]
    public void ExitCodesAreDistinctSoCallersCanDiscriminateFailures()
    {
        var codes = new[]
        {
            Program.ExitVerified, Program.ExitUnknownFailure, Program.ExitInputRejected,
            Program.ExitConfigRejected, Program.ExitAuthFailed, Program.ExitConnectFailed, Program.ExitTimeout,
        };
        Assert.Equal(codes.Length, codes.Distinct().Count());
    }
}