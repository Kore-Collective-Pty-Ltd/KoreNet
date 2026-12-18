const AZURE_REDIS_SUFFIXES = ['.redis.cache.windows.net', '.redis.azure.net'];

export function assertAzureManagedRedisUrl(value: string): void {
  let endpoint: URL;
  try {
    endpoint = new URL(value);
  } catch {
    throw new Error('Redis backend must be an Azure-managed TLS endpoint');
  }
  const hostname = endpoint.hostname.toLowerCase();
  const approvedHost = AZURE_REDIS_SUFFIXES.some(suffix => {
    if (!hostname.endsWith(suffix)) return false;
    const resource = hostname.slice(0, -suffix.length);
    return /^[a-z0-9](?:[a-z0-9-]*[a-z0-9])?$/.test(resource);
  });
  if (endpoint.protocol !== 'rediss:' || !approvedHost || endpoint.search || endpoint.hash
      || !/^\/(?:[0-9]+)?$/.test(endpoint.pathname || '/')) {
    throw new Error('Redis backend must be an Azure-managed TLS endpoint; self-hosted Redis is prohibited');
  }
}