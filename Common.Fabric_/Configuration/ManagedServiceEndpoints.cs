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

        public const string PostgresHost = "korenetprog.postgres.database.azure.com";
        public const int PostgresPort = 5432;

        public const string ServiceBusNamespace = "korenet-servicebus.servicebus.windows.net";
        public const int ServiceBusHttpsPort = 443;
        public const int ServiceBusAmqpTlsPort = 5671;

        public const string RedisConnectionPlaceholder = "${REDIS_CONNECTION_STRING}";
        public const string PostgresConnectionPlaceholder = "${ConnectionStrings__FabricDb}";
        public const string ServiceBusConnectionPlaceholder = "${SERVICEBUS_CONNECTION_STRING}";

        public const string RedisConnectionTemplate =
            "korenet-redis.redis.cache.windows.net:6380,password=${AZURE_REDIS_KEY},ssl=True,abortConnect=False";

        public const string PostgresConnectionTemplate =
            "Host=korenetprog.postgres.database.azure.com;Port=5432;Database=korenet;Username=${DB_USERNAME};Password=${DB_PASSWORD};SSL Mode=Require";
    }
}
