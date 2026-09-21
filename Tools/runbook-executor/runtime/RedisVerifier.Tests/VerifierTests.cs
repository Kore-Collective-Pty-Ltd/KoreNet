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
            Assert.Equal(1, await Program.Main([]));
            Assert.Equal("REDIS_VERIFICATION_FAILED" + Environment.NewLine, error.ToString());
        }
        finally
        {
            Console.SetIn(originalIn);
            Console.SetError(originalError);
        }
    }
}