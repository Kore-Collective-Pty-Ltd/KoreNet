// node --experimental-strip-types --test frontend/tests/vipSession.test.mjs
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { beginSignIn, consumeSignIn, isSignInReturn, sessionClaims } from '../src/contexts/vipSession.ts';

const origin = 'https://portal.example';
const email = 'operator@example.com';
const response = '&m365_token=example&m365_email=operator%40example.com';
const claims = { email, sub: 'M365-operator', purpose: 'session', exp: Date.now() / 1000 + 600 };

function tab() {
  const values = new Map();
  return {
    setItem: (key, value) => values.set(key, value),
    getItem: key => values.get(key) ?? null,
    removeItem: key => values.delete(key),
  };
}

test('callback mounts the login page before the guarded dashboard and takes priority over storage', () => {
  const storage = tab();
  const target = new URL(beginSignIn(origin, storage) + response);
  assert.equal(target.pathname, '/login');
  assert.equal(target.search, '');
  assert.equal(isSignInReturn(target), true);
  assert.deepEqual(consumeSignIn(target.hash, storage), { token: 'example', email });
  assert.throws(() => consumeSignIn(target.hash, storage));
  assert.equal(isSignInReturn(new URL(origin + '/login')), false);
  assert.equal(isSignInReturn(new URL(origin + '/login#other')), false);
});

test('a different tab or superseded sign-in cannot replace the selected account', () => {
  const storage = tab();
  const first = new URL(beginSignIn(origin, storage) + response);
  const next = new URL(beginSignIn(origin, storage) + response);
  assert.throws(() => consumeSignIn(first.hash, storage));
  assert.throws(() => consumeSignIn(next.hash, tab()));
  assert.equal(consumeSignIn(next.hash, storage).email, email);
});

test('cancelled, incomplete, duplicate and expired returns cannot create a session', () => {
  for (const suffix of ['&m365_error=cancelled', '&m365_token=example', response + '&m365_token=two',
    response + '&m365_state=two', response + '&m365_error=cancelled', response + '&m365_email=two']) {
    const storage = tab();
    const target = new URL(beginSignIn(origin, storage) + suffix);
    assert.throws(() => consumeSignIn(target.hash, storage));
  }
  const storage = tab();
  const target = new URL(beginSignIn(origin, storage) + response);
  const expired = { ...storage, getItem: key => JSON.stringify({ ...JSON.parse(storage.getItem(key)), started: 1 }) };
  assert.throws(() => consumeSignIn(target.hash, expired));
});

test('new and restored sessions accept the API role string or a role array without creating permissions', () => {
  for (const fresh of [true, false]) {
    for (const roles of ['vault.read, accounts.read', ['vault.read', 'accounts.read']]) {
      const decoded = sessionClaims({ ...claims, roles }, email, fresh);
      assert.deepEqual(decoded.roles, ['vault.read', 'accounts.read']);
      assert.equal(decoded.permissions, undefined);
    }
    assert.deepEqual(sessionClaims(claims, email, fresh).roles, []);
  }
});

test('reject a different account, malformed role, wrong session purpose or expired token', () => {
  for (const patch of [{ email: 'tenant@example.com' }, { email: [email, 'other@example.com'] },
    { roles: [false] }, { role: [] }, { permissions: 'admin:*' }, { exp: 1 },
    { purpose: 'activation' }, { sub: 'different-flow' }]) {
    assert.throws(() => sessionClaims({ ...claims, ...patch }, email, true));
  }
  assert.throws(() => sessionClaims(claims, 'other@example.com'));
  assert.throws(() => sessionClaims({ ...claims, exp: 1 }, email));
});
