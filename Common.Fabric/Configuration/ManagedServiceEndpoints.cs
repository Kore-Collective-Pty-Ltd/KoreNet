<<<<<<< origin/main
namespace Common.Fabric.Configuration
{
    /// <summary>
    /// Canonical managed Azure endpoints — use in appsettings placeholders and Helm values.
    /// No in-cluster Redis, PostgreSQL, or RabbitMQ pods.
    /// </summary>
    public static class ManagedServiceEndpoints
    {
        public const string RedisHost = "korenet-redis.redis.cache.windows.net";
        public const int RedisSslPort = 6380;

        public const string SqlHost = "korenet-sql-san-prod.database.windows.net";
        public const int SqlPort = 1433;

        public const string ServiceBusNamespace = "korenet-sbus-alias.servicebus.windows.net";
        public const int ServiceBusHttpsPort = 443;
        public const int ServiceBusAmqpTlsPort = 5671;

        public const string RedisConnectionPlaceholder = "${REDIS_CONNECTION_STRING}";
        public const string SqlConnectionPlaceholder = "${ConnectionStrings__FabricSqlDb}";
        public const string ServiceBusConnectionPlaceholder = "${SERVICEBUS_CONNECTION_STRING}";

        public const string RedisConnectionTemplate =
            "korenet-redis.redis.cache.windows.net:6380,password=${AZURE_REDIS_KEY},ssl=True,abortConnect=False";

        public const string SqlConnectionTemplate =
            "Server=tcp:korenet-sql-san-prod.database.windows.net,1433;Database=KoreNetProd;Authentication=Active Directory Default;Encrypt=True;TrustServerCertificate=False";
    }
}
=======
namespace Common.Fabric.Configuration
{
    /// <summary>
    /// Canonical managed Azure endpoints — use in appsettings placeholders and Helm values.
    /// No in-cluster Redis, PostgreSQL, or RabbitMQ pods.
    /// </summary>
    public static class ManagedServiceEndpoints
    {
        public const string RedisHost = "korenet-redis.redis.cache.windows.net";
        public const int RedisSslPort = 6380;

        public const string SqlHost = "korenet-sql-san-prod.database.windows.net";
        public const int SqlPort = 1433;

        public const string ServiceBusNamespace = "korenet-servicebus.servicebus.windows.net";
        public const int ServiceBusHttpsPort = 443;
        public const int ServiceBusAmqpTlsPort = 5671;

        public const string RedisConnectionPlaceholder = "${REDIS_CONNECTION_STRING}";
        public const string SqlConnectionPlaceholder = "${ConnectionStrings__FabricSqlDb}";
        public const string ServiceBusConnectionPlaceholder = "${SERVICEBUS_CONNECTION_STRING}";

        public const string RedisConnectionTemplate =
            "korenet-redis.redis.cache.windows.net:6380,password=${AZURE_REDIS_KEY},ssl=True,abortConnect=False";

        public const string SqlConnectionTemplate =
            "Server=tcp:korenet-sql-san-prod.database.windows.net,1433;Database=KoreNetProd;Authentication=Active Directory Default;Encrypt=True;TrustServerCertificate=False";
    }
}
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
