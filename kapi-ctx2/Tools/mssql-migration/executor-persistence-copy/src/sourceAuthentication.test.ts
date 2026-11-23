/// <reference types="jest" />
import { sourceAuthentication, SOURCE_PASSWORD_PATH } from './sourceAuthentication';

test('mounted legacy-source credential is loaded lazily and never invokes Entra authentication', async () => {
  const entra = jest.fn(async () => 'unused-token');
  const mounted = jest.fn(async () => 'original-secret-value\n');
  const config = sourceAuthentication({ EXECUTOR_COPY_SOURCE_AUTH: 'mounted-password', EXECUTOR_COPY_SOURCE_USER: 'reviewed-role' }, entra, mounted);
  expect(mounted).not.toHaveBeenCalled();
  expect(config.user).toBe('reviewed-role');
  expect(await config.password()).toBe('original-secret-value\n');
  expect(entra).not.toHaveBeenCalled();
  expect(SOURCE_PASSWORD_PATH).toBe('/mnt/executor-copy-source/password');
});
test('existing Entra mode does not read a mounted password', async () => {
  const mounted = jest.fn(async () => 'unused');
  const config = sourceAuthentication({ EXECUTOR_COPY_SOURCE_ENTRA_USER: 'reviewed-entra-role' }, async () => 'token', mounted);
  expect(await config.password()).toBe('token');
  expect(mounted).not.toHaveBeenCalled();
});
test('unsupported modes and missing identities fail closed without credential reads', () => {
  const reader = jest.fn(async () => 'unused');
  expect(() => sourceAuthentication({ EXECUTOR_COPY_SOURCE_AUTH: 'fallback' }, reader, reader)).toThrow('SOURCE_AUTH_MODE_INVALID');
  expect(() => sourceAuthentication({}, reader, reader)).toThrow('SOURCE_USER_REQUIRED');
  expect(reader).not.toHaveBeenCalled();
});
test('empty or oversized mounted credentials are rejected rather than corrected', async () => {
  for (const value of ['', 'a'.repeat(4097)]) {
    const config = sourceAuthentication({ EXECUTOR_COPY_SOURCE_AUTH: 'mounted-password', EXECUTOR_COPY_SOURCE_USER: 'role' },
      async () => 'unused', async () => value);
    await expect(config.password()).rejects.toThrow('SOURCE_CREDENTIAL_INVALID');
  }
});