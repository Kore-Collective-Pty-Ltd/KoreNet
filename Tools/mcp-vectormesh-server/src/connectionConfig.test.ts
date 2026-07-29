import { connectionConfigFromString } from './connectionConfig';

describe('connectionConfigFromString', () => {
  it('passes PostgreSQL URIs through unchanged', () => {
    const uri = 'postgresql://user:secret@example.test:5432/fabric?sslmode=require';
    expect(connectionConfigFromString(uri)).toEqual({ connectionString: uri });
  });

  it('parses the ADO-style Key Vault connection format', () => {
    expect(connectionConfigFromString(
      'Host=example.test;Port=5432;Database=korenet_fabric;Username=svc;Password=secret;SSL Mode=Require;Trust Server Certificate=true',
    )).toEqual({
      host: 'example.test',
      port: 5432,
      database: 'korenet_fabric',
      user: 'svc',
      password: 'secret',
      ssl: { rejectUnauthorized: false },
    });
  });

  it('supports common ADO aliases and TLS verification', () => {
    expect(connectionConfigFromString(
      'Server=example.test;Initial Catalog=db;User Id=svc;Pwd=secret;SSL Mode=VerifyFull;Trust Server Certificate=no',
    )).toMatchObject({
      host: 'example.test',
      database: 'db',
      user: 'svc',
      password: 'secret',
      ssl: { rejectUnauthorized: true },
    });
  });

  it('allows semicolons inside brace-wrapped passwords', () => {
    expect(connectionConfigFromString(
      'Host=example.test;Database=db;Username=svc;Password={a;b}}c};SSL Mode=Require',
    )).toMatchObject({ password: 'a;b}c' });
  });

  it('rejects missing required fields without echoing the secret', () => {
    expect(() => connectionConfigFromString('Host=example.test;Password=do-not-echo')).toThrow(
      'missing required fields: database, user',
    );
  });

  it('rejects malformed ports', () => {
    expect(() => connectionConfigFromString(
      'Host=example.test;Port=abc;Database=db;Username=svc',
    )).toThrow('port must be an integer');
  });
});
