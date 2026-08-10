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
