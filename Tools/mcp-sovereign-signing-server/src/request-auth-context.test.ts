import { authorizationFromMcpRequestInfo, currentRequestAuthorization, requestAuthorization, runWithRequestAuthorization } from './request-auth-context';

test('keeps authorization request-local across concurrent async work', async () => {
  const first = runWithRequestAuthorization('Bearer first', async () => {
    await new Promise(resolve => setTimeout(resolve, 5));
    return currentRequestAuthorization();
  });
  const second = runWithRequestAuthorization('Bearer second', async () => {
    await new Promise(resolve => setTimeout(resolve, 1));
    return currentRequestAuthorization();
  });
  await expect(first).resolves.toBe('Bearer first');
  await expect(second).resolves.toBe('Bearer second');
  expect(currentRequestAuthorization()).toBeUndefined();
});


test('prefers exact SDK request metadata and never fabricates a credential', () => {
  expect(authorizationFromMcpRequestInfo({ requestInfo: { headers: { authorization: 'Bearer exact' } } })).toBe('Bearer exact');
  expect(authorizationFromMcpRequestInfo({ requestInfo: { headers: { Authorization: 'Bearer exact' } } })).toBe('Bearer exact');
  expect(authorizationFromMcpRequestInfo({ requestInfo: { headers: {} } })).toBeUndefined();
  expect(authorizationFromMcpRequestInfo(undefined)).toBeUndefined();
});

test('uses AsyncLocalStorage only when SDK request metadata is absent', () => {
  runWithRequestAuthorization('Bearer fallback', () => {
    expect(requestAuthorization({ requestInfo: { headers: { authorization: 'Bearer exact' } } })).toBe('Bearer exact');
    expect(requestAuthorization({ requestInfo: { headers: {} } })).toBe('Bearer fallback');
  });
  expect(requestAuthorization(undefined)).toBeUndefined();
});
