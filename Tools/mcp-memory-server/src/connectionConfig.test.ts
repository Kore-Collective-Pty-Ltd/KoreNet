import { connectionConfigFromString, workloadIdentityConfig } from './connectionConfig';

const OPTS = { appName: 'mcp-test', requestTimeoutMs: 15000, poolMax: 5 };

describe('connectionConfigFromString', () => {
  it('rejects retired PostgreSQL URIs without echoing the secret', () => {
    const uri = 'postgresql://svc:<TEST_ONLY_SECRET>@example.test/fabric?sslmode=require';
    expect(() => connectionConfigFromString(uri, OPTS)).toThrow('PostgreSQL connection URIs are retired');
    try {
      connectionConfigFromString(uri, OPTS);
    } catch (err) {
      expect(String(err)).not.toContain('TEST_ONLY_SECRET');
    }
  });

  it('parses the ADO.NET Azure SQL Key Vault format (SQL auth)', () => {
    expect(connectionConfigFromString(
      'Server=tcp:example.database.windows.net,1433;Database=KoreNetProd;User ID=svc;Password=<TEST_ONLY_SECRET>;Encrypt=True;TrustServerCertificate=False',
      OPTS,
    )).toEqual({
      server: 'example.database.windows.net',
      port: 1433,
      database: 'KoreNetProd',
      user: 'svc',
      password: '<TEST_ONLY_SECRET>',
      pool: { max: 5, min: 0, idleTimeoutMillis: 30000 },
      options: { encrypt: true, trustServerCertificate: false, appName: 'mcp-test', requestTimeout: 15000, connectTimeout: 15000 },
    });
  });

  it('supports common ADO aliases, a custom port and TLS settings', () => {
    expect(connectionConfigFromString(
      'Data Source=example.test,14330;Initial Catalog=db;Uid=svc;Password=<TEST_ONLY_SECRET>;Encrypt=yes;Trust Server Certificate=yes',
      OPTS,
    )).toMatchObject({
      server: 'example.test',
      port: 14330,
      database: 'db',
      user: 'svc',
      password: '<TEST_ONLY_SECRET>',
      options: { encrypt: true, trustServerCertificate: true },
    });
  });

  it('maps Active Directory Default / Managed Identity to DefaultAzureCredential', () => {
    for (const mode of ['Active Directory Default', 'Active Directory Managed Identity', 'Active Directory MSI']) {
      expect(connectionConfigFromString(
        `Server=tcp:example.database.windows.net,1433;Database=db;Authentication=${mode}`,
        OPTS,
      )).toMatchObject({ authentication: { type: 'azure-active-directory-default', options: {} } });
    }
  });

  it('maps Active Directory Service Principal and requires a tenant', () => {
    const cs = 'Server=example.database.windows.net;Database=db;Authentication=Active Directory Service Principal;User Id=app-id;Password=<TEST_ONLY_SECRET>';
    expect(() => connectionConfigFromString(cs, OPTS)).toThrow('AZURE_TENANT_ID is required');
    expect(connectionConfigFromString(cs, { ...OPTS, tenantId: 'tenant' })).toMatchObject({
      authentication: {
        type: 'azure-active-directory-service-principal-secret',
        options: { clientId: 'app-id', clientSecret: '<TEST_ONLY_SECRET>', tenantId: 'tenant' },
      },
    });
  });

  it('allows semicolons inside brace-wrapped passwords', () => {
    expect(connectionConfigFromString(
      'Server=example.test;Database=db;User Id=svc;Password={<TEST_ONLY_SECRET>;part}}tail};Encrypt=true',
      OPTS,
    )).toMatchObject({ password: '<TEST_ONLY_SECRET>;part}tail' });
  });

  it('rejects missing required fields without echoing the secret', () => {
    expect(() => connectionConfigFromString('Server=example.test;Password=TEST_ONLY_SECRET', OPTS)).toThrow(
      'missing required fields: database',
    );
    expect(() => connectionConfigFromString('Server=example.test;Database=db;Password=TEST_ONLY_SECRET', OPTS)).toThrow(
      'missing required fields: user id',
    );
  });

  it('rejects malformed ports and unsupported auth modes', () => {
    expect(() => connectionConfigFromString('Server=example.test,abc;Database=db;User Id=svc', OPTS)).toThrow('port must be an integer');
    expect(() => connectionConfigFromString('Server=example.test;Database=db;Authentication=Active Directory Password;User Id=u;Password=p', OPTS)).toThrow('Unsupported Azure SQL Authentication mode');
  });
});

describe('workloadIdentityConfig', () => {
  it('builds a DefaultAzureCredential config with encryption enforced', () => {
    expect(workloadIdentityConfig({ server: 'tcp:example.database.windows.net', database: 'db' }, OPTS)).toEqual({
      server: 'example.database.windows.net',
      port: 1433,
      database: 'db',
      pool: { max: 5, min: 0, idleTimeoutMillis: 30000 },
      options: { encrypt: true, trustServerCertificate: false, appName: 'mcp-test', requestTimeout: 15000, connectTimeout: 15000 },
      authentication: { type: 'azure-active-directory-default', options: {} },
    });
  });

  it('fails closed without server or database', () => {
    expect(() => workloadIdentityConfig({ server: '', database: 'db' }, OPTS)).toThrow('SQL_SERVER and SQL_DATABASE');
  });
});
