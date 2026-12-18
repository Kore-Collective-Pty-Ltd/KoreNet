jest.mock('../utils/jwtHelper', () => ({
  verifyTokenSync: jest.fn(),
}));

jest.mock('../utils/logger', () => ({
  info: jest.fn(),
  warn: jest.fn(),
  error: jest.fn(),
}));

describe('CryptoHostAuth', () => {
  beforeEach(() => {
    jest.resetModules();
    jest.clearAllMocks();
    process.env.AUTH_SUPERADMIN_EMAILS = 'bryan@korenet.cloud,shaun-johannes';
    delete process.env.CRYPTOHOST_SUPERADMIN_TOKENS;
  });

  afterEach(() => {
    delete process.env.AUTH_SUPERADMIN_EMAILS;
    delete process.env.CRYPTOHOST_OPERATOR_IDENTITIES;
  });

  test('accepts the configured tenant-bound operator without granting superadmin', async () => {
    const tenantId = '11111111-1111-4111-8111-111111111111';
    const objectId = '22222222-2222-4222-8222-222222222222';
    process.env.CRYPTOHOST_OPERATOR_IDENTITIES = `${tenantId}:${objectId}`;
    const { verifyTokenSync } = require('../utils/jwtHelper');
    verifyTokenSync.mockReturnValue({ valid: true, decoded: { tid: tenantId, oid: objectId, roles: ['OPERATOR'] } });
    const { cryptohostAuth } = require('./cryptohostAuth');
    const req = { headers: { authorization: 'Bearer test-token' } };
    await expect(cryptohostAuth.getCurrentOperator(req)).resolves.toMatchObject({ tenantId, objectId, role: 'operator' });
    await expect(cryptohostAuth.getCurrentUser(req)).rejects.toThrow();
  });

  test('operator-status exposes only verified operator identity and does not unlock superadmin', async () => {
    const tenantId = '11111111-1111-4111-8111-111111111111';
    const objectId = '22222222-2222-4222-8222-222222222222';
    process.env.CRYPTOHOST_OPERATOR_IDENTITIES = `${tenantId}:${objectId}`;
    const { verifyTokenSync } = require('../utils/jwtHelper');
    verifyTokenSync.mockReturnValue({ valid: true, decoded: { tid: tenantId, oid: objectId, roles: ['operator'] } });
    const app = require('express')();
    app.use('/api/v1/cryptohost', require('../routes/authRoutes'));
    const request = require('supertest');
    const response = await request(app).get('/api/v1/cryptohost/operator-status').set('Authorization', 'Bearer test-token');
    expect(response.status).toBe(200);
    expect(response.body).toEqual({ authenticated: true, user: { tenantId, objectId, role: 'operator', authenticated_via: 'jwt_bearer_auth' } });
    expect((await request(app).get('/api/v1/cryptohost/operator-status')).status).toBe(401);
    expect((await request(app).get('/api/v1/cryptohost/superadmin').set('Authorization', 'Bearer test-token')).status).toBe(401);
  });

  test.each([
    { tid: '33333333-3333-4333-8333-333333333333' },
    { oid: '33333333-3333-4333-8333-333333333333' },
    { roles: ['viewer'] },
    { roles: ['superadmin'] },
    { tid: undefined },
    { oid: undefined },
  ])('rejects an operator with mismatched identity or role %j', async change => {
    const claims = { tid: '11111111-1111-4111-8111-111111111111', oid: '22222222-2222-4222-8222-222222222222', roles: ['operator'] };
    process.env.CRYPTOHOST_OPERATOR_IDENTITIES = `${claims.tid}:${claims.oid}`;
    const { verifyTokenSync } = require('../utils/jwtHelper');
    verifyTokenSync.mockReturnValue({ valid: true, decoded: { ...claims, ...change } });
    const { cryptohostAuth } = require('./cryptohostAuth');
    await expect(cryptohostAuth.getCurrentOperator({ headers: { authorization: 'Bearer test-token' } })).rejects.toThrow();
  });

  test('rejects an invalid token or an unconfigured operator', async () => {
    const { verifyTokenSync } = require('../utils/jwtHelper');
    const { cryptohostAuth } = require('./cryptohostAuth');
    const req = { headers: { authorization: 'Bearer test-token' } };
    verifyTokenSync.mockReturnValue({ valid: false });
    await expect(cryptohostAuth.getCurrentOperator(req)).rejects.toThrow();
    verifyTokenSync.mockReturnValue({ valid: true, decoded: { tid: '11111111-1111-4111-8111-111111111111', oid: '22222222-2222-4222-8222-222222222222', roles: ['operator'] } });
    await expect(cryptohostAuth.getCurrentOperator(req)).rejects.toThrow();
  });

  test('authorizes an allow-listed superadmin JWT as its verified principal', async () => {
    const { verifyTokenSync } = require('../utils/jwtHelper');
    verifyTokenSync.mockReturnValue({
      valid: true,
      decoded: { sub: 'shaun-johannes', roles: ['superadmin'] },
    });
    const { cryptohostAuth } = require('./cryptohostAuth');

    await expect(
      cryptohostAuth.getCurrentUser({
        headers: { authorization: 'Bearer signed-token' },
      }),
    ).resolves.toEqual({
      email: 'shaun-johannes',
      role: 'superadmin',
      authenticated_via: 'jwt_bearer_auth',
    });
  });

  test('uses an allow-listed subject when another identity claim is not authorized', async () => {
    const { verifyTokenSync } = require('../utils/jwtHelper');
    verifyTokenSync.mockReturnValue({
      valid: true,
      decoded: {
        email: 'email-not-established@example.invalid',
        sub: 'shaun-johannes',
        roles: 'viewer,superadmin',
      },
    });
    const { cryptohostAuth } = require('./cryptohostAuth');

    await expect(
      cryptohostAuth.getCurrentUser({
        headers: { authorization: 'Bearer signed-token' },
      }),
    ).resolves.toMatchObject({ email: 'shaun-johannes' });
  });

  test('rejects a verified JWT whose principal is not allow-listed', async () => {
    const { verifyTokenSync } = require('../utils/jwtHelper');
    verifyTokenSync.mockReturnValue({
      valid: true,
      decoded: { sub: 'unknown-user', roles: ['superadmin'] },
    });
    const { cryptohostAuth } = require('./cryptohostAuth');

    await expect(
      cryptohostAuth.getCurrentUser({
        headers: { authorization: 'Bearer signed-token' },
      }),
    ).rejects.toThrow('Principal is not authorized');
  });

  test('rejects an allow-listed principal without the superadmin role', async () => {
    const { verifyTokenSync } = require('../utils/jwtHelper');
    verifyTokenSync.mockReturnValue({
      valid: true,
      decoded: { sub: 'shaun-johannes', roles: ['viewer'] },
    });
    const { cryptohostAuth } = require('./cryptohostAuth');

    await expect(
      cryptohostAuth.getCurrentUser({
        headers: { authorization: 'Bearer signed-token' },
      }),
    ).rejects.toThrow('Principal is not authorized');
  });
});
