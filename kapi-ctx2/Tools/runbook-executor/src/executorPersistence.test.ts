import { executorStoreProvider } from './executorPersistence';
import { executorSqlConfig } from './executorPersistenceSql';

const sqlConn = 'Server=tcp:korenet-sql-san-prod.database.windows.net,1433;Database=KoreNetProd;Authentication=Active Directory Service Principal;User Id=client-id;Password=secret;Encrypt=True;TrustServerCertificate=False;Connection Timeout=15;Tenant Id=tenant-id';

test('provider is sqlserver-only and rejects postgres URIs fail-closed', () => {
  expect(executorStoreProvider({ EXECUTOR_SQL_CONNECTION_STRING: sqlConn })).toBe('sqlserver');
  expect(() => executorStoreProvider({ EXECUTOR_SQL_CONNECTION_STRING: 'postgresql://u:p@host/db' })).toThrow('Azure SQL only');
  expect(() => executorStoreProvider({ EXECUTOR_SQL_CONNECTION_STRING: 'postgres://u:p@host/db' })).toThrow('Azure SQL only');
  expect(() => executorStoreProvider({})).toThrow();
  expect(() => executorStoreProvider({ EXECUTOR_SQL_CONNECTION_STRING: 'Server=host;Database=db' })).not.toThrow();
});

test('SQL config requires the expected database and refuses weakened TLS', () => {
  const env = { EXECUTOR_SQL_CONNECTION_STRING: sqlConn, EXECUTOR_SQL_DATABASE: 'KoreNetProd' };
  const config = executorSqlConfig(env);
  expect(config.database).toBe('KoreNetProd');
  expect(config.server).toBe('korenet-sql-san-prod.database.windows.net');
  expect(config.options?.encrypt).toBe(true);
  expect(config.options?.trustServerCertificate).toBe(false);
  expect(() => executorSqlConfig({ EXECUTOR_SQL_CONNECTION_STRING: sqlConn, EXECUTOR_SQL_DATABASE: 'wrong' })).toThrow();
  expect(() => executorSqlConfig({ EXECUTOR_SQL_CONNECTION_STRING: sqlConn.replace('TrustServerCertificate=False', 'TrustServerCertificate=True'), EXECUTOR_SQL_DATABASE: 'KoreNetProd' })).toThrow();
  expect(() => executorSqlConfig({ EXECUTOR_SQL_CONNECTION_STRING: sqlConn.replace('Encrypt=True', 'Encrypt=False'), EXECUTOR_SQL_DATABASE: 'KoreNetProd' })).toThrow();
  expect(() => executorSqlConfig({})).toThrow();
});

test('service-principal auth requires client id, secret and tenant', () => {
  const env = { EXECUTOR_SQL_CONNECTION_STRING: sqlConn, EXECUTOR_SQL_DATABASE: 'KoreNetProd' };
  const config = executorSqlConfig(env);
  expect(config.authentication).toMatchObject({ type: 'azure-active-directory-service-principal-secret' });
  expect(() => executorSqlConfig({ EXECUTOR_SQL_CONNECTION_STRING: sqlConn.replace(';Tenant Id=tenant-id',''), EXECUTOR_SQL_DATABASE: 'KoreNetProd' })).toThrow('tenant');
});
